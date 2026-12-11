"""Reduce speech in a Geiru soundtrack using the local BandIt v2 cinematic separator."""
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import warnings

import numpy as np


SOURCE = Path(__file__).resolve().parent / "source"
WEIGHTS = SOURCE / "dialogue-weights" / "checkpoint-multi.ckpt"
WEIGHTS_SHA256 = "abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc"
RATE = 48000


def _ffmpeg(arguments, *, data=None):
    result = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                             *map(str, arguments)], input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError("Dialogue audio processing failed: " + result.stderr.decode(errors="replace").strip())
    return result.stdout


def _background_audio(stereo):
    with warnings.catch_warnings():
        # Triton probes for a CUDA compiler even when this separator runs on CPU.
        warnings.filterwarnings("ignore", message=r"^Failed to find CUDA\. Install CUDA Toolkit\b",
                                category=UserWarning, module=r"^triton\.windows_utils$")
        import torch

        sys.path.insert(0, str(SOURCE / "bandit-infer" / "src"))
        from bandit_infer import BanditSession

        torch.set_num_threads(min(6, torch.get_num_threads()))
        with BanditSession("v2-multi", device="cpu", checkpoint_path=WEIGHTS,
                           checkpoint_sha256=WEIGHTS_SHA256) as session:
            stems = session.infer(stereo, sample_rate=RATE)
    background = stems["effects"] + stems["music"]
    if background.shape != stereo.shape or not np.isfinite(background).all():
        raise RuntimeError("Dialogue separation returned an invalid soundtrack.")
    peak = float(np.max(np.abs(background)))
    if peak > 1.0:
        background /= peak
    return background


def reduce_voices(source_mp4: Path, destination_mp4: Path, *, audio_source=None, audio_master=None):
    """Copy the picture and replace its audio with the estimated non-dialogue stems.

    Optionally read an existing lossless master and save a cleaned FLAC for
    continuation. Standard Geiru timelines have a continuous 24 fps video track.
    """
    source = Path(source_mp4).resolve()
    dest = Path(destination_mp4).resolve()
    if source == dest:
        raise ValueError("Choose a separate destination for the voice-reduced take.")
    probe = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                     "-show_entries", "stream=duration_ts,time_base", "-of", "json", str(source)])
    video = json.loads(probe)["streams"][0]
    samples = round(int(video["duration_ts"]) * Fraction(video["time_base"]) * RATE)
    if samples <= 0:
        raise ValueError("The timeline needs a video track with a known duration.")
    audio = _ffmpeg(["-i", audio_source or source, "-map", "0:a:0", "-af",
                     f"aresample={RATE},apad,atrim=end_sample={samples}", "-ar", RATE, "-ac", 2,
                     "-f", "f32le", "pipe:1"])
    stereo = np.frombuffer(audio, dtype="<f4").reshape(samples, 2).T
    background = _background_audio(stereo)
    with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
        stage = Path(stage)
        master = stage / "background.flac"
        candidate = stage / "reduced.mp4"
        _ffmpeg(["-f", "f32le", "-ar", RATE, "-ac", 2, "-i", "pipe:0", "-c:a", "flac", master],
                data=background.T.astype("<f4", copy=False).tobytes())
        _ffmpeg(["-i", source, "-i", master, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                 "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", candidate])
        if audio_master is not None:
            master.replace(audio_master)
        candidate.replace(dest)
