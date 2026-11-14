from langchain_openai import ChatOpenAI
from openai import OpenAI

from app.config import API_KEY, BASE_URL, MODEL_NAME


def probe_llm(timeout: float = 15.0) -> None:
    """Lightweight availability check: a 1-token completion via LiteLLM.

    Raises if the model is missing, LiteLLM is down, or the backend vLLM is
    unreachable — used at startup to fail fast with a clear reason.
    """
    client = OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=timeout, max_retries=0)
    client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": "ping"}],
        max_tokens=1,
    )


def make_llm(temperature: float = 0.0) -> ChatOpenAI:
    return ChatOpenAI(
        model=MODEL_NAME,
        base_url=BASE_URL,
        api_key=API_KEY,
        temperature=temperature,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
