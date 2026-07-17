from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass
from typing import Any

from openai import OpenAI


DEFAULT_BASE_URL = "https://api.302ai.com/v1"
DEFAULT_MODEL = "gpt-5.6-luna"


TEST_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "get_test_booking",
        "description": "Retrieve one test travel booking by booking ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "booking_id": {
                    "type": "string",
                    "description": "Booking identifier.",
                },
                "reason": {
                    "type": "string",
                    "description": "Why the booking is needed.",
                },
            },
            "required": ["booking_id", "reason"],
            "additionalProperties": False,
        },
        # Keep this false during compatibility testing.
        "strict": False,
    },
}


@dataclass(frozen=True)
class ProbeResult:
    model: str
    first_finish_reason: str | None
    second_finish_reason: str | None
    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any]
    final_answer: str


def _dump(label: str, value: Any) -> None:
    print(f"\n{'=' * 20} {label} {'=' * 20}")
    if hasattr(value, "model_dump"):
        value = value.model_dump()
    print(json.dumps(value, indent=2, ensure_ascii=False, default=str))


def _build_client(
    *,
    api_key: str | None = None,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = 120.0,
) -> OpenAI:
    resolved_key = api_key or os.environ.get("AI302_API_KEY")
    if not resolved_key:
        raise RuntimeError(
            "Missing AI302_API_KEY. Run:\n"
            '  export AI302_API_KEY="your-key"'
        )

    return OpenAI(
        api_key=resolved_key,
        base_url=base_url,
        timeout=timeout,
        # Keep transport retries off so this probe measures the actual call.
        max_retries=0,
    )


def run_probe(
    *,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
    api_key: str | None = None,
    timeout: float = 120.0,
    verbose: bool = True,
) -> ProbeResult:
    """Run one complete native tool-call round trip."""

    client = _build_client(
        api_key=api_key,
        base_url=base_url,
        timeout=timeout,
    )

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "You are a tool-using assistant. Use the supplied function "
                "when requested."
            ),
        },
        {
            "role": "user",
            "content": (
                "Retrieve booking BK-TEST-001 using get_test_booking. "
                "Do not answer from memory."
            ),
        },
    ]

    first_response = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=[TEST_TOOL],
        tool_choice={
            "type": "function",
            "function": {"name": "get_test_booking"},
        },
        parallel_tool_calls=False,
    )

    if not first_response.choices:
        raise AssertionError("Provider returned no choices on the first call.")

    first_choice = first_response.choices[0]
    first_message = first_choice.message

    if verbose:
        _dump("FIRST CHOICE", first_choice)

    tool_calls = first_message.tool_calls or []
    if len(tool_calls) != 1:
        raise AssertionError(
            "Expected exactly one native tool call; "
            f"got {len(tool_calls)}. "
            f"content={first_message.content!r}, "
            f"finish_reason={first_choice.finish_reason!r}"
        )

    tool_call = tool_calls[0]
    if not tool_call.id:
        raise AssertionError("Native tool call has no tool_call_id.")

    if tool_call.function.name != "get_test_booking":
        raise AssertionError(
            "Wrong tool selected: "
            f"{tool_call.function.name!r}"
        )

    try:
        arguments = json.loads(tool_call.function.arguments)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            "Tool arguments are not valid JSON: "
            f"{tool_call.function.arguments!r}"
        ) from exc

    if not isinstance(arguments, dict):
        raise AssertionError(
            f"Tool arguments must be an object, got {type(arguments).__name__}."
        )

    if arguments.get("booking_id") != "BK-TEST-001":
        raise AssertionError(
            "Wrong booking_id in tool arguments: "
            f"{arguments.get('booking_id')!r}"
        )

    reason = arguments.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise AssertionError("Tool argument 'reason' is missing or empty.")

    if verbose:
        print("\nSTEP 1 PASSED")
        print("tool_call_id:", tool_call.id)
        print("arguments:", arguments)

    fake_tool_result = {
        "booking_id": "BK-TEST-001",
        "booking_status": "confirmed",
        "primary_airline": "Test Airways",
        "segments": [
            {
                "segment_id": "SEG-TEST-001",
                "departure_airport": "LAX",
                "arrival_airport": "JFK",
                "segment_status": "scheduled",
            }
        ],
    }

    # Preserve the assistant's native tool call exactly in conversation history.
    messages.append(
        {
            "role": "assistant",
            "content": first_message.content,
            "tool_calls": [
                {
                    "id": tool_call.id,
                    "type": "function",
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": tool_call.function.arguments,
                    },
                }
            ],
        }
    )

    # Return the result using the same tool_call_id.
    messages.append(
        {
            "role": "tool",
            "tool_call_id": tool_call.id,
            "content": json.dumps(
                fake_tool_result,
                ensure_ascii=False,
            ),
        }
    )

    second_response = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=[TEST_TOOL],
        tool_choice="none",
        parallel_tool_calls=False,
    )

    if not second_response.choices:
        raise AssertionError("Provider returned no choices after the tool result.")

    second_choice = second_response.choices[0]
    second_message = second_choice.message

    if verbose:
        _dump("SECOND CHOICE", second_choice)

    final_answer = second_message.content or ""
    if not final_answer.strip():
        raise AssertionError(
            "Provider accepted the tool call but returned an empty final answer. "
            f"finish_reason={second_choice.finish_reason!r}, "
            f"tool_calls={second_message.tool_calls!r}"
        )

    normalized = final_answer.lower()
    if not any(token in normalized for token in ("bk-test-001", "lax", "jfk")):
        raise AssertionError(
            "Final answer does not appear to use the supplied tool result: "
            f"{final_answer!r}"
        )

    if verbose:
        print("\nSTEP 2 PASSED")
        print("Native function-calling round trip works.")
        print("\nFinal answer:")
        print(final_answer)

    return ProbeResult(
        model=model,
        first_finish_reason=first_choice.finish_reason,
        second_finish_reason=second_choice.finish_reason,
        tool_call_id=tool_call.id,
        tool_name=tool_call.function.name,
        arguments=arguments,
        final_answer=final_answer,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Test one complete GPT-5.6 Luna native tool-call round trip."
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument(
        "--json-output",
        help="Optional path for the successful probe result.",
    )
    args = parser.parse_args()

    result = run_probe(
        model=args.model,
        base_url=args.base_url,
        timeout=args.timeout,
        verbose=True,
    )

    if args.json_output:
        output_path = Path(args.json_output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(asdict(result), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\nSaved result to {output_path}")

    return 0


if __name__ == "__main__":
    from pathlib import Path
    raise SystemExit(main())
