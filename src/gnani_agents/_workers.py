"""Keep blocking Gnani REST requests off the event loop."""

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

# A running requests call cannot be cancelled. Cap the actual worker count
# even when its awaiting coroutine is cancelled and releases an adapter slot.
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="gnani-rest")


async def run_rest[T, **P](fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> T:
    return await asyncio.get_running_loop().run_in_executor(_pool, partial(fn, *args, **kwargs))
