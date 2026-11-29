import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { PointerLockControls } from 'three/examples/jsm/controls/PointerLockControls.js'
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js'

const COLORS = { 'Living Room': 0x60a5fa, Kitchen: 0xfbbf24, Bedroom: 0xa78bfa, Bathroom: 0x34d399, Hall: 0x94a3b8,
  Office: 0xf472b6, 'Open Office': 0xfb7185, Meeting: 0xf97316, Reception: 0x2dd4bf, Store: 0x9ca3af, Toilet: 0x22d3ee }

export default function Viewer({ plan, highlight, hlDoors, onPick, walk, exportRef }) {
  const box = useRef(); const S = useRef({})
  useEffect(() => {
    const el = box.current
    const scene = new THREE.Scene(); scene.background = new THREE.Color(0x0b1220)
    const cam = new THREE.PerspectiveCamera(walk ? 70 : 50, el.clientWidth / el.clientHeight, 0.05, 300)
    const ren = new THREE.WebGLRenderer({ antialias: true }); ren.setSize(el.clientWidth, el.clientHeight)
    el.appendChild(ren.domElement)
    scene.add(new THREE.AmbientLight(0xffffff, 0.75))
    const sun = new THREE.DirectionalLight(0xffffff, 0.9); sun.position.set(10, 25, 12); scene.add(sun)
    const { width: W, height: H } = plan.size; const cx = W / 2, cz = H / 2
    const pick = [], rooms = {}, doors = {}, solid = []
    const add = (w, h, d, x, y, z, mat) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x - cx, y, z - cz); scene.add(m); return m }
    scene.add(new THREE.Mesh(new THREE.PlaneGeometry(W + 6, H + 6).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x111c30 })))
    // rooms: real polygons (handles L-shaped rooms)
    plan.rooms.forEach(r => {
      const sh = new THREE.Shape(r.poly.map(([x, y]) => new THREE.Vector2(x - cx, -(y - cz))))
      const g = new THREE.ExtrudeGeometry(sh, { depth: 0.12, bevelEnabled: false }).rotateX(-Math.PI / 2)
      const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: COLORS[r.name] || 0x94a3b8 }))
      m.userData.id = r.id; scene.add(m); rooms[r.id] = m; pick.push(m)
    })
    const wallMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0 })
    plan.walls.forEach(w => {
      add(w.w, 2.8, w.h, w.x + w.w / 2, 1.4, w.y + w.h / 2, wallMat)
      solid.push({ x0: w.x - cx - .2, x1: w.x + w.w - cx + .2, z0: w.y - cz - .2, z1: w.y + w.h - cz + .2 })
    })
    plan.doors.forEach(d => {   // door frame lintel + floor marker
      add(Math.max(d.w, .2), .7, Math.max(d.h, .2), d.cx, 2.45, d.cy, wallMat)
      doors[d.id] = add(Math.max(d.w, .3), .05, Math.max(d.h, .3), d.cx, .14, d.cy, new THREE.MeshStandardMaterial({ color: 0x22c55e, emissive: 0x052e16 }))
    })
    const glass = new THREE.MeshStandardMaterial({ color: 0x7dd3fc, transparent: true, opacity: .35 })
    ;(plan.windows || []).forEach(w => {   // sill + glass + lintel
      add(w.w, .9, w.h, w.cx, .45, w.cy, wallMat); add(w.w, .7, w.h, w.cx, 2.45, w.cy, wallMat); add(w.w, 1.2, w.h, w.cx, 1.5, w.cy, glass)
      solid.push({ x0: w.x - cx - .2, x1: w.x + w.w - cx + .2, z0: w.y - cz - .2, z1: w.y + w.h - cz + .2 })
    })
    ;(plan.diag_walls || []).forEach(d => {   // angled walls
      const m = add(d.len, 2.8, d.th, d.cx, 1.4, d.cy, wallMat); const a = d.angle * Math.PI / 180; m.rotation.y = -a
      for (let t = -d.len / 2; t <= d.len / 2; t += .4) { const px = d.cx - cx + t * Math.cos(a), pz = d.cy - cz + t * Math.sin(a); solid.push({ x0: px - .3, x1: px + .3, z0: pz - .3, z1: pz + .3 }) }
    })
    if (exportRef) exportRef.current = () => new Promise(res => new GLTFExporter().parse(scene, res, () => res(null), { binary: true }))
    let ctl, pl, raf; const keys = {}, clock = new THREE.Clock(), ray = new THREE.Raycaster(), mouse = new THREE.Vector2()
    const kd = e => { keys[e.code] = true }, ku = e => { keys[e.code] = false }
    const click = e => {
      const b = ren.domElement.getBoundingClientRect()
      mouse.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1)
      ray.setFromCamera(mouse, cam); const h = ray.intersectObjects(pick)[0]; if (h) onPick(h.object.userData.id)
    }
    const lock = () => pl.lock()
    if (walk) {   // first-person walkthrough with wall collision
      pl = new PointerLockControls(cam, ren.domElement)
      const r0 = plan.rooms[0]; cam.position.set(r0.cx - cx, 1.6, r0.cy - cz)
      ren.domElement.addEventListener('click', lock); window.addEventListener('keydown', kd); window.addEventListener('keyup', ku)
    } else {
      ctl = new OrbitControls(cam, ren.domElement); ctl.maxPolarAngle = Math.PI / 2.05
      const D = Math.max(W, H); cam.position.set(0, D * .9, D * .8); ctl.update()
      ren.domElement.addEventListener('click', click)
    }
    const hit = p => solid.some(s => p.x > s.x0 && p.x < s.x1 && p.z > s.z0 && p.z < s.z1)
    const loop = () => {
      raf = requestAnimationFrame(loop); const dt = Math.min(clock.getDelta(), .05)
      if (pl && pl.isLocked) {
        const f = (keys.KeyW || keys.ArrowUp ? 1 : 0) - (keys.KeyS || keys.ArrowDown ? 1 : 0)
        const r = (keys.KeyD || keys.ArrowRight ? 1 : 0) - (keys.KeyA || keys.ArrowLeft ? 1 : 0)
        const old = cam.position.clone(); pl.moveForward(f * 3 * dt); pl.moveRight(r * 3 * dt)
        if (hit(cam.position)) cam.position.copy(old)
      }
      if (ctl) ctl.update(); ren.render(scene, cam)
    }
    loop()
    const resize = () => { cam.aspect = el.clientWidth / el.clientHeight; cam.updateProjectionMatrix(); ren.setSize(el.clientWidth, el.clientHeight) }
    window.addEventListener('resize', resize); S.current = { rooms, doors }
    return () => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); window.removeEventListener('keydown', kd); window.removeEventListener('keyup', ku); ren.dispose(); el.removeChild(ren.domElement) }
  }, [plan, walk])

  useEffect(() => {
    const { rooms = {}, doors = {} } = S.current
    Object.entries(rooms).forEach(([id, m]) => { const on = highlight.includes(+id); m.material.emissive.setHex(on ? 0xffffff : 0); m.material.emissiveIntensity = on ? .45 : 0; m.scale.y = on ? 4 : 1 })
    Object.entries(doors).forEach(([id, m]) => m.material.color.setHex(hlDoors.includes(+id) ? 0xef4444 : 0x22c55e))
  }, [highlight, hlDoors, plan, walk])

  return <div className="vwrap"><div ref={box} className="viewer" />
    {walk && <div className="hint">Click the view to look around · W A S D / arrows to walk · Esc to release the mouse</div>}</div>
}
