import asyncio
import grpc
import time
import model_pb2, model_pb2_grpc

SERVER_ADDRESS = "localhost:50051"
N = 100000


async def call_predict(stub, request_id):
    request = model_pb2.PredictRequest(
        features=[1.1313123123123123123, 2.1313123123123123123, 3.1313123123123123123]
    )
    response = await stub.Predict(request) # serialize to binary (RPC)


async def main():
    async with grpc.aio.insecure_channel(SERVER_ADDRESS) as channel:
        stub = model_pb2_grpc.ModelServiceStub(channel) # wrapper

        start = time.perf_counter()

        tasks = [call_predict(stub, i) for i in range(N)]
        await asyncio.gather(*tasks)

        end = time.perf_counter()
        total_time = end - start
        print(f"\n⚡ Выполнено {N} запросов за {total_time:.2f} секунд")
        print(f"📈 Среднее время на запрос: {total_time / N * 1000:.2f} мс")


if __name__ == "__main__":
    asyncio.run(main())
