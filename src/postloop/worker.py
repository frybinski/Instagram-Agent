import asyncio
import logging

from postloop.jobs.app import queue
from postloop.jobs.tasks import beat


async def run() -> None:
    beat()  # alive right at start, not only after the first minute
    async with queue.open_async():
        await queue.run_worker_async(install_signal_handlers=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())


if __name__ == "__main__":
    main()
