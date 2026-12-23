/* What gives the globe its depth: the relief of the land, the lights of its cities at night, a darker edge and a glow round the rim.
   One MapLibre layer, drawn over the land's colours and under the borders. It covers the whole view with a single triangle: for each
   pixel it works out which spot on the earth is under it, and reads that spot's height and light from one picture (earth.jpg, made
   by tools/earth-picture.py). If the picture does not come, the rim is still drawn and the land stays plain. */
import type { CustomLayerInterface, CustomRenderMethodInput, Map } from 'maplibre-gl'
import picture from './earth.jpg'

const RAD = Math.PI / 180
const WORLD = 512 // px the whole world is wide at zoom 0
/* the radius in px of the globe as it is drawn, at a zoom and the latitude the view is centred on */
export const globeRadius = (zoom: number, lat: number) => (WORLD * 2 ** zoom) / (2 * Math.PI) / Math.cos(lat * RAD)
/* 1 below a, 0 above b, and straight between them */
const fade = (v: number, a: number, b: number) => Math.min(1, Math.max(0, (b - v) / (b - a)))

const VERTEX = `#version 300 es
in vec2 a;
void main() { gl_Position = vec4(a, 0., 1.); }`
/* uCentre: the middle of the view on the screen. uAt: the longitude and latitude there. uRadius: the globe's, in px. uEye: how far the
   eye is from the nearest point of the globe, in px. uFlat: the width of the flat world in px, or 0 for the globe. uPower: how strong
   the relief and the lights are. */
const FRAGMENT = `#version 300 es
precision highp float;
uniform vec2 uCentre, uAt, uPower;
uniform float uRadius, uEye, uFlat, uLight, uScale;
uniform vec3 uGlow;
uniform sampler2D uEarth;
out vec4 colour;
const float PI = 3.14159265;
float height(vec2 p, float detail) { return textureLod(uEarth, p, detail).r; }
float speck(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
vec4 over(vec4 top, vec4 under) { return top + under * (1. - top.a); }
vec4 earth(vec2 spot, float size) {
  vec2 p = vec2(spot.x / (2. * PI) + .5, .5 - spot.y / PI);
  float detail = clamp(log2(2048. / size), 0., 4.), one = max(1.2, exp2(detail)) / 2048.;
  float east = height(p + vec2(one, 0.), detail) - height(p - vec2(one, 0.), detail);
  float south = height(p + vec2(0., one * 2.), detail) - height(p - vec2(0., one * 2.), detail);
  /* lit from the north west */
  float shade = clamp((-east / max(.25, cos(spot.y)) - south) * 3.2, -1., 1.) * uPower.x;
  vec4 relief = shade > 0. ? vec4(vec3(1.), 1.) * shade * mix(.2, .5, uLight) : vec4(0., 0., 0., 1.) * -shade * mix(.55, .22, uLight);
  float city = pow(max(0., textureLod(uEarth, p, detail).g - .05), 1.4) * uPower.y;
  return relief + vec4(vec3(1., .93, .8) * city, 0.);
}
void main() {
  vec2 at = (gl_FragCoord.xy - uCentre) / uScale;
  if (uFlat > 0.) {
    float x = uAt.x + at.x / uFlat * 2. * PI, y = log(tan(PI / 4. + uAt.y / 2.)) + at.y / uFlat * 2. * PI;
    if (abs(x) > PI || abs(y) > PI) discard;
    colour = earth(vec2(x, 2. * atan(exp(y)) - PI / 2.), uFlat * uScale);
    return;
  }
  vec3 eye = vec3(0., 0., uRadius + uEye), ray = normalize(vec3(at, -uEye));
  float along = dot(eye, ray), miss = along * along - dot(eye, eye) + uRadius * uRadius;
  if (miss < 0.) {
    float off = sqrt(max(0., dot(eye, eye) - along * along)) / uRadius - 1.;
    float glow = exp(-off * 15.) * mix(.34, .55, uLight);
    vec2 cell = floor(at / 5.);
    float star = speck(cell);
    float dot5 = length(fract(at / 5.) * 5. - 1.5 - 2. * vec2(speck(cell + 3.), speck(cell + 5.)));
    float shine = star > .9975 && off > .02 ? (.12 + .45 * speck(cell + 7.)) * smoothstep(1.1, .35, dot5) * (1. - uLight) : 0.;
    colour = over(vec4(uGlow, 1.) * glow, vec4(.75, .82, .95, 1.) * shine);
    return;
  }
  vec3 n = (eye + ray * (-along - sqrt(miss))) / uRadius;
  float facing = max(0., dot(n, -ray)), s = sin(uAt.y), c = cos(uAt.y);
  vec2 spot = vec2(uAt.x + atan(n.x, n.z * c - n.y * s), asin(clamp(n.y * c + n.z * s, -1., 1.)));
  float edge = (1. - smoothstep(0., .62, facing)) * mix(.55, .13, uLight);
  float glow = pow(1. - facing, 4.5) * mix(.42, .5, uLight);
  colour = over(vec4(uGlow, 1.) * glow, over(vec4(0., 0., 0., 1.) * edge, earth(spot, 2. * PI * uRadius * uScale)));
}`
const UNIFORMS = [
  'uCentre',
  'uAt',
  'uPower',
  'uRadius',
  'uEye',
  'uFlat',
  'uLight',
  'uScale',
  'uGlow',
  'uEarth',
] as const

/* above this zoom the street map takes over and nothing is drawn */
const GONE = 7
export type Earth = CustomLayerInterface & { theme: (light: boolean, glow: string) => void }
/* still: without the short fade in */
export function earthLayer(still: () => boolean): Earth {
  let map: Map | undefined,
    program: WebGLProgram | null = null,
    corners: WebGLVertexArrayObject | null = null,
    buffer: WebGLBuffer | null = null,
    texture: WebGLTexture | null = null,
    image: ImageBitmap | null = null, // the picture, until it is on the graphics card
    came = 0, // when the picture arrived
    light = false,
    glow = [0, 0, 0],
    gone = false
  const at = {} as Record<(typeof UNIFORMS)[number], WebGLUniformLocation | null>

  async function load() {
    const r = await fetch(picture)
    if (!r.ok) return
    const bits = await createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })
    if (gone) return bits.close()
    image = bits
    map?.triggerRepaint()
  }
  /* the picture goes to the graphics card while the map draws, the one time a layer may change the card's settings */
  function upload(gl: WebGL2RenderingContext) {
    texture = gl.createTexture()
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, texture)
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, image!)
    gl.generateMipmap(gl.TEXTURE_2D)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
    image!.close()
    image = null
    came = performance.now()
  }

  return {
    id: 'earth',
    type: 'custom',
    renderingMode: '2d',
    theme(l, g) {
      light = l
      glow = [1, 3, 5].map(i => parseInt(g.slice(i, i + 2), 16) / 255)
      map?.triggerRepaint()
    },
    onAdd(m, context) {
      const gl = context as WebGL2RenderingContext
      map = m
      /* it may come back after the browser took the graphics card away: nothing of the first time is left */
      program = texture = image = null
      gone = false
      const p = gl.createProgram()
      for (const [kind, source] of [
        [gl.VERTEX_SHADER, VERTEX],
        [gl.FRAGMENT_SHADER, FRAGMENT],
      ] as const) {
        const s = gl.createShader(kind)!
        gl.shaderSource(s, source)
        gl.compileShader(s)
        gl.attachShader(p, s)
      }
      gl.bindAttribLocation(p, 0, 'a')
      gl.linkProgram(p)
      /* a browser that cannot run it keeps the plain globe */
      if (!gl.getProgramParameter(p, gl.LINK_STATUS))
        return console.warn('No relief on the map:', gl.getProgramInfoLog(p))
      program = p
      for (const u of UNIFORMS) at[u] = gl.getUniformLocation(p, u)
      corners = gl.createVertexArray()
      gl.bindVertexArray(corners)
      buffer = gl.createBuffer()
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
      gl.enableVertexAttribArray(0)
      gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0)
      gl.bindVertexArray(null)
      load().catch(() => undefined)
    },
    onRemove(_, gl) {
      gone = true
      image?.close()
      gl.deleteTexture(texture)
      gl.deleteBuffer(buffer)
      ;(gl as WebGL2RenderingContext).deleteVertexArray(corners)
      gl.deleteProgram(program)
    },
    render(context, view: CustomRenderMethodInput) {
      const gl = context as WebGL2RenderingContext,
        zoom = map!.getZoom()
      if (!program || zoom >= GONE) return
      if (image) upload(gl)
      const box = map!.getContainer(),
        [w, h] = [box.clientWidth, box.clientHeight],
        scale = gl.canvas.width / w,
        c = map!.getCenter(),
        pad = map!.getPadding(),
        flat = map!.getProjection()?.type === 'mercator',
        radius = globeRadius(zoom, c.lat)
      const shown = !texture ? 0 : still() ? 1 : Math.min(1, (performance.now() - came) / 400)
      gl.useProgram(program)
      gl.uniform2f(
        at.uCentre,
        ((pad.left! + w - pad.right!) / 2) * scale,
        gl.canvas.height - ((pad.top! + h - pad.bottom!) / 2) * scale,
      )
      gl.uniform2f(at.uAt, c.lng * RAD, c.lat * RAD)
      gl.uniform1f(at.uRadius, radius)
      gl.uniform1f(at.uEye, h / 2 / Math.tan(view.fov / 2))
      gl.uniform1f(at.uFlat, flat ? WORLD * 2 ** zoom : 0)
      gl.uniform1f(at.uLight, light ? 1 : 0)
      gl.uniform1f(at.uScale, scale)
      gl.uniform3f(at.uGlow, glow[0], glow[1], glow[2])
      /* the picture has six dots to a degree: closer than that it would only be a blur, so both fade as the globe grows */
      gl.uniform2f(at.uPower, shown * fade(zoom, 4.2, GONE), light ? 0 : shown * 0.95 * fade(zoom, 2.4, 5))
      gl.uniform1i(at.uEarth, 0)
      gl.activeTexture(gl.TEXTURE0)
      gl.bindTexture(gl.TEXTURE_2D, texture)
      gl.disable(gl.DEPTH_TEST)
      gl.disable(gl.STENCIL_TEST)
      gl.disable(gl.CULL_FACE)
      gl.bindVertexArray(corners)
      gl.drawArrays(gl.TRIANGLES, 0, 3)
      gl.bindVertexArray(null)
      if (texture && shown < 1) map!.triggerRepaint()
    },
  }
}
