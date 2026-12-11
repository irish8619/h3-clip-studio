"""Store Geiru's continuation state next to each independently resumable timeline."""
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from uuid import uuid4

from geiru_references import ReferenceSet
from geiru_models import DEFAULT_MODEL, HER_MODEL, resolve_model

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "input"
CLIPS = ROOT / "clips"
PHOTOS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
sys.path.insert(0, str(ROOT.parent / "Photo Video Tools"))
from photo_video_chain import assemble, media, prepare_part, streams, video_stream


# Keep reduce_voices as the saved ID for ambience-only prompt direction.
AUDIO_MODES = ("generated", "reduce_voices", "silent")


def resolve_audio_mode(audio_mode=None, reduce_voices=False):
    """Accept old boolean callers while exposing one canonical output policy."""
    if type(reduce_voices) is not bool:
        raise ValueError("Ambience-only prompt direction must be enabled or disabled.")
    if audio_mode is None:
        return "reduce_voices" if reduce_voices else "generated"
    if not isinstance(audio_mode, str) or audio_mode not in AUDIO_MODES:
        raise ValueError("Audio mode must be generated, reduce_voices or silent.")
    return audio_mode


def _set_audio_mode(state):
    # dataclasses.replace(old_take, reduce_voices=True) remains a supported
    # historical caller, even after old_take exposed its generated default.
    mode = resolve_audio_mode(None if state.audio_mode == "generated" and state.reduce_voices else state.audio_mode,
                              state.reduce_voices)
    object.__setattr__(state, "audio_mode", mode)
    object.__setattr__(state, "reduce_voices", mode == "reduce_voices")


@dataclass(frozen=True)
class Timeline:
    reference: Path
    first_latent: Path
    last_latent: Path
    shot_number: int
    frames: int
    full_tail: bool
    audio_master: Path | None = None
    references: ReferenceSet = ReferenceSet()
    reduce_voices: bool = False
    audio_mode: str | None = None
    model: str = DEFAULT_MODEL

    def __post_init__(self):
        _set_audio_mode(self)
        object.__setattr__(self, "model", resolve_model(self.model))


@dataclass(frozen=True)
class Take:
    folder: Path
    reference: Path
    shot_number: int
    parent: Path | None
    prior_full_tail: bool
    latent_dir: Path
    references: ReferenceSet = ReferenceSet()
    # Preset portraits provide identity; explicit scene photos also fix frame 0.
    anchor_opening: bool = True
    reduce_voices: bool = False
    audio_mode: str | None = None
    prior_audio_mode: str | None = None
    model: str = DEFAULT_MODEL

    def __post_init__(self):
        _set_audio_mode(self)
        object.__setattr__(self, "model", resolve_model(self.model))


def stored_file(relative, allowed_root):
    candidate = (ROOT / relative).resolve()
    if not candidate.is_relative_to(allowed_root) or not candidate.is_file():
        raise ValueError("A project photo, audio file, or saved motion file is missing. Restore the project folder to continue this take.")
    return candidate


def load_timeline(path):
    path = Path(path).resolve()
    manifest = path.with_suffix(".geiru.json")
    if path.suffix.lower() != ".mp4" or not path.is_file():
        raise ValueError("Choose a finished Geiru MP4.")
    if not manifest.is_file() and path.is_relative_to(CLIPS):
        from geiru_browser_import import import_browser_timeline
        import_browser_timeline(path)
    if not manifest.is_file():
        raise ValueError("Choose an app timeline with its .geiru.json file, or a Geiru browser shot with its saved motion state.")
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if (data["format"] != "geiru-timeline-v1" or data["video_bytes"] != path.stat().st_size
                or type(data["full_tail"]) is not bool or type(data["shot_number"]) is not int
                or not 1 <= data["shot_number"] <= 9999 or type(data["frames"]) is not int or data["frames"] < 1
                or type(data.get("reduce_voices", False)) is not bool):
            raise ValueError("The saved motion state does not match this timeline.")
        audio = stored_file(data["audio_master"], CLIPS) if data.get("audio_master") else None
        mode = resolve_audio_mode(data.get("audio_mode"), data.get("reduce_voices", False))
        model = resolve_model(data.get("model", DEFAULT_MODEL))
        references = ReferenceSet.from_dict(data.get("references", {}), lambda value: stored_file(value, INPUT))
        return Timeline(stored_file(data["reference"], INPUT), stored_file(data["first_latent"], CLIPS),
                        stored_file(data["last_latent"], CLIPS), data["shot_number"], data["frames"],
                        data["full_tail"], audio, references, audio_mode=mode, model=model)
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("The Geiru timeline's state file is incomplete or unreadable.") from exc


def write_manifest(path, timeline, video_bytes):
    data = {"format": "geiru-timeline-v1", "reference": timeline.reference.relative_to(ROOT).as_posix(),
            "first_latent": timeline.first_latent.relative_to(ROOT).as_posix(),
            "last_latent": timeline.last_latent.relative_to(ROOT).as_posix(),
            "shot_number": timeline.shot_number, "frames": timeline.frames,
            "full_tail": timeline.full_tail, "video_bytes": video_bytes,
            "reduce_voices": getattr(timeline, "reduce_voices", False),
            "model": resolve_model(getattr(timeline, "model", DEFAULT_MODEL))}
    # The two historical modes remain readable by older applications; only
    # silence needs a new field to distinguish it from generated audio.
    mode = resolve_audio_mode(getattr(timeline, "audio_mode", None), data["reduce_voices"])
    if mode == "silent":
        data["audio_mode"] = mode
    if timeline.audio_master:
        data["audio_master"] = timeline.audio_master.relative_to(ROOT).as_posix()
    if timeline.references != ReferenceSet():
        data["references"] = timeline.references.to_dict(lambda path: path.relative_to(ROOT).as_posix())
    manifest = path.with_suffix(".geiru.json")
    pending = manifest.with_suffix(".json.tmp")
    pending.write_text(json.dumps(data, indent=2), encoding="utf-8")
    pending.replace(manifest)


def keep_slot(source, destination):
    try:
        os.link(source, destination)
    except OSError:
        shutil.copyfile(source, destination)


def reusable_references(selection, inherited):
    """Find immutable snapshots from an earlier take when rerolling or switching branches."""
    known = [inherited]
    projects = INPUT / "Geiru projects"
    owners = set()
    for path in (*selection.pictures, *(video.path for video in selection.videos), *selection.audios):
        path = path.resolve()
        if path.is_relative_to(projects):
            parts = path.relative_to(projects).parts
            if len(parts) >= 3 and parts[1] == "References":
                owners.add(CLIPS / "Long videos" / parts[0] / "Long video.mp4")
    for video in owners:
        if video.is_file() and video.with_suffix(".geiru.json").is_file():
            try:
                known.append(load_timeline(video).references)
            except (ValueError, OSError):
                # A remaining media file can still be imported as a fresh reference.
                continue
    picture_indices = [i for i, p in enumerate(selection.pictures) if any(p in r.pictures for r in known)]
    return ReferenceSet(selection.subject,
                        tuple(selection.pictures[i] for i in picture_indices),
                        tuple(v for v in selection.videos if any(v in r.videos for r in known)),
                        tuple(a for a in selection.audios if any(a in r.audios for r in known)),
                        tuple(selection.picture_roles[i] for i in picture_indices) if selection.picture_roles else ())


def _scene_photo(source):
    if not source.is_relative_to((ROOT / "identity-presets").resolve()):
        return True
    from geiru_identity_presets import load_identity_presets
    return source not in {preset.start for preset in load_identity_presets(ROOT).values()}


def begin_take(source, references=None, *, reduce_voices=None, audio_mode=None, model=None):
    source = Path(source).resolve()
    if not source.is_file():
        raise ValueError("Choose a photo or a saved Geiru timeline on this PC.")
    previous = None
    if source.suffix.lower() == ".mp4":
        previous = load_timeline(source)
        if previous.shot_number == 9999:
            raise ValueError("This chain has reached Geiru's last saved slot.")
    elif source.suffix.lower() not in PHOTOS:
        raise ValueError("Choose a supported photo or a finished Geiru MP4.")
    if audio_mode is None and reduce_voices is None:
        audio_mode = getattr(previous, "audio_mode", "generated")
    mode = resolve_audio_mode(audio_mode, False if reduce_voices is None else reduce_voices)
    selected_model = resolve_model(model if model is not None else getattr(previous, "model", DEFAULT_MODEL))
    anchor_opening = previous is None and _scene_photo(source)
    run = datetime.now().strftime("%Y-%m-%d %H-%M-%S") + "-" + uuid4().hex[:8]
    folder = CLIPS / "Long videos" / run
    latent_dir = folder / "latents"
    saved = previous.references if previous else ReferenceSet()
    # The command-line renderer also supports the same one-photo workflow as
    # the desktop and phone. Continuations inherit their exact saved inputs.
    if previous is None and references is None and selected_model == HER_MODEL:
        from geiru_identity_presets import load_identity_presets
        preset = load_identity_presets(ROOT).get("her")
        references = preset.references if preset else ReferenceSet("her")
    selection = saved if references is None else references
    known = selection if selection == saved else reusable_references(selection, saved)
    input_folder = INPUT / "Geiru projects" / run
    owned = []
    try:
        if not previous or selection != known:
            input_folder.mkdir(parents=True)
            owned.append((input_folder, INPUT))
        if selection != known:
            from geiru_reference_media import prepare_references
            selection = prepare_references(selection, input_folder / "References", known)
        folder.mkdir(parents=True)
        owned.append((folder, CLIPS))
        latent_dir.mkdir()
        if previous:
            keep_slot(previous.first_latent, latent_dir / "clip_00001.safetensors")
            if previous.shot_number > 1:
                keep_slot(previous.last_latent, latent_dir / f"clip_{previous.shot_number:05}.safetensors")
            return Take(folder, previous.reference, previous.shot_number + 1, source, previous.full_tail,
                        latent_dir, selection, anchor_opening=False, audio_mode=mode,
                        prior_audio_mode=previous.audio_mode, model=selected_model)
        reference = input_folder / ("reference" + source.suffix.lower())
        shutil.copyfile(source, reference)
        return Take(folder, reference, 1, None, False, latent_dir, selection,
                    anchor_opening=anchor_opening, audio_mode=mode, model=selected_model)
    except Exception:
        for directory, root in reversed(owned):
            if directory.resolve() == directory and directory.is_relative_to(root.resolve()) and directory.name == run:
                shutil.rmtree(directory)
        raise


def has_timeline_timing(path, video, frames):
    if int(video["nb_frames"]) != frames:
        return False
    if video["avg_frame_rate"] == "24/1":
        return True
    # Joining H.264 segments with different B-frame settings can change the
    # reported average while every presentation timestamp is still on the 24 fps grid.
    if video.get("r_frame_rate") != "24/1" or abs(float(video["duration"]) - frames / 24) > 0.003:
        return False
    packets = json.loads(media(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                "-show_entries", "packet=pts", "-of", "json", str(path)], True))["packets"]
    if len(packets) != frames or any("pts" not in packet for packet in packets):
        return False
    tick = float(Fraction(video["time_base"]))
    times = sorted(int(packet["pts"]) * tick for packet in packets)
    return all(abs(seconds - index / 24) <= 0.001 for index, seconds in enumerate(times))


def finish_take(take, raw_mp4, new_latent, raw_frames):
    raw_mp4, new_latent = Path(raw_mp4).resolve(), Path(new_latent).resolve()
    expected_slot = take.latent_dir / f"clip_{take.shot_number:05}.safetensors"
    if (not raw_mp4.is_relative_to(take.folder) or new_latent != expected_slot
            or not new_latent.is_file() or not new_latent.stat().st_size):
        raise ValueError("The render did not return the expected Geiru motion state for this take.")
    raw = video_stream(streams(raw_mp4))
    mode = resolve_audio_mode(getattr(take, "audio_mode", None), getattr(take, "reduce_voices", False))
    added = raw_frames - (17 if take.parent is None else 39)
    if int(raw["nb_frames"]) != added or raw["avg_frame_rate"] != "24/1":
        raise ValueError("The Geiru render does not have the expected overlap-trimmed duration.")
    expected = added
    sources = [raw_mp4]
    previous = None
    parent_has_audio = False
    if take.parent:
        previous = load_timeline(take.parent)
        parent_info = streams(take.parent)
        parent_has_audio = any(s["codec_type"] == "audio" for s in parent_info)
        pv = video_stream(parent_info)
        if ((pv["width"], pv["height"]) != (raw["width"], raw["height"])
                or not has_timeline_timing(take.parent, pv, previous.frames)):
            raise ValueError("The earlier timeline no longer matches this shot's frame size or timing.")
        sources.insert(0, take.parent)
        expected += previous.frames
    final = take.folder / "Long video.mp4"
    with tempfile.TemporaryDirectory(dir=take.folder) as stage:
        work = Path(stage)
        parts = []
        count = 0
        all_silent = mode == "silent" and not parent_has_audio
        for i, source in enumerate(sources):
            part = work / f"part-{i}.mov"
            if all_silent:
                # No silence generator or audio codec is needed for a wholly
                # silent timeline. Native H.264 and its exact frames survive.
                media(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source),
                       "-map", "0:v:0", "-an", "-c:v", "copy", "-video_track_timescale", "24000", str(part)])
                count += previous.frames if source == take.parent else added
            elif source == take.parent and previous.audio_master:
                # Carry approved audio forward without another round of AAC compression.
                media(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source),
                       "-i", str(previous.audio_master), "-map", "0:v:0", "-map", "1:a:0",
                       "-c:v", "copy", "-video_track_timescale", "24000", "-c:a", "pcm_s16le", str(part)])
                count += previous.frames
            else:
                if source == raw_mp4 and mode == "silent":
                    # Ignore any unexpected audio in a silent shot's raw file.
                    # Mixed timelines need padding only where earlier approved
                    # sound already exists; never retain this shot's raw sound.
                    muted = work / "silent-shot.mp4"
                    media(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source),
                           "-map", "0:v:0", "-an", "-c:v", "copy", str(muted)])
                    source = muted
                count += prepare_part(source, part, raw["width"], raw["height"], 0, None)
            parts.append(part)
        if count != expected:
            raise ValueError("The saved timeline and new shot have inconsistent frame counts.")
        candidate = work / "full.mp4"
        audio_master = None
        if all_silent:
            listing = work / "parts.txt"
            listing.write_text("".join(f"file '{part.name}'\n" for part in parts), encoding="ascii")
            media(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "concat", "-safe", "1",
                   "-i", str(listing), "-map", "0:v:0", "-an", "-c:v", "copy",
                   "-video_track_timescale", "24000", "-movflags", "+faststart", str(candidate)])
            joined = video_stream(streams(candidate))
            if not has_timeline_timing(candidate, joined, count):
                raise RuntimeError("The silent MP4 did not match the planned timeline.")
        else:
            assemble(parts, work, candidate, count)
            audio_master = take.folder / "timeline-audio.flac"
            media(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "concat", "-safe", "1",
                   "-i", str(work / "parts.txt"), "-map", "0:a:0", "-c:a", "flac", str(audio_master)])
        state = Timeline(take.reference, take.latent_dir / "clip_00001.safetensors", new_latent,
                         take.shot_number, count, False, audio_master, take.references,
                         audio_mode=mode, model=getattr(take, "model", DEFAULT_MODEL))
        write_manifest(final, state, candidate.stat().st_size)
        candidate.replace(final)
    return final
