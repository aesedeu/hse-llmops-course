from pathlib import Path
from threading import Lock

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

app = FastAPI()
lock = Lock()


def artifact(name):
    path = Path("/models") / name
    if path.exists():
        return str(path)
    return hf_hub_download(
        "intfloat/multilingual-e5-small", f"onnx/{name}", cache_dir="/models/hub"
    )


tokenizer = Tokenizer.from_file(artifact("tokenizer.json"))
tokenizer.no_truncation()
tokenizer.no_padding()
opts = ort.SessionOptions()
opts.intra_op_num_threads = 3
model = ort.InferenceSession(
    artifact("model_qint8_avx512_vnni.onnx"), opts, providers=["CPUExecutionProvider"]
)


@app.post("/chunks")
def chunks(pages: list[str]):
    result = []
    for page, text in enumerate(pages, 1):
        offsets = tokenizer.encode(text, add_special_tokens=False).offsets
        start = 0
        while start < len(offsets):
            end = min(start + 400, len(offsets))
            if end < len(offsets):
                # Prefer a complete paragraph when it fits near the token limit.
                for boundary in range(end, start + 280, -1):
                    if (
                        "\n\n"
                        in text[offsets[boundary - 1][1] : offsets[boundary][0] + 1]
                    ):
                        end = boundary
                        break
            piece = text[offsets[start][0] : offsets[end - 1][1]].strip()
            if piece:
                result.append({"page": page, "text": piece})
            if end == len(offsets):
                break
            start = end - 60
    return result


@app.post("/embed")
def embed(texts: list[str]):
    rows = [tokenizer.encode(t).ids[:512] for t in texts]
    ids = np.full((len(rows), max(map(len, rows))), 1, dtype=np.int64)
    for i, row in enumerate(rows):
        ids[i, : len(row)] = row
    mask = (ids != 1).astype(np.int64)
    inputs = dict(input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids))
    with lock:
        hidden = model.run(None, {k.name: inputs[k.name] for k in model.get_inputs()})[
            0
        ]
    vectors = (hidden * mask[:, :, None]).sum(1) if hidden.ndim == 3 else hidden
    return (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).tolist()
