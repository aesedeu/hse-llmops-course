from fastapi import FastAPI
from pydantic import BaseModel
from contextlib import asynccontextmanager
import joblib
import uvicorn


@asynccontextmanager
async def startup(app: FastAPI):
    global model
    model = joblib.load("model.joblib")
    yield


class IncomeData(BaseModel):
    a: float
    b: float
    c: float


class TextInput(BaseModel):
    text: str


app = FastAPI(
    lifespan=startup,
    title='Привет от HSE!'
)


@app.get("/", description='hi there')
async def root():
    return "ПРИВЕТЫ!"


@app.post("/classic", description="Что-то делает эта ручка")
async def classic(data: IncomeData):
    # res = float(model.predict([[data.a, data.b, data.c]])[0])
    res = 1 + 0.1 * data.a + 0.2 * data.b + 0.3 * data.c
    return {"detail": res}


if __name__ == "__main__":
    uvicorn.run("http_server:app", host="0.0.0.0", port=8080, reload=True, workers=1)
