"use strict";
const token = location.hash.slice(1);
history.replaceState(null, "", "/");
const viewport = document.querySelector("#viewport");
const map = document.querySelector("#map");
const status = document.querySelector("#status");
const list = document.querySelector("#notes");
let graph, drag, zoom = 1;

async function request(path, body = "") {
  const response = await fetch(path, {
    method: "POST", headers: { Authorization: `Bearer ${token}` }, body,
    cache: "no-store", credentials: "omit",
  });
  if (!response.ok) throw new Error("Graph request failed");
  return response.json();
}

async function activate(node) {
  try {
    await request("/open", node.id);
    status.textContent = "Opened in Neovim.";
  } catch {
    status.textContent = "Could not open note. Refresh saved notes or reopen Graph from Neovim.";
  }
}

function svg(tag, attrs, parent) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
  parent.append(element);
  return element;
}

function scale(next) {
  zoom = Math.min(4, Math.max(.25, next));
  if (graph) {
    map.setAttribute("width", graph.width * zoom);
    map.setAttribute("height", graph.height * zoom);
  }
}

function render() {
  map.replaceChildren();
  list.replaceChildren();
  map.setAttribute("viewBox", `0 0 ${graph.width} ${graph.height}`);
  const outgoing = graph.nodes.map(() => []);
  for (const [from, to] of graph.edges) {
    const a = graph.nodes[from - 1], b = graph.nodes[to - 1];
    outgoing[from - 1].push(b);
    svg("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y }, map);
  }
  for (const [index, node] of graph.nodes.entries()) {
    const group = svg("g", { transform: `translate(${node.x},${node.y})`, "data-node": node.id }, map);
    svg("rect", { x: -68, y: -13, width: 136, height: 26, rx: 5 }, group);
    svg("title", {}, group).textContent = node.title;
    const chars = Array.from(node.title);
    svg("text", { y: 4, "text-anchor": "middle" }, group).textContent =
      chars.length > 17 ? `${chars.slice(0, 16).join("")}…` : node.title;
    group.addEventListener("click", () => activate(node));
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.textContent = node.title;
    button.addEventListener("click", () => activate(node));
    item.append(button);
    if (outgoing[index].length) {
      const links = document.createElement("ul");
      for (const target of outgoing[index]) {
        const entry = document.createElement("li");
        const link = document.createElement("button");
        link.textContent = target.title;
        link.addEventListener("click", () => activate(target));
        entry.append(link);
        links.append(entry);
      }
      item.append(" links to:", links);
    }
    list.append(item);
  }
  scale(zoom);
}

async function refresh() {
  const button = document.querySelector("#refresh");
  button.disabled = true;
  try {
    graph = await request("/snapshot");
    render();
    status.textContent = `${graph.nodes.length} notes, ${graph.edges.length} links.`;
  } catch {
    status.textContent = "Graph unavailable. Reopen Graph from Neovim.";
  } finally {
    button.disabled = false;
  }
}

document.querySelector("#refresh").onclick = refresh;
document.querySelector("#smaller").onclick = () => scale(zoom / 1.25);
document.querySelector("#larger").onclick = () => scale(zoom * 1.25);
document.querySelector("#reset").onclick = () => scale(1);
viewport.addEventListener("pointerdown", (event) => {
  if (event.button !== 0 || event.target.closest("[data-node]")) return;
  viewport.setPointerCapture(event.pointerId);
  drag = { x: event.clientX, y: event.clientY, left: viewport.scrollLeft, top: viewport.scrollTop };
});
viewport.addEventListener("pointermove", (event) => {
  if (drag) viewport.scrollTo(drag.left + drag.x - event.clientX, drag.top + drag.y - event.clientY);
});
viewport.addEventListener("lostpointercapture", () => { drag = null; });
refresh();
