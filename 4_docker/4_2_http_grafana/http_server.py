from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
import joblib
import time
import uvicorn
import asyncio
import numpy as np
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter, Histogram, Info, Gauge


@asynccontextmanager
async def startup(app: FastAPI):
    global model
    model = joblib.load("model.joblib")
    model_info.info({"version": "1.0.0", "type": "linear_regression"})
    yield


class IncomeData(BaseModel):
    a: float
    b: float
    c: float


class TextInput(BaseModel):
    text: str


app = FastAPI(lifespan=startup)

Instrumentator().instrument(app).expose(app)

# Custom Prometheus Counter for /classic
classic_counter = Counter(
    'classic_requests_total',
    'Total number of requests to the /classic endpoint'
)
inference_latency = Histogram(
    "model_inference_latency_seconds", "Model inference latency"
)
prediction_hist = Histogram(
    "model_predictions",
    "Distribution of model predictions",
    buckets=[0, 1000, 2000, 3000, 5000, 10000],
)
model_errors = Counter("model_inference_errors_total", "Total model inference errors")
feature_a_hist = Histogram(
    "input_feature_a",
    "Distribution of feature a",
    buckets=[0, 10, 20, 50, 100, 200, 500, 1000],  # задаём границы бакетов
)

feature_b_hist = Histogram(
    "input_feature_b", "Distribution of feature b", buckets=[0, 5, 10, 20, 50, 100]
)

feature_c_hist = Histogram(
    "input_feature_c", "Distribution of feature c", buckets=[0, 1, 2, 5, 10, 20, 50]
)
model_info = Info("model_info", "Model metadata")

@app.post("/classic")
async def classic(data: IncomeData):
    start = time.perf_counter()
    try:
        res = float(model.predict([[data.a, data.b, data.c]])[0])
        prediction_hist.observe(res)
        feature_a_hist.observe(data.a)
        feature_b_hist.observe(data.b)
        feature_c_hist.observe(data.c)
    except Exception:
        model_errors.inc()
        raise HTTPException(500, "Model inference failed")
    inference_latency.observe(time.perf_counter() - start)
    classic_counter.inc()

    return {"detail": res}


start_time = time.time()
uptime = Gauge("service_uptime_seconds", "Service uptime")

@app.get("/health")
def health():
    uptime.set(time.time() - start_time)
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("http_server:app", host="0.0.0.0", port=8080, reload=True)
