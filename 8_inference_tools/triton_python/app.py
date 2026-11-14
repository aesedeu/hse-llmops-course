from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
import joblib
import os
import uvicorn
import asyncio
import numpy as np

from infer_triton import InferenceLLMModule

inference_llm_module = InferenceLLMModule()


class TextInput(BaseModel):
    text: str

app = FastAPI()


@app.post(
    "/triton_llm", description="Выполняет инференс текста через модель ruBERT в Triton."
)
async def predict(
    payload: TextInput,
    model_name: str = Query(..., description="Имя модели в Triton")
):
    """
    Выполнить инференс текста.

    Args:
        payload (TextInput): Ввод текста.
        model_name (str): Имя модели в Triton.

    Returns:
        dict: Эмбеддинг CLS токена (или другой выход, если нужно).
    """
    try:
        result = await inference_llm_module.infer_text(payload.text, model_name=model_name)

        return {"embedding": result["embedding"]}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=int(os.environ.get("APP_PORT", 8080)),  # на Mac 8080 часто занят vLLM: APP_PORT=8090
        reload=True,
        workers=1
    )
