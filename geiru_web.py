"""Private phone interface for the existing Geiru desktop engine."""
import asyncio
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import tempfile
from uuid import UUID, uuid4

from aiohttp import web
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

from geiru_app_engine import FRAME_CHOICES
from geiru_identity_presets import load_identity_presets
from geiru_project import load_timeline
from geiru_references import ReferenceSet, SUBJECT_LABELS, VideoReference
from geiru_models import MODEL_LABELS
from geiru_web_ai import ai_status, draft
from geiru_web_export import EXPORT_METADATA, EXPORT_NAME, load_export_metadata
import geiru_web_gallery as gallery
from geiru_web_jobs import JobRunner, normalize_audio_mode, normalize_model
from geiru_web_pictures import PHOTO_LIMIT, PictureMaker
from geiru_web_plans import PlanStore, review_prompts


ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "geiru_web_static"
CLIPS = ROOT / "clips" / "Long videos"
UPLOADS = ROOT / "session" / "phone-uploads"
CONFIG = ROOT / "session" / "phone-config.json"
CLIP_ID = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}-[0-9a-f]{8}")
UPLOAD_ID = re.compile(r"([pva])[0-9a-f]{32}\.[a-z0-9]{2,5}")
PICTURES = {".jpeg", ".jpg", ".heic", ".heif", ".avif", ".webp", ".png", ".bmp", ".tiff", ".tif"}
MOVIES = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
SOUNDS = {".mp3", ".m4a", ".wav", ".ogg", ".aac", ".wma", ".flac", ".opus"}
UPLOAD_LIMIT = 256 * 1024**2
PUBLIC_JOB_KEYS = ("id", "status", "total", "completed", "progress", "message", "target_seconds", "export_url", "model")
register_heif_opener()


class BadInput(ValueError):
    pass


def problem(message, status=400):
    return web.json_response({"error": message}, status=status)


def clip_file(clip_id):
    if not isinstance(clip_id, str) or not CLIP_ID.fullmatch(clip_id):
        raise BadInput("Select a video from the library.")
    path = CLIPS / clip_id / "Long video.mp4"
    if path.resolve() != path or not path.is_file() or not path.with_suffix(".geiru.json").is_file():
        raise BadInput("This video is no longer available.")
    return path


def export_info(master):
    path = master.with_name(EXPORT_NAME)
    metadata = master.with_name(EXPORT_METADATA)
    if not path.is_file() or path.resolve() != path or metadata.resolve() != metadata:
        return None
    data = load_export_metadata(master)
    if data:
        return {"target_seconds": data["target_seconds"], "export_url": "/export/" + master.parent.name.replace(" ", "%20")}
    return None


def library():
    clips = []
    for folder in CLIPS.glob("*"):
        if not CLIP_ID.fullmatch(folder.name):
            continue
        try:
            path = clip_file(folder.name)
            state = load_timeline(path)
            stamp = path.stat().st_mtime
        except (ValueError, OSError):
            continue
        date = datetime.fromtimestamp(stamp).astimezone()
        title = date.strftime("%b %d, %I:%M %p")
        try:
            label = json.loads(path.with_suffix(".geiru.json").read_text(encoding="utf-8")).get("title")
            if isinstance(label, str) and label.strip():
                title = label.strip()
        except (OSError, json.JSONDecodeError, TypeError, AttributeError):
            pass
        clips.append({"id": folder.name, "title": title,
                      "url": "/media/" + folder.name.replace(" ", "%20"), "modified": date.isoformat(),
                      "shots": state.shot_number, "duration": state.frames / 24, "subject": state.references.subject,
                      "audio_mode": getattr(state, "audio_mode", "reduce_voices" if getattr(state, "reduce_voices", False) else "generated"),
                      "model": getattr(state, "model", "triprism"),
                      **(export_info(path) or {})})
    return sorted(clips, key=lambda c: c["modified"], reverse=True)


def uploaded(handle, kind):
    match = UPLOAD_ID.fullmatch(handle) if isinstance(handle, str) else None
    if not match or match[1] != kind:
        raise BadInput("Choose an uploaded file of the correct type.")
    path = UPLOADS / handle
    if path.resolve() != path or not path.is_file():
        raise BadInput("An upload is missing. Select the file again.")
    return path


def finish_upload(temp, suffix):
    if suffix in PICTURES:
        target = UPLOADS / ("p" + uuid4().hex + ".png")
        try:
            with Image.open(temp) as image:
                if image.width * image.height > 65_000_000:
                    raise BadInput("For phone uploads, use a photo under 65 megapixels.")
                image.thumbnail((4096, 4096), Image.Resampling.LANCZOS)
                normalized = ImageOps.exif_transpose(image).convert("RGB")
                normalized.info.clear()
                normalized.save(target, "PNG")
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
            target.unlink(missing_ok=True)
            raise BadInput("This photo could not be opened. Try a JPEG, PNG or HEIC under 65 megapixels.") from None
        return target.name, "picture"

    # Restrict FFmpeg to ordinary local media containers, also on the initial probe.
    command = ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-format_whitelist",
               "mov,matroska,webm,avi,mp3,wav,ogg,aac,asf,flac", "-show_entries",
               "stream=codec_type:stream_disposition=attached_pic", "-of", "json", str(temp)]
    try:
        response = subprocess.run(command, capture_output=True, timeout=30, check=True,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        streams = json.loads(response.stdout)["streams"]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        raise BadInput("This media file could not be read. Try an MP4 video or a WAV or M4A sound.") from None
    if suffix in MOVIES and any(s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic") for s in streams):
        prefix, kind = "v", "video"
    elif any(s.get("codec_type") == "audio" for s in streams):
        prefix, kind = "a", "audio"
    else:
        raise BadInput("The file contains no usable video or audio.")
    target = UPLOADS / (prefix + uuid4().hex + suffix)
    temp.replace(target)
    return target.name, kind


async def json_object(request):
    if request.content_type != "application/json":
        raise BadInput("Send a JSON object.")
    try:
        body = await request.json()
    except (ValueError, UnicodeError):
        raise BadInput("The request could not be read.") from None
    if not isinstance(body, dict):
        raise BadInput("Send a JSON object.")
    return body


def ref_list(refs, key, limit):
    values = refs.get(key, [])
    if not isinstance(values, list) or len(values) > limit:
        raise BadInput(f"Choose up to {limit} extra {key} for this preset.")
    return values


def build_submission(data, presets):
    normalize_audio_mode(data.get("audio_mode"))
    normalize_model(data.get("model"))
    frames = data.get("frames")
    prompts = data.get("prompts")
    if type(frames) is not int or frames not in FRAME_CHOICES:
        raise BadInput("Choose one of the available shot lengths.")
    if (not isinstance(prompts, list) or not 1 <= len(prompts) <= 160
            or any(not isinstance(p, str) or not p.strip() or len(p) > 32000 for p in prompts)):
        raise BadInput("Enter 1 to 160 shots, with up to 32,000 characters per shot.")
    refs = data.get("references", {})
    if not isinstance(refs, dict):
        raise BadInput("Invalid reference selection.")
    if data.get("source_clip"):
        if data.get("start_upload") or any(refs.get(k) for k in ("pictures", "videos", "audios")):
            raise BadInput("A continuation uses the selected video's saved references.")
        source = clip_file(data["source_clip"])
        load_timeline(source)
        return source, None, frames, prompts
    key = data.get("preset")
    if not isinstance(key, str) or key not in presets:
        raise BadInput("Choose a people preset.")
    preset = presets[key]
    source = uploaded(data["start_upload"], "p") if data.get("start_upload") else preset.start
    base = preset.references
    pics = tuple(uploaded(x, "p") for x in ref_list(refs, "pictures", 8 - len(base.pictures)))
    videos = list(base.videos)
    for v in ref_list(refs, "videos", 3 - len(videos)):
        if not isinstance(v, dict) or type(v.get("soundtrack", False)) is not bool:
            raise BadInput("Choose a reference video and its sound option.")
        videos.append(VideoReference(uploaded(v.get("id"), "v"), v.get("soundtrack", False)))
    audio = tuple(uploaded(x, "a") for x in ref_list(refs, "audios", 3 - len(base.audios)))
    roles = (base.picture_roles or ("",) * len(base.pictures)) + ("",) * len(pics)
    selection = ReferenceSet(key, base.pictures + pics, tuple(videos), base.audios + audio, roles)
    return source, selection, frames, prompts


def plan_media(data):
    # build_submission validates upload handles and limits before they are retained.
    refs = data.get("references", {})
    result = {"source_clip": data.get("source_clip") or None, "start_upload": data.get("start_upload") or None,
            "audio_mode": normalize_audio_mode(data.get("audio_mode")),
            "references": {k: refs[k] for k in ("pictures", "videos", "audios") if refs.get(k)}}
    # Keep old saved plans, which have no model field, reviewable unchanged.
    if normalize_model(data.get("model")) is not None:
        result["model"] = normalize_model(data["model"])
    return result


def plan_settings(data, presets):
    brief = data.get("brief")
    if not isinstance(brief, str) or not brief.strip() or len(brief) > 12000:
        raise BadInput("Describe your video in 1 to 12,000 characters.")
    source, references, frames, _ = build_submission(dict(data, preset=data.get("subject"), prompts=[brief]), presets)
    timeline = load_timeline(source) if data.get("source_clip") else None
    return {"brief": brief.strip(), "frames": frames, "target_seconds": data.get("target_seconds"),
            "subject": timeline.references.subject if timeline else references.subject,
            "base_frames": timeline.frames if timeline else 0, "existing_shots": timeline.shot_number if timeline else 0,
            **plan_media(data)}


def create_app(config, runner, plans=None, pictures=None):
    public = config["authority"].lower()
    owner = config["login"].casefold()
    if not owner or not re.fullmatch(r"[a-z0-9.-]+\.ts\.net:[0-9]{1,5}", public):
        raise ValueError("Geiru phone configuration needs a Tailscale hostname and user login.")
    hostnames = {public, f"127.0.0.1:{config['port']}", f"localhost:{config['port']}"}

    @web.middleware
    async def access(request, handler):
        if (request.headers.get("Host", "").lower() not in hostnames
                or request.headers.get("Tailscale-User-Login", "").casefold() != owner):
            return problem("Open Geiru with Tailscale connected under the PC owner's account.", 403)
        if request.method not in {"GET", "HEAD"} and request.headers.get("Origin") != "https://" + public:
            return problem("Open the phone app and try again.", 403)
        try:
            return await handler(request)
        except BadInput as exc:
            return problem(str(exc))
        except web.HTTPRequestEntityTooLarge:
            return problem("This upload or request is too large.", 413)

    app = web.Application(middlewares=[access], client_max_size=2 * 1024**2)
    upload_slots = asyncio.Semaphore(2)
    presets = load_identity_presets(ROOT)
    plans = plans or PlanStore(ROOT / "session" / "web-plans")
    pictures = pictures or PictureMaker(ROOT)

    async def plan_lifespan(_app):
        plans.start()
        try:
            yield
        finally:
            plans.close()
    app.cleanup_ctx.append(plan_lifespan)

    def plan_snapshot(record):
        job_id = UUID(record["id"]).hex
        submitted = any(j["id"] == job_id for j in runner.jobs())
        return dict(record, job_id=job_id if submitted else None)

    async def headers(_request, response):
        response.headers.update({"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer",
                                 "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                                 "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"})
    app.on_response_prepare.append(headers)

    async def static(request):
        name = request.path.lstrip("/") or "index.html"
        return web.FileResponse(STATIC / name)

    async def state(request):
        clips, desktop, ai = await asyncio.gather(asyncio.to_thread(library), asyncio.to_thread(runner.desktop),
                                                  asyncio.to_thread(ai_status))
        jobs = [{k: job.get(k) for k in PUBLIC_JOB_KEYS} for job in runner.jobs()]
        return web.json_response({"clips": clips, "presets": [{"id": key, "label": SUBJECT_LABELS[key],
                                  "portraitCount": sum(bool(role) for role in p.references.picture_roles),
                                  "audioCount": len(p.references.audios),
                                  "extraPictures": 8 - len(p.references.pictures)} for key, p in presets.items()],
                                  "frames": FRAME_CHOICES, "models": MODEL_LABELS, "jobs": jobs, "desktop": desktop, "ai": ai})

    async def media(request):
        return web.FileResponse(clip_file(request.match_info["clip"]), headers={"Content-Type": "video/mp4"})

    async def finished_export(request):
        master = clip_file(request.match_info["clip"])
        if not export_info(master):
            return problem("This finished export is unavailable.", 404)
        return web.FileResponse(master.with_name(EXPORT_NAME), headers={"Content-Type": "video/mp4"})

    async def upload(request):
        if request.content_type != "multipart/form-data":
            raise BadInput("Choose a file to upload.")
        if request.content_length and request.content_length > UPLOAD_LIMIT + 65536:
            return problem("Choose a file smaller than 256 MiB.", 413)
        if upload_slots.locked():
            return problem("Two uploads are in progress. Try again when one finishes.", 429)
        async with upload_slots:
            try:
                reader = await request.multipart()
                field = await reader.next()
            except (ValueError, AssertionError):
                raise BadInput("The file upload could not be read.") from None
            if getattr(field, "name", None) != "file" or not field.filename:
                raise BadInput("Select one file per upload.")
            filename = Path(field.filename).name
            suffix = Path(filename).suffix.lower()
            if suffix not in PICTURES | MOVIES | SOUNDS:
                raise BadInput("Choose a photo, video or sound file.")
            UPLOADS.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=UPLOADS, suffix=suffix, prefix="pending-", delete=False) as f:
                temp = Path(f.name)
            try:
                size = 0
                with temp.open("wb") as handle:
                    while chunk := await field.read_chunk(131072):
                        size += len(chunk)
                        if size > UPLOAD_LIMIT:
                            return problem("Choose a file smaller than 256 MiB.", 413)
                        handle.write(chunk)
                if not size or await reader.next() is not None:
                    raise BadInput("Select one nonempty file per upload.")
                handle_id, kind = await asyncio.to_thread(finish_upload, temp, suffix)
            finally:
                temp.unlink(missing_ok=True)
            return web.json_response({"id": handle_id, "kind": kind, "name": filename}, status=201)

    async def submit(request):
        data = await json_object(request)
        try:
            args = await asyncio.to_thread(build_submission, data, presets)
            if "plan_id" in data or "target_seconds" in data:
                plan = plans.get(data.get("plan_id"))
                if plan["status"] != "ready":
                    raise BadInput("Review the finished draft before starting its queue.")
                if (type(data.get("target_seconds")) is not int or data["target_seconds"] != plan["target_seconds"]
                        or data.get("frames") != plan["frames"]
                        or any(plan.get(k) != v for k, v in plan_media(data).items())
                        or normalize_model(plan.get("model")) != normalize_model(data.get("model"))
                        or (not plan["source_clip"] and data.get("preset") != plan["subject"])):
                    raise BadInput("The starting settings have changed. Restore the plan or draft a new one.")
                review_prompts(args[3], plan["total"])
                job_id = runner.submit(*args, request_id=plan["id"], plan_id=plan["id"], target_seconds=plan["target_seconds"],
                                       audio_mode=normalize_audio_mode(data.get("audio_mode")), model=normalize_model(data.get("model")))
                plans.review(plan["id"], args[3])
            else:
                job_id = runner.submit(*args, request_id=data.get("request_id"),
                                       audio_mode=normalize_audio_mode(data.get("audio_mode")), model=normalize_model(data.get("model")))
        except KeyError:
            return problem("This video plan could not be found.", 404)
        except ValueError as exc:
            raise BadInput(str(exc)) from None
        return web.json_response({"id": job_id}, status=201)

    async def start_plan(request):
        body = await json_object(request)
        try:
            settings = await asyncio.to_thread(plan_settings, body, presets)
            record = plans.create(body.get("request_id"), settings)
        except ValueError as exc:
            raise BadInput(str(exc)) from None
        except RuntimeError as exc:
            return problem(str(exc), 409)
        return web.json_response(plan_snapshot(record), status=202)

    async def access_plan(request):
        key = request.match_info["plan"]
        try:
            record = plans.get(key)
            if request.method == "POST":
                body = await json_object(request)
                if request.match_info["action"] == "cancel":
                    record = plans.cancel(key, body.get("draft_attempt"))
                elif request.match_info["action"] == "retry":
                    record = plans.retry(key, has_job=bool(plan_snapshot(record)["job_id"]),
                                         attempt=body.get("draft_attempt"))
                elif plan_snapshot(record)["job_id"]:
                    return problem("This approved plan already has a queue. Its submitted prompts are saved.", 409)
                else:
                    record = plans.review(key, body.get("prompts"), expected=body.get("expected_prompts"))
            status = 202 if request.match_info.get("action") == "retry" and record["status"] == "working" else 200
            return web.json_response(plan_snapshot(record), status=status)
        except KeyError:
            return problem("This video plan could not be found.", 404)
        except ValueError as exc:
            raise BadInput(str(exc)) from None
        except RuntimeError as exc:
            return problem(str(exc), 409)

    async def action(request):
        body = await json_object(request)
        choice = body.get("action")
        if choice not in ("pause", "resume"):
            raise BadInput("Choose pause or resume.")
        try:
            runner.action(request.match_info["job"], choice, model=body.get("model"))
        except KeyError:
            return problem("This queue could not be found.", 404)
        except ValueError as exc:
            raise BadInput(str(exc)) from None
        return web.json_response({"ok": True})

    async def write_draft(request):
        body = await json_object(request)
        try:
            result = await asyncio.to_thread(draft, body.get("idea"), body.get("subject", "auto"),
                                             body.get("continuation", False),
                                             audio_mode=normalize_audio_mode(body.get("audio_mode")) or "generated")
        except ValueError as exc:
            raise BadInput(str(exc)) from None
        except RuntimeError as exc:
            return problem(str(exc), 503)
        return web.json_response(result)

    preview_slots = asyncio.Semaphore(3)

    async def gallery_page(_request):
        return web.FileResponse(STATIC / "gallery.html")

    async def gallery_list(_request):
        return web.json_response({"groups": await asyncio.to_thread(gallery.listing)})

    def gallery_item(request):
        path = gallery.find(request.match_info["group"], request.match_info["name"])
        if path is None:
            raise web.HTTPNotFound()
        return path

    async def gallery_file(request):
        path = gallery_item(request)
        return web.FileResponse(path, headers={"Content-Type": gallery.TYPES[path.suffix.lower()]})

    async def gallery_thumb(request):
        path = gallery_item(request)
        async with preview_slots:
            preview = await asyncio.to_thread(gallery.thumbnail, path)
        if preview is None:
            raise web.HTTPNotFound()
        return web.FileResponse(preview, headers={"Content-Type": "image/jpeg"})

    async def picture_page(_request):
        return web.FileResponse(STATIC / "picture.html")

    async def picture_state(_request):
        return web.json_response(await asyncio.to_thread(pictures.state))

    async def picture_photo(request):
        path = await asyncio.to_thread(pictures.photo, request.query.get("folder", ""), request.query.get("name", ""))
        if path is None:
            raise web.HTTPNotFound()
        async with preview_slots:
            preview = await asyncio.to_thread(gallery.thumbnail, path)
        if preview is None:
            raise web.HTTPNotFound()
        return web.FileResponse(preview, headers={"Content-Type": "image/jpeg"})

    async def picture_start(request):
        body = await json_object(request)
        try:
            job = await asyncio.to_thread(pictures.start, body.get("folder"), body.get("photos"), body.get("prompt"),
                                          body.get("shape"), body.get("same_person"))
        except ValueError as exc:
            raise BadInput(str(exc)) from None
        except RuntimeError as exc:
            return problem(str(exc), 409)
        return web.json_response(job, status=202)

    async def picture_use(request):
        body = await json_object(request)
        try:
            handle = await asyncio.to_thread(pictures.use_as_start, body.get("name"), UPLOADS)
        except ValueError as exc:
            raise BadInput(str(exc)) from None
        return web.json_response({"id": handle}, status=201)

    async def picture_add_photo(request):
        if request.content_type != "multipart/form-data":
            raise BadInput("Choose a photo to add.")
        if request.content_length and request.content_length > PHOTO_LIMIT + 65536:
            return problem("Choose a photo smaller than 64 MiB.", 413)
        if upload_slots.locked():
            return problem("Two uploads are in progress. Try again when one finishes.", 429)
        async with upload_slots:
            try:
                reader = await request.multipart()
                field = await reader.next()
            except (ValueError, AssertionError):
                raise BadInput("The photo upload could not be read.") from None
            if getattr(field, "name", None) != "file" or not field.filename:
                raise BadInput("Select one photo per upload.")
            pictures.work.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=pictures.work, prefix="pending-", delete=False) as f:
                temp = Path(f.name)
            try:
                size = 0
                with temp.open("wb") as handle:
                    while chunk := await field.read_chunk(131072):
                        size += len(chunk)
                        if size > PHOTO_LIMIT:
                            return problem("Choose a photo smaller than 64 MiB.", 413)
                        handle.write(chunk)
                if not size:
                    raise BadInput("This photo is empty.")
                try:
                    name = await asyncio.to_thread(pictures.add_photo, request.query.get("folder", ""), temp,
                                                   field.filename)
                except ValueError as exc:
                    raise BadInput(str(exc)) from None
            finally:
                temp.unlink(missing_ok=True)
            return web.json_response({"name": name}, status=201)

    for route in ("/", "/app.js", "/style.css", "/gallery.js", "/picture.js", "/viewer.js"):
        app.router.add_get(route, static)
    app.router.add_get("/picture", picture_page)
    app.router.add_get("/api/picture", picture_state)
    app.router.add_get("/picture/photo", picture_photo)
    app.router.add_post("/api/picture", picture_start)
    app.router.add_post("/api/picture/use", picture_use)
    app.router.add_post("/api/picture/photos", picture_add_photo)
    app.router.add_get("/gallery", gallery_page)
    app.router.add_get("/api/gallery", gallery_list)
    app.router.add_get("/gallery/file/{group}/{name:.+}", gallery_file)
    app.router.add_get("/gallery/thumb/{group}/{name:.+}", gallery_thumb)
    app.router.add_get("/api/state", state)
    app.router.add_get("/media/{clip}", media)
    app.router.add_get("/export/{clip}", finished_export)
    app.router.add_post("/api/plans", start_plan)
    app.router.add_get("/api/plans/{plan}", access_plan)
    app.router.add_post("/api/plans/{plan}/{action:review|cancel|retry}", access_plan)
    app.router.add_post("/api/upload", upload)
    app.router.add_post("/api/jobs", submit)
    app.router.add_post("/api/jobs/{job}/action", action)
    app.router.add_post("/api/draft", write_draft)
    return app


def main():
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    runner = JobRunner(ROOT)
    app = create_app(config, runner)
    async def lifespan(_app):
        runner.start()
        try:
            yield
        finally:
            runner.close()
    app.cleanup_ctx.insert(0, lifespan)
    web.run_app(app, host="127.0.0.1", port=config["port"], access_log=None, print=None)


if __name__ == "__main__":
    main()
