import asyncio
import json
from datetime import datetime, timezone

import aiohttp
import websockets

COINGECKO_URL = (
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids=bitcoin&vs_currencies=usd,eur,gbp,rub"
)


async def get_btc_price():
    async with aiohttp.ClientSession() as session:
        async with session.get(COINGECKO_URL) as resp:
            data = await resp.json()

    return data["bitcoin"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def handler(websocket):
    client = websocket.remote_address
    print(f"[{utc_now()}] CONNECTED: {client}")

    try:
        async for message in websocket:
            currency = message.lower()
            prices = await get_btc_price()

            if currency not in prices:
                await websocket.send(
                    json.dumps({"error": "Unknown currency", "time_utc": utc_now()})
                )
                continue

            response = {
                "currency": currency.upper(),
                "price": prices[currency],
                "time_utc": utc_now(),
            }

            await websocket.send(json.dumps(response))

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        print(f"[{utc_now()}] DISCONNECTED: {client}")


async def main():
    async with websockets.serve(handler, "localhost", 8765):
        print(f"[{utc_now()}] Server started on ws://localhost:8765")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
