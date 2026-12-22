/* Whether this browser can draw the map at all: MapLibre draws with WebGL 2 and throws without it (an old browser, graphics
   acceleration switched off, some remote desktops). Asked once, before the map's code is fetched. */
let can: boolean | null = null
export function canMap(): boolean {
  if (can == null) {
    try {
      const gl = document.createElement('canvas').getContext('webgl2')
      can = !!gl
      gl?.getExtension('WEBGL_lose_context')?.loseContext() // give it back: a browser allows only a few at once
    } catch {
      can = false
    }
  }
  return can
}
