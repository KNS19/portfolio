// Self-check: node src/three/constellation.check.mjs
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { buildConstellation, MAX_LEAVES } from './constellation.js'

const profile = JSON.parse(readFileSync(new URL('../../../BackEnd/data/profile.json', import.meta.url), 'utf8'))
const { nodes, edges } = buildConstellation(profile, 10)

const hubs = nodes.filter((n) => n.kind === 'hub')
assert.equal(hubs.length, profile.skills.length + 1, 'one hub per skill group + Projects')
// at most MAX_LEAVES skills per group in 3D (the Skills cards still list everything)
assert.equal(nodes.filter((n) => n.kind === 'skill').length, profile.skills.reduce((sum, g) => sum + Math.min(g.items.length, MAX_LEAVES), 0))
assert.equal(nodes.filter((n) => n.kind === 'project').length, profile.projects.length)
// every skill/project leaf hangs off its own group's hub
for (const n of nodes.filter((x) => x.kind === 'skill' || x.kind === 'project')) {
  assert.ok(edges.some(([a, b]) => b === n.id && nodes[a].kind === 'hub' && nodes[a].group === n.group), `leaf ${n.label} linked to hub`)
}
assert.ok(edges.every(([a, b]) => nodes[a] && nodes[b] && a !== b), 'edges reference real, distinct nodes')
assert.deepEqual(buildConstellation(profile, 10).nodes.map((n) => n.pos), nodes.map((n) => n.pos), 'layout is deterministic')
// empty profile must not crash
assert.equal(buildConstellation({}, 0).nodes.length, 0)
console.log(`ok: ${nodes.length} nodes, ${edges.length} edges`)
