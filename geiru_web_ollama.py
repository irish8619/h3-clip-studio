"""Short-lived, private GPU Ollama sessions; never manage the normal service.

The caller must hold its renderer/VRAM gate for the entire context. Only an
already installed allowlisted local model is used. Windows owns the server and its
runners in a kill-on-close job, so parent death also releases GPU memory.
"""
from __future__ import annotations

import atexit
import ctypes
from ctypes import wintypes
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import threading
import time

from geiru_writer_model import DEFAULT_WRITER_MODEL, validate_writer_model

_MAX_RESPONSE = 1024 * 1024
_IDLE_SECONDS = 120.0


class GPUUnavailable(RuntimeError):
    """Safe to display; never includes private prompts or server responses."""


class _WindowsJob:
    """A non-inheritable handle keeps only our server's process tree alive."""

    def __init__(self):
        self.handle = None
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)

        class BasicLimits(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                        ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class IOCounters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_ulonglong) for name in
                        ("ReadOperationCount", "WriteOperationCount",
                         "OtherOperationCount", "ReadTransferCount",
                         "WriteTransferCount", "OtherTransferCount")]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BasicLimits),
                        ("IoInfo", IOCounters),
                        ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        self.kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.kernel.CreateJobObjectW.restype = wintypes.HANDLE
        self.kernel.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        self.kernel.SetInformationJobObject.restype = wintypes.BOOL
        self.kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.kernel.AssignProcessToJobObject.restype = wintypes.BOOL
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.kernel.CloseHandle.restype = wintypes.BOOL
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise GPUUnavailable("Private GPU process protection is unavailable.")
        limits = ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.kernel.SetInformationJobObject(
                self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            self.close()
            raise GPUUnavailable("Private GPU process protection is unavailable.")

    def assign(self, process):
        if not self.kernel.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise GPUUnavailable("Could not protect the private GPU process.")

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


def _listener_pid(port):
    """Read Windows' IPv4 listener ownership, without spawning shell commands."""
    class TCPRow(ctypes.Structure):
        _fields_ = [(name, wintypes.DWORD) for name in
                    ("state", "address", "port", "remote_address", "remote_port", "pid")]

    api = ctypes.WinDLL("iphlpapi", use_last_error=True).GetExtendedTcpTable
    api.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.ULONG),
                    wintypes.BOOL, wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    api.restype = wintypes.DWORD
    size = wintypes.ULONG(0)
    result = api(None, ctypes.byref(size), False, socket.AF_INET, 5, 0)
    if result not in (0, 122):  # ERROR_INSUFFICIENT_BUFFER
        return None
    # Connections can change while sizing the table.
    for _ in range(3):
        buffer = ctypes.create_string_buffer(size.value)
        result = api(buffer, ctypes.byref(size), False, socket.AF_INET, 5, 0)
        if result == 122:
            continue
        if result:
            return None
        count = wintypes.DWORD.from_buffer(buffer).value
        for index in range(count):
            row = TCPRow.from_buffer(buffer, 4 + index * ctypes.sizeof(TCPRow))
            if row.state == 2 and socket.ntohs(row.port & 0xffff) == port:
                # Reject all-interface bindings, even if the PID is ours.
                if socket.inet_ntoa(row.address.to_bytes(4, "little")) != "127.0.0.1":
                    return None
                return row.pid
        return None
    return None


def _installed_paths(model=DEFAULT_WRITER_MODEL):
    try:
        validate_writer_model(model)
    except ValueError as error:
        raise GPUUnavailable(str(error)) from None
    executable = shutil.which("ollama.exe")
    if not executable:
        candidate = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe"
        if candidate.is_file():
            executable = str(candidate)
    models = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama/models")
    name, tag = model.split(":")
    manifest = models / "manifests/registry.ollama.ai/library" / name / tag
    if not executable or not manifest.is_file():
        raise GPUUnavailable("The selected installed local writer model is unavailable.")
    return executable, str(models.resolve())


class _GPUSession:
    def __init__(self, model=DEFAULT_WRITER_MODEL):
        try:
            self.model = validate_writer_model(model)
        except ValueError as error:
            raise GPUUnavailable(str(error)) from None
        self.device = "unverified"
        self.residency = None
        self.port = None
        self.process = None
        self._job = None
        self._closed = False
        self._lock = threading.RLock()
        self._idle_timer = None
        self._last_active = time.monotonic()

    @property
    def pid(self):
        return self.process.pid if self.process else None

    def __enter__(self):
        try:
            if os.name != "nt":
                raise GPUUnavailable("Private GPU sessions require Windows.")
            executable, models = _installed_paths(self.model)
            with socket.socket() as reservation:
                reservation.bind(("127.0.0.1", 0))
                self.port = reservation.getsockname()[1]
            environment = os.environ.copy()
            environment.update({
                "OLLAMA_HOST": f"127.0.0.1:{self.port}",
                "OLLAMA_MODELS": models,
                "OLLAMA_NO_CLOUD": "1",
                "OLLAMA_KEEP_ALIVE": "120s",
                "OLLAMA_MAX_LOADED_MODELS": "1",
                "OLLAMA_NUM_PARALLEL": "1",
                "OLLAMA_MAX_QUEUE": "1",
                "OLLAMA_CONTEXT_LENGTH": "2048",
                "OLLAMA_DEBUG": "0",
                "OLLAMA_VULKAN": "0",
                "CUDA_VISIBLE_DEVICES": "0",
            })
            self._job = _WindowsJob()
            self.process = subprocess.Popen(
                [executable, "serve"], env=environment,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, close_fds=True,
                creationflags=subprocess.CREATE_NO_WINDOW)
            # No inference is requested before assignment, so runners cannot
            # escape the job during the short server startup interval.
            self._job.assign(self.process)
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise GPUUnavailable("The private GPU service could not start.")
                if _listener_pid(self.port) == self.pid:
                    try:
                        tags = self._request("/api/tags", timeout=2)
                        if any(item.get("name") == self.model and not item.get("remote_host")
                               for item in tags.get("models", []) if isinstance(item, dict)):
                            atexit.register(self.close)
                            self._arm_idle_cleanup()
                            return self
                        raise GPUUnavailable("The selected installed local writer model is unavailable.")
                    except (OSError, http.client.HTTPException):
                        pass
                time.sleep(0.1)
            raise GPUUnavailable("The private GPU service did not become ready.")
        except BaseException:
            self.close()
            raise

    def _assert_owned(self):
        if (self._closed or self.process is None or self.process.poll() is not None
                or _listener_pid(self.port) != self.pid):
            raise GPUUnavailable("The private GPU session is no longer available.")

    def _request(self, path, payload=None, *, timeout=3):
        self._assert_owned()
        deadline = time.monotonic() + timeout
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            body = None if payload is None else json.dumps(payload).encode("utf-8")
            connection.request("GET" if body is None else "POST", path, body=body,
                               headers={"Content-Type": "application/json"})
            if connection.sock is not None:
                connection.sock.settimeout(max(0.01, deadline - time.monotonic()))
            response = connection.getresponse()
            if response.status != 200:
                raise GPUUnavailable("The private GPU service rejected the request.")
            chunks, size = [], 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                if connection.sock is not None:
                    connection.sock.settimeout(remaining)
                chunk = response.read1(min(8192, _MAX_RESPONSE + 1 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                if size > _MAX_RESPONSE:
                    raise GPUUnavailable("The private GPU response was too large.")
            result = json.loads(b"".join(chunks))
            if not isinstance(result, dict) or result.get("error"):
                raise GPUUnavailable("The private GPU response was invalid.")
            return result
        finally:
            connection.close()

    def _arm_idle_cleanup(self):
        self._last_active = time.monotonic()
        if self._idle_timer:
            self._idle_timer.cancel()
        self._idle_timer = threading.Timer(_IDLE_SECONDS, self._expire_idle)
        self._idle_timer.daemon = True
        self._idle_timer.start()

    def _expire_idle(self):
        with self._lock:
            if not self._closed and time.monotonic() - self._last_active >= _IDLE_SECONDS:
                self.close()

    def chat(self, payload, timeout=75):
        """Return non-streaming Ollama JSON only after GPU residency is proven.

        Caller options are retained except GPU offload and context lifetime.
        An error closes the session before the caller can attempt CPU fallback.
        """
        with self._lock:
            try:
                self._assert_owned()
                if not isinstance(payload, dict) or payload.get("model") != self.model:
                    raise GPUUnavailable("The request must specify this session's local writer model.")
                timeout = float(timeout)
                if not 0 < timeout <= 600:
                    raise GPUUnavailable("The private GPU request timeout is invalid.")
                if self._idle_timer:
                    self._idle_timer.cancel()
                request = dict(payload)
                options = dict(request.get("options") or {})
                options.update({"num_gpu": 999, "main_gpu": 0})
                options.setdefault("num_ctx", 2048)
                request.update({"model": self.model, "stream": False,
                                "keep_alive": "120s", "options": options})
                started = time.monotonic()
                result = self._request("/api/chat", request, timeout=timeout)
                remaining = timeout - (time.monotonic() - started)
                if remaining <= 0:
                    raise TimeoutError
                models = self._request("/api/ps", timeout=min(3, remaining)).get("models", [])
                resident = next((item for item in models if isinstance(item, dict)
                                 and (item.get("name") == self.model or item.get("model") == self.model)), None)
                if (not resident or not isinstance(resident.get("size_vram"), (int, float))
                        or resident["size_vram"] <= 0):
                    raise GPUUnavailable("The local model did not load on the GPU.")
                if result.get("done") is not True or not isinstance(result.get("message"), dict):
                    raise GPUUnavailable("The private GPU response was incomplete.")
                self.residency = resident
                self.device = "gpu"
                self._arm_idle_cleanup()
                return result
            except BaseException as error:
                self.close()
                if isinstance(error, (KeyboardInterrupt, SystemExit, GPUUnavailable)):
                    raise
                raise GPUUnavailable("Local GPU inference failed; try again when the GPU is free.") from None

    def close(self):
        """Unload only our model, then stop only the process tree we created."""
        with self._lock:
            if self._closed:
                return
            if self._idle_timer:
                self._idle_timer.cancel()
            try:
                if self.process is not None and self.process.poll() is None:
                    try:
                        self._request("/api/generate", {"model": self.model, "keep_alive": 0}, timeout=2)
                    except Exception:
                        pass
            finally:
                self._closed = True
                self.device = "unverified"
                if self._job:
                    self._job.close()  # also kills runner children on timeout/error
                if self.process is not None:
                    try:
                        self.process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait(timeout=5)
                atexit.unregister(self.close)

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False


def gpu_session(model=DEFAULT_WRITER_MODEL):
    """Create a dedicated context; no service is started until context entry."""
    return _GPUSession(model)
