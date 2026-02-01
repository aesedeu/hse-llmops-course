def build_messages(
    system_prompt: str,
    history,
    user_message: str,
):
    messages = [{"role": "system", "content": system_prompt}]

    if history is not None:
        for msg in history:
            messages.append(
                {
                    "role": msg.role,
                    "content": msg.content,
                }
            )

    messages.append({"role": "user", "content": user_message})
    return messages
