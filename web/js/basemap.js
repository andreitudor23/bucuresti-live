/* Fondul: cerneluri plate, ca pe un plan de oraș, în ton de noapte. Date OpenStreetMap prin OpenFreeMap. */
import { INK } from "./signs.js";
import { theme } from "./palette.js";
import { gridLines } from "./grid.js";

const C = theme.base;
const QUIET = theme.quiet; // cât de retrase stau semnele când vezi tot orașul
const width = (...stops) => ["interpolate", ["exponential", 1.6], ["zoom"], ...stops];
const road = (id, classes, casing, inner, minzoom) => {
  const base = {
    source: "osm", "source-layer": "transportation", minzoom,
    filter: ["all", ["in", ["get", "class"], ["literal", classes]], ["==", ["geometry-type"], "LineString"], ["!=", ["get", "brunnel"], "tunnel"]],
    layout: { "line-cap": "round", "line-join": "round" },
  };
  return [
    { id: `${id}-casing`, type: "line", ...base, paint: { "line-color": C.casing, "line-width": width(...casing) } },
    { id, type: "line", ...base, paint: { "line-color": C.street, "line-width": width(...inner) } },
  ];
};
const [minorCase, minor] = road("minor", ["minor", "service"], [12, 0.8, 14, 3.4, 17, 17], [12, 0.6, 14, 2.4, 17, 14], 12);
const [midCase, mid] = road("mid", ["tertiary", "secondary"], [10, 0.8, 13, 4, 17, 25], [10, 0.7, 13, 3, 17, 22], 10);
const [mainCase, main] = road("main", ["primary", "trunk", "motorway"], [9, 1.4, 11, 3, 13, 6.4, 17, 34], [9, 1, 11, 2.2, 13, 5, 17, 30], 8);
const name = ["coalesce", ["get", "name:ro"], ["get", "name"]];
const empty = { type: "FeatureCollection", features: [] };
const face = (file) => [
  { url: new URL(`../fonts/${file}-latin-ext-wght-normal.woff2`, import.meta.url).href, "unicode-range": ["U+0100-02FF", "U+1E00-1EFF"] },
  { url: new URL(`../fonts/${file}-latin-wght-normal.woff2`, import.meta.url).href, "unicode-range": ["U+0000-00FF", "U+2000-206F"] },
];

export const style = {
  version: 8,
  "font-faces": { "Sofia Sans Condensed Bold": face(theme.label), "Sofia Sans Condensed Medium": face(theme.label) },
  sources: {
    osm: { type: "vector", url: "https://tiles.openfreemap.org/planet" },
    grid: { type: "geojson", data: gridLines },
    tubes: { type: "geojson", data: empty },
    stops: { type: "geojson", data: empty },
    rails: { type: "geojson", data: empty },
    traffic: { type: "geojson", data: empty },
    route: { type: "geojson", data: empty },
    mask: { type: "geojson", data: empty },
    marks: { type: "geojson", data: empty },
    focus: { type: "geojson", data: empty },
  },
  layers: [
    { id: "field", type: "background", paint: { "background-color": C.field } },
    { id: "blocks", type: "fill", source: "osm", "source-layer": "landuse", filter: ["in", ["get", "class"], ["literal", ["residential", "suburb", "quarter", "neighbourhood", "commercial", "retail", "school", "university", "hospital", "college"]]], paint: { "fill-color": C.blocks } },
    { id: "industry", type: "fill", source: "osm", "source-layer": "landuse", filter: ["in", ["get", "class"], ["literal", ["industrial", "railway", "military"]]], paint: { "fill-color": C.industry } },
    { id: "grass", type: "fill", source: "osm", "source-layer": "landcover", filter: ["in", ["get", "class"], ["literal", ["grass", "wood"]]], paint: { "fill-color": ["match", ["get", "class"], "wood", C.wood, C.green], "fill-opacity": ["interpolate", ["linear"], ["zoom"], 10, 0.75, 13, 1] } },
    { id: "water", type: "fill", source: "osm", "source-layer": "water", paint: { "fill-color": C.water, "fill-outline-color": C.shore } },
    { id: "river", type: "line", source: "osm", "source-layer": "waterway", minzoom: 10, paint: { "line-color": C.water, "line-width": width(10, 1, 14, 5) } },
    { id: "building", type: "fill", source: "osm", "source-layer": "building", minzoom: 14, paint: { "fill-color": C.building, "fill-outline-color": C.casing } },
    minorCase, midCase, mainCase, minor, mid, main,
    { id: "train", type: "line", source: "osm", "source-layer": "transportation", filter: ["==", ["get", "class"], "rail"], paint: { "line-color": C.train, "line-width": width(9, 0.5, 14, 1.6), "line-opacity": 0.55 } },
    { id: "rails", type: "line", source: "rails", layout: { "line-join": "round" }, paint: { "line-color": C.rail, "line-width": width(10, 0.7, 14, 1.8), "line-opacity": 0.75 } },
    { id: "tubes", type: "line", source: "tubes", layout: { "line-join": "round" }, paint: { "line-color": INK.metrou, "line-width": width(10, 1, 14, 2.6), "line-opacity": 0.45 } },
    { id: "grid", type: "line", source: "grid", paint: { "line-color": C.grid, "line-width": 0.8, "line-opacity": 0.35 } },
    { id: "slow", type: "line", source: "traffic", filter: ["!", ["get", "closed"]], layout: { "line-cap": "butt", "line-join": "round" }, paint: { "line-color": INK.slow, "line-width": ["interpolate", ["linear"], ["zoom"], 10, ["interpolate", ["linear"], ["get", "delay"], 0, 1.4, 400, 3.4], 15, ["interpolate", ["linear"], ["get", "delay"], 0, 6, 300, 13]] } },
    { id: "closed-back", type: "line", source: "traffic", filter: ["get", "closed"], minzoom: 11.5, paint: { "line-color": INK.paper, "line-width": width(11, 3, 15, 8) } },
    { id: "closed", type: "line", source: "traffic", filter: ["get", "closed"], paint: { "line-color": INK.ink, "line-width": width(10, 1.2, 15, 4.5), "line-dasharray": [1.4, 0.9] } },
    { id: "route-back", type: "line", source: "route", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": INK.paper, "line-width": width(10, 6, 15, 13) } },
    { id: "route", type: "line", source: "route", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": ["get", "color"], "line-width": width(10, 3, 15, 7) } },
    { id: "mask", type: "fill", source: "mask", paint: { "fill-color": C.mask, "fill-opacity": 0.62 } },
    { id: "mask-edge", type: "line", source: "mask", paint: { "line-color": INK.ink, "line-width": 2.5 } },
    { id: "street-name", type: "symbol", source: "osm", "source-layer": "transportation_name", minzoom: 12.5, layout: { "symbol-placement": "line", "text-field": name, "text-font": ["Sofia Sans Condensed Medium"], "text-size": ["interpolate", ["linear"], ["zoom"], 12, 11, 16, 15] }, paint: { "text-color": C.text, "text-halo-color": C.textHalo, "text-halo-width": 1.6 } },
    { id: "water-name", type: "symbol", source: "osm", "source-layer": "water_name", minzoom: 11.5, layout: { "text-field": name, "text-font": ["Sofia Sans Condensed Medium"], "text-size": 13, "text-max-width": 7 }, paint: { "text-color": C.waterText, "text-halo-color": C.water, "text-halo-width": 1.2 } },
    { id: "place", type: "symbol", source: "osm", "source-layer": "place", filter: ["in", ["get", "class"], ["literal", ["suburb", "quarter", "neighbourhood", "town", "village"]]], maxzoom: 15, layout: { "text-field": name, "text-font": ["Sofia Sans Condensed Bold"], "text-size": ["interpolate", ["linear"], ["zoom"], 10, ["match", ["get", "class"], ["town", "suburb", "quarter"], 13, 11.5], 14, 20], "text-max-width": 6, "text-padding": 8, "symbol-sort-key": ["get", "rank"] }, paint: { "text-color": C.text, "text-halo-color": C.textHalo, "text-halo-width": 1.6 } },
    { id: "stops", type: "circle", source: "stops", minzoom: 13.6, filter: ["==", ["get", "kind"], "statie"], paint: { "circle-radius": width(13.6, 2.6, 16, 6), "circle-color": C.mask, "circle-stroke-color": INK.ink, "circle-stroke-width": 1.4, "circle-opacity": 0.9, "circle-stroke-opacity": 0.8 } },
    { id: "stop-name", type: "symbol", source: "stops", minzoom: 15.2, filter: ["==", ["get", "kind"], "statie"], layout: { "text-field": ["get", "name"], "text-font": ["Sofia Sans Condensed Medium"], "text-size": 13, "text-anchor": "left", "text-offset": [0.8, 0], "text-max-width": 9 }, paint: { "text-color": C.text, "text-halo-color": C.textHalo, "text-halo-width": 1.6 } },
    { id: "metro-stops", type: "circle", source: "stops", minzoom: 10.8, filter: ["==", ["get", "kind"], "metrou"], paint: { "circle-radius": width(10.8, 2.4, 14, 6), "circle-color": C.mask, "circle-stroke-color": INK.metrou, "circle-stroke-width": 1.8 } },
    { id: "metro-name", type: "symbol", source: "stops", minzoom: 12.6, filter: ["==", ["get", "kind"], "metrou"], layout: { "text-field": ["get", "name"], "text-font": ["Sofia Sans Condensed Bold"], "text-size": 13, "text-anchor": "left", "text-offset": [0.9, 0], "text-max-width": 8 }, paint: { "text-color": INK.metrou, "text-halo-color": C.textHalo, "text-halo-width": 1.8 } },
    { id: "air", type: "circle", source: "marks", filter: ["==", ["get", "sign"], "aer"], paint: { "circle-color": INK.air, "circle-opacity": 0.5 * QUIET, "circle-stroke-opacity": QUIET, "circle-stroke-color": INK.ink, "circle-stroke-width": 1, "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, ["interpolate", ["linear"], ["get", "value"], 0, 5, 75, 14], 10.5, ["interpolate", ["linear"], ["get", "value"], 0, 9, 25, 16, 75, 28]] } },
    { id: "air-value", type: "symbol", source: "marks", minzoom: 9.9, filter: ["==", ["get", "sign"], "aer"], layout: { "text-field": ["to-string", ["round", ["get", "value"]]], "text-font": ["Sofia Sans Condensed Bold"], "text-size": 13, "text-allow-overlap": true }, paint: { "text-color": INK.ink } },
    { id: "signs", type: "symbol", source: "marks", filter: ["!", ["in", ["get", "sign"], ["literal", ["aer", "stire"]]]], layout: { "icon-image": ["get", "sign"], "icon-size": ["interpolate", ["linear"], ["zoom"], 9, 0.3, 10.2, 0.5, 14, 1.05], "icon-allow-overlap": true, "symbol-sort-key": ["get", "order"] }, paint: { "icon-opacity": ["interpolate", ["linear"], ["zoom"], 11, ["case", ["==", ["get", "sign"], "accident"], 1, QUIET], 13, 1] } },
    { id: "news", type: "symbol", source: "marks", filter: ["==", ["get", "sign"], "stire"], layout: { "icon-image": "stire", "icon-size": ["interpolate", ["linear"], ["zoom"], 9, 0.7, 10.5, 1.05], "icon-allow-overlap": true, "text-field": ["to-string", ["get", "number"]], "text-font": ["Sofia Sans Condensed Bold"], "text-size": ["interpolate", ["linear"], ["zoom"], 9, 10, 10.5, 13], "text-allow-overlap": true }, paint: { "text-color": INK.ink } },
    { id: "focus", type: "circle", source: "focus", paint: { "circle-radius": 19, "circle-color": "transparent", "circle-opacity": 0, "circle-stroke-color": INK.ink, "circle-stroke-width": 3 } },
  ],
};
