"""Batch login workflow."""

from __future__ import annotations

import logging
from pathlib import Path

from config.settings import Settings
from core.csv_manager import CsvManager, ThreadSafeResultWriter
from core.proxy_manager import ProxyManager
from core.session_manager import SessionManager
from models.account import LoginCredentials
from models.result import AutomationResult
from workflows.login_flow import LoginWorkflow
from batch.worker_pool import WorkerPool


class BatchLoginRunner:
    """Reads login credentials from CSV and writes structured results."""

    def __init__(self, settings: Settings, logger: logging.Logger) -> None:
        self.settings = settings
        self.logger = logger
        self.session_manager = SessionManager(settings)

    def run(
        self,
        *,
        input_path: Path,
        output_path: Path,
        workers: int,
        proxy_file: Path | None = None,
    ) -> list[AutomationResult]:
        accounts = CsvManager.read_login_credentials(input_path)
        result_writer = ThreadSafeResultWriter(output_path)
        proxy_manager = ProxyManager(proxy_file)
        pool = WorkerPool(workers, self.logger)

        self.logger.info(
            "Batch login started: accounts=%s workers=%s proxy_enabled=%s",
            len(accounts),
            max(1, workers),
            proxy_manager.enabled,
            extra={"step": "batch.start"},
        )

        def worker(credentials: LoginCredentials) -> AutomationResult:
            self.logger.info("Worker lifecycle start: %s", credentials.email, extra={"step": "batch.worker.start"})
            workflow = LoginWorkflow(self.settings, self.session_manager, self.logger)
            result = workflow.run(credentials, proxies=proxy_manager.next_proxy())
            result_writer.write(credentials, result)
            self.logger.info(
                "Worker lifecycle finish: %s status=%s",
                credentials.email,
                result.status_label,
                extra={"step": "batch.worker.finish"},
            )
            return result

        results = pool.run(accounts, worker)
        success_count = sum(1 for result in results if result.success_status)
        self.logger.info(
            "Batch login complete: success=%s failed=%s output=%s",
            success_count,
            len(results) - success_count,
            output_path,
            extra={"step": "batch.complete"},
        )
        return results
