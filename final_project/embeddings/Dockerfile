FROM python:3.12-slim
WORKDIR /srv
RUN pip install --no-cache-dir fastapi uvicorn onnxruntime tokenizers numpy 'huggingface_hub<2'
RUN pip install --no-cache-dir tokenizers==0.22.2
COPY main.py .
CMD ["uvicorn","main:app","--host","0.0.0.0"]
