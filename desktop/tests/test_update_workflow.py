import threading

import httpx
from PySide6.QtCore import QCoreApplication, QEventLoop, QObject, QTimer, Slot

from ui.main_window import UpdateWorker


_APPLICATION = QCoreApplication.instance() or QCoreApplication([])


class WorkerResult(QObject):
    def __init__(self, loop: QEventLoop):
        super().__init__()
        self.loop = loop
        self.value = None

    @Slot(object)
    def capture_result(self, value):
        self.value = value
        self.loop.quit()

    @Slot(str)
    def capture_error(self, value):
        self.value = value
        self.loop.quit()


def _run_worker(worker: UpdateWorker, result_signal: str):
    loop = QEventLoop()
    result = WorkerResult(loop)
    getattr(worker, result_signal).connect(
        result.capture_result if result_signal == "succeeded" else result.capture_error
    )
    worker.finished.connect(loop.quit)
    worker.start()
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    assert worker.wait(1000)
    return result.value


def test_update_operation_runs_off_the_ui_thread():
    ui_thread_id = threading.get_ident()
    worker = UpdateWorker(threading.get_ident)

    operation_thread_id = _run_worker(worker, "succeeded")

    assert operation_thread_id != ui_thread_id


def test_update_worker_surfaces_network_errors():
    def fail():
        raise httpx.ConnectError("update endpoint unavailable")

    worker = UpdateWorker(fail)

    error = _run_worker(worker, "failed")

    assert error == "update endpoint unavailable"
