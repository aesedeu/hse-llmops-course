```bash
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


curl -X POST \
  "http://localhost/api/reranker" \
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
```