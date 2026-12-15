"""One bounded audio segment ahead; producer owns and closes its TTS stream."""
import asyncio


class AudioPrefetch:
    def __init__(self, factory):
        self.factory = factory
        self.queue = asyncio.Queue(maxsize=1)
        self.task = asyncio.create_task(self._produce())

    async def _produce(self):
        try:
            async with self.factory() as frames:
                if frames is None:
                    await self.queue.put(('none', None))
                    return
                async for frame in frames:
                    await self.queue.put(('frame', frame))
            await self.queue.put(('end', None))
        except asyncio.CancelledError:
            raise
        except Exception as error:
            await self.queue.put(('error', error))

    async def audio(self):
        kind, value = await self.queue.get()
        if kind == 'error':
            raise value
        if kind == 'none':
            return None
        async def frames():
            current_kind, current_value = kind, value
            while current_kind != 'end':
                if current_kind == 'error':
                    raise current_value
                yield current_value
                current_kind, current_value = await self.queue.get()
        return frames()

    async def close(self):
        self.task.cancel()
        await asyncio.gather(self.task, return_exceptions=True)
