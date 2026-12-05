import logging
import queue
import threading

_STOP = object()


class Worker():
    """Runs submitted jobs one at a time, in order, on a dedicated thread."""

    def __init__(self, name):
        self._name = name
        self._queue = queue.Queue()
        self._pending = 0
        self._idle = threading.Condition()
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)
        self._thread.start()

    def submit(self, job, *args):
        with self._idle:
            self._pending += 1
        self._queue.put((job, args))

    def wait_idle(self, timeout=None):
        """Wait until every submitted job has finished. Returns False on timeout."""
        with self._idle:
            return self._idle.wait_for(lambda: self._pending == 0, timeout)

    def stop(self, timeout=None):
        self._queue.put(_STOP)
        self._thread.join(timeout)

    def _run(self):
        while True:
            item = self._queue.get()
            if item is _STOP:
                return
            job, args = item
            try:
                job(*args)
            except Exception:
                logging.exception(f"Job on worker [{self._name}] failed")
            finally:
                with self._idle:
                    self._pending -= 1
                    self._idle.notify_all()
