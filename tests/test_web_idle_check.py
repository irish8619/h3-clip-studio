"""The phone video queue's check that the H3 server is idle. No server, process list or GPU is touched."""
import io
import json
from pathlib import Path
import socket
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import urllib.error

import psutil

import geiru_web_jobs as jobs

WAITING = "Cannot confirm the H3 queue is idle; waiting safely."


def listener(port):
    return SimpleNamespace(status=psutil.CONN_LISTEN, laddr=SimpleNamespace(ip="127.0.0.1", port=port))


class IdleCheckTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name) / "studio"
        root.mkdir()
        (root.parent / "Photo Video Tools").mkdir()  # Holds the shared lock the check probes.
        self.runner = jobs.JobRunner(root)
        patcher = patch.object(jobs.psutil, "process_iter", return_value=[])
        patcher.start()
        self.addCleanup(patcher.stop)

    def check(self, connections, answer=None):
        """connections: listener list or an exception. answer: queue count, an exception, or None for no call."""
        def reply(_url, timeout):
            if isinstance(answer, BaseException):
                raise answer
            return io.BytesIO(json.dumps({"exec_info": {"queue_remaining": answer}}).encode())

        listing = {"side_effect": connections} if isinstance(connections, BaseException) else {"return_value": connections}
        with patch.object(jobs.psutil, "net_connections", **listing), \
                patch.object(jobs._LOCAL, "open", side_effect=reply) as probe:
            busy, message, _ = self.runner._activity()
        return busy, message, probe.call_count

    def test_a_stopped_server_counts_as_idle_without_waiting_for_a_refusal(self):
        others = [listener(8227), listener(8766),
                  SimpleNamespace(status=psutil.CONN_ESTABLISHED, laddr=SimpleNamespace(ip="127.0.0.1", port=8206)),
                  SimpleNamespace(status=psutil.CONN_NONE, laddr=())]
        timeout = urllib.error.URLError(socket.timeout("timed out"))
        self.assertEqual(self.check(others, timeout), (False, "Desktop rendering is idle.", 0))
        self.assertEqual(self.check([], timeout), (False, "Desktop rendering is idle.", 0))

    def test_a_running_server_is_asked_for_its_queue(self):
        self.assertEqual(self.check([listener(8206)], 0), (False, "Desktop rendering is idle.", 1))
        busy, message, calls = self.check([listener(8206)], 2)
        self.assertEqual((busy, calls), (True, 1))
        self.assertIn("2 active or queued", message)
        self.assertEqual(self.check([listener(8206)], "many"), (True, WAITING, 1))

    def test_a_running_server_that_does_not_answer_still_waits_safely(self):
        for problem in (urllib.error.URLError(socket.timeout("timed out")), TimeoutError("timed out"),
                        ValueError("not JSON")):
            with self.subTest(problem=type(problem).__name__):
                self.assertEqual(self.check([listener(8206)], problem), (True, WAITING, 1))

    def test_unknown_listeners_fall_back_to_asking(self):
        unknown = psutil.AccessDenied()
        self.assertEqual(self.check(unknown, urllib.error.URLError(ConnectionRefusedError(10061, "refused"))),
                         (False, "Desktop rendering is idle.", 1))
        self.assertEqual(self.check(unknown, urllib.error.URLError(socket.timeout("timed out"))), (True, WAITING, 1))
        self.assertEqual(self.check(OSError("no table"), 0), (False, "Desktop rendering is idle.", 1))


if __name__ == "__main__":
    unittest.main()
