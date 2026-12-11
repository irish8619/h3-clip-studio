"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const state = { clips: [], presets: [], models: {}, jobs: [], ai: {}, online: false, start: null, references: [], uploading: 0, submitting: false, drafting: false, submittedSignature: null, selectedClip: null, missingSource: false, actions: new Set() };
  const initialUrl = new URL(location.href);
  const trainedModelPage = initialUrl.searchParams.get("model") === "triprism_her" && !initialUrl.searchParams.has("plan") && !new URLSearchParams(initialUrl.hash.slice(1)).has("plan");
  const planStorageKey = trainedModelPage ? "geiru.activeVideoPlan.triprism_her.v1" : "geiru.activeVideoPlan.v1";
  let savedPlan = null;
  try { savedPlan = JSON.parse(localStorage.getItem(planStorageKey) || "null"); } catch { /* Storage may be unavailable. */ }
  const planner = { id: typeof savedPlan?.id === "string" ? savedPlan.id : null, snapshot: null, creating: false, loading: false, cancelling: false, retrying: false, requestVersion: 0, context: null, draftBody: null, prompts: [], runBody: null, runPending: !!savedPlan?.runPending, submitted: !!savedPlan?.submitted, error: "", restored: false, requestMissing: false, reviewDirty: false, savesPending: 0, reviewError: "", saveChain: Promise.resolve(), saveTimer: null };
  const linkedPlan = { id: null, pending: false, loading: false, error: "", version: 0, initial: true };
  function readPlanLink(initial = false) {
    const url = new URL(location.href);
    const ids = [...url.searchParams.getAll("plan"), ...new URLSearchParams(url.hash.slice(1)).getAll("plan")].map(id => id.toLowerCase());
    linkedPlan.version++; linkedPlan.initial = initial; linkedPlan.error = "";
    linkedPlan.id = ids[0] || null;
    linkedPlan.pending = !!ids.length;
    if (ids.length && (ids.some(id => id !== ids[0]) || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(ids[0]))) {
      linkedPlan.pending = false;
      linkedPlan.error = "This review link is invalid. Your current plan has been kept. Open a link containing one saved plan ID.";
    }
  }
  readPlanLink(true);
  let linkedHerModelPending = trainedModelPage;
  let modelTouched = false;
  const LOOK = { triprism: "Original TriPRISM", triprism_w6a8: "W6A8", triprism_her: "her trained face", fast_h3_omni: "faster trial" };
  function preferredModel() {
    if (modelTouched || planner.id || linkedPlan.id || linkedHerModelPending) return null;
    return source() || state.missingSource ? "auto" : "triprism_w6a8";
  }
  function modelSelected() {
    modelTouched = true;
    linkedHerModelPending = false;
    if ($("video-model").value === "triprism_her") document.querySelector('input[name="subject"][value="her"]').checked = true;
    updateForm();
  }
  function savePlan() { try { if (planner.id) localStorage.setItem(planStorageKey, JSON.stringify({ id: planner.id, runPending: planner.runPending, submitted: planner.submitted })); else localStorage.removeItem(planStorageKey); } catch { /* The current page still works without storage. */ } }
  const busyStatus = status => ["queued", "waiting", "pending", "running", "rendering", "pausing", "starting"].includes(status);
  const STATUS_PLAIN = { queued: "Waiting to start", waiting: "Waiting for the PC", pending: "Waiting to start", running: "Making this shot", rendering: "Making this shot", starting: "Starting", pausing: "Finishing this shot, then pausing", paused: "Paused", interrupted: "Stopped. Finished shots are safe.", failed: "Stopped. Finished shots are safe.", completed: "Finished", error: "Stopped" };
  const requestIds = new Map();
  function requestId(key) {
    if (!requestIds.has(key)) {
      if (typeof crypto.randomUUID === "function") {
        requestIds.set(key, crypto.randomUUID());
        return requestIds.get(key);
      }
      const bytes = crypto.getRandomValues(new Uint8Array(16)); bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128;
      const hex = [...bytes].map(byte => byte.toString(16).padStart(2, "0")).join("");
      requestIds.set(key, `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`);
    }
    return requestIds.get(key);
  }
  const splitPrompts = text => text.split(/^\s*---\s*$/m).map(part => part.trim()).filter(Boolean);
  const shotCastMarker = "shot_cast: supporting_person_exits";
  const hasShotCastMarker = text => text === shotCastMarker || text.startsWith(`${shotCastMarker}\n`) || text.startsWith(`${shotCastMarker}\r\n`);
  const shotPromptBody = text => hasShotCastMarker(text) ? text.slice(shotCastMarker.length).replace(/^\r?\n/, "") : text;
  const subject = () => document.querySelector('input[name="subject"]:checked').value;
  const source = () => state.clips.find(clip => String(clip.id) === $("source-clip").value);
  const trainedFresh = () => !source() && !state.missingSource && subject() === "her" && $("video-model").value === "triprism_her";
  const pictureLimit = () => state.presets.find(preset => preset.id === subject())?.extraPictures;
  const tooManyPictures = () => Number.isInteger(pictureLimit()) && state.references.filter(file => file.kind === "picture").length > pictureLimit();
  const statusText = (id, message, error = false) => { $(id).textContent = message; $(id).classList.toggle("error", error); };
  function node(tag, className, text) { const el = document.createElement(tag); if (className) el.className = className; if (text !== undefined) el.textContent = text; return el; }
  async function api(path, options = {}) {
    let response;
    try { response = await fetch(path, { ...options, headers: { ...(options.body && !(options.body instanceof FormData) ? { "Content-Type": "application/json" } : {}), ...options.headers } }); }
    catch { throw new Error("The request could not be confirmed. Check your connection and studio activity before trying again."); }
    let data;
    try { data = await response.json(); } catch { throw new Error(response.ok ? "The studio returned an unreadable response." : `The studio could not complete the request (${response.status}).`); }
    if (!response.ok) throw new Error(typeof data.error === "string" ? data.error : `The studio could not complete the request (${response.status}).`);
    return data;
  }
  function payload() {
    const clip = source();
    const result = { preset: clip && ["me", "her", "both"].includes(clip.subject) ? clip.subject : subject(), frames: Number($("frames").value), prompts: splitPrompts($("prompts").value) };
    if ($("audio-mode").value !== "auto") result.audio_mode = $("audio-mode").value;
    if ($("video-model").value !== "auto") result.model = $("video-model").value;
    else if (!clip && !modelTouched) result.model = "triprism_w6a8";
    if (clip) result.source_clip = clip.id;
    else {
      if (state.start) result.start_upload = state.start.id;
      if (state.references.length) result.references = {
        pictures: state.references.filter(file => file.kind === "picture").map(file => file.id),
        videos: state.references.filter(file => file.kind === "video").map(file => ({ id: file.id, soundtrack: !!file.soundtrack })),
        audios: state.references.filter(file => file.kind === "audio").map(file => file.id)
      };
    }
    return result;
  }
  const signature = () => JSON.stringify(payload());
  function updateForm() {
    const prompts = splitPrompts($("prompts").value);
    const continuing = !!source() || state.missingSource;
    $("new-video-controls").hidden = continuing;
    $("continuation-note").hidden = !continuing;
    const selectedLook = $("video-model").value;
    const model = selectedLook !== "auto" ? selectedLook : continuing ? (source()?.model || "triprism") : modelTouched ? "triprism" : "triprism_w6a8";
    const look = LOOK[model] || state.models[model] || model;
    $("model-hint").textContent = `${continuing ? "Continuing" : "New video"} · ${look}. Every shot in this queue uses that look.`;
    const shotSeconds = ((Number($("frames").value) - (continuing ? 39 : 17)) / 24).toFixed(1);
    const soundWord = { auto: continuing ? "same sound" : "with sound", generated: "with sound", reduce_voices: "background only", silent: "silent" }[$("audio-mode").value] || "with sound";
    $("settings-summary").textContent = `${shotSeconds}s · ${look} · ${soundWord}`;
    $("start-upload").disabled = continuing || state.uploading > 0;
    $("reference-upload").disabled = continuing || state.uploading > 0;
    const chosen = state.presets.find(preset => preset.id === subject());
    const portraitCount = chosen?.portraitCount;
    const voiceNote = chosen?.audioCount > 0 ? " Her saved voice is included." : "";
    statusText("portrait-count", trainedFresh() ? `Her trained face and ${portraitCount || 0} saved portraits are included.${voiceNote} Choose a starting photo and describe the action.` : Number.isInteger(portraitCount) && portraitCount > 0
      ? "Your selection includes " + portraitCount + " saved face portrait" + (portraitCount === 1 ? "." : "s.") + voiceNote
      : "Uses the saved portraits for your selection." + voiceNote);
    const pictureCount = state.references.filter(file => file.kind === "picture").length;
    statusText("reference-capacity", Number.isInteger(pictureLimit()) ? `${pictureCount} of ${pictureLimit()} ${trainedFresh() ? "optional extra photos selected" : "extra photos selected for this preset"}. Up to 3 video and 3 audio references.` : "Up to 3 video and 3 audio references.", tooManyPictures());
    document.querySelector('label[for="start-upload"] + p').textContent = trainedFresh()
      ? "Upload your chosen starting photo to guide the first frame. Her trained likeness is already included."
      : "Upload a photo to guide the first frame. Leave this empty to create a new scene using your saved portraits.";
    [...$("frames").options].forEach(option => {
      const following = ((Number(option.value) - 39) / 24).toFixed(1);
      option.textContent = continuing ? `${following}s per shot` : `${((Number(option.value) - 17) / 24).toFixed(1)}s first shot · ${following}s after`;
    });
    $("shot-count").textContent = `${prompts.length} shot${prompts.length === 1 ? "" : "s"}`;
    $("queue-preview").hidden = prompts.length < 2;
    $("queue-preview").replaceChildren(...prompts.map(prompt => node("li", "", prompt.length > 130 ? `${prompt.slice(0, 130)}…` : prompt)));
    const submitted = state.submittedSignature === signature();
    $("queue-submit").disabled = linkedPlan.loading || !state.online || state.submitting || !!state.uploading || !prompts.length || submitted || state.missingSource;
    $("queue-submit").replaceChildren(document.createTextNode(state.submitting ? "Starting…" : submitted ? "Started" : `Make ${prompts.length || "these"} shot${prompts.length === 1 ? "" : "s"}`), node("span", "", "↗"));
    $("append-draft").disabled = !splitPrompts($("draft-text").value).length;
    $("draft-button").disabled = state.drafting || !state.online || !state.ai.available || !$("draft-idea").value.trim();
    updatePlanner();
  }
  function formatTime(seconds) {
    const tenths = Math.round(Math.max(0, seconds) * 10);
    const whole = Math.floor(tenths / 10);
    return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}${tenths % 10 ? `.${tenths % 10}` : ""}`;
  }
  function targetSeconds() {
    const minutes = Number($("target-minutes").value), seconds = Number($("target-seconds").value);
    return $("target-minutes").value !== "" && $("target-seconds").value !== "" && Number.isInteger(minutes) && minutes >= 0 && minutes <= 999 && Number.isInteger(seconds) && seconds >= 0 && seconds < 60 ? minutes * 60 + seconds : 0;
  }
  function planConfig() {
    const { prompts, ...config } = payload();
    return { ...config, target_seconds: targetSeconds() };
  }
  function estimatePlan() {
    const frames = Number($("frames").value), target = targetSeconds(), clip = source();
    const base = clip ? Math.round(Number(clip.duration) * 24) : 0;
    if (!Number.isFinite(base) || base < 0 || !target || frames <= 39) return { error: "Choose a valid finished duration and shot length." };
    if (target * 24 <= base) return { error: "The finished duration must be longer than the selected full timeline." };
    const first = clip ? frames - 39 : frames - 17;
    const count = 1 + Math.max(0, Math.ceil((target * 24 - base - first) / (frames - 39)));
    if (count > 160) return { error: `This needs about ${count} shots. Choose a longer shot length or a shorter finished duration (maximum 160 shots).` };
    return { count, base, full: base + first + (count - 1) * (frames - 39), target };
  }
  function validPlan(plan, id = planner.id) {
    if (!plan || String(plan.id) !== id || !["working", "ready", "failed", "cancelled"].includes(plan.status)) throw new Error("The studio returned an incomplete plan. Reconnect to recover it before proceeding.");
    if (!Number.isInteger(plan.frames) || plan.frames <= 39 || !Number.isInteger(plan.target_seconds) || plan.target_seconds <= 0 || !["auto", "me", "her", "both"].includes(plan.subject)) throw new Error("The plan settings could not be verified.");
    if (plan.audio_mode != null && !["auto", "inherit", "generated", "reduce_voices", "silent"].includes(plan.audio_mode)) throw new Error("The plan sound setting could not be verified.");
    if (plan.model != null && !Object.hasOwn(state.models, plan.model)) throw new Error("The plan video model could not be verified.");
    const refs = plan.references;
    if (refs != null && (typeof refs !== "object" || Array.isArray(refs) || ["pictures", "videos", "audios"].some(kind => refs[kind] != null && !Array.isArray(refs[kind])) || refs.videos?.some(file => !file || typeof file !== "object"))) throw new Error("The plan references could not be verified.");
    if (plan.outline_shots != null && !Array.isArray(plan.outline_shots)) throw new Error("The plan outline could not be verified.");
    if (plan.status === "ready") {
      if (!Array.isArray(plan.prompts) || !plan.prompts.length || plan.prompts.length > 160 || plan.prompts.some(prompt => typeof prompt !== "string" || !shotPromptBody(prompt).trim() || prompt.length > 32000) || !Array.isArray(plan.schedule) || plan.schedule.length !== plan.prompts.length || !Number.isInteger(plan.base_frames) || !Number.isInteger(plan.full_frames)) throw new Error("The completed plan is incomplete. Keep it open and reconnect before approving.");
      let end = plan.base_frames;
      for (const shot of plan.schedule) { if (!Number.isInteger(shot.start_frame) || !Number.isInteger(shot.end_frame) || shot.start_frame !== end || shot.end_frame <= shot.start_frame) throw new Error("The plan timings could not be verified."); end = shot.end_frame; }
      if (end !== plan.target_seconds * 24 || plan.full_frames < end || plan.base_frames >= end) throw new Error("The plan does not cover the requested duration.");
    }
    return plan;
  }
  function linkSwitchBlocked() {
    return state.submitting || state.uploading || planner.creating || planner.loading || planner.retrying || planner.cancelling
      || planner.reviewDirty || planner.savesPending || !!planner.reviewError
      || (planner.runPending && (!linkedPlan.initial || !!planner.snapshot));
  }
  async function openLinkedPlan() {
    if (!linkedPlan.pending || linkedPlan.loading) return;
    if (linkedPlan.id === planner.id) { linkedPlan.pending = false; switchView("create"); return; }
    linkedPlan.pending = false;
    if (linkSwitchBlocked()) {
      linkedPlan.error = "Your current plan has edits or an action awaiting confirmation. Finish saving or checking it, then reopen the review link. Your current plan has been kept.";
      updateForm(); return;
    }
    const id = linkedPlan.id, version = linkedPlan.version;
    linkedPlan.loading = true; updateForm();
    try {
      // Validate the linked draft before replacing the recoverable active plan.
      const result = validPlan(await api(`/api/plans/${encodeURIComponent(id)}`, { cache: "no-store" }), id);
      if (linkedPlan.version !== version) return;
      if (linkSwitchBlocked()) throw new Error("Finish saving or checking the current plan, then reopen this review link.");
      clearTimeout(planner.saveTimer);
      Object.assign(planner, { id, snapshot: result, context: null, draftBody: null, prompts: [], runBody: null, runPending: false, submitted: !!result.job_id, error: "", restored: false, requestMissing: false, reviewDirty: false, savesPending: 0, reviewError: "", saveChain: Promise.resolve(), saveTimer: null });
      planner.requestVersion++;
      restorePlanConfig(result);
      if (result.status === "ready") renderPlanShots(result);
      savePlan(); switchView("create");
    } catch (error) {
      if (linkedPlan.version === version) linkedPlan.error = `Could not open the linked plan. Your current plan has been kept. ${error.message}`;
    } finally { linkedPlan.loading = false; updateForm(); }
  }
  function restorePlanConfig(plan) {
    const preset = ["me", "her", "both"].includes(plan.subject) ? plan.subject : "me";
    document.querySelector(`input[name="subject"][value="${preset}"]`).checked = true;
    if (![...$("frames").options].some(option => Number(option.value) === plan.frames)) { const option = node("option", "", `${plan.frames} frames (saved plan)`); option.value = String(plan.frames); $("frames").append(option); }
    $("frames").value = String(plan.frames);
    $("audio-mode").value = ["generated", "reduce_voices", "silent"].includes(plan.audio_mode) ? plan.audio_mode : "auto";
    $("video-model").value = plan.model || "auto";
    $("target-minutes").value = String(Math.floor(plan.target_seconds / 60)); $("target-seconds").value = String(plan.target_seconds % 60);
    const sourceId = plan.source_clip == null ? "" : String(plan.source_clip);
    if (sourceId && !state.clips.some(clip => String(clip.id) === sourceId)) { const option = node("option", "", "Plan source video is unavailable"); option.value = sourceId; option.disabled = true; $("source-clip").append(option); }
    $("source-clip").value = sourceId; state.missingSource = !!sourceId && !source();
    const refs = plan.references || {};
    state.start = plan.start_upload ? { id: plan.start_upload, name: "Saved starting photo", kind: "picture" } : null;
    state.references = [
      ...(refs.pictures || []).map((id, index) => ({ id, name: `Saved photo ${index + 1}`, kind: "picture" })),
      ...(refs.videos || []).map((file, index) => ({ id: file.id, soundtrack: !!file.soundtrack, name: `Saved video ${index + 1}`, kind: "video" })),
      ...(refs.audios || []).map((id, index) => ({ id, name: `Saved audio ${index + 1}`, kind: "audio" }))
    ];
    if (typeof plan.brief === "string") $("plan-brief").value = plan.brief;
    planner.context = JSON.stringify(planConfig()); planner.restored = true; renderUploads();
  }
  function renderPlanShots(plan) {
    const sequence = plan.sequence;
    const validSequence = Array.isArray(sequence) && sequence.length && sequence.every(entry => entry && Number.isInteger(entry.first_index) && Number.isInteger(entry.last_index) && entry.first_index >= 1 && entry.last_index >= entry.first_index && entry.last_index <= plan.prompts.length && Array.isArray(entry.actions) && entry.actions.length && entry.actions.every(action => typeof action === "string" && action.trim()));
    $("plan-sequence").hidden = !validSequence;
    $("plan-sequence-list").replaceChildren(...(validSequence ? sequence.map(entry => {
      const item = node("li");
      item.append(node("strong", "", entry.first_index === entry.last_index ? `Shot ${entry.first_index}` : `Shots ${entry.first_index}–${entry.last_index}`));
      const actions = node("ol");
      actions.append(...entry.actions.map(action => node("li", "", action)));
      item.append(actions); return item;
    }) : []));
    if (validSequence && linkedPlan.id === plan.id) {
      const details = $("plan-sequence");
      details.open = true;
      window.requestAnimationFrame?.(() => {
        if (planner.id === plan.id && details.open) details.scrollIntoView?.({ block: "start" });
      });
    }
    planner.prompts = [...plan.prompts];
    $("plan-shots").replaceChildren(...plan.prompts.map((prompt, index) => {
      const item = node("li"), label = node("label"), shot = plan.schedule[index];
      const start = shot.start_frame / 24, end = Math.min(shot.end_frame / 24, plan.target_seconds);
      label.htmlFor = `plan-shot-${index}`; label.textContent = `Shot ${index + 1} · ${formatTime(start)}–${formatTime(end)}${index === plan.prompts.length - 1 && plan.full_frames > plan.target_seconds * 24 ? " · end trimmed" : ""}`;
      if (plan.outline_shots?.includes(index + 1)) label.textContent += " · drafted from the scene outline";
      const marked = hasShotCastMarker(prompt);
      const cast = node("input"); cast.type = "checkbox"; cast.checked = marked;
      const input = node("textarea"); input.id = `plan-shot-${index}`; input.rows = 4; input.maxLength = marked ? 32000 - shotCastMarker.length - 1 : 32000; input.value = shotPromptBody(prompt);
      const edited = () => {
        input.maxLength = cast.checked ? 32000 - shotCastMarker.length - 1 : 32000;
        planner.prompts[index] = (cast.checked ? `${shotCastMarker}\n${shotPromptBody(input.value)}` : input.value);
        planner.reviewDirty = true;
        clearTimeout(planner.saveTimer);
        planner.saveTimer = setTimeout(() => saveReview().catch(() => {}), 700);
        updatePlanner();
      };
      input.addEventListener("input", edited);
      input.addEventListener("blur", () => saveReview().catch(() => {}));
      if (marked) {
        const castLabel = node("label", "helper");
        castLabel.append(cast, document.createTextNode(" A supporting person leaves in this shot"));
        cast.addEventListener("change", edited);
        item.append(castLabel);
      }
      item.append(label, input); return item;
    }));
  }
  function updatePlanner() {
    const bound = !!planner.id, plan = planner.snapshot, estimate = estimatePlan();
    $("plan-brief").placeholder = source()
      ? "What just happened in the video, what happens next, and how it should end."
      : "Where does it begin, what happens, and how should it end?";
    ["source-clip", "frames", "audio-mode", "video-model", "target-minutes", "target-seconds", "plan-brief"].forEach(id => { $(id).disabled = bound; });
    document.querySelectorAll('input[name="subject"]').forEach(input => { input.disabled = bound; });
    if (bound) { $("start-upload").disabled = true; $("reference-upload").disabled = true; }
    document.querySelectorAll(".remove-upload, .upload-info input").forEach(input => { input.disabled = bound; });
    if (estimate.error) {
      $("plan-estimate").textContent = estimate.error;
    } else {
      const existing = estimate.base ? ` Includes ${formatTime(estimate.base / 24)} from your selected video.` : "";
      const trim = estimate.full > estimate.target * 24 ? " The last shot will be trimmed to fit." : "";
      $("plan-estimate").textContent = `${estimate.count} new shot${estimate.count === 1 ? "" : "s"} · ${formatTime(estimate.target)} finished.${existing}${trim}`;
    }
    $("plan-estimate").classList.toggle("error", !!estimate.error);
    $("plan-draft").hidden = bound && !(planner.requestMissing && planner.draftBody);
    $("plan-draft").textContent = bound ? "Try the plan again" : "Write the plan";
    $("plan-draft").disabled = planner.creating || !state.online || !state.ai.available || !!state.uploading || state.missingSource || (!bound && (!!estimate.error || !$("plan-brief").value.trim() || tooManyPictures()));
    $("plan-retry").hidden = plan?.status !== "failed" || !!plan?.job_id || planner.submitted || planner.runPending;
    $("plan-retry").disabled = planner.retrying || planner.creating || planner.cancelling || !state.online || !state.ai.available || state.submitting;
    $("plan-retry").textContent = planner.retrying ? "Retrying drafting…" : "Retry drafting";
    $("plan-cancel").hidden = !bound || (!!plan && plan.status !== "working") || planner.submitted;
    $("plan-cancel").disabled = !state.online || planner.cancelling || planner.creating || planner.retrying;
    $("plan-clear").hidden = !bound || (plan ? plan.status === "working" : !planner.requestMissing) || planner.runPending;
    $("plan-clear").disabled = state.submitting || planner.retrying || planner.cancelling;
    $("plan-review").hidden = plan?.status !== "ready";
    $("plan-progress").hidden = plan?.status !== "working";
    if (plan?.status === "working") { $("plan-progress").max = Math.max(1, Number(plan.total) || 1); $("plan-progress").value = Math.max(0, Number(plan.completed) || 0); }
    const matches = planner.context === JSON.stringify(planConfig());
    const validPrompts = plan?.status === "ready" && planner.prompts.length === plan.schedule.length && planner.prompts.every(prompt => shotPromptBody(prompt).trim() && prompt.length <= 32000);
    const run = $("plan-run");
    let runLabel = "Approve and start";
    if (planner.submitted) runLabel = "Started";
    else if (state.submitting) runLabel = "Submitting approved plan…";
    else if (planner.runPending) runLabel = planner.runBody ? "Retry approved submission" : "Checking submission";
    run.textContent = runLabel;
    run.disabled = !state.online || state.submitting || !!state.uploading || !validPrompts || !matches
      || state.missingSource || planner.submitted || (planner.runPending && !planner.runBody);
    document.querySelectorAll("#plan-shots textarea, #plan-shots input").forEach(input => {
      input.disabled = planner.runPending || planner.submitted || state.submitting;
    });
    if (plan?.status === "ready") {
      const details = [`${planner.prompts.length} new shots`, `${formatTime(plan.target_seconds)} finished`];
      if (plan.base_frames) details.push(`${formatTime(plan.base_frames / 24)} from the selected video`);
      if (plan.full_frames > plan.target_seconds * 24) details.push(`${formatTime(plan.full_frames / 24)} full timeline`);
      $("plan-summary").textContent = details.join(" · ");
    }
    if (linkedPlan.loading) {
      ["plan-draft", "plan-retry", "plan-cancel", "plan-clear", "plan-run"].forEach(id => { $(id).disabled = true; });
      document.querySelectorAll("#plan-shots textarea, #plan-shots input").forEach(input => { input.disabled = true; });
    }
    let message = linkedPlan.loading ? "Opening the linked draft for review…" : linkedPlan.error || planner.error || planner.reviewError;
    if (!message && bound) {
      if (planner.submitted) message = "Approved plan started. Follow it under What's happening.";
      else if (planner.runPending) message = "Checking the approved queue. You can safely retry this submission.";
      else if (!plan) message = "Retrieving your draft from the PC…";
      else if (plan.status === "working") message = `${plan.completed} of ${plan.total} shots drafted. ${plan.message}`;
      else if (plan.status !== "ready") message = plan.message;
      else if (!matches) message = "Settings changed. Restore the plan settings or start a new draft.";
      else if (planner.reviewDirty || planner.savesPending) message = "Saving your edits on the PC…";
      else message = "Draft saved. Review the shots and approve when ready.";
    }
    if (planner.id || linkedPlan.pending || linkedPlan.loading) $("planner-fold").open = true;
    statusText("plan-status", message || "", !!linkedPlan.error || !!planner.error || !!planner.reviewError || ["failed", "cancelled"].includes(plan?.status));
  }
  async function pollPlan() {
    if (!planner.id || planner.loading || planner.creating || planner.retrying) return;
    planner.loading = true; const id = planner.id, version = planner.requestVersion;
    try {
      const result = validPlan(await api(`/api/plans/${encodeURIComponent(id)}`, { cache: "no-store" }));
      if (planner.id !== id || planner.requestVersion !== version) return;
      const firstReady = result.status === "ready" && planner.snapshot?.status !== "ready";
      if (!planner.restored) restorePlanConfig(result);
      planner.snapshot = result; planner.error = ""; planner.requestMissing = false;
      if (result.job_id) { planner.submitted = true; planner.runPending = false; savePlan(); }
      if (firstReady) {
        renderPlanShots(result);
        if (planner.runPending && !result.job_id) {
          const { prompts: manualPrompts, ...config } = payload();
          planner.runBody = { ...config, prompts: [...result.prompts], target_seconds: result.target_seconds, plan_id: planner.id, request_id: planner.id };
        }
      }
      updateForm();
    } catch (error) { if (planner.id === id && planner.requestVersion === version) { planner.requestMissing = true; planner.error = `Could not recover this plan yet. ${error.message} ${planner.draftBody ? "You can retry the same draft request." : "Keep this page open; it will check again. No render has been requested by this draft."}`; updatePlanner(); } }
    finally { planner.loading = false; }
  }
  async function draftPlan() {
    if (planner.creating || !state.online || state.uploading) return;
    if (!planner.id) {
      const estimate = estimatePlan(), brief = $("plan-brief").value.trim();
      if (estimate.error || !brief || brief.length > 12000 || tooManyPictures() || state.missingSource) return;
      const config = planConfig(); planner.id = requestId(`plan:${Date.now()}:${Math.random()}`);
      const { preset, ...settings } = config;
      planner.draftBody = { ...settings, brief, subject: source()?.subject || preset, request_id: planner.id };
      planner.context = JSON.stringify(config); planner.restored = true; savePlan(); renderUploads();
    }
    if (!planner.draftBody) return;
    planner.creating = true; planner.error = ""; updateForm();
    try {
      const result = validPlan(await api("/api/plans", { method: "POST", body: JSON.stringify(planner.draftBody) }));
      planner.snapshot = result; planner.requestMissing = false;
      if (result.status === "ready") renderPlanShots(result);
    } catch (error) { planner.error = `Draft request could not be confirmed. Reconnecting will check this same plan. ${error.message}`; planner.requestMissing = true; }
    finally { planner.creating = false; updateForm(); }
  }
  async function retryPlan() {
    if ($("plan-retry").disabled || planner.snapshot?.status !== "failed" || planner.submitted || planner.runPending || !planner.id) return;
    const id = planner.id;
    planner.retrying = true; planner.requestVersion++; planner.error = ""; updatePlanner();
    try {
      const result = validPlan(await api(`/api/plans/${encodeURIComponent(id)}/retry`, { method: "POST", body: JSON.stringify({ draft_attempt: planner.snapshot.draft_attempt }) }));
      if (planner.id !== id) return;
      const firstReady = result.status === "ready" && planner.snapshot?.status !== "ready";
      planner.snapshot = result; planner.requestMissing = false;
      if (result.job_id) { planner.submitted = true; planner.runPending = false; savePlan(); }
      if (firstReady && !planner.reviewDirty && !planner.savesPending) renderPlanShots(result);
    } catch (error) { if (planner.id === id) planner.error = `Retry could not be confirmed. Reconnecting will check this same draft. ${error.message}`; }
    finally { planner.retrying = false; updateForm(); }
  }
  function saveReview(force = false) {
    clearTimeout(planner.saveTimer);
    if (!planner.id || planner.snapshot?.status !== "ready" || planner.runPending || planner.submitted || (!force && !planner.reviewDirty)) return planner.saveChain;
    if (planner.prompts.some(prompt => !shotPromptBody(prompt).trim() || prompt.length > 32000)) { planner.reviewError = "Each shot needs a prompt before edits can be saved."; updatePlanner(); return Promise.reject(new Error(planner.reviewError)); }
    const id = planner.id, prompts = [...planner.prompts];
    planner.reviewDirty = false;
    planner.savesPending++;
    updatePlanner();
    planner.saveChain = planner.saveChain.catch(() => {}).then(async () => {
      try {
        await api(`/api/plans/${encodeURIComponent(id)}/review`, { method: "POST", body: JSON.stringify({ prompts }) });
        if (planner.id === id) planner.reviewError = "";
      } catch (error) {
        if (planner.id === id) { planner.reviewDirty = true; planner.reviewError = `Edits have not been confirmed saved. Keep this page open and retry approval or edit again. ${error.message}`; }
        throw error;
      } finally {
        if (planner.id === id) {
          planner.savesPending--;
          updatePlanner();
        }
      }
    });
    return planner.saveChain;
  }
  async function runPlan() {
    if ($("plan-run").disabled || !planner.snapshot || planner.snapshot.status !== "ready") return;
    state.submitting = true; planner.error = ""; updateForm();
    try {
      if (!planner.runPending) {
        const prompts = [...planner.prompts];
        await saveReview(true);
        const { prompts: manualPrompts, ...config } = payload();
        planner.runBody = { ...config, prompts, target_seconds: planner.snapshot.target_seconds, plan_id: planner.id, request_id: planner.id };
        planner.runPending = true; savePlan();
      }
      await api("/api/jobs", { method: "POST", body: JSON.stringify(planner.runBody) });
      planner.submitted = true; planner.runPending = false; savePlan();
      await poll();
    } catch (error) { planner.error = planner.runPending ? `Submission could not be confirmed. Check What's happening, then retry the same approved submission if needed. ${error.message}` : `Your review could not be saved. Rendering has not been requested. ${error.message}`; }
    finally { state.submitting = false; updateForm(); }
  }
  $("plan-draft").addEventListener("click", draftPlan);
  $("plan-retry").addEventListener("click", retryPlan);
  $("plan-run").addEventListener("click", runPlan);
  ["target-minutes", "target-seconds", "plan-brief"].forEach(id => $(id).addEventListener("input", updatePlanner));
  ["target-minutes", "target-seconds"].forEach(id => {
    $(id).addEventListener("keydown", event => {
      if (event.key === "Enter") {
        // The phone keyboard's Done key finishes the duration edit inside the shared form.
        event.preventDefault();
        event.currentTarget.blur();
      }
    });
  });
  $("plan-cancel").addEventListener("click", async () => {
    if (planner.cancelling || planner.retrying || !planner.id) return;
    planner.cancelling = true; updatePlanner();
    try { const result = validPlan(await api(`/api/plans/${encodeURIComponent(planner.id)}/cancel`, { method: "POST", body: JSON.stringify({ draft_attempt: planner.snapshot?.draft_attempt }) })); planner.snapshot = result; planner.error = ""; }
    catch (error) { planner.error = `Cancellation could not be confirmed. The plan will be checked again. ${error.message}`; }
    finally { planner.cancelling = false; updateForm(); }
  });
  $("plan-clear").addEventListener("click", () => {
    if (linkedPlan.loading || planner.snapshot?.status === "working" || planner.runPending || state.submitting || planner.retrying || planner.cancelling) return;
    clearTimeout(planner.saveTimer);
    Object.assign(planner, { id: null, snapshot: null, context: null, draftBody: null, prompts: [], runBody: null, runPending: false, submitted: false, error: "", restored: false, requestMissing: false, reviewDirty: false, savesPending: 0, reviewError: "", saveChain: Promise.resolve() });
    $("plan-shots").replaceChildren(); savePlan(); renderUploads(); updateForm();
  });
  function switchView(view) {
    ["create", "library"].forEach(name => { const selected = name === view; $(`${name}-view`).hidden = !selected; $(`${name}-tab`).classList.toggle("active", selected); $(`${name}-tab`).setAttribute("aria-pressed", String(selected)); });
  }
  function continueClip(id) {
    if (planner.id) { switchView("create"); statusText("plan-status", "Clear the current plan before choosing a different starting video.", true); $("plan-clear").focus(); return; }
    state.missingSource = false;
    $("source-clip").value = String(id);
    switchView("create"); updateForm();
    $("source-clip").focus(); window.scrollTo({ top: 0, behavior: "smooth" });
  }
  function clipMeta(clip) {
    const parts = [];
    if (Number.isFinite(Number(clip.shots))) parts.push(`${clip.shots} shot${Number(clip.shots) === 1 ? "" : "s"}`);
    if (Number(clip.duration) > 0) { const duration = Math.round(Number(clip.duration)); parts.push(`${Math.floor(duration / 60)}:${String(duration % 60).padStart(2, "0")}`); }
    return parts.join(" · ");
  }
  function playerMeta(clip, finished) {
    return finished ? `${Number(clip.target_seconds) > 0 ? `${formatTime(Number(clip.target_seconds))} · ` : ""}Exact-duration finished cut · full timeline available for continuing` : `${clipMeta(clip)} · Full timeline · used for continuing`;
  }
  function safeVideoUrl(value) { if (typeof value !== "string" || !value.trim()) return null; try { const url = new URL(value, location.href); return url.origin === location.origin && ["http:", "https:"].includes(url.protocol) ? url.href : null; } catch { return null; } }
  function playClip(id, finished = false) {
    const clip = state.clips.find(item => String(item.id) === String(id));
    if (!clip) return;
    const url = safeVideoUrl(finished ? clip.export_url : clip.url);
    if (!url) { statusText("activity-status", "This video has an invalid playback URL.", true); return; }
    state.selectedClip = clip.id; if ($("clip-player").src !== url) $("clip-player").src = url;
    state.playingFinished = finished;
    $("player-title").textContent = clip.title || "Untitled video";
    $("player-meta").textContent = playerMeta(clip, finished);
    $("play-export").hidden = !safeVideoUrl(clip.export_url);
    $("player-panel").hidden = false;
    document.querySelectorAll(".clip-card").forEach(card => { const selected = card.dataset.id === String(clip.id); card.classList.toggle("selected", selected); card.setAttribute("aria-pressed", String(selected)); });
  }
  let clipsKey = "";
  function renderClips() {
    $("clip-count").textContent = state.clips.length;
    const currentSource = $("source-clip").value;
    const key = JSON.stringify(state.clips.map(({ id, title, shots, duration, subject, export_url, target_seconds }) => ({ id, title, shots, duration, subject, export_url, target_seconds })));
    if (key !== clipsKey) {
      clipsKey = key;
      const fresh = node("option", "", "Start a new video"); fresh.value = "";
      $("source-clip").replaceChildren(fresh, ...state.clips.map(clip => { const option = node("option", "", clip.title || "Untitled video"); option.value = String(clip.id); return option; }));
      if (state.clips.some(clip => String(clip.id) === currentSource)) { $("source-clip").value = currentSource; state.missingSource = false; }
      else if (currentSource) {
        const missing = node("option", "", "Selected video is unavailable — choose another"); missing.value = currentSource; missing.disabled = true; $("source-clip").append(missing); $("source-clip").value = currentSource; state.missingSource = true;
        statusText("queue-status", "The selected source video is no longer available. Choose another starting point.", true);
      }
      $("clip-list").replaceChildren(...state.clips.map(clip => {
        const button = node("button", "clip-card"); button.type = "button"; button.dataset.id = String(clip.id); button.setAttribute("aria-pressed", String(String(state.selectedClip) === String(clip.id))); button.classList.toggle("selected", String(state.selectedClip) === String(clip.id));
        const info = node("span"); info.append(node("strong", "", clip.title || "Untitled video"), node("small", "", clipMeta(clip))); button.append(node("span", "play-icon", "▶"), info); button.addEventListener("click", () => playClip(clip.id)); return button;
      }));
    }
    $("library-empty").hidden = !!state.clips.length;
    if (state.selectedClip !== null) {
      const clip = state.clips.find(item => String(item.id) === String(state.selectedClip));
      $("continue-playing").disabled = !clip;
      if (clip) { $("player-title").textContent = clip.title || "Untitled video"; $("player-meta").textContent = playerMeta(clip, state.playingFinished); $("play-export").hidden = !safeVideoUrl(clip.export_url); }
    }
  }
  let jobsKey = "";
  function jobCard(job) {
    const done = Number(job.completed) || 0;
    const total = Number(job.total) || 0;
    const busy = busyStatus(job.status);
    const card = node("article", busy ? "job current" : "job");
    const title = job.status === "completed" ? `Finished · ${total} shot${total === 1 ? "" : "s"}` : busy ? `Shot ${Math.min(done + 1, total || 1)} of ${total}` : `${done} of ${total} shots saved`;
    const header = node("div", "job-header");
    header.append(node("strong", "", title), node("span", "job-status", STATUS_PLAIN[job.status] || "Waiting"));
    card.append(header);
    const look = LOOK[job.model] || "";
    const percent = Math.max(0, Math.min(100, Number(job.progress) || 0));
    card.append(node("p", "", [`${done} of ${total} saved`, look, `${percent.toFixed(1).replace(/\.0$/, "")}%`].filter(Boolean).join(" · ")));
    if (job.message) card.append(node("p", job.status === "failed" || job.status === "error" ? "error" : "", job.message));
    const progress = node("progress"); progress.max = 100; progress.value = percent; progress.setAttribute("aria-label", `${title} progress`); card.append(progress);
    const resumable = ["paused", "interrupted", "failed", "pausing"].includes(job.status);
    if (resumable || busy) {
      const actions = node("div", "job-actions");
      const button = node("button", "secondary", state.actions.has(String(job.id)) ? "Updating…" : job.status === "pausing" ? "Keep going" : job.status === "failed" ? "Try the unfinished shot again" : resumable ? "Continue this queue" : "Pause after this shot");
      button.type = "button"; button.disabled = !state.online || state.actions.has(String(job.id));
      button.addEventListener("click", () => jobAction(job.id, resumable ? "resume" : "pause"));
      actions.append(button, node("span", "", resumable ? "Finished shots stay saved" : "The current shot finishes first"));
      card.append(actions);
    }
    const exportUrl = safeVideoUrl(job.export_url);
    if (exportUrl) { const link = node("a", "secondary finished-link", "Play finished video"); link.href = exportUrl; link.target = "_blank"; link.rel = "noopener"; card.append(link, node("p", "", `Exact-length cut${Number(job.target_seconds) > 0 ? ` · ${formatTime(Number(job.target_seconds))}` : ""}. The full video in Your videos is what a continuation uses.`)); }
    return card;
  }
  function renderJobs() {
    const key = JSON.stringify(state.jobs) + [...state.actions].join(",") + state.online;
    const running = state.jobs.filter(job => busyStatus(job.status)).length;
    $("job-count").textContent = running ? `${running} running` : "Idle";
    $("jobs-empty").hidden = !!state.jobs.length;
    if (key === jobsKey) return;
    jobsKey = key;
    const working = state.jobs.filter(job => busyStatus(job.status));
    const rest = state.jobs.filter(job => !busyStatus(job.status)).slice().reverse();
    const current = working.length ? working : rest.slice(0, 1);
    const earlier = working.length ? rest : rest.slice(1);
    $("jobs").replaceChildren(...current.map(jobCard));
    $("older-jobs").replaceChildren(...earlier.map(jobCard));
    $("older-count").textContent = String(earlier.length);
    $("older-fold").hidden = !earlier.length;
  }
  let polling = false;
  async function poll() {
    if (polling) return; polling = true;
    try {
      const data = await api("/api/state", { cache: "no-store" });
      if (!Array.isArray(data.clips) || !Array.isArray(data.jobs)) throw new Error("The studio returned an incomplete status update.");
      state.clips = data.clips; state.presets = Array.isArray(data.presets) ? data.presets : []; state.jobs = data.jobs; state.ai = data.ai || {}; state.online = true;
      if (data.models && typeof data.models === "object" && !Array.isArray(data.models)) {
        state.models = data.models;
        const entries = Object.entries(state.models);
        if ([...$("video-model").options].slice(1).map(option => option.value).join() !== entries.map(([id]) => id).join()) {
          const previous = $("video-model").value;
          const automatic = node("option", "", "Keep this video's look"); automatic.value = "auto";
          $("video-model").replaceChildren(automatic, ...entries.map(([id, label]) => { const option = node("option", "", LOOK[id] || label); option.value = id; return option; }));
          $("video-model").value = Object.hasOwn(state.models, previous) ? previous : "auto";
        }
      }
      if ($("video-model").value === "auto") {
        const preferred = preferredModel();
        if (preferred && [...$("video-model").options].some(option => option.value === preferred)) $("video-model").value = preferred;
      }
      if (linkedHerModelPending && Object.hasOwn(state.models, "triprism_her")) {
        linkedHerModelPending = false;
        if (!planner.id && !linkedPlan.id && !source() && !state.missingSource) {
          $("video-model").value = "triprism_her";
          modelTouched = true;
          if ([...$("frames").options].some(option => option.value === "141")) $("frames").value = "141";
          $("audio-mode").value = "silent";
          modelSelected();
        }
      }
      statusText("connection", "Connected to your private studio"); $("connection").classList.remove("offline");
      $("desktop-status").hidden = !data.desktop?.busy; $("desktop-status").textContent = data.desktop?.message || "Your PC is already rendering. New work will wait for the studio to be available.";
      if (Array.isArray(data.frames) && data.frames.length && data.frames.every(frame => Number.isInteger(frame) && frame > 0)) {
        const frameValues = data.frames.map(String);
        if ([...$("frames").options].map(option => option.value).join() !== frameValues.join()) {
          const previous = $("frames").value; $("frames").replaceChildren(...frameValues.map(frame => { const option = node("option", "", `${frame} frames`); option.value = frame; return option; }));
          $("frames").value = frameValues.includes(previous) ? previous : frameValues[0];
        }
      }
      if (!state.drafting && $("draft-review").hidden && !$("draft-status").classList.contains("error")) statusText("draft-status", state.ai.available ? `Ready${state.ai.model ? ` · ${state.ai.model}` : ""}. Drafts stay editable before you add them.` : "Local AI is unavailable. You can still write and queue your own prompts.");
      $("ai-device").textContent = [state.ai.model, state.ai.device_status || "GPU when available · video renders have priority"].filter(Boolean).join(" · ");
      if (state.drafting && state.ai.device && state.ai.device !== "auto") statusText("draft-status", state.ai.device_status);
      renderClips(); renderJobs(); updateForm();
      await openLinkedPlan();
      if (planner.id) await pollPlan();
    } catch (error) {
      state.online = false; statusText("connection", `Studio unavailable. ${error.message}`); $("connection").classList.add("offline"); jobsKey = ""; renderJobs(); updateForm();
    } finally { polling = false; }
  }
  function normalizeKind(kind, mime, name = "") {
    if (["picture", "photo", "image"].includes(kind)) return "picture";
    if (["video", "audio"].includes(kind)) return kind;
    mime = String(mime || "");
    if (mime.startsWith("image/")) return "picture";
    if (mime.startsWith("video/")) return "video";
    if (mime.startsWith("audio/")) return "audio";
    const suffix = name.toLowerCase().split(".").pop();
    if (["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff", "heic", "heif", "avif"].includes(suffix)) return "picture";
    if (["mp4", "mov", "m4v", "webm", "avi", "mkv"].includes(suffix)) return "video";
    if (["mp3", "wav", "m4a", "aac", "flac", "ogg", "opus"].includes(suffix)) return "audio";
    return null;
  }
  function renderUploads() {
    const row = (file, isStart) => {
      const el = node("div", "upload-row"), info = node("div", "upload-info"); info.append(node("strong", "", file.name), node("small", "", file.kind === "picture" ? "Photo" : file.kind));
      if (file.kind === "video" && !isStart) { const label = node("label"); const checkbox = node("input"); checkbox.type = "checkbox"; checkbox.checked = !!file.soundtrack; checkbox.disabled = !!planner.id; checkbox.addEventListener("change", () => { file.soundtrack = checkbox.checked; updateForm(); }); label.append(checkbox, document.createTextNode("Include this video's own audio")); info.append(label); }
      const remove = node("button", "remove-upload", "×"); remove.type = "button"; remove.disabled = !!planner.id; remove.setAttribute("aria-label", `Remove ${file.name}`); remove.addEventListener("click", () => { if (isStart) state.start = null; else state.references = state.references.filter(item => item !== file); renderUploads(); updateForm(); }); el.append(info, remove); return el;
    };
    $("start-file").replaceChildren(...(state.start ? [row(state.start, true)] : [])); $("reference-files").replaceChildren(...state.references.map(file => row(file, false)));
  }
  async function uploadFiles(input, isStart) {
    const files = [...input.files]; input.value = "";
    if (!files.length || planner.id) return;
    state.uploading++; updateForm();
    let completed = 0;
    try {
      for (const file of files) {
        if (file.size > 256 * 1024 * 1024) throw new Error(`${file.name} is too large. Choose a file no larger than 256 MiB.`);
        const localKind = normalizeKind("", file.type, file.name);
        if (isStart && localKind && localKind !== "picture") throw new Error("Choose a photo for the starting point. To continue a video, select one from your studio.");
        statusText("upload-status", `Uploading ${file.name}…`);
        const form = new FormData(); form.append("file", file);
        const result = await api("/api/upload", { method: "POST", body: form });
        if (!result.id) throw new Error("The studio did not return an upload ID.");
        const uploaded = { id: result.id, name: result.name || file.name, kind: normalizeKind(result.kind, file.type, file.name), soundtrack: false };
        if (!uploaded.kind) throw new Error("This file is not a supported photo, video, or audio reference.");
        if (isStart && uploaded.kind !== "picture") throw new Error("Choose a photo for the starting point. To continue a video, select one from your studio.");
        if (isStart) state.start = uploaded; else state.references.push(uploaded);
        completed++; renderUploads();
      }
      statusText("upload-status", `${completed} file${completed === 1 ? "" : "s"} ready.`);
    } catch (error) { statusText("upload-status", `${completed ? `${completed} file(s) ready. ` : ""}${error.message}`, true); }
    finally { state.uploading--; updateForm(); }
  }
  async function jobAction(id, action) {
    const key = String(id); if (state.actions.has(key)) return;
    state.actions.add(key); renderJobs();
    try { await api(`/api/jobs/${encodeURIComponent(id)}/action`, { method: "POST", body: JSON.stringify({ action }) }); statusText("activity-status", action === "pause" ? "Pause requested. The current shot may finish first." : "Resume requested."); await poll(); }
    catch (error) { statusText("activity-status", error.message, true); }
    finally { state.actions.delete(key); renderJobs(); }
  }
  $("queue-form").addEventListener("submit", async event => {
    event.preventDefault(); if (linkedPlan.loading || state.submitting || state.uploading || !state.online || state.missingSource) return;
    const body = payload();
    if (!body.prompts.length) { statusText("queue-status", "Write at least one shot before starting your queue.", true); $("prompts").focus(); return; }
    if (body.prompts.length > 160 || body.prompts.some(prompt => prompt.length > 32000)) { statusText("queue-status", "Use up to 160 shots, with no more than 32,000 characters in each shot.", true); $("prompts").focus(); return; }
    if (!body.source_clip && tooManyPictures()) { statusText("queue-status", "Remove extra photos or choose a preset with more photo slots.", true); return; }
    if (!Number.isInteger(body.frames) || body.frames <= 0) { statusText("queue-status", "Choose a shot length.", true); return; }
    const sentSignature = JSON.stringify(body); if (state.submittedSignature === sentSignature) return;
    state.submitting = true; statusText("queue-status", "Sending your shot queue…"); updateForm();
    try {
      await api("/api/jobs", { method: "POST", body: JSON.stringify({ ...body, request_id: requestId(sentSignature) }) });
      state.submittedSignature = sentSignature;
      statusText("queue-status", `${body.prompts.length} shot${body.prompts.length === 1 ? "" : "s"} started. Progress stays at the top. Change the description to start another.`);
      await poll();
    } catch (error) { statusText("queue-status", error.message, true); }
    finally { state.submitting = false; updateForm(); }
  });
  $("draft-button").addEventListener("click", async () => {
    if (state.drafting || !state.ai.available || !state.online) return;
    const idea = $("draft-idea").value.trim(); if (!idea) return;
    if (idea.length > 4000) { statusText("draft-status", "Keep your idea to 4,000 characters or fewer.", true); return; }
    const clip = source(); state.drafting = true; updateForm(); statusText("draft-status", "Writing a draft on your PC…");
    try {
      const audioMode = $("audio-mode").value === "auto" ? (clip?.audio_mode || "generated") : $("audio-mode").value;
      const result = await api("/api/draft", { method: "POST", body: JSON.stringify({ idea, subject: clip && ["auto", "me", "her", "both"].includes(clip.subject) ? clip.subject : subject(), continuation: !!clip, audio_mode: audioMode }) });
      if (typeof result.draft !== "string" || !result.draft.trim()) throw new Error("Local AI returned an empty draft. Try a more specific idea.");
      $("draft-text").value = result.draft; $("draft-review").hidden = false;
      statusText("draft-status", `Draft ready${result.model ? ` · ${result.model}` : ""}${result.device ? ` · ${result.device}` : ""}. Review and edit it below.`); $("draft-text").focus();
    } catch (error) { statusText("draft-status", error.message, true); }
    finally { state.drafting = false; updateForm(); }
  });
  $("append-draft").addEventListener("click", () => {
    const draft = $("draft-text").value.trim(); if (!splitPrompts(draft).length) return;
    const current = $("prompts").value.trim(); $("prompts").value = current ? `${current}\n\n---\n\n${draft}` : draft;
    $("draft-text").value = ""; $("draft-review").hidden = true;
    statusText("draft-status", "Draft added. Press Make these shots when you are ready. Nothing is rendering yet."); updateForm(); $("prompts").focus();
  });
  $("play-timeline").addEventListener("click", () => { if (state.selectedClip !== null) playClip(state.selectedClip); });
  $("play-export").addEventListener("click", () => { if (state.selectedClip !== null) playClip(state.selectedClip, true); });
  $("create-tab").addEventListener("click", () => switchView("create")); $("library-tab").addEventListener("click", () => switchView("library"));
  $("continue-playing").addEventListener("click", () => { if (state.selectedClip !== null) continueClip(state.selectedClip); });
  $("start-upload").addEventListener("change", event => uploadFiles(event.target, true)); $("reference-upload").addEventListener("change", event => uploadFiles(event.target, false));
  $("source-clip").addEventListener("input", () => { state.missingSource = false; const preferred = preferredModel(); if (preferred && [...$("video-model").options].some(option => option.value === preferred)) $("video-model").value = preferred; updateForm(); });
  $("video-model").addEventListener("input", modelSelected);
  ["frames", "audio-mode", "prompts", "draft-idea", "draft-text"].forEach(id => $(id).addEventListener("input", updateForm));
  document.querySelectorAll('input[name="subject"]').forEach(input => input.addEventListener("change", updateForm));
  document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
  window.addEventListener("beforeunload", event => {
    if (planner.reviewDirty || planner.savesPending || state.submitting) {
      event.preventDefault(); event.returnValue = "";
    }
  });
  ["hashchange", "popstate"].forEach(event => window.addEventListener(event, () => { readPlanLink(); updateForm(); poll(); }));
  // A picture from "Make a picture" arrives as ?start=<upload id> and becomes the starting photo.
  if (initialUrl.searchParams.has("start")) {
    const pictureStart = initialUrl.searchParams.get("start");
    if (!/^p[0-9a-f]{32}\.png$/.test(pictureStart)) { /* Ignore anything that is not an upload ID. */ }
    else if (planner.id) statusText("queue-status", "Clear the current plan before starting a video from a new picture.", true);
    else {
      state.start = { id: pictureStart, name: "Picture you made", kind: "picture" };
      $("source-clip").value = ""; renderUploads(); document.querySelector("details.references").open = true;
      statusText("upload-status", "Your picture is the starting photo. Describe what happens, then press the button.");
    }
    initialUrl.searchParams.delete("start"); history.replaceState(history.state, "", initialUrl);
  }
  updateForm(); poll(); setInterval(() => { if (!document.hidden) poll(); }, 5000);
})();
