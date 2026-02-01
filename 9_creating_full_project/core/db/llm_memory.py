def build_messages(
    system_prompt: str,
    history,
    user_message: str,
):
    """
    Строит список сообщений для LLM в формате:
    [
        {"role": "system", "content": ...},
        {"role": "user", "content": ...},
        {"role": "assistant", "content": ...},
        ...
    ]
    Использует схему Message (user_content + assistant_content + reasoning_content)
    """

    messages = [{"role": "system", "content": system_prompt}]

    if history:
        for msg in history:
            messages.append({"role": "user", "content": msg.user_content})
            messages.append({"role": "assistant", "content": msg.assistant_content})
            # messages.append({"role": "assistant_reasoning", "content": msg.reasoning_content})

    # текущее сообщение пользователя
    messages.append({"role": "user", "content": user_message})

    return messages
