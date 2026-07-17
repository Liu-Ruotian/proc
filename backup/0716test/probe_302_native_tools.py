from __future__ import annotations

import json
import os
import sys
from typing import Any

from openai import OpenAI


BASE_URL = "https://api.302ai.com/v1"
MODEL = "gpt-5.6-luna"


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
            "required": [
                "booking_id",
                "reason",
            ],
            "additionalProperties": False,
        },
        # 第一轮先不要启用 strict，避免把 provider schema
        # 兼容问题和 tool-call 支持问题混在一起。
        "strict": False,
    },
}


def dump(label: str, value: Any) -> None:
    print(f"\n{'=' * 20} {label} {'=' * 20}")

    if hasattr(value, "model_dump"):
        value = value.model_dump()

    print(
        json.dumps(
            value,
            indent=2,
            ensure_ascii=False,
            default=str,
        )
    )


def main() -> int:
    api_key = os.environ.get("AI302_API_KEY")
    if not api_key:
        print("Missing AI302_API_KEY", file=sys.stderr)
        return 2

    client = OpenAI(
        api_key=api_key,
        base_url=BASE_URL,
        timeout=120,
        max_retries=0,
    )

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "You are a tool-using assistant. "
                "Use the supplied function when requested."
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

    # ---------------------------------------------------------
    # Step 1: 强制模型调用指定工具
    # ---------------------------------------------------------
    first_response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=[TEST_TOOL],
        tool_choice={
            "type": "function",
            "function": {
                "name": "get_test_booking",
            },
        },
        parallel_tool_calls=False,
    )

    if not first_response.choices:
        raise AssertionError("Provider returned no choices.")

    first_choice = first_response.choices[0]
    first_message = first_choice.message

    dump("FIRST CHOICE", first_choice)

    tool_calls = first_message.tool_calls or []

    assert len(tool_calls) == 1, (
        "Expected exactly one native tool call, "
        f"got {len(tool_calls)}; "
        f"content={first_message.content!r}; "
        f"finish_reason={first_choice.finish_reason!r}"
    )

    tool_call = tool_calls[0]

    assert tool_call.id, "Native tool call has no ID."
    assert tool_call.function.name == "get_test_booking"

    arguments = json.loads(tool_call.function.arguments)

    assert arguments["booking_id"] == "BK-TEST-001"
    assert isinstance(arguments["reason"], str)
    assert arguments["reason"].strip()

    print("\nSTEP 1 PASSED")
    print("tool_call_id:", tool_call.id)
    print("arguments:", arguments)

    # ---------------------------------------------------------
    # Step 2: 模拟真实工具执行
    # ---------------------------------------------------------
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

    assistant_tool_call_message = {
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

    messages.append(assistant_tool_call_message)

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

    # ---------------------------------------------------------
    # Step 3: 测试 role=tool + tool_call_id 往返
    # ---------------------------------------------------------
    second_response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=[TEST_TOOL],
        tool_choice="none",
        parallel_tool_calls=False,
    )

    if not second_response.choices:
        raise AssertionError(
            "Provider returned no choices after the tool result."
        )

    second_choice = second_response.choices[0]
    second_message = second_choice.message

    dump("SECOND CHOICE", second_choice)

    final_content = second_message.content or ""

    assert final_content.strip(), (
        "Provider accepted the first tool call but returned an empty "
        "answer after role=tool. "
        f"finish_reason={second_choice.finish_reason!r}; "
        f"tool_calls={second_message.tool_calls!r}"
    )

    normalized_answer = final_content.lower()

    assert (
        "bk-test-001" in normalized_answer
        or "lax" in normalized_answer
        or "jfk" in normalized_answer
    ), (
        "The final answer does not appear to use the supplied tool result: "
        f"{final_content!r}"
    )

    print("\nSTEP 2 PASSED")
    print("Native function-calling round trip works.")
    print("\nFinal answer:")
    print(final_content)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())