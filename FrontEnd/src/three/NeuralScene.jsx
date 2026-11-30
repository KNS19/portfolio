import { OrbitControls } from '@react-three/drei'
import { Canvas, useFrame } from '@react-three/fiber'
import { Bloom, EffectComposer } from '@react-three/postprocessing'
import { useEffect, useMemo, useRef, useState } from 'react'
import * as THREE from 'three'
import { useLang } from '../i18n.jsx'
import { buildConstellation } from './constellation.js'

const SIGNALS = 24
const SIZE = { hub: 0.15, skill: 0.075, project: 0.095 }
const tmp = new THREE.Vector3()
const a3 = new THREE.Vector3()
const b3 = new THREE.Vector3()

function Node({ node, active, dimmed, onHover, onPick }) {
  const ref = useRef()
  useFrame((_, delta) => {
    const s = active ? 1.7 : 1
    ref.current.scale.lerp(tmp.set(s, s, s), Math.min(1, delta * 10))
  })
  const over = (e) => {
    e.stopPropagation()
    onHover(node.id)
  }
  const click = (e) => {
    e.stopPropagation()
    onPick(node)
  }
  return (
    <group position={node.pos}>
      <mesh ref={ref}>
        <sphereGeometry args={[SIZE[node.kind], 20, 20]} />
        <meshBasicMaterial color={node.color} toneMapped={false} transparent opacity={dimmed ? 0.35 : 1} />
      </mesh>
      {/* invisible, larger hit area so small nodes are easy to hover / tap */}
      <mesh onPointerOver={over} onPointerOut={() => onHover(null)} onClick={click}>
        <sphereGeometry args={[SIZE[node.kind] * 2.4, 8, 8]} />
        <meshBasicMaterial visible={false} />
      </mesh>
    </group>
  )
}

function Constellation({ nodes, edges, hovered, lit, setHovered, onPick, labelEls, animate }) {
  const group = useRef()
  const signalGeo = useRef()

  const { linePos, lineCol, dustPos } = useMemo(() => {
    const col = (n) => new THREE.Color(n.kind === 'dust' ? '#3b3b55' : n.color).toArray()
    return {
      linePos: new Float32Array(edges.flatMap(([a, b]) => [...nodes[a].pos, ...nodes[b].pos])),
      lineCol: new Float32Array(edges.flatMap(([a, b]) => [...col(nodes[a]), ...col(nodes[b])])),
      dustPos: new Float32Array(nodes.filter((n) => n.kind === 'dust').flatMap((n) => n.pos)),
    }
  }, [nodes, edges])

  const hiPos = useMemo(
    () => new Float32Array(hovered === null ? [] : edges.filter(([a, b]) => a === hovered || b === hovered).flatMap(([a, b]) => [...nodes[a].pos, ...nodes[b].pos])),
    [hovered, edges, nodes],
  )

  const realEdges = useMemo(() => edges.filter(([a, b]) => nodes[a].kind !== 'dust' && nodes[b].kind !== 'dust'), [edges, nodes])
  const signals = useMemo(
    () => Array.from({ length: realEdges.length ? SIGNALS : 0 }, (_, i) => ({ edge: i % realEdges.length, t: (i * 0.37) % 1, speed: 0.3 + ((i * 7) % 5) * 0.1 })),
    [realEdges],
  )
  const signalPos = useMemo(() => new Float32Array(SIGNALS * 3), [])

  useFrame(({ camera, size }, delta) => {
    const g = group.current
    if (!g) return
    if (animate && hovered === null) g.rotation.y += delta * 0.08
    signals.forEach((s, i) => {
      if (animate) s.t += delta * s.speed
      if (s.t > 1) {
        s.t = 0
        s.edge = (s.edge + 5) % realEdges.length
      }
      const [a, b] = realEdges[s.edge]
      tmp.lerpVectors(a3.fromArray(nodes[a].pos), b3.fromArray(nodes[b].pos), s.t).toArray(signalPos, i * 3)
    })
    if (signalGeo.current) signalGeo.current.attributes.position.needsUpdate = true
    // project node positions to screen space and move the HTML labels there
    g.updateMatrixWorld()
    labelEls.current.forEach((el, id) => {
      if (!el) return
      const n = nodes[id]
      tmp.set(n.pos[0], n.pos[1] + SIZE[n.kind] + 0.12, n.pos[2]).applyMatrix4(g.matrixWorld).project(camera)
      const x = ((tmp.x + 1) / 2) * size.width
      const y = ((1 - tmp.y) / 2) * size.height
      el.style.transform = `translate(-50%, -100%) translate3d(${x}px, ${y}px, 0)`
      el.style.visibility = tmp.z > 1 ? 'hidden' : 'visible'
    })
  })

  return (
    <group ref={group}>
      <lineSegments>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[linePos, 3]} />
          <bufferAttribute attach="attributes-color" args={[lineCol, 3]} />
        </bufferGeometry>
        <lineBasicMaterial vertexColors transparent opacity={lit ? 0.12 : 0.35} depthWrite={false} />
      </lineSegments>
      {hiPos.length > 0 && (
        <lineSegments key={hovered}>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[hiPos, 3]} />
          </bufferGeometry>
          <lineBasicMaterial color="#e0f7ff" transparent opacity={0.9} toneMapped={false} />
        </lineSegments>
      )}
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[dustPos, 3]} />
        </bufferGeometry>
        <pointsMaterial color="#7c7ca8" size={0.05} sizeAttenuation transparent opacity={0.7} depthWrite={false} />
      </points>
      <points>
        <bufferGeometry ref={signalGeo}>
          <bufferAttribute attach="attributes-position" args={[signalPos, 3]} />
        </bufferGeometry>
        <pointsMaterial color="#e0f7ff" size={0.06} sizeAttenuation transparent opacity={0.9} depthWrite={false} toneMapped={false} />
      </points>
      {nodes
        .filter((n) => n.kind !== 'dust')
        .map((n) => (
          <Node key={n.id} node={n} active={hovered === n.id} dimmed={lit !== null && !lit.has(n.id)} onHover={setHovered} onPick={onPick} />
        ))}
    </group>
  )
}

export default function NeuralScene({ profile, onAsk, effects = true, animate = true, interactive = true, distance = 6.5 }) {
  const { pick, t } = useLang()
  const wrap = useRef()
  const labelEls = useRef([])
  const [visible, setVisible] = useState(true)
  const [hovered, setHovered] = useState(null)
  const { nodes, edges } = useMemo(() => buildConstellation(profile), [profile])

  useEffect(() => {
    // stop rendering while the hero is scrolled out of view (battery / mobile)
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting))
    io.observe(wrap.current)
    return () => io.disconnect()
  }, [])

  useEffect(() => {
    document.body.style.cursor = hovered !== null ? 'pointer' : ''
    return () => {
      document.body.style.cursor = ''
    }
  }, [hovered])

  // the hovered node and its neighbours stay lit; everything else dims
  const lit = useMemo(() => {
    if (hovered === null) return null
    const s = new Set([hovered])
    edges.forEach(([a, b]) => {
      if (a === hovered) s.add(b)
      if (b === hovered) s.add(a)
    })
    return s
  }, [hovered, edges])

  const onPick = (node) => {
    const label = pick(node.label)
    if (node.kind === 'hub') onAsk(t(node.projects ? 'ask.projects' : 'ask.group').replace('{x}', label))
    else onAsk(t(node.kind === 'project' ? 'ask.project' : 'ask.skill').replace('{x}', label))
  }

  return (
    <div ref={wrap} className="scene">
      <Canvas
        frameloop={visible ? 'always' : 'never'}
        camera={{ position: [0, 0, distance], fov: 50 }}
        dpr={[1, 2]}
        gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
        onPointerMissed={() => setHovered(null)}
      >
        <Constellation nodes={nodes} edges={edges} hovered={hovered} lit={lit} setHovered={setHovered} onPick={onPick} labelEls={labelEls} animate={animate} />
        {/* drag-to-rotate on desktop only: on touch screens it would block page scrolling */}
        {interactive && <OrbitControls enableZoom={false} enablePan={false} rotateSpeed={0.5} />}
        {effects && (
          <EffectComposer>
            <Bloom intensity={1.1} luminanceThreshold={0.2} luminanceSmoothing={0.4} mipmapBlur />
          </EffectComposer>
        )}
      </Canvas>
      <div className="scene-labels">
        {nodes.map((n) => {
          // hubs always show their name; leaves show when they or a neighbour are hovered
          const show = n.kind === 'hub' || (lit !== null && lit.has(n.id) && n.kind !== 'dust')
          if (!show) {
            labelEls.current[n.id] = null
            return null
          }
          const active = hovered === n.id
          const dim = lit !== null && !lit.has(n.id)
          return (
            <span
              key={n.id}
              ref={(el) => (labelEls.current[n.id] = el)}
              className={`node-label ${n.kind === 'hub' ? 'hub' : ''} ${active ? 'active' : ''} ${dim ? 'dim' : ''}`}
              style={{ '--c': n.color }}
            >
              {pick(n.label)}
            </span>
          )
        })}
      </div>
    </div>
  )
}
