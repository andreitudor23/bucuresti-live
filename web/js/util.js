export const $ = (selector) => document.querySelector(selector);

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "html") node.innerHTML = value; // doar pentru semnele SVG din signs.js
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c != null && c !== false));
  return node;
}

const numbers = new Intl.NumberFormat("ro-RO", { useGrouping: "always" });
export const num = (n) => numbers.format(n);

/** 1 vehicul, 7 vehicule, 24 de vehicule, 101 vehicule */
export function plural(n, one, many) {
  if (n === 1) return `1 ${one}`;
  const rest = n % 100;
  return `${num(n)} ${n !== 0 && (rest === 0 || rest >= 20) ? "de " : ""}${many}`;
}

const clockFormat = new Intl.DateTimeFormat("ro-RO", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Bucharest" });
export const clock = (ts) => clockFormat.format(ts * 1000);

export function ago(ts, now = Date.now() / 1000) {
  const s = Math.max(0, Math.round(now - ts));
  if (s < 60) return `acum ${plural(s, "secundă", "secunde")}`;
  if (s < 3600) return `acum ${plural(Math.round(s / 60), "minut", "minute")}`;
  if (s < 86400) return `acum ${plural(Math.round(s / 3600), "oră", "ore")}`;
  return `acum ${plural(Math.round(s / 86400), "zi", "zile")}`;
}

export const minutes = (s) => (s < 60 ? plural(s, "secundă", "secunde") : plural(Math.round(s / 60), "minut", "minute"));

export function metres(a, b) {
  const kx = 111320 * Math.cos((a[1] * Math.PI) / 180);
  return Math.hypot((b[0] - a[0]) * kx, (b[1] - a[1]) * 110540);
}
