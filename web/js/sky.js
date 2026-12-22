/* Ce se mișcă în afara străzilor: metroul, după orar, și avioanele. */
import { INK } from "./signs.js";
import { metres } from "./util.js";

const HOP = 30000; // intervalul dintre două citiri ale avioanelor

export class Sky {
  constructor(fleet) {
    this.fleet = fleet; this.trains = []; this.planes = new Map(); this.offset = 0;
    fleet.extra = this;
  }

  setTrains(trains) { this.trains = trains; this.fleet.dirty = true; }

  setPlanes(items) {
    const now = performance.now(), seen = new Set();
    for (const p of items) {
      seen.add(p.id);
      const old = this.planes.get(p.id), to = [p.lon, p.lat], at = old ? this.planeAt(old, now) : to;
      this.planes.set(p.id, { ...p, to, from: metres(at, to) < 25000 ? at : to, start: now });
    }
    for (const id of this.planes.keys()) if (!seen.has(id)) this.planes.delete(id);
    this.fleet.dirty = true;
  }

  planeAt(p, now) {
    const k = Math.min(1, (now - p.start) / HOP);
    return [p.from[0] + (p.to[0] - p.from[0]) * k, p.from[1] + (p.to[1] - p.from[1]) * k];
  }

  /** Locul trenului după orar; null cât nu e în cursă. */
  trainAt(train, clock = Date.now() / 1000 + this.offset) {
    const path = train.path;
    if (clock < path[0][0] || clock > path[path.length - 1][0]) return null;
    let low = 0, high = path.length - 1;
    while (high - low > 1) { const mid = (low + high) >> 1; if (path[mid][0] <= clock) low = mid; else high = mid; }
    const [a, b] = [path[low], path[high]], k = b[0] > a[0] ? (clock - a[0]) / (b[0] - a[0]) : 0;
    return [a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
  }

  running(route) { return this.trains.filter((t) => (!route || t.route === route) && this.trainAt(t)); }

  showsTrain(t) { const { route, hidden } = this.fleet; return route ? route === t.route : !hidden.has("metrou"); }
  get showsPlanes() { return !this.fleet.route && !this.fleet.hidden.has("avion"); }

  drawBelow(g, project, zoom, numbers) {
    const half = Math.max(2.4, Math.min(6, 2.8 + (zoom - 10.5)));
    for (const t of this.trains) {
      const at = this.showsTrain(t) && this.trainAt(t);
      if (!at) continue;
      const p = project(at);
      if (zoom >= 13.4 || this.fleet.route) {
        g.font = "700 13px 'Sofia Sans Condensed'"; g.textAlign = "center"; g.textBaseline = "middle";
        g.fillStyle = INK.paper; g.fillRect(p.x - 13.5, p.y - 9.5, 27, 19);
        g.strokeStyle = INK.metrou; g.lineWidth = 1.5; g.strokeRect(p.x - 12, p.y - 8, 24, 16);
        g.fillStyle = INK.metrou; g.fillText(numbers[t.route]?.n ?? "M", p.x, p.y + 1);
      } else { // pătrat gol: poziție din orar, nu raportată
        g.fillStyle = INK.paper; g.fillRect(p.x - half, p.y - half, half * 2, half * 2);
        g.strokeStyle = INK.metrou; g.lineWidth = 1.5; g.strokeRect(p.x - half, p.y - half, half * 2, half * 2);
      }
    }
  }

  drawAbove(g, project, zoom, now) {
    if (!this.showsPlanes) return;
    const size = zoom < 10 ? 0.7 : 1;
    for (const plane of this.planes.values()) {
      const p = project(this.planeAt(plane, now));
      g.save(); g.translate(p.x, p.y); g.rotate(((plane.track ?? 0) * Math.PI) / 180); g.scale(size, size);
      g.beginPath();
      g.moveTo(0, -11); g.lineTo(2, -4); g.lineTo(11, 3); g.lineTo(11, 5.5); g.lineTo(2, 2.5); g.lineTo(1.5, 7.5);
      g.lineTo(4.5, 10); g.lineTo(4.5, 11.5); g.lineTo(0, 10.5); g.lineTo(-4.5, 11.5); g.lineTo(-4.5, 10);
      g.lineTo(-1.5, 7.5); g.lineTo(-2, 2.5); g.lineTo(-11, 5.5); g.lineTo(-11, 3); g.lineTo(-2, -4); g.closePath();
      g.lineWidth = 2.5; g.strokeStyle = INK.paper; g.stroke(); g.fillStyle = INK.ink; g.fill();
      g.restore();
      if (zoom >= 10 && plane.flight) {
        g.font = "700 12px 'Sofia Sans Condensed'"; g.textAlign = "left"; g.textBaseline = "middle";
        g.lineWidth = 3; g.strokeStyle = INK.paper; g.strokeText(plane.flight, p.x + 15, p.y); g.fillStyle = INK.ink; g.fillText(plane.flight, p.x + 15, p.y);
      }
    }
  }

  hit(point, reach) {
    const now = performance.now(), near = (at, extra = 0) => {
      const p = this.fleet.map.project(at);
      return Math.hypot(p.x - point.x, p.y - point.y) < reach + extra;
    };
    if (this.showsPlanes) for (const p of this.planes.values()) if (near(this.planeAt(p, now), 3)) return { plane: p };
    for (const t of this.trains) { const at = this.showsTrain(t) && this.trainAt(t); if (at && near(at)) return { train: t }; }
    return null;
  }
}
