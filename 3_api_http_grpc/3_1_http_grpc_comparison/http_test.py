import aiohttp
import asyncio
import time

N = 5000
CONCURRENCY = 200


async def send_request(session, sem):
    try:
        async with sem:
            async with session.post(
                "http://localhost:8080/classic", json={"a": 1, "b": 2, "c": 3}
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    return result
                print(
                    f"Request failed with status {response.status}, body: {await response.text()}"
                )
    except Exception as e:
        print(f"Error during request: {e}")


async def main():
    """Отправка большого числа HTTP-запросов с ограничением параллелизма."""
    tasks = []
    sem = asyncio.Semaphore(CONCURRENCY)
    async with aiohttp.ClientSession() as session:
        for i in range(N):
            task = asyncio.create_task(send_request(session, sem))
            tasks.append(task)

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        ok = 0
        for i, response in enumerate(responses):
            if isinstance(response, Exception):
                print(f"Error in request {i + 1}: {response}")
            elif response is not None:
                ok += 1

        print(f"Successful requests: {ok}/{N}")


start_time = time.time()
asyncio.run(main())
elapsed_time = time.time() - start_time
print(f"All requests {N} completed in {elapsed_time:.2f} seconds.")
