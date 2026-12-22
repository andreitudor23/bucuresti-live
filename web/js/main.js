import * as maplibre from "../vendor/maplibre-gl.mjs";
import { $, ago, clock, el, minutes, num, plural } from "./util.js";
import { INK, SIGNS, loadSigns } from "./signs.js";
import { CITY, cellAt, cellBounds, maskAround, mountRulers } from "./grid.js";
import { style } from "./basemap.js";
import { Fleet } from "./fleet.js";
import { Sky } from "./sky.js";

const EMPTY = { type: "FeatureCollection", features: [] };
const data = { transport: null, metro: null, planes: null, weather: null, traffic: null, reports: null, heating: null, air: null, news: null };
const state = { sources: {}, routes: {}, stops: new Map(), view: { kind: "city" }, off: new Set(["groapa", "lucrari"]) };
try { state.off = new Set(JSON.parse(localStorage.getItem("semne-ascunse")) ?? ["groapa", "lucrari"]); } catch { /* fără memorie locală */ }

/* Legenda: [semn, text, sursă, numărătoare] */
const LEGEND = [
  ["tramvai", "Tramvai", "transport", () => fleet.counts().tramvai],
  ["troleibuz", "Troleibuz", "transport", () => fleet.counts().troleibuz],
  ["autobuz", "Autobuz", "transport", () => fleet.counts().autobuz],
  ["metrou", "Metrou, după orar", "metro", () => sky.running().length],
  ["avion", "Avion", "planes", (d) => d.count],
  ["slow", "Stradă aglomerată", "traffic", (d) => d.count],
  ["closed", "Stradă închisă", "traffic", (d) => d.closed],
  ["oprit", "Căldură sau apă oprită", "heating", (d) => d.off],
  ["deficienta", "Căldură slabă", "heating", (d) => d.count - d.off],
  ["accident", "Accident", "reports", (d) => d.by.accident ?? 0],
  ["pericol", "Pericol pe drum", "reports", (d) => d.by.pericol ?? 0],
  ["lucrari", "Lucrări", "reports", (d) => d.by.lucrari ?? 0],
  ["groapa", "Groapă", "reports", (d) => d.by.groapa ?? 0],
  ["aer", "Aer, PM2.5 în µg/m³", "air", (d) => d.count],
  ["stire", "Știre, loc aproximativ", "news", (d) => d.placed],
];

if (!document.createElement("canvas").getContext("webgl2")) {
  $("#pulse").textContent = "Browserul acesta nu poate desena harta (lipsește WebGL 2). Încearcă Chrome, Edge, Firefox sau Safari la zi, cu accelerarea grafică pornită.";
  $("#legend-box").hidden = true;
  $(".zoom").hidden = true;
  $("#finder").hidden = true;
  throw new Error("WebGL 2 indisponibil");
}
const map = new maplibre.Map({
  container: "map", style, bounds: CITY, fitBoundsOptions: fit(), minZoom: 9.2, maxZoom: 17.5,
  maxBounds: [[25.5, 44.1], [26.75, 44.8]], attributionControl: false, dragRotate: false, pitchWithRotate: false,
});
map.touchZoomRotate.disableRotation();
map.keyboard.disableRotation();
const fleet = new Fleet(map, $("#fleet"));
const sky = new Sky(fleet);
const markRuler = mountRulers(map, $(".ruler-top"), $(".ruler-side"), (axis, i) => {
  const now = state.view.kind === "cell" ? state.view.ref : cellAt(...map.getCenter().toArray()) ?? "D4";
  show({ kind: "cell", ref: axis === "col" ? String.fromCharCode(65 + i) + now.slice(1) : now[0] + (i + 1) });
});

function fit() {
  // Pe ecrane late, orașul stă la dreapta cartușului, nu sub el.
  return { padding: innerWidth > 1100 ? { left: 200, right: 6, top: 6, bottom: 6 } : 4 };
}

/* ---------- Hartă ---------- */
function drawMarks() {
  if (!map.getSource("marks")) return;
  const features = [];
  const add = (sign, item, props) => {
    if (!state.off.has(sign)) features.push({ type: "Feature", geometry: { type: "Point", coordinates: [item.lon, item.lat] }, properties: { sign, id: item.id, ...props } });
  };
  data.air?.items.forEach((i) => add("aer", i, { value: i.pm25 }));
  data.reports?.items.forEach((i) => add(i.family, i, { order: { groapa: 0, lucrari: 1, pericol: 2, accident: 5 }[i.family] }));
  data.heating?.items.forEach((i) => add(i.state, i, { order: i.state === "oprit" ? 4 : 3 }));
  data.news?.items.filter((i) => i.place).forEach((i) => add("stire", i, { number: i.number }));
  map.getSource("marks").setData({ type: "FeatureCollection", features });
}

function applyToggles() {
  for (const mode of ["tramvai", "troleibuz", "autobuz", "metrou", "avion"]) fleet.hidden[state.off.has(mode) ? "add" : "delete"](mode);
  fleet.dirty = true;
  const shown = (ids, on) => ids.forEach((id) => map.getLayer(id) && map.setLayoutProperty(id, "visibility", on ? "visible" : "none"));
  shown(["slow"], !state.off.has("slow"));
  shown(["closed", "closed-back"], !state.off.has("closed"));
  shown(["tubes", "metro-stops", "metro-name"], !state.off.has("metrou"));
  drawMarks();
}

function focusOn(item, zoom = 14.2) {
  map.getSource("focus")?.setData(item ? { type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [item.lon, item.lat] } } : EMPTY);
  if (item && zoom) map.easeTo({ center: [item.lon, item.lat], zoom: Math.max(map.getZoom(), zoom), duration: 700 });
}

/* ---------- Legendă ---------- */
const signs = new Map();
for (const [sign, text] of LEGEND) {
  const count = el("b", {}, "–");
  const button = el("button", {
    type: "button", className: "sign", "aria-pressed": String(!state.off.has(sign)),
    onclick() {
      state.off.has(sign) ? state.off.delete(sign) : state.off.add(sign);
      button.setAttribute("aria-pressed", String(!state.off.has(sign)));
      try { localStorage.setItem("semne-ascunse", JSON.stringify([...state.off])); } catch { /* ignoră */ }
      applyToggles();
    },
  }, el("span", { html: SIGNS[sign], style: "display:contents" }), el("span", {}, text), count);
  signs.set(sign, { button, count });
  $("#legend").append(button);
}
if (innerWidth <= 860) $("#legend-box").open = false;

function drawLegend() {
  for (const [sign, , source, count] of LEGEND) {
    const row = signs.get(sign), s = state.sources[source];
    row.button.hidden = !s; // sursă oprită pe acest server
    const down = s?.ok === false && !data[source];
    row.button.classList.toggle("down", down);
    row.count.textContent = data[source] ? num(count(data[source])) : down ? "fără date" : "–";
  }
}

function drawPulse() {
  const s = state.sources.transport;
  $("#pulse").textContent = data.transport && s?.at
    ? `${plural(data.transport.count, "vehicul", "vehicule")} pe traseu, citite ${ago(s.at)}`
    : s?.ok === false ? "Pozițiile vehiculelor nu sunt disponibile" : "Se citesc sursele";
}

function drawWeather() {
  const w = data.weather;
  $("#weather").textContent = w ? [`${String(w.temperature).replace("-", "\u2212")} °C`, w.sky, w.wind >= 30 && `vânt ${w.wind} km/h`].filter(Boolean).join(", ") : "";
}

// Pentru acestea ajunge „fără date” în legendă; lipsa lor nu merită un avertisment.
const EXTRA = new Set(["planes", "weather"]);
function drawAlerts() {
  const lost = Object.entries(state.sources).filter(([name, s]) => s.ok === false && !EXTRA.has(name)).map(([, s]) => s);
  $("#alerts").replaceChildren(...lost.map((s) => el("p", {},
    `${s.label}: sursa nu răspunde. ${s.at ? `Pe hartă sunt datele de la ${clock(s.at)}.` : "Stratul e gol până revine."} Se reîncearcă automat.`)));
}

/* ---------- Indice ---------- */
const entry = ({ sign, number, title, at, note, onclick }) => el("button", { type: "button", className: "entry", onclick },
  number ? el("span", { className: "no" }, String(number)) : el("span", { html: SIGNS[sign], style: "display:contents" }),
  el("span", {}, title), at ? el("span", { className: "at" }, at) : el("span"), note ? el("small", {}, note) : null);
const section = (title, rows, empty) => (rows.length || empty ? [el("h3", {}, title), ...(rows.length ? rows : [el("p", { className: "lead" }, empty)])] : []);
const cellOf = (i) => (i.lon == null ? "" : cellAt(i.lon, i.lat) ?? "");
const heatTitle = (i) => `${i.name.replace(/^MILITARI - /, "Militari, ")}${i.blocks ? `, ${plural(i.blocks, "bloc", "blocuri")}` : ""}`;
const heatRow = (i) => entry({ sign: i.state, title: heatTitle(i), at: cellOf(i), note: [i.agent && (i.state === "oprit" ? `Fără ${i.agent}` : `Slab: ${i.agent}`), i.until && `până la ${i.until}`].filter(Boolean).join(", "), onclick: () => show({ kind: "heating", id: i.id }) });
const reportRow = (i) => entry({ sign: i.family, title: i.street ? `${i.text}, ${i.street}` : i.text, at: cellOf(i), note: [i.note, ago(i.ts)].filter(Boolean).join(", "), onclick: () => show({ kind: "report", id: i.id }) });
const newsRow = (i) => entry({ sign: "stire", number: i.number, title: i.title, at: cellOf(i), note: `${i.publisher}, ${ago(i.ts)}`, onclick: () => (i.place ? show({ kind: "news", id: i.id }) : open(i.link, "_blank", "noopener")) });
const slowRow = (f) => entry({ sign: "slow", title: f.properties.street || "Stradă fără nume", at: cellOf(middle(f)), note: `${f.properties.kph} km/h, întârziere de ${minutes(f.properties.delay)}`, onclick: () => show({ kind: "traffic", id: f.properties.id }) });
const middle = (f) => { const c = f.geometry.coordinates, p = c[Math.floor(c.length / 2)]; return { lon: p[0], lat: p[1] }; };
const slowest = () => (data.traffic?.features.features ?? []).filter((f) => !f.properties.closed).sort((a, b) => b.properties.delay - a.properties.delay);
const back = () => el("button", { type: "button", className: "back", onclick: () => show({ kind: "city" }) }, "Înapoi la tot orașul");
const facts = (pairs) => el("dl", { className: "facts" }, ...pairs.filter(([, v]) => v != null && v !== "").flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));

function limited(rows, view, key, max) {
  if (rows.length <= max || view[key]) return rows;
  return [...rows.slice(0, max), el("button", { type: "button", className: "link more", onclick: () => { view[key] = true; render(); } }, `Arată toate cele ${num(rows.length)}`)];
}

function cityView(view) {
  const heat = (data.heating?.items ?? []).filter((i) => i.state === "oprit").sort((a, b) => (b.blocks ?? 0) - (a.blocks ?? 0));
  const reports = (data.reports?.items ?? []).filter((i) => i.family === "accident" || i.family === "pericol");
  reports.sort((a, b) => (b.family === "accident") - (a.family === "accident") || b.ts - a.ts);
  return [
    ...section("Cele mai lente străzi", limited(slowest().map(slowRow), view, "slow", 4)),
    ...section("Fără căldură sau apă caldă", limited(heat.map(heatRow), view, "heat", 4), data.heating && "Niciun punct termic oprit."),
    ...section("Accidente și pericole", limited(reports.map(reportRow), view, "reports", 4), data.reports && "Nimic raportat acum."),
    ...section("Știri din oraș", limited((data.news?.items ?? []).map(newsRow), view, "news", 6)),
  ];
}

function cellView(view) {
  const here = (i) => cellOf(i) === view.ref;
  const modes = { tramvai: 0, troleibuz: 0, autobuz: 0 };
  for (const v of fleet.items.values()) if (v.mode in modes && cellAt(...v.to) === view.ref) modes[v.mode]++;
  const total = modes.tramvai + modes.troleibuz + modes.autobuz;
  const slow = slowest().filter((f) => here(middle(f)));
  const closed = (data.traffic?.features.features ?? []).filter((f) => f.properties.closed && here(middle(f)) && f.properties.street);
  const names = [...new Set(closed.map((f) => f.properties.street))];
  const heat = (data.heating?.items ?? []).filter(here).sort((a, b) => (b.state === "oprit") - (a.state === "oprit"));
  const reports = (data.reports?.items ?? []).filter(here);
  const news = (data.news?.items ?? []).filter((i) => i.place && here(i));
  const air = (data.air?.items ?? []).filter(here);
  const nothing = !total && !slow.length && !names.length && !heat.length && !reports.length && !news.length && !air.length;
  return [
    el("h2", {}, el("span", { className: "plate-no" }, view.ref), "Acum, în acest careu"),
    el("p", { className: "lead" }, nothing ? "Nicio sursă nu raportează nimic aici." : [
      total && plural(total, "vehicul pe traseu", "vehicule pe traseu"),
      air.length && `PM2.5 de ${num(air.reduce((s, i) => s + i.pm25, 0) / air.length | 0)} µg/m³`,
    ].filter(Boolean).join(", ")),
    ...section("Străzi aglomerate", limited(slow.map(slowRow), view, "slow", 5)),
    ...(names.length ? [el("h3", {}, "Străzi închise"), el("ul", { className: "streets" }, ...names.slice(0, 12).map((n) => el("li", {}, n)))] : []),
    ...section("Căldură și apă caldă", limited(heat.map(heatRow), view, "heat", 5)),
    ...section("Raportări", limited(reports.map(reportRow), view, "reports", 6)),
    ...section("Știri", news.map(newsRow)),
    back(),
  ];
}

function lineView(view) {
  const line = state.routes[view.routeId], v = view.vehicle && fleet.items.get(view.vehicle);
  const metro = line.mode === "metrou";
  const count = metro ? sky.running(view.routeId).length : [...fleet.items.values()].filter((x) => x.routeId === view.routeId).length;
  return [
    el("h2", {}, el("span", { className: `plate-no ${line.mode}` }, line.n), line.mode[0].toUpperCase() + line.mode.slice(1)),
    el("p", { className: "lead" }, line.name),
    facts([
      ["Pe traseu", metro ? plural(count, "tren", "trenuri") : plural(count, "vehicul", "vehicule")],
      ["Trenul ales merge spre", view.train?.to],
      ["Direcția", v ? view.full?.ways?.[v.direction]?.to : null],
      ["Careul", v ? cellAt(...v.to) : null],
      ["Poziție raportată", v ? ago(v.ts) : null],
    ]),
    view.vehicle && !v ? el("p", { className: "lead" }, "Vehiculul nu mai transmite poziția.") : null,
    metro ? el("p", { className: "lead" }, "Pozițiile sunt calculate din orar. Metroul nu publică date live.") : null,
    back(),
  ];
}

const wait = (ts) => { const m = Math.floor((ts - (Date.now() / 1000 + sky.offset)) / 60); return m < 1 ? "acum" : `${m} min`; };

function stopView(view) {
  const { stop } = view, metro = stop?.kind === "metrou";
  if (!stop) return [el("p", { className: "lead", style: "margin-top:26px" }, view.lost ? "Stația nu a putut fi citită. Se reîncearcă." : "Se citesc sosirile."), back()];
  const empty = stop.ok === false ? "Sursa sosirilor nu răspunde acum." : metro ? "Niciun tren în ora următoare, după orar." : "TPBI nu are estimări pentru stația aceasta acum.";
  return [
    el("h2", {}, stop.name),
    el("p", { className: "lead" }, metro ? "Stație de metrou. Plecări după orar." : "Sosiri estimate de TPBI."),
    el("div", { className: "board" }, ...stop.board.filter((r) => state.routes[r.route]).map((r) => {
      const line = state.routes[r.route];
      return el("button", { type: "button", className: "call", onclick: () => show({ kind: "line", routeId: r.route }) },
        el("span", { className: `plate-no ${line.mode}` }, line.n), el("span", {}, r.to || line.name), el("b", {}, wait(r.ts)), el("small", {}, clock(r.ts)));
    })),
    stop.board.length ? null : el("p", {}, empty),
    back(),
  ];
}

async function readStop(view) {
  const answer = await fetch(`/api/stop/${encodeURIComponent(view.id)}`).catch(() => null);
  if (state.view !== view) return;
  view.lost = !answer?.ok;
  if (answer?.ok) view.stop = await answer.json();
  if (state.view === view) render();
}

function itemView(view) {
  if (view.kind === "plane") {
    const p = sky.planes.get(view.id);
    return p && [el("h2", {}, p.flight || "Avion fără indicativ"),
      el("p", { className: "lead" }, p.climb > 300 ? "Urcă." : p.climb < -300 ? "Coboară." : "Zboară la altitudine constantă."),
      facts([["Tip", p.type], ["Altitudine", `${num(p.metres)} m`], ["Viteză", `${num(p.kph)} km/h`], ["Semnal", ago(p.ts)]]), back()];
  }
  if (view.kind === "heating") {
    const i = data.heating?.items.find((x) => x.id === view.id);
    return i && [el("h2", {}, `Punctul termic ${i.name}`),
      el("p", { className: "lead" }, i.state === "oprit" ? `Oprit: ${i.agent}` : `Livrare slabă: ${i.agent}`),
      facts([["Afectează", i.blocks ? plural(i.blocks, "bloc sau imobil", "blocuri și imobile") : null], ["Revine, estimat", i.until], ["Careul", cellOf(i)]]),
      i.cause && el("p", {}, i.cause),
      i.streets?.length ? el("h3", {}, "Adrese") : null,
      i.streets?.length ? el("ul", { className: "streets" }, ...i.streets.map((s) => el("li", {}, s))) : null, back()];
  }
  if (view.kind === "report") {
    const i = data.reports?.items.find((x) => x.id === view.id);
    return i && [el("h2", {}, i.text), el("p", { className: "lead" }, i.street),
      facts([["Raportat", ago(i.ts)], ["Detalii", i.note], ["Careul", cellOf(i)]]),
      el("p", { className: "lead" }, "Raportare de la șoferi, neconfirmată oficial."), back()];
  }
  if (view.kind === "news") {
    const i = data.news?.items.find((x) => x.id === view.id);
    return i && [el("h2", {}, i.title),
      facts([["Publicat", ago(i.ts)], ["Sursa", i.publisher], ["Loc dedus din text", `${i.place}, ${cellOf(i)}`]]),
      el("p", {}, el("a", { href: i.link, target: "_blank", rel: "noopener" }, `Citește pe ${i.publisher}`)), back()];
  }
  if (view.kind === "air") {
    const i = data.air?.items.find((x) => x.id === view.id);
    return i && [el("h2", {}, `PM2.5: ${num(i.pm25)} µg/m³`),
      el("p", { className: "lead" }, i.pm25 > 15 ? "Peste pragul zilnic recomandat de OMS, 15 µg/m³." : "Sub pragul zilnic recomandat de OMS, 15 µg/m³."),
      facts([["Mediana orașului", `${num(data.air.median)} µg/m³`], ["Careul", cellOf(i)]]),
      el("p", { className: "lead" }, "Senzor montat de un voluntar. E o valoare de moment, nu media pe 24 de ore."), back()];
  }
  const f = data.traffic?.features.features.find((x) => x.properties.id === view.id), p = f?.properties;
  return f && [el("h2", {}, p.street || "Stradă fără nume"),
    el("p", { className: "lead" }, p.closed ? "Marcată închisă în sursa de trafic." : "Circulație lentă."),
    facts([["Viteză", p.closed ? null : `${p.kph} km/h`], ["Întârziere", p.closed ? null : minutes(p.delay)], ["Lungime", `${num(p.length)} m`], ["Spre", p.to], ["Careul", cellOf(middle(f))]]), back()];
}

function render() {
  const { view } = state;
  const parts = view.kind === "city" ? cityView(view) : view.kind === "cell" ? cellView(view) : view.kind === "line" ? lineView(view) : view.kind === "stop" ? stopView(view) : itemView(view);
  $("#content").replaceChildren(...(parts || [el("p", { className: "lead", style: "margin-top:26px" }, "Între timp, semnul a dispărut din sursă."), back()]).filter(Boolean));
}

async function show(view) {
  state.view = view;
  const ref = view.kind === "cell" ? view.ref : null;
  markRuler(ref);
  fleet.route = view.kind === "line" ? view.routeId : null;
  fleet.selected = view.vehicle ?? null;
  fleet.dirty = true;
  if (map.getSource("mask")) {
    map.getSource("mask").setData(maskAround(ref));
    if (view.kind !== "line") map.getSource("route").setData(EMPTY);
  }
  const lists = { heating: data.heating?.items, report: data.reports?.items, news: data.news?.items, air: data.air?.items };
  const item = lists[view.kind]?.find((i) => i.id === view.id);
  const segment = view.kind === "traffic" && data.traffic?.features.features.find((f) => f.properties.id === view.id);
  focusOn(item || (segment ? middle(segment) : null));
  if (ref) map.fitBounds(cellBounds(ref), { padding: innerWidth > 1100 ? { left: 290, right: 30, top: 30, bottom: 30 } : 24, duration: 700 });
  if (view.kind === "city") map.fitBounds(CITY, { ...fit(), duration: 700 });
  render();
  $(".index").scrollTop = 0;
  if (view.kind === "stop") {
    const place = state.stops.get(view.id);
    if (place) focusOn(place, 15.4);
    return readStop(view);
  }
  if (view.kind !== "line") return;
  const answer = await fetch(`/api/route/${encodeURIComponent(view.routeId)}`).catch(() => null);
  if (!answer?.ok || state.view !== view) return;
  view.full = await answer.json();
  const ways = Object.values(view.full.ways ?? {});
  map.getSource("route").setData({ type: "FeatureCollection", features: ways.map((w) => ({ type: "Feature", properties: { color: INK[view.full.mode] }, geometry: { type: "LineString", coordinates: w.path } })) });
  if (!view.vehicle && ways.length) {
    const box = new maplibre.LngLatBounds();
    ways.forEach((w) => w.path.forEach((p) => box.extend(p)));
    map.fitBounds(box, { padding: innerWidth > 1100 ? { left: 300, right: 40, top: 40, bottom: 40 } : 36, duration: 700 });
  }
  render();
}

/* ---------- Date ---------- */
async function readLayer(name) {
  const answer = await fetch(`/api/layer/${name}`).catch(() => null);
  if (!answer?.ok) return;
  data[name] = await answer.json();
  if (name === "transport") fleet.update(data.transport.vehicles, state.routes);
  else if (name === "metro") sky.setTrains(data.metro.trains);
  else if (name === "planes") sky.setPlanes(data.planes.items);
  else if (name === "traffic") map.getSource("traffic")?.setData(data.traffic.features);
  else drawMarks();
}

async function readRoutes() {
  const answer = await fetch("/api/routes").catch(() => null);
  if (!answer?.ok) return;
  const { routes, rails, tubes } = await answer.json();
  state.routes = fleet.routes = routes;
  map.getSource("tubes")?.setData({ type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: tubes } });
  if (data.transport) fleet.update(data.transport.vehicles, routes);
  const stops = await fetch("/api/stops").then((a) => a.json()).catch(() => []);
  state.stops = new Map(stops.map(([id, name, lon, lat, kind]) => [id, { id, name, lon, lat, kind }]));
  map.getSource("stops")?.setData({ type: "FeatureCollection", features: stops.map(([id, name, lon, lat, kind]) => ({ type: "Feature", properties: { id, name, kind }, geometry: { type: "Point", coordinates: [lon, lat] } })) });
  map.getSource("rails")?.setData({ type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: rails } });
}

const refresh = () => { drawLegend(); drawPulse(); drawWeather(); drawAlerts(); };

async function readAll() {
  const answer = await fetch("/api/state").catch(() => null);
  if (!answer?.ok) return;
  const now = await answer.json();
  state.sources = now.sources;
  sky.offset = now.now - Date.now() / 1000; // ceasul serverului, ca trenurile să nu depindă de cel al vizitatorului
  refresh(); // legenda arată imediat doar sursele acestui server
  await Promise.all([readRoutes(), ...Object.keys(data).filter((name) => state.sources[name]).map(readLayer)]);
  const trails = await fetch("/api/trails").catch(() => null);
  if (trails?.ok) fleet.seed(await trails.json());
  refresh();
  render();
}

function listen() {
  const stream = new EventSource("/api/stream");
  let lost = false;
  stream.addEventListener("open", () => { if (lost) { lost = false; readAll(); } });
  stream.addEventListener("error", () => {
    lost = true;
    if (stream.readyState === EventSource.CLOSED) { clearInterval(pulse); clearInterval(board); setTimeout(() => { readAll(); listen(); }, 30000); return; } // server plin: mai încercăm
    $("#pulse").textContent = "Legătura cu serverul s-a întrerupt. Se reconectează."; });
  stream.addEventListener("status", (e) => { const m = JSON.parse(e.data); state.sources[m.name] = m.state; refresh(); });
  stream.addEventListener("routes", async () => { await readRoutes(); refresh(); render(); });
  stream.addEventListener("layer", async (e) => {
    const m = JSON.parse(e.data);
    state.sources[m.name] = m.state;
    if (m.name === "arrivals") { refresh(); if (state.view.kind === "stop") readStop(state.view); return; }
    await readLayer(m.name);
    refresh();
    // Indicele nu se rescrie sub degetul cititorului: vehiculele schimbă doar vederile care le arată.
    if (m.name !== "transport" || ["cell", "line"].includes(state.view.kind)) { if (!["weather", "metro"].includes(m.name)) render(); }
  });
  const pulse = setInterval(() => { if (!lost) drawPulse(); if (state.view.kind === "stop" && state.view.stop) render(); drawLegend(); }, 10000);
  const board = setInterval(() => { if (state.view.kind === "stop") readStop(state.view); }, 60000);
}

/* ---------- Interacțiune ---------- */
map.on("click", (e) => {
  const v = fleet.hit(e.point, matchMedia("(pointer: coarse)").matches ? 20 : 11);
  if (v && state.routes[v.routeId]) return show({ kind: "line", routeId: v.routeId, vehicle: v.id });
  const far = sky.hit(e.point, matchMedia("(pointer: coarse)").matches ? 20 : 11);
  if (far?.plane) return show({ kind: "plane", id: far.plane.id });
  if (far?.train && state.routes[far.train.route]) return show({ kind: "line", routeId: far.train.route, train: far.train });
  const box = [[e.point.x - 5, e.point.y - 5], [e.point.x + 5, e.point.y + 5]];
  const [f] = map.queryRenderedFeatures(box, { layers: ["news", "signs", "stops", "metro-stops", "air", "slow", "closed"] });
  if (f?.source === "stops") return show({ kind: "stop", id: f.properties.id });
  if (f) {
    const { sign, id } = f.properties;
    const kind = f.source === "traffic" ? "traffic" : sign === "stire" ? "news" : sign === "aer" ? "air" : ["oprit", "deficienta"].includes(sign) ? "heating" : "report";
    return show({ kind, id });
  }
  const ref = cellAt(e.lngLat.lng, e.lngLat.lat);
  if (ref) show(state.view.ref === ref ? { kind: "city" } : { kind: "cell", ref });
});
map.on("mousemove", (e) => {
  const over = fleet.hit(e.point) || sky.hit(e.point, 11) || map.queryRenderedFeatures(e.point, { layers: ["news", "signs", "stops", "metro-stops", "air", "slow", "closed"].filter((l) => map.getLayer(l)) }).length;
  map.getCanvas().style.cursor = over ? "pointer" : "";
});
$("#zoom-in").onclick = () => map.zoomIn();
$("#zoom-out").onclick = () => map.zoomOut();
$("#zoom-all").onclick = () => show({ kind: "city" });
addEventListener("keydown", (e) => { if (e.key === "Escape" && state.view.kind !== "city") show({ kind: "city" }); });
$("#finder").addEventListener("submit", (e) => {
  e.preventDefault();
  const wanted = $("#line").value.trim().toUpperCase();
  const found = Object.entries(state.routes).find(([, r]) => r.n.toUpperCase() === wanted);
  $("#finder-note").textContent = found ? "" : !wanted ? "Scrie numărul liniei." : Object.keys(state.routes).length ? `Linia ${wanted} nu există în orarul TPBI.` : "Orarul încă se descarcă. Încearcă peste câteva secunde.";
  if (found) show({ kind: "line", routeId: found[0] });
});
$("#locate").onclick = () => {
  $("#finder-note").textContent = "";
  navigator.geolocation?.getCurrentPosition(
    ({ coords }) => {
      const ref = cellAt(coords.longitude, coords.latitude);
      if (ref) show({ kind: "cell", ref }); else $("#finder-note").textContent = "Ești în afara planului.";
    },
    () => { $("#finder-note").textContent = "Browserul nu a dat locația. Alege careul direct pe hartă."; },
    { timeout: 10000 },
  );
};
const link = (href, text) => el("a", { href, target: "_blank", rel: "noopener" }, text);
$("#credits").append(
  el("p", {}, "Date: ", link("https://tpbi.ro", "TPBI"), ", ", link("https://www.cmteb.ro", "Termoenergetica"), ", ", link("https://sensor.community", "sensor.community"), ", ", link("https://adsb.fi", "adsb.fi"), ", ", link("https://adsb.lol", "adsb.lol"), ", ", link("https://open-meteo.com", "Open-Meteo"), ", ", link("https://b365.ro", "B365"), ", ", link("https://buletin.de/bucuresti", "Buletin de București"), "."),
  el("p", {}, "Fond: ", link("https://openfreemap.org", "OpenFreeMap"), ", © ", link("https://openmaptiles.org", "OpenMapTiles"), ", date ", link("https://www.openstreetmap.org/copyright", "OpenStreetMap"), "."),
  el("p", {}, "Proiect independent. Nu e un serviciu oficial."),
);

// Nu așteptăm tot fondul: datele live apar imediat ce harta poate primi straturi.
map.once("style.load", async () => {
  await Promise.all([loadSigns(map), document.fonts.load("700 13px 'Sofia Sans Condensed'")]);
  await readAll();
  applyToggles();
  if (data.traffic) map.getSource("traffic").setData(data.traffic.features);
  listen();
  document.documentElement.dataset.ready = "da";
});
if (new URLSearchParams(location.search).has("dev")) window.harta = { map, fleet, sky, show, data, state };
