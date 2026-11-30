// Builds the 3D "skill constellation" from profile.json: one hub per skill group
// (+ a Projects hub), leaves for each skill / project, and dim dust for texture.

export const MAX_LEAVES = 6 // per group, so the 3D view stays readable

const PALETTE = ['#8b5cf6', '#22d3ee', '#f472b6', '#fbbf24', '#34d399', '#60a5fa', '#fb923c']

function rng(seed) {
  // mulberry32: deterministic so the layout is identical on every render / language switch
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function fibonacci(i, n) {
  const y = n === 1 ? 0 : 1 - (i / (n - 1)) * 2
  const r = Math.sqrt(1 - y * y)
  const a = Math.PI * (3 - Math.sqrt(5)) * i
  return [Math.cos(a) * r, y, Math.sin(a) * r]
}

const scale = (v, s) => v.map((x) => x * s)
const add = (a, b) => a.map((x, i) => x + b[i])
const norm = (v) => {
  const l = Math.hypot(...v) || 1
  return v.map((x) => x / l)
}

/**
 * @returns {{ nodes: Array<{id:number, kind:'hub'|'skill'|'project'|'dust', label:any, group:number, color:string, pos:number[]}>,
 *            edges: Array<[number, number]> }}
 * `label` is the raw profile value (string or {th,en}); resolve it with pick() at render time.
 */
export function buildConstellation(profile = {}, dustCount = 40) {
  const rand = rng(7)
  const nodes = []
  const edges = []
  const groups = (profile.skills || []).map((g) => ({ label: g.group, items: g.items.slice(0, MAX_LEAVES).map((s) => ({ label: s, kind: 'skill' })) }))
  if (profile.projects?.length) {
    groups.push({ label: { th: 'ผลงาน', en: 'Projects' }, items: profile.projects.map((p) => ({ label: p.name, kind: 'project' })), projects: true })
  }

  const hubIds = []
  groups.forEach((g, gi) => {
    const color = PALETTE[gi % PALETTE.length]
    const hubPos = scale(fibonacci(gi, groups.length), groups.length > 1 ? 1.4 + groups.length * 0.1 : 0)
    const hub = nodes.push({ id: nodes.length, kind: 'hub', label: g.label, group: gi, color, pos: hubPos, projects: !!g.projects }) - 1
    hubIds.push(hub)
    g.items.forEach((item) => {
      // leaves scatter around their hub, biased outward so clusters stay readable
      const jitter = [rand() - 0.5, rand() - 0.5, rand() - 0.5]
      const dir = norm(add(norm(hubPos.some(Boolean) ? hubPos : [0, 1, 0]), scale(jitter, 2.2)))
      const leaf = nodes.push({ id: nodes.length, kind: item.kind, label: item.label, group: gi, color, pos: add(hubPos, scale(dir, 0.75 + rand() * 0.45)) }) - 1
      edges.push([hub, leaf])
    })
  })
  // ring of hubs + one cross link, so the groups read as one connected mind
  hubIds.forEach((h, i) => hubIds.length > 1 && edges.push([h, hubIds[(i + 1) % hubIds.length]]))
  if (hubIds.length > 3) edges.push([hubIds[0], hubIds[Math.floor(hubIds.length / 2)]])

  const real = nodes.length
  for (let i = 0; i < dustCount; i++) {
    const p = scale(fibonacci(i, dustCount), 2.6 + rand() * 0.8)
    nodes.push({ id: nodes.length, kind: 'dust', label: '', group: -1, color: '#6b6b8a', pos: add(p, scale([rand() - 0.5, rand() - 0.5, rand() - 0.5], 0.6)) })
  }
  // each dust particle links to its nearest real node or dust neighbour
  for (let i = real; i < nodes.length; i++) {
    let best = -1
    let bestD = Infinity
    for (let j = 0; j < nodes.length; j++) {
      if (j === i || nodes[j].kind === 'hub') continue
      const d = Math.hypot(...nodes[i].pos.map((x, k) => x - nodes[j].pos[k]))
      if (d < bestD) {
        bestD = d
        best = j
      }
    }
    if (best >= 0 && bestD < 1.6) edges.push([i, best])
  }
  return { nodes, edges }
}
