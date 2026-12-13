"""Shared SDK adapter. Only the fixture host constructs the dispatcher."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from mcp import types
from mcp.server import Server

from ..demo import demo_reader, demo_request
from ..registry import Dispatcher, failure


def fixture_dispatcher():
    return Dispatcher(demo_reader(), demo_request())


class Worker:
    """SQLite connection and reads live on exactly one thread."""
    def __init__(self, timeout):
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.timeout = timeout
        self.busy = False

    async def execute(self, fn, *args):
        if self.busy:
            raise TimeoutError()
        self.busy = True
        future = asyncio.get_running_loop().run_in_executor(self.pool, fn, *args)
        future.add_done_callback(lambda _: setattr(self, "busy", False))
        return await asyncio.wait_for(asyncio.shield(future), self.timeout)


@asynccontextmanager
async def host(factory=fixture_dispatcher, timeout=5):
    worker = Worker(timeout)
    server = Server("chronic-synthetic", version="1.0.0")
    try:
        dispatcher = await worker.execute(factory)

        @server.list_tools()
        async def listing():
            try:
                tools = await worker.execute(dispatcher.discover)
            except Exception:
                return []
            return [types.Tool(name=name, description=spec.description,
                     inputSchema=spec.args.model_json_schema(),
                     outputSchema=spec.result.model_json_schema())
                    for name, spec in tools.items()]

        # Dispatcher validates before executing. Avoid SDK echoing rejected inputs.
        @server.call_tool(validate_input=False)
        async def call(name, arguments):
            try:
                result = await worker.execute(dispatcher.call, name, arguments)
            except TimeoutError:
                result = failure("EXECUTION_FAILURE", "TIMEOUT")
            except Exception:
                result = failure("EXECUTION_FAILURE", "UNAVAILABLE")
            return result.model_dump(mode="json")

        try:
            yield server
        finally:
            await asyncio.get_running_loop().run_in_executor(worker.pool, dispatcher.reader.gateway.close)
    finally:
        worker.pool.shutdown(wait=False, cancel_futures=True)
