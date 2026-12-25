/* The door: every request goes to the one collector. A cron tick wakes it should its chain of rounds ever break. */
import type { Env } from './collector.ts'
export { Collector } from './collector.ts'

const PATHS = ['/health', '/live.json', '/totals.json', '/ws']
const one = (env: Env) => env.LIVE.get(env.LIVE.idFromName('world'))

export default {
  async fetch(req, env): Promise<Response> {
    const { pathname } = new URL(req.url)
    if (req.method !== 'GET') return new Response('GET only', { status: 405 })
    if (!PATHS.includes(pathname) || (env.LANE !== 'on' && pathname !== '/health'))
      return new Response('Not found', { status: 404 })
    if (pathname === '/ws') {
      if (req.headers.get('Upgrade') !== 'websocket') return new Response('A socket', { status: 426 })
      /* a socket held open by another site would use up the free allowance */
      const from = req.headers.get('Origin') ?? ''
      if (!(env.APP_ORIGINS ?? '').split(' ').includes(from)) return new Response('Not from here', { status: 403 })
      return one(env).fetch(req)
    }
    const r = await one(env).fetch(req)
    const out = new Response(r.body, r)
    out.headers.set('Access-Control-Allow-Origin', '*')
    out.headers.set('X-Content-Type-Options', 'nosniff')
    return out
  },
  async scheduled(_, env) {
    await one(env).poke()
  },
} satisfies ExportedHandler<Env>
