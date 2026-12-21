// Draws Kestrel's icons (KESTREL_SPEC.md 11.3): writes favicon.svg and icon-maskable.svg into warwatch/static/, then renders
// every PNG icon from them with the preinstalled Playwright, so they can be rebuilt by hand: node web/scripts/icons.mjs
// The PNGs are committed; the build does not run this.
import { writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const { chromium } = require('playwright')
const STATIC = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'warwatch', 'static')

/* the mark in its 32-unit box (components/ui.tsx Mark): two arched wings and a fanned tail. Its drawn extent, strokes included,
   runs x 1.25 to 30.75 and y 8.2 to 25.9, so its visual middle is (16, 17). */
const WINGS = 'M2.8 13.6Q9.4 5.6 16 14Q22.6 5.6 29.2 13.6'
const TAIL = 'M16 14.5 13.2 25h5.6z'
const EXTENT = 29.5,
  MID = [16, 17.05]
const INK = '#e8ecf2',
  BG = '#080b11',
  PAPER_INK = '#161a20'

/* the mark scaled to share of the tile's width, centred on its visual middle; wing stroke 3.6 below 16 px on screen */
function mark(tile, share, fill, wing = 3.1) {
  const s = (tile * share) / EXTENT,
    tx = tile / 2 - MID[0] * s,
    ty = tile / 2 - MID[1] * s
  return (
    `<g transform="translate(${tx.toFixed(2)} ${ty.toFixed(2)}) scale(${s.toFixed(4)})" fill="none" stroke="${fill}" stroke-linecap="round" stroke-linejoin="round">` +
    `<path d="${WINGS}" stroke-width="${wing}"/><path d="${TAIL}" fill="${fill}" stroke-width="1.8"/></g>`
  )
}
const tileSvg = (share, round) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64"${round ? ' rx="14"' : ''} fill="${BG}"/>${mark(64, share, INK, 3.3)}</svg>`

/* favicon.svg: the bare mark in ink, dark ink on light tabs and light ink on dark ones */
const favicon =
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><style>g{stroke:${PAPER_INK}}path+path{fill:${PAPER_INK}}` +
  `@media (prefers-color-scheme:dark){g{stroke:${INK}}path+path{fill:${INK}}}</style>` +
  `<g fill="none" stroke-linecap="round" stroke-linejoin="round" transform="translate(0 -1)"><path d="${WINGS}" stroke-width="3.6"/><path d="${TAIL}" stroke-width="1.8"/></g></svg>`
const maskable = tileSvg(0.48, false)
writeFileSync(join(STATIC, 'favicon.svg'), favicon + '\n')
writeFileSync(join(STATIC, 'icon-maskable.svg'), maskable + '\n')

const PNGS = [
  ['favicon-32.png', 32, tileSvg(0.7, true)],
  ['apple-touch-icon.png', 180, tileSvg(0.64, false)],
  ['icon-192.png', 192, tileSvg(0.64, true)],
  ['icon-512.png', 512, tileSvg(0.64, true)],
  ['icon-maskable-192.png', 192, maskable],
  ['icon-maskable-512.png', 512, maskable],
]
const browser = await chromium.launch()
const page = await browser.newPage({ deviceScaleFactor: 1 })
for (const [name, size, svg] of PNGS) {
  await page.setViewportSize({ width: size, height: size })
  await page.setContent(
    `<html><body style="margin:0;background:transparent"><img src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}" width="${size}" height="${size}" style="display:block"></body></html>`,
  )
  await page.screenshot({
    path: join(STATIC, name),
    omitBackground: true,
    clip: { x: 0, y: 0, width: size, height: size },
  })
  console.log(name, size)
}
await browser.close()
