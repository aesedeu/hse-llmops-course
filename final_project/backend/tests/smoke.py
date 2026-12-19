"""Run inside the backend container against an isolated test chat and local mock OpenAI server."""

import asyncio
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path
import httpx
from app import main
from app.db import cfg, engine
from app.rag import search


class MockGateway(BaseHTTPRequestHandler):
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def delta(**fields):
            chunk = {
                "id": "answer",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "test",
                "choices": [{"index": 0, "delta": fields, "finish_reason": None}],
            }
            self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())

        if (
            req["messages"][-1]["content"] != "stop"
            and req.get("tools")
            and req["messages"][-1]["role"] != "tool"
        ):
            delta(
                tool_calls=[
                    {
                        "id": "call1",
                        "index": 0,
                        "type": "function",
                        "function": {
                            "name": "search_documents",
                            "arguments": json.dumps(
                                {"query": "нерушимое единство испанской нации"}
                            ),
                        },
                    }
                ]
            )
        else:
            delta(content="Проверка ")
            if req["messages"][-1]["content"] == "stop":
                time.sleep(2)
            delta(content="ответа")
        self.wfile.write(b"data: [DONE]\n\n")


async def test():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockGateway)
    Thread(target=server.serve_forever, daemon=True).start()
    cfg.litellm_base_url = f"http://127.0.0.1:{server.server_port}/v1"
    cfg.litellm_api_key = "test"
    cfg.litellm_model = "test"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test/api/"
    ) as client:
        chat = (await client.post("chats")).json()["id"]
        path = "chats/" + chat
        try:
            if len(sys.argv) > 1:
                pdf = {
                    "file": (
                        "spain.pdf",
                        Path(sys.argv[1]).read_bytes(),
                        "application/pdf",
                    )
                }
                (await client.post(path + "/documents", files=pdf)).raise_for_status()
                assert (
                    await client.post(path + "/documents", files=pdf)
                ).status_code == 409
                for i in range(180):
                    doc = (await client.get(path + "/documents")).json()[0]
                    if doc["status"] in ["ready", "failed"]:
                        break
                    await asyncio.sleep(1)
                assert doc["status"] == "ready", doc
                assert (
                    await client.get("documents/" + doc["id"] + "/file")
                ).content.startswith(b"%PDF")
                assert not await search(
                    "00000000-0000-0000-0000-000000000000", "Испания", 6
                )
            for retry in [False, True]:
                response = await client.post(
                    path + "/stream", json={"content": "Статья 2", "retry": retry}
                )
                print(response.text[:450])
                assert response.text.count("event: content_delta") == 2
                history = (await client.get(path + "/messages")).json()
                assert (
                    len(history) == 2 and history[-1]["content"] == "Проверка ответа"
                ), history
                if len(sys.argv) > 1:
                    assert any(s["page"] == 2 for s in history[-1]["sources"]), history
            task = asyncio.create_task(
                client.post(path + "/stream", json={"content": "stop"})
            )
            for _ in range(100):
                await asyncio.sleep(0.01)
                if main.runs:
                    break
            await asyncio.sleep(0.15)
            mid = next(iter(main.runs))
            await client.post(f"runs/{mid}/cancel")
            assert "cancelled" in (await task).text
            print("PASS")
        finally:
            (await client.delete(path)).raise_for_status()
            await engine.dispose()
            server.shutdown()


if __name__ == "__main__":
    asyncio.run(test())
