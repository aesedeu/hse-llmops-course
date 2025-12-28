import numpy as np
import triton_python_backend_utils as pb_utils
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification


class TritonPythonModel:
    def initialize(self, args):
        model_path = "BAAI/bge-reranker-v2-m3"

        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_path)
        self.model.eval()

        # Определяем параметры токенизации
        self.max_length = 512
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)

    def execute(self, requests):
        responses = []

        for request in requests:
            # Получаем входные данные
            query_input = pb_utils.get_input_tensor_by_name(request, "query")
            documents_input = pb_utils.get_input_tensor_by_name(request, "documents")

            # Преобразуем в Python объекты
            query = query_input.as_numpy()[0].decode("utf-8")
            documents = [doc.decode("utf-8") for doc in documents_input.as_numpy()]

            # Формируем пары для реранжирования
            pairs = [[query, doc] for doc in documents]

            # Токенизация и инференс
            with torch.no_grad():
                inputs = self.tokenizer(
                    pairs,
                    padding=True,
                    truncation=True,
                    return_tensors="pt",
                    max_length=self.max_length,
                ).to(self.device)

                scores = (
                    self.model(**inputs, return_dict=True)
                    .logits.view(-1)
                    .float()
                    .cpu()
                    .numpy()
                )

            # Конвертируем в 0-1
            logits = scores.astype(np.float32)
            scores = torch.sigmoid(torch.tensor(logits)).cpu().numpy()

            # Создаем выходной тензор
            scores_tensor = pb_utils.Tensor("scores", scores.astype(np.float32))

            # Формируем ответ
            inference_response = pb_utils.InferenceResponse(
                output_tensors=[scores_tensor]
            )
            
            responses.append(inference_response)

        return responses
