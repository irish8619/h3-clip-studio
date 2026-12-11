"""Choose an inference device for local drafting, giving video renders priority."""
from contextlib import contextmanager, ExitStack
import http.client
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

import psutil

from geiru_writer_model import validate_writer_model, writer_gpu_required_mib

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Photo Video Tools"))
from draft_gpu_gate import render_wants_gpu, try_draft_gpu_turn

_PORTS = {8197, 8204, 8205, 8206}
_LONG_VIDEO_LOCK = Path(__file__).resolve().parent.parent / "Photo Video Tools" / "long-video.lock"
_IDLE = {"device": "auto", "device_status": "GPU when available · video renders have priority"}
_status = _IDLE
_local = threading.local()


def device_status():
    return dict(_status)


def current_device():
    return _local.device


def _render_active():
    if render_wants_gpu():
        return True
    # Existing renderer processes may predate the GPU gate. On Windows an
    # active renderer's mandatory byte lock prevents this read without making
    # the reader acquire a lock that could collide with the next render launch.
    try:
        with _LONG_VIDEO_LOCK.open("rb", buffering=0) as guard:
            guard.read(1)
    except FileNotFoundError:
        pass
    except OSError:
        return True
    # Connected ComfyUI clients can bypass the desktop render lock. Query only
    # listening ports: on Windows, even a refused TCP connection can take seconds.
    try:
        ports = {c.laddr.port for c in psutil.net_connections(kind="tcp")
                 if c.status == psutil.CONN_LISTEN and c.laddr.port in _PORTS}
    except psutil.Error:
        return True
    for port in ports:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.8)
        try:
            conn.request("GET", "/prompt")
            reply = conn.getresponse()
            if reply.status != 200 or json.loads(reply.read(8192))["exec_info"]["queue_remaining"] != 0:
                return True
        except ConnectionRefusedError:
            continue
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
            return True
        finally:
            conn.close()
    return False


def _gpu_available(context, model):
    required_mib = writer_gpu_required_mib(model, context)
    try:
        result = subprocess.run(["nvidia-smi", "--id=0", "--query-gpu=name,memory.free,utilization.gpu",
                                 "--format=csv,noheader,nounits"], capture_output=True, timeout=3,
                                check=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        name, free, utilization = result.stdout.strip().rsplit(",", 2)
        if int(free) >= required_mib and int(utilization) < 65:
            return name.strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


class DraftDevice:
    def __init__(self):
        self.resources = ExitStack()
        self.session = None
        self.name = ""
        self.try_gpu_after = 0
        self.last_device = None

    def release(self):
        # Stop the private model server before handing its VRAM back to a renderer.
        self.resources.close()
        self.session = None

    def chat(self, payload, timeout, cpu_chat):
        global _status
        # Validate before choosing either device: malformed requests must not
        # silently switch models or reach the normal CPU service.
        if not isinstance(payload, dict):
            raise ValueError("A model-bearing writer request is required.")
        model = validate_writer_model(payload.get("model"))
        options = payload.get("options")
        if options is None:
            options = {}
        if not isinstance(options, dict):
            raise ValueError("The writer options must be an object.")
        context = options.get("num_ctx", 2048)
        writer_gpu_required_mib(model, context)
        if self.session is not None and self.session.model != model:
            self.release()
            self.try_gpu_after = 0
        busy = _render_active()
        reason = "video render has priority" if busy else "GPU busy or unavailable"
        if busy and self.session is not None:
            self.release()
        if not busy and self.session is None and time.monotonic() >= self.try_gpu_after:
            self.name = _gpu_available(context, model)
            if self.name:
                try:
                    if self.resources.enter_context(try_draft_gpu_turn()) and not _render_active():
                        from geiru_web_ollama import gpu_session
                        _status = {"device": "loading", "device_status": f"Loading the AI on {self.name}…"}
                        self.session = self.resources.enter_context(gpu_session(model=model))
                except (OSError, RuntimeError):
                    reason = "GPU session unavailable"
                    self.try_gpu_after = time.monotonic() + 30
                if self.session is None:
                    self.release()
        if self.session is not None:
            try:
                loaded = self.session.device == "gpu"
                if loaded:
                    _status = {"device": "gpu", "device_status": f"Writing on {self.name}"}
                else:
                    _status = {"device": "loading", "device_status": f"Starting GPU inference on {self.name}…"}
                result = self.session.chat(payload, timeout=timeout if loaded else max(150, timeout))
                self.last_device = "GPU"
                _status = {"device": "gpu", "device_status": f"Writing on {self.name}"}
                return result
            except (OSError, RuntimeError):
                self.release()
                self.try_gpu_after = time.monotonic() + 30
                reason = "GPU request unavailable"
        _status = {"device": "cpu", "device_status": f"Writing on the CPU · {reason}"}
        result = cpu_chat(payload, timeout)
        self.last_device = "CPU"
        return result


@contextmanager
def draft_session(lock):
    global _status
    if not lock.acquire(blocking=False):
        raise RuntimeError("A local AI draft or plan is already being prepared. Try again shortly.")
    device = DraftDevice()
    _local.device = device
    try:
        yield device
    finally:
        try:
            device.release()
        finally:
            _status = _IDLE
            del _local.device
            lock.release()
