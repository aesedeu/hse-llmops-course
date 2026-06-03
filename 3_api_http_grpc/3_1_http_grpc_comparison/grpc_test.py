import asyncio
import grpc
import time
import model_pb2, model_pb2_grpc

SERVER_ADDRESS = "localhost:50051"
N = 5000
CONCURRENCY = 200


async def call_predict(stub, sem):
    async with sem:
        request = model_pb2.PredictRequest(
            features=[1.13, 2.13, 3.13]
        )
        await stub.Predict(request)


async def main():
    async with grpc.aio.insecure_channel(SERVER_ADDRESS) as channel:
        stub = model_pb2_grpc.ModelServiceStub(channel)
        sem = asyncio.Semaphore(CONCURRENCY)

        start = time.perf_counter()
        tasks = [call_predict(stub, sem) for _ in range(N)]
        await asyncio.gather(*tasks)

        end = time.perf_counter()
        total_time = end - start
        print(f"\n⚡ Выполнено {N} запросов за {total_time:.2f} секунд")
        print(f"📈 Среднее время на запрос: {total_time / N * 1000:.2f} мс")


if __name__ == "__main__":
    asyncio.run(main())
