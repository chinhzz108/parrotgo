"""Serialize blocking runner control without blocking the audio event loop."""
import asyncio


class RunnerBridge:
    def __init__(self, runner):
        self.runner = runner
        self.lock = asyncio.Lock()

    async def call(self, method, *args, **kwargs):
        async with self.lock:
            operation = asyncio.create_task(asyncio.to_thread(getattr(self.runner, method), *args, **kwargs))
            try:
                return await asyncio.shield(operation)
            except asyncio.CancelledError:
                # Cancellation cannot stop SQLite/thread work. Keep ordering until
                # it settles, then let the invalidation barrier inspect the result.
                while not operation.done():
                    try:
                        await asyncio.shield(operation)
                    except asyncio.CancelledError:
                        continue
                # Retrieve failures without making cancellation skip the barrier.
                operation.result()
                raise
