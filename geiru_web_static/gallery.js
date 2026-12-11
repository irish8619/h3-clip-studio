"use strict";
(() => {
  const groups = document.getElementById("gallery-groups");
  const status = document.getElementById("gallery-status");
  const refresh = document.getElementById("gallery-refresh");

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function when(value) {
    return new Date(value).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  function tile(item, groupId) {
    const button = element("button", "gallery-tile");
    button.type = "button";
    const frame = element("div", "gallery-frame");
    const image = element("img");
    image.loading = "lazy";
    image.alt = "";
    image.src = item.thumb;
    frame.append(image);
    if (item.kind === "video") frame.append(element("span", "play-icon", "▶"));
    button.append(frame, element("strong", "", item.title), element("small", "", when(item.modified)));
    // Only pictures made with "Make a picture" can start a video.
    const name = decodeURIComponent(item.url.split("/").pop());
    const actions = groupId === "pictures" && item.kind === "picture"
      ? [{ label: "Start a video from this picture", run: (control, note) => geiruViewer.startVideo(name, control, note) }]
      : [];
    button.addEventListener("click", () => geiruViewer.open(item, actions));
    return button;
  }

  async function load() {
    refresh.disabled = true;
    status.textContent = "Loading…";
    try {
      const response = await fetch("/api/gallery", { cache: "no-store" });
      if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || "The list could not be loaded.");
      const data = await response.json();
      groups.replaceChildren();
      let shown = 0;
      for (const group of data.groups) {
        if (!group.items.length) continue;
        shown += group.items.length;
        const section = element("section", "panel");
        const heading = element("div", "section-heading");
        const count = group.total > group.items.length ? `newest ${group.items.length} of ${group.total}` : String(group.total);
        heading.append(element("h2", "", group.label), element("span", "badge", count));
        const grid = element("div", "gallery-grid");
        group.items.forEach(item => grid.append(tile(item, group.id)));
        section.append(heading, grid);
        groups.append(section);
      }
      status.textContent = shown ? "" : "Nothing has been saved yet.";
    } catch (error) {
      status.textContent = error.message || "The list could not be loaded. Check that Tailscale is connected.";
    } finally {
      refresh.disabled = false;
    }
  }

  refresh.addEventListener("click", load);
  load();
})();
