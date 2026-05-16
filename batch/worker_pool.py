"""ThreadPoolExecutor wrapper for configurable parallel execution."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import TypeVar


T = TypeVar("T")
R = TypeVar("R")


class WorkerPool:
    """Run work sequentially or in a thread pool depending on max_workers."""

    def __init__(self, max_workers: int, logger: logging.Logger) -> None:
        self.max_workers = max(1, max_workers)
        self.logger = logger

    def run(self, items: Iterable[T], worker: Callable[[T], R]) -> list[R]:
        item_list = list(items)
        if self.max_workers == 1:
            self.logger.info("Worker pool running sequentially", extra={"step": "batch.worker_pool"})
            return [worker(item) for item in item_list]

        self.logger.info(
            "Worker pool starting with max_workers=%s",
            self.max_workers,
            extra={"step": "batch.worker_pool"},
        )
        results: list[R] = []
        with ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="worker") as executor:
            future_map = {executor.submit(worker, item): item for item in item_list}
            for future in as_completed(future_map):
                results.append(future.result())
        self.logger.info("Worker pool finished", extra={"step": "batch.worker_pool"})
        return results
