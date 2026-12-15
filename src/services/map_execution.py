"""One bounded map executor per process; no nested submission from workers."""

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context

MAP_EXECUTOR = ThreadPoolExecutor(max_workers=3, thread_name_prefix='parrot-map')


def ordered_map(function, items):
    from src.config import settings
    items = list(items)
    if not settings.MAP_PARALLEL_ENABLED:
        return [function(item) for item in items]
    futures = [MAP_EXECUTOR.submit(copy_context().run, function, item) for item in items]
    return [future.result() for future in futures]
