/* Vehiculele: un canvas peste hartă, cu mișcare lină între două poziții raportate. */
import { INK } from "./signs.js";
import { theme } from "./palette.js";
import { metres } from "./util.js";

const calm = matchMedia("(prefers-reduced-motion: reduce)");
const GLIDE = 20000;   // cât ține alunecarea, egal cu intervalul de citire
const JUMP = 900;      // peste atâția metri nu inventăm drumul: vehiculul sare direct

const TRAIL = 15;      // poziții păstrate în dâră, circa 5 minute

/** Mercator, ca hărții să-i cerem doar două proiecții pe cadru, nu mii. */
const flat = ([lon, lat]) => [lon, Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))];

export class Fleet {
  constructor(map, canvas) {
    this.map = map; this.canvas = canvas; this.g = canvas.getContext("2d");
    this.items = new Map(); this.hidden = new Set(); this.route = null; this.selected = null; this.last = 0;
    this.extra = null; this.routes = {}; // extra: metroul și avioanele, desenate pe același canvas
    this.dirty = true;
    for (const event of ["move", "resize"]) map.on(event, () => { this.dirty = true; });
    const loop = (t) => {
      const alive = t < this.until || this.extra;
      if (!document.hidden && (this.dirty || (alive && t - this.last > 40))) { this.last = t; this.draw(t); }
      requestAnimationFrame(loop);
    };
    this.until = 0;
    requestAnimationFrame(loop);
  }

  /** Drumurile deja știute de server, pentru o pagină abia deschisă. */
  seed(trails) {
    for (const [id, points] of Object.entries(trails)) {
      const v = this.items.get(id);
      if (v && v.trail.length < 2) v.trail = points.map(flat);
    }
    this.dirty = true;
  }

  update(vehicles, routes) {
    this.routes = routes;
    const now = performance.now(), seen = new Set();
    for (const [id, routeId, direction, lon, lat, ts] of vehicles) {
      seen.add(id);
      const line = routes[routeId];
      const old = this.items.get(id), to = [lon, lat];
      const at = old ? this.position(old, now) : to;
      const gap = metres(at, to);
      let trail = old?.trail ?? [];
      if (old && metres(old.to, to) >= JUMP) trail = [];
      if (!old || metres(old.to, to) > 4) trail = [...trail, flat(to)].slice(-TRAIL);
      this.items.set(id, {
        trail,
        id, routeId, direction, ts, to, start: now, from: !calm.matches && gap > 4 && gap < JUMP ? at : to,
        mode: line?.mode ?? "autobuz", number: line?.n ?? "",
      });
    }
    for (const id of this.items.keys()) if (!seen.has(id)) this.items.delete(id);
    this.until = now + GLIDE + 100;
    this.dirty = true;
  }

  position(v, now) {
    const k = Math.min(1, (now - v.start) / GLIDE);
    return [v.from[0] + (v.to[0] - v.from[0]) * k, v.from[1] + (v.to[1] - v.from[1]) * k];
  }

  visible(v) { return this.route ? this.route === v.routeId : !this.hidden.has(v.mode); }

  counts() {
    const out = { tramvai: 0, troleibuz: 0, autobuz: 0 };
    for (const v of this.items.values()) if (v.mode in out) out[v.mode]++;
    return out;
  }

  draw(now) {
    this.dirty = false;
    const { canvas, g, map } = this, ratio = Math.min(devicePixelRatio || 1, 2);
    const w = canvas.clientWidth, h = canvas.clientHeight, zoom = map.getZoom();
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
      canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio);
    }
    g.setTransform(ratio, 0, 0, ratio, 0, 0);
    g.clearRect(0, 0, w, h);
    const plates = zoom >= 13.4 || this.route;
    const r = Math.max(1.6, Math.min(6, 2.6 + (zoom - 10.5) * 1.1));
    const boxes = [];
    const A = [26, 44.3], B = [26.2, 44.5], fa = flat(A), fb = flat(B), pa = map.project(A), pb = map.project(B);
    const kx = (pb.x - pa.x) / (fb[0] - fa[0]), ky = (pb.y - pa.y) / (fb[1] - fa[1]);
    const ax = pa.x - fa[0] * kx, ay = pa.y - fa[1] * ky;
    g.lineCap = "butt";
    const shown = zoom >= 13.4 ? 4 : TRAIL; // de aproape se vede mersul însuși, dâra rămâne scurtă
    const project = (at) => { const f = flat(at); return { x: ax + f[0] * kx, y: ay + f[1] * ky }; };
    this.extra?.drawBelow(g, project, zoom, this.routes);
    for (const v of this.items.values()) {
      if (!this.visible(v)) continue;
      const f = flat(this.position(v, now)), p = { x: ax + f[0] * kx, y: ay + f[1] * ky };
      if (p.x < -40 || p.y < -40 || p.x > w + 40 || p.y > h + 40) continue;
      const colour = INK[v.mode];
      // Dâra: drumul raportat, mai vag spre coadă. Ultimul punct e chiar poziția desenată.
      const moving = v.from !== v.to && now - v.start < GLIDE;
      const path = (moving ? v.trail.slice(0, -1) : v.trail).slice(-shown);
      if (path.length) {
        g.strokeStyle = colour; g.lineWidth = Math.max(1.4, r * 0.8);
        let bx = p.x, by = p.y;
        for (let i = path.length - 1, step = 0; i >= 0; i--, step++) {
          const x = ax + path[i][0] * kx, y = ay + path[i][1] * ky;
          if (Math.hypot(x - bx, y - by) < 1.5 && i) continue; // sub un pixel și jumătate nu se vede
          g.globalAlpha = theme.trail * (1 - step / shown);
          g.beginPath(); g.moveTo(bx, by); g.lineTo(x, y); g.stroke();
          bx = x; by = y;
        }
        g.globalAlpha = 1;
      }
      if (plates && v.number) boxes.push([p, v, colour]);
      else {
        g.beginPath(); g.arc(p.x, p.y, r, 0, 6.2832); g.fillStyle = colour; g.fill();
        g.lineWidth = r > 3.4 ? 1.3 : r > 2.2 ? 0.8 : 0.4; g.strokeStyle = INK.paper; g.stroke();
      }
    }
    g.font = "700 13px 'Sofia Sans Condensed'"; g.textAlign = "center"; g.textBaseline = "middle";
    for (const [p, v, colour] of boxes) {
      const half = Math.max(10, g.measureText(v.number).width / 2 + 4);
      const on = v.id === this.selected;
      g.fillStyle = on ? INK.ink : INK.paper; g.fillRect(p.x - half - (on ? 4 : 1.5), p.y - 8 - (on ? 4 : 1.5), half * 2 + (on ? 8 : 3), 16 + (on ? 8 : 3));
      g.fillStyle = colour; g.fillRect(p.x - half, p.y - 8, half * 2, 16);
      g.fillStyle = INK.plate; g.fillText(v.number, p.x, p.y + 1);
    }
    this.extra?.drawAbove(g, project, zoom, now);
  }

  hit(point, reach = 11) {
    let best = null, nearest = reach;
    const now = performance.now();
    for (const v of this.items.values()) {
      if (!this.visible(v)) continue;
      const p = this.map.project(this.position(v, now)), d = Math.hypot(p.x - point.x, p.y - point.y);
      if (d < nearest) { nearest = d; best = v; }
    }
    return best;
  }
}
