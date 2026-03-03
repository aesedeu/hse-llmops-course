from locust import HttpUser, task, between
from transformers import AutoTokenizer
import numpy as np
import json

TRITON_API = "/v2/models/bert_model/infer"

# Загружаем токенизатор один раз
tokenizer = AutoTokenizer.from_pretrained("ai-forever/ruBert-base")

class BertUser(HttpUser):
    wait_time = between(1, 2)
    host = "http://localhost:8000"  # Triton сервер

    @task
    def infer_text(self):
        text = "example of the text!"

        # Токенизация
        encoded = tokenizer(
            text,
            return_tensors="np",
            padding="max_length",
            truncation=True,
            max_length=128
        )

        payload = {
            "inputs": [
                {
                    "name": "input_ids",
                    "shape": list(encoded["input_ids"].shape),
                    "datatype": "INT64",
                    "data": encoded["input_ids"].tolist()
                },
                {
                    "name": "attention_mask",
                    "shape": list(encoded["attention_mask"].shape),
                    "datatype": "INT64",
                    "data": encoded["attention_mask"].tolist()
                },
                {
                    "name": "token_type_ids",
                    "shape": list(encoded["token_type_ids"].shape),
                    "datatype": "INT64",
                    "data": encoded["token_type_ids"].tolist()
                }
            ]
        }

        try:
            response = self.client.post(
                TRITON_API,
                headers={"Content-Type": "application/json"},
                data=json.dumps(payload),
                timeout=30
            )
            if response.status_code == 200:
                # Можно проверять shape выходов
                result = response.json()
                pooler_output = np.array(result["outputs"][0]["data"])
                # print("Pooler output shape:", pooler_output.shape)
            else:
                print("Error:", response.status_code, response.text)
        except Exception as e:
            print("Request failed:", e)