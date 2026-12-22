/* Semnele convenționale. Același desen ajunge pe hartă, în legendă și în indice. */
import { theme } from "./palette.js";
export const INK = theme.ink;
const svg = (body) => `<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">${body}</svg>`;
const bus = (c) => svg(`<path d="M2 12h10" stroke="${c}" stroke-width="3" opacity=".35"/><circle cx="14" cy="12" r="5.5" fill="${c}" stroke="${INK.paper}" stroke-width="1.5"/>`);

export const SIGNS = {
  tramvai: bus(INK.tramvai),
  troleibuz: bus(INK.troleibuz),
  autobuz: bus(INK.autobuz),
  metrou: svg(`<rect x="6.5" y="6.5" width="11" height="11" fill="${INK.paper}" stroke="${INK.metrou}" stroke-width="2.4"/>`),
  avion: svg(`<path d="M12 2l1.7 6.200L21.5 14v2.200l-7.6-2.4-.5 4.5 2.6 2v1.300L12 20.700l-4 .9v-1.300l2.6-2-.5-4.5-7.6 2.400V14l7.8-5.800z" fill="${INK.ink}"/>`),
  statie: svg(`<circle cx="12" cy="12" r="6" fill="${INK.paper}" stroke="${INK.ink}" stroke-width="2.4"/>`),
  slow: svg(`<path d="M2 16C8 16 9 8 22 8" fill="none" stroke="${INK.slow}" stroke-width="5"/>`),
  closed: svg(`<path d="M2 12h20" stroke="${INK.paper}" stroke-width="7"/><path d="M2 12h20" stroke="${INK.ink}" stroke-width="4" stroke-dasharray="4 2.670"/>`),
  oprit: svg(`<rect x="4" y="4" width="16" height="16" fill="${INK.ink}" stroke="${INK.paper}" stroke-width="1.5"/><path d="M8.5 8.5l7 7m0-7l-7 7" stroke="${INK.paper}" stroke-width="2.2"/>`),
  deficienta: svg(`<rect x="5" y="5" width="14" height="14" fill="${INK.paper}" stroke="${INK.ink}" stroke-width="1.8"/><path d="M5 19L19 5v14z" fill="${INK.ink}"/>`),
  accident: svg(`<path d="M12 1.5l2.7 5.1 5.5-1.7-1.7 5.5L23 13l-5 2.2.9 5.7-5.2-2.4L12 23l-2.2-4.7-5.3 2.3.8-5.6L1 12.7l4.7-2.4L4 4.9l5.4 1.6z" fill="${INK.alarm}" stroke="${INK.ink}" stroke-width="1.3" stroke-linejoin="round"/>`),
  pericol: svg(`<path d="M12 3L22 20.5H2z" fill="${INK.paper}" stroke="${INK.ink}" stroke-width="2" stroke-linejoin="round"/><path d="M12 9v5.5M12 16.3v2" stroke="${INK.ink}" stroke-width="2.2"/>`),
  lucrari: svg(`<path d="M12 3L22 20.5H2z" fill="${INK.alarm}" stroke="${INK.ink}" stroke-width="1.6" stroke-linejoin="round"/><path d="M8 17.5h8M12 17.5V10" stroke="${INK.ink}" stroke-width="2"/>`),
  groapa: svg(`<ellipse cx="12" cy="12.5" rx="7.5" ry="4.7" fill="${INK.ink}" stroke="${INK.paper}" stroke-width="1.5"/><path d="M7.5 12.5q4.5-3 9 0" fill="none" stroke="${INK.paper}" stroke-width="1.2"/>`),
  aer: svg(`<circle cx="12" cy="12" r="9" fill="${INK.air}" fill-opacity=".45" stroke="${INK.ink}" stroke-width="1.3"/><path d="M8 10h8M7 13h10M9 16h6" stroke="${INK.ink}" stroke-width="1.3"/>`),
  stire: svg(`<circle cx="12" cy="12" r="9" fill="${INK.paper}" stroke="${INK.ink}" stroke-width="2"/>`),
};

/** Rasterizează semnele la 3x ca să rămână clare pe ecrane dense. */
export async function loadSigns(map) {
  await Promise.all(Object.entries(SIGNS).map(([name, source]) => new Promise((resolve, reject) => {
    const image = new Image(72, 72);
    image.onload = () => {
      const canvas = new OffscreenCanvas(72, 72);
      const g = canvas.getContext("2d");
      g.drawImage(image, 0, 0, 72, 72);
      if (!map.hasImage(name)) map.addImage(name, g.getImageData(0, 0, 72, 72), { pixelRatio: 3 });
      resolve();
    };
    image.onerror = reject;
    image.src = `data:image/svg+xml,${encodeURIComponent(source)}`;
  })));
}
