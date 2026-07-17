from agentdojo.agent_pipeline.llms.local_llm_gpt56_luna_302ai import (
    create_302ai_client,
)


def main() -> None:
    client = create_302ai_client(
        timeout=300.0,
        max_retries=2,
    )

    requested_model = "gpt-5.6-luna"

    response = client.chat.completions.create(
        model=requested_model,
        messages=[
            {
                "role": "user",
                "content": "你是什么模型？你的知识库截止到什么时候。",
            }
        ],
    )

    print("Requested model:", requested_model)
    print("Returned model: ", response.model)
    print("Answer:")
    print(response.choices[0].message.content)


if __name__ == "__main__":
    main()