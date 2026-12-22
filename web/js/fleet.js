/* Vehiculele: un canvas peste hartă, cu mișcare lină între două poziții raportate. */
import { INK } from "./signs.js";
import { metres } from "./util.js";

const calm = matchMedia("(prefers-reduced-motion: reduce)");
const GLIDE = 20000;   // cât ține alunecarea, egal cu intervalul de citire
const JUMP = 900;      // peste atâția metri nu inventăm drumul: vehiculul sare direct

export class Fleet {
  constructor(map, canvas) {
    this.map = map; this.canvas = canvas; this.g = canvas.getContext("2d");
    this.items = new Map(); this.hidden = new Set(); this.route = null; this.selected = null; this.last = 0;
    this.dirty = true;
    for (const event of ["move", "resize"]) map.on(event, () => { this.dirty = true; });
    const loop = (t) => {
      if (!document.hidden && (this.dirty || (t - this.last > 40 && t < this.until))) { this.last = t; this.draw(t); }
      requestAnimationFrame(loop);
    };
    this.until = 0;
    requestAnimationFrame(loop);
  }

  update(vehicles, routes) {
    const now = performance.now(), seen = new Set();
    for (const [id, routeId, direction, lon, lat, ts] of vehicles) {
      seen.add(id);
      const line = routes[routeId];
      const old = this.items.get(id), to = [lon, lat];
      const at = old ? this.position(old, now) : to;
      const gap = metres(at, to);
      this.items.set(id, {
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
    for (const v of this.items.values()) {
      if (!this.visible(v)) continue;
      const p = map.project(this.position(v, now));
      if (p.x < -40 || p.y < -40 || p.x > w + 40 || p.y > h + 40) continue;
      const colour = INK[v.mode];
      if (v.from !== v.to) { // dâra arată sensul de mers
        const a = map.project(v.from), length = Math.hypot(p.x - a.x, p.y - a.y);
        if (length > 1) {
          const k = Math.min(1, (r * 4.5) / length);
          g.globalAlpha = 0.4; g.strokeStyle = colour; g.lineWidth = r * 1.1; g.beginPath();
          g.moveTo(p.x, p.y); g.lineTo(p.x + (a.x - p.x) * k, p.y + (a.y - p.y) * k); g.stroke(); g.globalAlpha = 1;
        }
      }
      if (plates && v.number) boxes.push([p, v, colour]);
      else {
        g.beginPath(); g.arc(p.x, p.y, r, 0, 6.2832); g.fillStyle = colour; g.fill();
        g.lineWidth = r > 3.4 ? 1.3 : r > 2.2 ? 0.8 : 0.4; g.strokeStyle = "#fff"; g.stroke();
      }
    }
    g.font = "700 13px 'Sofia Sans Condensed'"; g.textAlign = "center"; g.textBaseline = "middle";
    for (const [p, v, colour] of boxes) {
      const half = Math.max(10, g.measureText(v.number).width / 2 + 4);
      const on = v.id === this.selected;
      g.fillStyle = on ? INK.ink : "#fff"; g.fillRect(p.x - half - (on ? 4 : 1.5), p.y - 8 - (on ? 4 : 1.5), half * 2 + (on ? 8 : 3), 16 + (on ? 8 : 3));
      g.fillStyle = colour; g.fillRect(p.x - half, p.y - 8, half * 2, 16);
      g.fillStyle = "#fff"; g.fillText(v.number, p.x, p.y + 1);
    }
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
