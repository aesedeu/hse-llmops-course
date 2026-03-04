import time
from locust import HttpUser, task, between
import numpy as np

class ApiUser(HttpUser):
    wait_time = between(0.5, 1)  # Время ожидания между задачами (в секундах)

    # triton ONNX llm model inferencece
    @task
    def predict_llm(self):
        try:
            self.client.post(
                "/triton_llm/", # FastAPI uri
                params={"model_name": "bert_model"},
                json={"text": "some text for locust inference"},
            )
        except Exception as e:
            print(f"Error during request: {e}")

    # # triton TensorRT llm model inferencece
    # @task
    # def predict_llm(self):
    #     try:
    #         self.client.post(
    #             "/triton_llm/",
    #             params={"model_name": "bert_trt"},
    #             json={"text": "some text for locust inference"},
    #         )
    #     except Exception as e:
    #         print(f"Error during request: {e}")
