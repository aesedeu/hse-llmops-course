#!/bin/sh

# reranker
curl -v localhost:8000/v2/models/reranker/ready

curl -X POST \
  "http://localhost:8000/v2/models/reranker/infer" \
  -H "Content-Type: application/json" \
  -d '{
    "inputs": [
      {
        "name": "query",
        "shape": [1],
        "datatype": "BYTES",
        "data": ["what is panda?"]
      },
      {
        "name": "documents",
        "shape": [2],
        "datatype": "BYTES",
        "data": [
            ["The giant panda (Ailuropoda melanoleuca), sometimes called a panda bear or simply panda, is a bear species endemic to China."],
            ["The giant panda (Ailuropoda melanoleuca), sometimes called a panda bear or simply panda, is a bear species endemic to China."]
            ]
      }
    ]
  }'
  echo ''

# embedder
curl -X POST "http://localhost:8000/v2/models/embedder/infer" \
  -H "Content-Type: application/json" \
  -d '{
    "inputs": [
      {
        "name": "texts",
        "shape": [2],
        "datatype": "BYTES",
        "data": [
          "What is BGE M3?",
          "Definition of BM25"
        ]
      },
      {
        "name": "max_length",
        "shape": [1],
        "datatype": "INT32",
        "data": [128]
      }
    ]
  }'
