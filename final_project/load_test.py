"""15 одновременных длинных генераций через API Folio. Python 3.10+."""

import argparse
import json
import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, build_opener
from uuid import uuid4

TOPICS = [
    "город подо льдом Европы",
    "полёт к соседней звезде",
    "библиотека исчезнувших языков",
    "экспедиция в Марианскую впадину",
    "первая зима на Марсе",
    "архипелаг летающих островов",
    "загадка маяка в Арктике",
    "археологи далёкого будущего",
    "путешествие по подземной реке",
    "обсерватория на Луне",
    "последний поезд через Сибирь",
    "сад на орбитальной станции",
    "поиски затерянного города",
    "радиосигнал из другой эпохи",
    "экспедиция в жерло вулкана",
]


def request(base, path, method="GET", body=None, timeout=30):
    req = Request(
        base + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Content-Type": "application/json",
            "Accept": "text/event-stream" if body else "application/json",
        },
    )
    try:
        return build_opener(ProxyHandler({})).open(req, timeout=timeout)
    except HTTPError as exc:
        with exc:
            detail = exc.read(300).decode(errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc


def generate(args, number, cid, gate, stop):
    prompt = (
        f"Тема рассказа — {TOPICS[number % len(TOPICS)]}. Код экспедиции {uuid4().hex[:8]}. "
        f"Напиши на русском языке увлекательный приключенческий роман объёмом не менее {args.words} слов. "
        "Раздели его на 12 развёрнутых глав с диалогами, описаниями и неожиданной развязкой. "
        "Напиши все главы полностью в одном ответе. Начни сразу с первой главы, без плана и пояснений."
    )
    gate.wait(timeout=30)
    start = time.monotonic()
    first = None
    parts = []
    tokens = None
    error = None
    event = ""
    with request(
        args.url, f"/chats/{cid}/stream", "POST", {"content": prompt}, 600
    ) as response:
        for raw in response:
            if stop.is_set():
                raise RuntimeError("Прервано")
            if raw.startswith(b"event:"):
                event = raw[6:].strip().decode()
            elif raw.startswith(b"data:"):
                value = json.loads(raw[5:])
                if event == "content_delta" and value:
                    if first is None:
                        first = time.monotonic() - start
                        print(
                            f"#{number+1:02} Первый текст через {first:.2f} с",
                            flush=True,
                        )
                    parts.append(value)
                elif event == "usage":
                    tokens = value.get("completion_tokens") or None
                elif event == "error":
                    error = value
                elif event == "done":
                    if error or value != "done" or not parts:
                        raise RuntimeError(
                            error or f"Статус {value}, фрагментов {len(parts)}"
                        )
                    return (
                        first,
                        time.monotonic() - start,
                        len("".join(parts).split()),
                        tokens,
                    )
    raise RuntimeError(error or "Поток оборвался до done")


def report(rows, elapsed, args):
    print(f"\nУспешно {len(rows)}/{args.users} · время волны {elapsed:.2f} с")
    if not rows:
        return
    for i, title in enumerate(("До первого текста", "До завершения")):
        values = sorted(row[i] for row in rows)
        p95 = values[math.ceil(0.95 * len(values)) - 1]
        print(f"{title}: среднее {sum(values)/len(values):.2f} с, p95 {p95:.2f} с")
    print(f"Короче {args.words} слов: {sum(row[2]<args.words for row in rows)}")
    if all(row[3] for row in rows):
        total = sum(row[3] for row in rows)
        print(
            f"Токенов генерации по usage: {total}, общая скорость {total/elapsed:.1f} ток/с"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url", default="http://127.0.0.1:3000/api", help="Базовый URL API"
    )
    parser.add_argument(
        "--users", type=int, default=15, help="Число параллельных чатов"
    )
    parser.add_argument(
        "--words", type=int, default=5000, help="Запрашиваемый объём на пользователя"
    )
    parser.add_argument(
        "--keep", action="store_true", help="Оставить тестовые чаты в истории"
    )
    args = parser.parse_args()
    args.url = args.url.rstrip("/")
    if args.users < 1 or args.words < 1:
        parser.error("Число пользователей и слов должно быть положительным")
    with request(args.url, "/health") as response:
        health = json.load(response)
    if not health.get("configured"):
        raise SystemExit("Backend не настроен для LiteLLM")
    print(
        f"Модель {health['model']} · {args.users} чатов по {args.words} слов",
        flush=True,
    )
    ids, rows = [], []
    stop = threading.Event()
    gate = threading.Barrier(args.users + 1)
    pool = ThreadPoolExecutor(max_workers=args.users)
    try:
        for _ in range(args.users):
            with request(args.url, "/chats", "POST") as response:
                ids.append(json.load(response)["id"])
        jobs = {
            pool.submit(generate, args, i, cid, gate, stop): i + 1
            for i, cid in enumerate(ids)
        }
        print("Все чаты готовы. Запускаю генерации одновременно.", flush=True)
        start = time.monotonic()
        gate.wait(timeout=30)
        for job in as_completed(jobs):
            try:
                row = job.result()
                rows.append(row)
                print(
                    f"#{jobs[job]:02} Готово за {row[1]:.1f} с · {row[2]} слов · {row[3] or 'н/д'} ток.",
                    flush=True,
                )
            except Exception as exc:
                print(f"#{jobs[job]:02} Ошибка: {exc}", flush=True)
        report(rows, time.monotonic() - start, args)
        return int(len(rows) != args.users)
    finally:
        stop.set()
        gate.abort()
        pool.shutdown(wait=True, cancel_futures=True)
        if not args.keep:
            for cid in ids:
                try:
                    with request(args.url, f"/chats/{cid}", "DELETE"):
                        pass
                except Exception as exc:
                    print(f"Не удалось удалить тестовый чат {cid}: {exc}")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except Exception as exc:
        raise SystemExit(f"Ошибка запуска: {exc}")
