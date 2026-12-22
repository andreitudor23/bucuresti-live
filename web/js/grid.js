/* Careurile planului: 8 coloane A–H, 7 rânduri, fiecare de circa 3,2 km. */
const WEST = 25.94, NORTH = 44.54, STEP_X = 0.04, STEP_Y = 0.02857, COLS = 8, ROWS = 7;

export const CITY = [[WEST, NORTH - ROWS * STEP_Y], [WEST + COLS * STEP_X, NORTH]];

export function cellAt(lon, lat) {
  const c = Math.floor((lon - WEST) / STEP_X), r = Math.floor((NORTH - lat) / STEP_Y);
  return c < 0 || r < 0 || c >= COLS || r >= ROWS ? null : String.fromCharCode(65 + c) + (r + 1);
}

export function cellBounds(ref) {
  const c = ref.charCodeAt(0) - 65, r = Number(ref.slice(1)) - 1;
  const w = WEST + c * STEP_X, n = NORTH - r * STEP_Y;
  return [[w, n - STEP_Y], [w + STEP_X, n]];
}

const line = (a, b) => ({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [a, b] } });
export const gridLines = {
  type: "FeatureCollection",
  features: [
    ...Array.from({ length: COLS + 1 }, (_, i) => line([WEST + i * STEP_X, CITY[0][1]], [WEST + i * STEP_X, NORTH])),
    ...Array.from({ length: ROWS + 1 }, (_, i) => line([WEST, NORTH - i * STEP_Y], [CITY[1][0], NORTH - i * STEP_Y])),
  ],
};

/** Restul planului, estompat cât timp un careu e ales. */
export function maskAround(ref) {
  if (!ref) return { type: "FeatureCollection", features: [] };
  const [[w, s], [e, n]] = cellBounds(ref);
  return {
    type: "Feature", properties: {},
    geometry: { type: "Polygon", coordinates: [[[24, 43], [28, 43], [28, 46], [24, 46], [24, 43]], [[w, s], [w, n], [e, n], [e, s], [w, s]]] },
  };
}

/** Literele și cifrele de pe margine urmăresc harta. */
export function mountRulers(map, top, side, pick) {
  const make = (host, count, text) => Array.from({ length: count }, (_, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.tabIndex = -1; b.textContent = text(i);
    b.addEventListener("click", () => pick(host === top ? "col" : "row", i));
    host.append(b);
    return b;
  });
  const cols = make(top, COLS, (i) => String.fromCharCode(65 + i));
  const rows = make(side, ROWS, (i) => String(i + 1));
  const place = () => {
    cols.forEach((b, i) => { b.style.transform = `translate(${map.project([WEST + (i + 0.5) * STEP_X, 44.43]).x - 12}px, 1px)`; });
    rows.forEach((b, i) => { b.style.transform = `translate(0, ${map.project([26.1, NORTH - (i + 0.5) * STEP_Y]).y - 11}px)`; });
  };
  map.on("move", place);
  map.on("resize", place);
  place();
  return (ref) => {
    cols.forEach((b, i) => b.classList.toggle("on", !!ref && ref.charCodeAt(0) - 65 === i));
    rows.forEach((b, i) => b.classList.toggle("on", !!ref && Number(ref.slice(1)) - 1 === i));
  };
}
