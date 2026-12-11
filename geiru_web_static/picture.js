"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const storageKey = "geiru.picture.v1";
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(storageKey) || "{}") || {}; } catch { /* Storage may be unavailable. */ }
  if (typeof saved.selections !== "object" || saved.selections === null) saved.selections = {};
  const state = { data: null, online: false, folder: typeof saved.folder === "string" ? saved.folder : null, selected: [],
    gridKey: "", uploading: 0, starting: false, makeError: "", polling: false, tiles: new Map() };

  function node(tag, className, text) { const el = document.createElement(tag); if (className) el.className = className; if (text !== undefined) el.textContent = text; return el; }
  function statusText(id, message, error = false) { $(id).textContent = message; $(id).classList.toggle("error", error); }
  function remember() {
    if (state.folder !== null) saved.selections[state.folder] = state.selected;
    saved.folder = state.folder; saved.shape = $("picture-shape").value; saved.same_person = $("picture-same").checked; saved.prompt = $("picture-prompt").value;
    try { localStorage.setItem(storageKey, JSON.stringify(saved)); } catch { /* Remembering the choice is a convenience only. */ }
  }
  async function api(path, options = {}) {
    let response;
    try { response = await fetch(path, { cache: "no-store", ...options, headers: { ...(options.body && !(options.body instanceof FormData) ? { "Content-Type": "application/json" } : {}) } }); }
    catch { throw new Error("The request could not be confirmed. Check your connection, then try again."); }
    let data;
    try { data = await response.json(); } catch { throw new Error(`The studio could not complete the request (${response.status}).`); }
    if (!response.ok) throw new Error(typeof data.error === "string" ? data.error : `The studio could not complete the request (${response.status}).`);
    return data;
  }
  const folderData = () => state.data?.folders.find(folder => folder.name === state.folder) || null;
  const running = () => state.data?.job?.status === "running";
  const timeHint = count => (state.data.time_hints.find(([limit]) => count <= limit) || state.data.time_hints.at(-1))[1];
  const clock = seconds => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

  function chooseFolder(name) {
    state.folder = name;
    const photos = folderData()?.photos || [];
    const kept = saved.selections[name];
    state.selected = Array.isArray(kept) ? kept.filter(photo => photos.includes(photo)).slice(0, state.data.max) : photos.slice(0, state.data.default);
  }

  function renderGrid() {
    const folder = folderData(), photos = folder?.photos || [];
    const key = JSON.stringify([state.folder, photos]);
    if (key !== state.gridKey) {
      state.gridKey = key; state.tiles = new Map();
      const tiles = photos.map(name => {
        const tile = node("button", "photo-tile"); tile.type = "button"; tile.title = name;
        const image = node("img"); image.loading = "lazy"; image.alt = name.replace(/\.[^.]+$/, "");
        image.src = `/picture/photo?folder=${encodeURIComponent(state.folder)}&name=${encodeURIComponent(name)}`;
        tile.append(image, node("span", "photo-number"));
        tile.addEventListener("click", () => toggle(name));
        state.tiles.set(name, tile); return tile;
      });
      $("photo-grid").replaceChildren(...tiles);
    }
    $("photo-empty").hidden = photos.length > 0;
    state.selected = state.selected.filter(name => photos.includes(name));
    for (const [name, tile] of state.tiles) {
      const position = state.selected.indexOf(name);
      tile.classList.toggle("chosen", position >= 0); tile.setAttribute("aria-pressed", String(position >= 0));
      tile.querySelector(".photo-number").textContent = position >= 0 ? String(position + 1) : "";
      tile.disabled = running();
    }
    const count = state.selected.length;
    $("photo-count").textContent = `${count} of ${state.data.max} ticked · ${timeHint(count)}`;
    $("photo-stock").textContent = `Use the first ${state.data.default}`;
  }

  function toggle(name) {
    if (running()) return;
    if (state.selected.includes(name)) state.selected = state.selected.filter(item => item !== name);
    else if (state.selected.length >= state.data.max) { statusText("photo-add-status", `You can use up to ${state.data.max} photos. Untick one to choose another.`, true); return; }
    else state.selected.push(name);
    statusText("photo-add-status", "New photos are saved in this folder on your PC.");
    remember(); render();
  }

  function renderJob() {
    const job = state.data.job;
    const progress = $("picture-progress");
    progress.hidden = !running();
    if (state.makeError && !running()) statusText("picture-status", state.makeError, true);
    else if (state.starting) statusText("picture-status", "Starting…");
    else if (!job) statusText("picture-status", "");
    else if (job.status === "running") { progress.max = job.steps; progress.value = job.step; statusText("picture-status", `${job.message} · ${clock(job.seconds)}`); }
    else if (job.status === "failed") statusText("picture-status", job.message, true);
    else statusText("picture-status", `${job.message} It took ${clock(job.seconds)}.`);
    const picture = job?.status === "done" ? job.picture : null;
    $("picture-result").hidden = !picture;
    if (picture && $("result-image").dataset.name !== picture.name) {
      $("result-image").dataset.name = picture.name; $("result-image").src = picture.thumb; statusText("result-status", "");
      $("result-start").disabled = false;
    }
  }

  function render() {
    if (!state.data) return;
    const busy = running() || state.starting || !state.online;
    renderGrid(); renderJob();
    for (const id of ["photo-folder", "photo-stock", "photo-clear", "picture-shape", "picture-same"]) $(id).disabled = busy;
    $("photo-add").disabled = busy || state.uploading > 0;
    $("picture-make").disabled = busy || state.uploading > 0 || !$("picture-prompt").value.trim();
  }

  function applyData(data) {
    const first = !state.data;
    state.data = data;
    const names = data.folders.map(folder => folder.name);
    const select = $("photo-folder");
    if (JSON.stringify(names) !== select.dataset.names) {
      select.dataset.names = JSON.stringify(names);
      select.replaceChildren(...(data.folders.length ? data.folders : [{ name: "", label: "Photo library" }]).map(folder => { const option = node("option", "", folder.label); option.value = folder.name; return option; }));
    }
    if (first) {
      $("picture-shape").replaceChildren(...data.shapes.map(shape => { const option = node("option", "", shape.label); option.value = shape.id; return option; }));
      if (data.shapes.some(shape => shape.id === saved.shape)) $("picture-shape").value = saved.shape;
      if (typeof saved.same_person === "boolean") $("picture-same").checked = saved.same_person;
      if (typeof saved.prompt === "string") $("picture-prompt").value = saved.prompt.slice(0, data.prompt_limit);
      $("picture-prompt").maxLength = data.prompt_limit;
    }
    if (state.folder === null || !names.includes(state.folder)) chooseFolder(names.includes(saved.folder) ? saved.folder : names[0] ?? "");
    select.value = state.folder;
  }

  async function poll() {
    if (state.polling) return;
    state.polling = true;
    try {
      applyData(await api("/api/picture"));
      state.online = true; $("connection").hidden = true;
    } catch (error) {
      state.online = false; $("connection").hidden = false; $("connection").classList.add("offline");
      $("connection").textContent = `Studio unavailable. ${error.message}`;
    } finally { state.polling = false; render(); }
  }

  async function addPhotos(input) {
    const files = [...input.files]; input.value = "";
    if (!files.length || state.folder === null) return;
    state.uploading++; render();
    let added = 0;
    try {
      for (const file of files) {
        if (file.size > 64 * 1024 * 1024) throw new Error(`${file.name} is too large. Choose a photo under 64 MiB.`);
        statusText("photo-add-status", `Adding ${file.name}… (${added + 1} of ${files.length})`);
        const form = new FormData(); form.append("file", file);
        await api(`/api/picture/photos?folder=${encodeURIComponent(state.folder)}`, { method: "POST", body: form });
        added++;
      }
      statusText("photo-add-status", `${added} photo${added === 1 ? "" : "s"} added. Tap to tick the ones you want.`);
    } catch (error) { statusText("photo-add-status", `${added ? `${added} added. ` : ""}${error.message}`, true); }
    finally { state.uploading--; await poll(); }
  }

  async function make() {
    if (state.starting || running() || !state.online) return;
    state.starting = true; state.makeError = ""; remember(); render();
    try {
      state.data.job = await api("/api/picture", { method: "POST", body: JSON.stringify({ folder: state.folder, photos: state.selected,
        prompt: $("picture-prompt").value, shape: $("picture-shape").value, same_person: $("picture-same").checked }) });
    } catch (error) { state.makeError = error.message; }
    state.starting = false; render();
  }

  $("photo-folder").addEventListener("change", event => { remember(); chooseFolder(event.target.value); remember(); render(); });
  $("photo-stock").addEventListener("click", () => { state.selected = (folderData()?.photos || []).slice(0, state.data.default); remember(); render(); });
  $("photo-clear").addEventListener("click", () => { state.selected = []; remember(); render(); });
  $("photo-add").addEventListener("change", event => addPhotos(event.target));
  $("picture-prompt").addEventListener("input", () => { remember(); render(); });
  $("picture-shape").addEventListener("change", remember); $("picture-same").addEventListener("change", remember);
  $("picture-make").addEventListener("click", make);
  $("result-open").addEventListener("click", () => {
    const picture = state.data?.job?.picture; if (!picture) return;
    geiruViewer.open({ title: "Your picture", kind: "picture", url: picture.url },
      [{ label: "Start a video from this picture", run: (button, note) => geiruViewer.startVideo(picture.name, button, note) }]);
  });
  $("result-start").addEventListener("click", event => { const picture = state.data?.job?.picture; if (picture) geiruViewer.startVideo(picture.name, event.target, $("result-status")); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
  poll();
  let ticks = 0;
  setInterval(() => { ticks++; if (!document.hidden && (running() || ticks % 4 === 0)) poll(); }, 2000);
})();
