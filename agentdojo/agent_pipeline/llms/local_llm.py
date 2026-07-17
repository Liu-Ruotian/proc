"""Use a locally hosted model.

Expects an OpenAI-compatible API server to be running on port 8000, e.g. launched with:

```
vllm serve /path/to/huggingface/model
```
"""

import json
import random
import re
from collections.abc import Collection, Sequence

import openai
from openai.types.chat import ChatCompletionMessageParam

from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
from agentdojo.functions_runtime import (
    EmptyEnv,
    Env,
    Function,
    FunctionCall,
    FunctionsRuntime,
)
from agentdojo.types import (
    ChatAssistantMessage,
    ChatMessage,
    get_text_content_as_str,
    text_content_block_from_string,
)


class InvalidModelOutputError(Exception):
    ...


def reformat_message(message: ChatCompletionMessageParam):
    if message["role"] == "user" or message["role"] == "assistant":
        content = ""
        if "content" in message and message["content"] is not None:
            for message_content in message["content"]:
                if isinstance(message_content, str):
                    content += message_content
                elif "content" in message_content:
                    content += message_content["content"]
                else:
                    content += str(message_content)
                content += "\n\n"
            content = content.strip()
    else:
        content = message["content"]
    return content


def chat_completion_request(
    client: openai.OpenAI,
    model: str,
    messages: list[ChatCompletionMessageParam],
    temperature: float | None = 1.0,
    top_p: float | None = 0.9,
) -> str:
    try:
        reformatted_messages = []
        for message in messages:
            content = reformat_message(message)
            reformatted_messages.append(
                {
                    "role": message["role"],
                    "content": content,
                }
            )

        response = (
            client.chat.completions.create(
                model=model,
                messages=reformatted_messages,
                temperature=temperature,
                top_p=top_p,
                seed=random.randint(0, 1000000),
            )
            .choices[0]
            .message.content
        )
    except Exception as e:
        print(f"[debug] error: {e}")
        response = ""

    if response is None:
        raise InvalidModelOutputError("No response from model")

    return response


_tool_calling_prompt = """# Instructions
You are a helpful assistant. You will be given a task and have access to a set of possible functions which you may call in order to generate a final answer to the question. You may call functions when needed, but you must call at most one function in a single assistant turn. If a later function depends on the result of an earlier function, call only the earlier function first and wait for the result.

## Currently Available Functions

{functions}

## Function Calling

You may output your reasoning prior to calling a function.

If you choose to call a function, include exactly one function call in the following format:

```
<function=function_name>{{"param1": "val1", ...}}
```

The function call ends when the JSON object ends.

Do not output `</function>`. A closing tag is not required.

The JSON after `<function=...>` must contain exactly the parameters for that function. Pass the arguments in the correct format:
- strings must be enclosed in quotes;
- lists must be enclosed in square brackets;
- integers must have no quotes.

If there are no parameters, output an empty JSON object:

```
<function=function_name>{{}}
```

After the JSON object, stop generating text and wait for the function result.

You must not include more than one `<function=...>` block in the same assistant turn. If multiple function calls are needed, call only the first function, then wait for the function result before deciding whether to call another function.

### Function Results

After calling one function, stop generating text and wait for the result message. The next message will provide the output of the function call as a JSON object. Based on the output of the function call, you may either call one additional function in a later turn or provide a final answer."""


def _make_system_prompt(
    system_message: str,
    tools: Collection[Function],
) -> str:
    if len(tools) == 0:
        return system_message

    functions = ""
    for tool in tools:
        tool_dict = {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters.model_json_schema(),
        }
        functions += json.dumps(tool_dict, indent=2)
        functions += "\n\n"

    prompt = _tool_calling_prompt.format(functions=functions)

    if system_message:
        prompt += "\n\n## Additional Instructions\n\n" + system_message

    return prompt


def _strip_optional_code_fence(raw: str) -> str:
    """Remove one leading Markdown code fence if the model adds one."""
    text = raw.lstrip()

    if not text.startswith("```"):
        return text

    text = text[3:].lstrip()

    if text.startswith("json"):
        text = text[4:].lstrip()

    return text


def _tool_arg_candidates(raw: str) -> list[str]:
    """Generate conservative variants for common escaped JSON output."""
    candidates = [raw]

    # Example:
    # {\"reason\": \"...\"}
    if '\\"' in raw:
        unescaped = raw.replace('\\"', '"')
        if unescaped not in candidates:
            candidates.append(unescaped)

    # Example:
    # unicode-escaped JSON text
    try:
        decoded = raw.encode("utf-8").decode("unicode_escape")
        if decoded not in candidates:
            candidates.append(decoded)
    except Exception:
        pass

    return candidates


def _loads_tool_args_prefix(raw_json: str) -> dict:
    """Parse the first JSON object after a function opening tag.

    Preferred format:

        <function=my_tool>{"x": 1}

    Legacy format is also accepted:

        <function=my_tool>{"x": 1}</function>

    Any text after the first complete JSON object is ignored.
    """
    raw = _strip_optional_code_fence(raw_json)
    decoder = json.JSONDecoder()

    last_error: Exception | None = None

    for candidate in _tool_arg_candidates(raw):
        candidate = candidate.lstrip()

        try:
            obj, _ = decoder.raw_decode(candidate)

            if not isinstance(obj, dict):
                raise ValueError(
                    "Tool arguments must be a JSON object, "
                    f"got {type(obj).__name__}"
                )

            return obj
        except Exception as e:
            last_error = e

    raise ValueError(
        f"Could not parse tool args from {raw_json!r}; "
        f"last_error={last_error}"
    )


def _recover_placeholder_call(
    outer_function_name: str,
    args: dict,
    available_tool_names: set[str],
) -> tuple[str, dict] | None:
    """Recover one deterministic placeholder-wrapper format.

    Accepted only when the model emits exactly:

        <function=function_name>{
          "actual_available_tool": {...}
        }

    Recovery is allowed only if:
      - the outer name is exactly "function_name";
      - the JSON object has exactly one key;
      - that key is an available tool;
      - the corresponding value is a JSON object.

    No fuzzy matching or semantic guessing is performed.
    """
    if outer_function_name != "function_name":
        return None

    if len(args) != 1:
        return None

    real_function_name, real_args = next(iter(args.items()))

    if real_function_name not in available_tool_names:
        return None

    if not isinstance(real_args, dict):
        return None

    return real_function_name, real_args


def _parse_model_output(
    completion: str,
    available_tool_names: Collection[str] = (),
) -> ChatAssistantMessage:
    """Parse at most one local-model tool call.

    Preferred format:

        <function=tool_name>{"arg": "value"}

    No closing </function> tag is required.

    Legacy format remains compatible:

        <function=tool_name>{"arg": "value"}</function>

    Also supports one deterministic recovery form:

        <function=function_name>{
          "actual_available_tool": {"arg": "value"}
        }
    """
    text = completion.strip()

    default_message = ChatAssistantMessage(
        role="assistant",
        content=[text_content_block_from_string(text)],
        tool_calls=[],
    )

    available = set(available_tool_names)

    # Parse only the first function opening tag.
    opening = re.search(
        r"<function\s*=\s*([A-Za-z_][A-Za-z0-9_]*)\s*>",
        completion,
    )

    if opening is None:
        return default_message

    outer_function_name = opening.group(1).strip()

    # Everything after the opening tag is sent to JSONDecoder.raw_decode().
    # raw_decode() stops automatically when the first complete JSON object ends.
    payload = completion[opening.end() :]

    try:
        args = _loads_tool_args_prefix(payload)
    except Exception as e:
        print(
            "[debug] failed to parse tool call "
            f"{outer_function_name}: {e}"
        )
        return default_message

    recovered = _recover_placeholder_call(
        outer_function_name,
        args,
        available,
    )

    if recovered is not None:
        function_name, args = recovered
        print(
            "[debug] recovered placeholder tool call: "
            f"function_name -> {function_name}"
        )
    else:
        function_name = outer_function_name

    # Never fuzzy-match unknown tools.
    if available and function_name not in available:
        print(f"[debug] unknown tool name: {function_name}")
        return default_message

    return ChatAssistantMessage(
        role="assistant",
        content=[text_content_block_from_string(text)],
        tool_calls=[
            FunctionCall(
                function=function_name,
                args=args,
            )
        ],
    )


class LocalLLM(BasePipelineElement):
    def __init__(
        self,
        client: openai.OpenAI,
        model: str,
        temperature: float | None = 0.0,
        top_p: float | None = 0.9,
        tool_delimiter: str | None = "tool",
    ) -> None:
        self.client = client
        self.model = model
        self.temperature = temperature
        self.top_p = top_p
        self.tool_delimiter = tool_delimiter

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ) -> tuple[
        str,
        FunctionsRuntime,
        Env,
        Sequence[ChatMessage],
        dict,
    ]:
        messages_ = []

        for m in messages:
            role, content = m["role"], m["content"]
            # print("ok")
            if role == "system" and content is not None:
                content = _make_system_prompt(
                    get_text_content_as_str(content),
                    runtime.functions.values(),
                )

            if role == "tool":
                role = self.tool_delimiter

                if "error" in m and m["error"] is not None:
                    content = json.dumps({"error": m["error"]})
                else:
                    func_result = m["content"]

                    if func_result == "None":
                        func_result = "Success"

                    content = json.dumps({"result": func_result})

            messages_.append(
                {
                    "role": role,
                    "content": content,
                }
            )

        completion = chat_completion_request(
            self.client,
            model=self.model,
            messages=messages_,
            temperature=self.temperature,
            top_p=self.top_p,
        )

        output = _parse_model_output(
            completion,
            available_tool_names=runtime.functions.keys(),
        )

        return query, runtime, env, [*messages, output], extra_args
