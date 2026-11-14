import numpy as np
import json
import triton_python_backend_utils as pb_utils
import torch
from FlagEmbedding import BGEM3FlagModel



sentences_1 = ["What is BGE M3?", "Defination of BM25"]

class TritonPythonModel:
    def initialize(self, args):
        model_path = "BAAI/bge-m3"
        # GPU, если есть (сервер с NVIDIA); иначе CPU (например, Docker на Mac)
        use_cuda = torch.cuda.is_available()
        self.model = BGEM3FlagModel(
            model_name_or_path=model_path,
            normalize_embeddings=True,
            use_fp16=use_cuda,                     # fp16 только на GPU; на CPU — fp32
            devices="cuda:0" if use_cuda else "cpu",
        )

    def execute(self, requests):
        responses = []

        for request in requests:
            # Получаем входные данные
            text_input_tensor = pb_utils.get_input_tensor_by_name(request, "texts")
            text_input = [doc.decode("utf-8") for doc in text_input_tensor.as_numpy()]

            max_length_tensor = pb_utils.get_input_tensor_by_name(request, "max_length")
            max_length = int(max_length_tensor.as_numpy()[0])

            output = self.model.encode(
                text_input,
                return_dense=True,
                return_sparse=False,
                return_colbert_vecs=False,
                max_length=max_length
            )
            # dense, sparse, multiv = output['dense_vecs'], output['lexical_weights'], output['colbert_vecs']
            dense = output['dense_vecs'] # shape=(n, 1024)
            dense_embedding = pb_utils.Tensor("embeddings", dense.astype(np.float32))
            
            # Формируем ответ
            inference_response = pb_utils.InferenceResponse(
                output_tensors=[dense_embedding]
            )

            
            
            responses.append(inference_response)

        return responses
