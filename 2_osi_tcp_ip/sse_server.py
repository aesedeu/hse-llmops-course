"""Мини-«LLM API» для семинара 1.2 — только стандартная библиотека Python 3.8+.

Имитирует OpenAI-совместимый сервер (как vLLM / Ollama), но без модели:
  GET  /health                 -> {"status": "ok"}
  GET  /v1/models              -> список «моделей»
  POST /v1/chat/completions    -> ответ целиком или поток токенов (SSE), если "stream": true
  GET  /stream                 -> простой SSE-поток токенов

Зачем: разобрать HTTP-запрос к LLM по слоям (curl -v, tcpdump на loopback),
увидеть keep-alive, chunked-передачу и TTFT/межтокенную задержку без GPU.

Запуск:
  python3 sse_server.py                       # 127.0.0.1:8000
  python3 sse_server.py --think 2 --delay 0.2 # «думает» 2 с до первого токена, 0.2 с между токенами
"""
import argparse
import json
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ANSWER = ("Сеть — это часть модели : TCP доставляет токены по порядку , "
          "а TLS шифрует их по дороге к пользователю .").split()

ARGS = None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"          # keep-alive по умолчанию
    server_version = "mini-llm/0.1"

    # ---------- helpers ----------
    def log_message(self, fmt, *args):
        # порт клиента показывает, новое это TCP-соединение или переиспользованное
        print(f"[{self.client_address[0]}:{self.client_address[1]}] {fmt % args}", flush=True)

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _chunk(self, text):
        data = text.encode()
        self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
        self.wfile.flush()

    def _sse(self, events):
        """events: iterable of str payloads -> 'data: ...\\n\\n' в chunked-ответе."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")   # подсказка nginx не буферизовать
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        try:
            time.sleep(ARGS.think)                     # «prefill»: время до первого токена
            for payload in events:
                self._chunk(f"data: {payload}\n\n")
                time.sleep(ARGS.delay)                 # «decode»: межтокенная задержка
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            self.log_message("client closed the stream")
            self.close_connection = True

    # ---------- routes ----------
    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"status": "ok"})
        elif self.path == "/v1/models":
            self._json(200, {"object": "list", "data": [{"id": ARGS.model, "object": "model"}]})
        elif self.path == "/stream":
            self._sse(ANSWER)
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self._json(404, {"error": "not found"})
            return
        n = int(self.headers.get("Content-Length", 0))
        try:
            req = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid JSON"})
            return
        cid = "chatcmpl-" + uuid.uuid4().hex[:12]
        model = req.get("model", ARGS.model)
        if not req.get("stream"):
            time.sleep(ARGS.think + ARGS.delay * len(ANSWER))
            self._json(200, {
                "id": cid, "object": "chat.completion", "model": model,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": " ".join(ANSWER)}}],
                "usage": {"completion_tokens": len(ANSWER)},
            })
            return

        def events():
            for tok in ANSWER:
                yield json.dumps({"id": cid, "object": "chat.completion.chunk", "model": model,
                                  "choices": [{"index": 0, "delta": {"content": tok + " "}}]},
                                 ensure_ascii=False)
            yield json.dumps({"id": cid, "object": "chat.completion.chunk", "model": model,
                              "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
            yield "[DONE]"

        self._sse(events())


def main():
    global ARGS
    p = argparse.ArgumentParser(description="Mini OpenAI-compatible SSE server for the networking seminar")
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 — слушать на всех интерфейсах")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--think", type=float, default=0.5, help="задержка до первого токена, с")
    p.add_argument("--delay", type=float, default=0.15, help="задержка между токенами, с")
    p.add_argument("--model", default="mini-llm")
    ARGS = p.parse_args()
    srv = ThreadingHTTPServer((ARGS.host, ARGS.port), Handler)
    print(f"mini-llm listening on http://{ARGS.host}:{ARGS.port}  (Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
