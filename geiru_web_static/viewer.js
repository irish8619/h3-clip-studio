"use strict";
// Full-screen viewer that stays inside the page, so there is always a Close button.
// The phone's Back gesture or button closes it too.
window.geiruViewer = (() => {
  let overlay = null;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function remove() {
    if (!overlay) return;
    const video = overlay.querySelector("video");
    if (video) { video.pause(); video.removeAttribute("src"); video.load(); }
    overlay.remove();
    overlay = null;
    document.body.classList.remove("viewing");
  }

  function close() {
    if (!overlay) return;
    if (history.state && history.state.geiruViewer) history.back();  // popstate removes the overlay
    else remove();
  }

  // item: { title, kind: "picture" | "video", url }. actions: [{ label, run(button, note) }]
  function open(item, actions = []) {
    remove();
    overlay = element("div", "viewer");
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", item.title);
    const bar = element("div", "viewer-bar");
    const back = element("button", "viewer-close", "‹ Back");
    back.type = "button";
    back.addEventListener("click", close);
    bar.append(back, element("strong", "viewer-title", item.title));
    const stage = element("div", "viewer-stage");
    if (item.kind === "video") {
      const video = element("video");
      video.controls = true;
      video.playsInline = true;
      video.preload = "metadata";
      video.src = item.url;
      stage.append(video);
    } else {
      const image = element("img");
      image.alt = item.title;
      image.src = item.url;
      stage.append(image);
    }
    overlay.append(bar, stage);
    if (actions.length) {
      const foot = element("div", "viewer-actions");
      const note = element("p", "form-status");
      note.setAttribute("role", "status");
      for (const action of actions) {
        const button = element("button", "secondary", action.label);
        button.type = "button";
        button.addEventListener("click", () => action.run(button, note));
        foot.append(button);
      }
      foot.append(note);
      overlay.append(foot);
    }
    document.body.append(overlay);
    document.body.classList.add("viewing");
    history.pushState({ geiruViewer: true }, "");
    back.focus();
  }

  // Copies a finished picture into the video form's starting photo, then opens that form.
  async function startVideo(name, button, note) {
    button.disabled = true;
    note.classList.remove("error");
    note.textContent = "Setting it as the starting photo…";
    try {
      const response = await fetch("/api/picture/use", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.id) throw new Error(data.error || "The picture could not be set as the starting photo.");
      location.assign("/?start=" + encodeURIComponent(data.id));
    } catch (error) {
      note.classList.add("error");
      note.textContent = error.message;
      button.disabled = false;
    }
  }

  window.addEventListener("popstate", remove);
  document.addEventListener("keydown", event => { if (event.key === "Escape") close(); });
  return { open, close, startVideo };
})();
