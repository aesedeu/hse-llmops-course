"""Loopback-only bridge for Docker Desktop when SSH is bound to IPv6 only."""

import asyncio


async def pipe(reader, writer):
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()
    writer.write_eof()


async def relay(reader, writer):
    remote = None
    try:
        upstream, remote = await asyncio.open_connection("::1", 8080)
        await asyncio.gather(pipe(reader, remote), pipe(upstream, writer))
    except OSError:
        pass
    finally:
        writer.close()
        if remote:
            remote.close()


async def main():
    server = await asyncio.start_server(relay, "127.0.0.1", 18080)
    async with server:
        await server.serve_forever()


asyncio.run(main())
