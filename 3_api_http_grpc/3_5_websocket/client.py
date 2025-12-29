import asyncio
import json
import websockets

CURRENCIES = {
    "1": "usd",
    "2": "eur",
    "3": "gbp",
    "4": "rub",
}


async def main():
    uri = "ws://localhost:8765"
    async with websockets.connect(uri) as websocket:
        while True:
            print("\nВыберите валюту:")
            print("1 — USD")
            print("2 — EUR")
            print("3 — GBP")
            print("4 — RUB")
            print("q — выход")

            choice = input("> ").strip()

            if choice == "q":
                break

            if choice not in CURRENCIES:
                print("Неверный выбор")
                continue

            await websocket.send(CURRENCIES[choice])
            response = await websocket.recv()
            data = json.loads(response)

            if "error" in data:
                print("Ошибка:", data["error"])
            else:
                print(
                    f"BTC price: {data['price']:,} {data['currency']} "
                    f"(time_utc={data['time_utc']})"
                )


if __name__ == "__main__":
    asyncio.run(main())
