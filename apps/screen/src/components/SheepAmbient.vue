<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{
  stage: string
  chargePct: number
  slamSeq: number
  celebrateSeq: number
}>()

const W = 1920
const H = 1080
const TAU = Math.PI * 2

const canvasEl = ref<HTMLCanvasElement | null>(null)
const sceneOpacity = computed(() =>
  props.stage === 'warmup' ? 1 : props.stage === 'game' ? 0.72 : 0.85,
)

type Depth = 'far' | 'mid' | 'near'

type Sheep = {
  x: number
  y: number
  baseY: number
  scale: number
  dir: 1 | -1
  speed: number
  depth: Depth
  alpha: number
  phase: number
  bobPhase: number
  timer: number
  state: 'walk' | 'graze' | 'hop'
  hop: number
  graze: number
  detail: boolean
  warmupOnly?: boolean
}

type Dust = {
  x: number
  y: number
  r: number
  vy: number
  a: number
  phase: number
}

let ctx: CanvasRenderingContext2D | null = null
let bgCanvas: HTMLCanvasElement | null = null
let dustSprite: HTMLCanvasElement | null = null
let raf = 0
let last = 0
let time = 0
let focus = 0
let sheep: Sheep[] = []
let dust: Dust[] = []
let ripples: { r: number; a: number; w: number }[] = []
let stopped = false

const BODY = new Path2D(
  'M56 44C54 28 70 20 82 26C88 12 110 12 118 26C132 18 148 28 144 44C158 50 156 68 142 72C144 86 128 94 116 88C108 100 90 100 82 90C70 98 54 92 54 80C40 82 34 68 40 58C32 48 40 38 52 40Z',
)
const HORN = new Path2D('M42 43c-6-10-19-9-22-1-2 7 5 12 11 7')

const GOLD = 'rgba(243, 215, 154, 1)'
const CREAM = '#f3e6c9'
const GOLD_LINE = 'rgba(201, 150, 60, 1)'

function makeSheep(): Sheep[] {
  const defs: Array<{
    x: number
    y: number
    s: number
    a: number
    depth: Depth
    detail?: boolean
    dir?: 1 | -1
    warmupOnly?: boolean
  }> = [
    // 远景
    { x: 60, y: 842, s: 0.46, a: 0.16, depth: 'far' },
    { x: 300, y: 892, s: 0.42, a: 0.14, depth: 'far' },
    { x: 560, y: 856, s: 0.48, a: 0.15, depth: 'far' },
    { x: 1180, y: 876, s: 0.44, a: 0.14, depth: 'far' },
    { x: 1430, y: 838, s: 0.5, a: 0.16, depth: 'far' },
    { x: 1700, y: 902, s: 0.42, a: 0.13, depth: 'far' },
    // 中景
    { x: 30, y: 724, s: 0.82, a: 0.26, depth: 'mid' },
    { x: 420, y: 772, s: 0.72, a: 0.24, depth: 'mid' },
    { x: 820, y: 806, s: 0.78, a: 0.25, depth: 'mid' },
    { x: 1080, y: 742, s: 0.7, a: 0.24, depth: 'mid' },
    { x: 1540, y: 780, s: 0.82, a: 0.27, depth: 'mid' },
    { x: 1830, y: 866, s: 0.66, a: 0.22, depth: 'mid' },
    // 近景纸雕
    { x: -60, y: 872, s: 1.55, a: 0.62, depth: 'near', detail: true, dir: -1 },
    { x: 1580, y: 812, s: 1.7, a: 0.58, depth: 'near', detail: true, dir: 1 },
    { x: 790, y: 956, s: 1.35, a: 0.48, depth: 'near', detail: true, dir: -1 },
    // 暖场：标题与二维码之间的空白区
    { x: 1120, y: 284, s: 0.55, a: 0.22, depth: 'far', warmupOnly: true },
    { x: 1245, y: 226, s: 0.44, a: 0.18, depth: 'far', warmupOnly: true },
    { x: 1350, y: 360, s: 0.62, a: 0.24, depth: 'far', warmupOnly: true },
    { x: 1290, y: 428, s: 0.5, a: 0.19, depth: 'far', warmupOnly: true },
  ]
  return defs.map((d, i) => ({
    x: d.x,
    y: d.y,
    baseY: d.y,
    scale: d.s,
    dir: d.dir ?? (i % 2 ? 1 : -1),
    speed: d.depth === 'near' ? 9 : d.depth === 'mid' ? 13 : 8,
    depth: d.depth,
    alpha: d.a,
    phase: Math.random() * TAU,
    bobPhase: Math.random() * TAU,
    timer: 1 + Math.random() * 5,
    state: 'walk',
    hop: 0,
    graze: 0,
    detail: !!d.detail,
    warmupOnly: !!d.warmupOnly,
  }))
}

function makeDust(): Dust[] {
  return Array.from({ length: 86 }, () => ({
    x: Math.random() * W,
    y: 120 + Math.random() * 900,
    r: 0.6 + Math.random() * 2.3,
    vy: 3 + Math.random() * 10,
    a: 0.12 + Math.random() * 0.42,
    phase: Math.random() * TAU,
  }))
}

function buildBackdrop() {
  const c = document.createElement('canvas')
  c.width = W
  c.height = H
  const g = c.getContext('2d')
  if (!g) return
  // 远山
  g.fillStyle = 'rgba(88, 15, 12, 0.5)'
  g.beginPath()
  g.moveTo(0, 900)
  g.lineTo(150, 820)
  g.lineTo(280, 872)
  g.lineTo(430, 790)
  g.lineTo(580, 868)
  g.lineTo(730, 806)
  g.lineTo(900, 880)
  g.lineTo(1060, 812)
  g.lineTo(1220, 878)
  g.lineTo(1380, 800)
  g.lineTo(1530, 866)
  g.lineTo(1690, 812)
  g.lineTo(1840, 870)
  g.lineTo(1920, 836)
  g.lineTo(1920, 1080)
  g.lineTo(0, 1080)
  g.closePath()
  g.fill()

  g.fillStyle = 'rgba(58, 10, 8, 0.72)'
  g.beginPath()
  g.moveTo(0, 948)
  g.lineTo(170, 888)
  g.lineTo(330, 938)
  g.lineTo(500, 876)
  g.lineTo(680, 944)
  g.lineTo(860, 890)
  g.lineTo(1040, 950)
  g.lineTo(1220, 892)
  g.lineTo(1400, 946)
  g.lineTo(1580, 886)
  g.lineTo(1760, 940)
  g.lineTo(1920, 900)
  g.lineTo(1920, 1080)
  g.lineTo(0, 1080)
  g.closePath()
  g.fill()

  // 淡月
  const mx = 1220
  const my = 230
  const moon = g.createRadialGradient(mx - 30, my - 30, 10, mx, my, 170)
  moon.addColorStop(0, 'rgba(255, 241, 204, 0.14)')
  moon.addColorStop(0.55, 'rgba(235, 203, 134, 0.05)')
  moon.addColorStop(1, 'rgba(235, 203, 134, 0)')
  g.fillStyle = moon
  g.beginPath()
  g.arc(mx, my, 170, 0, TAU)
  g.fill()
  g.strokeStyle = 'rgba(235, 203, 134, 0.07)'
  g.lineWidth = 1
  g.beginPath()
  g.arc(mx, my, 188, 0, TAU)
  g.stroke()

  // 中心涟漪底圈
  g.strokeStyle = 'rgba(243, 215, 154, 0.07)'
  g.lineWidth = 1.2
  g.beginPath()
  g.arc(W / 2, 540, 330, 0, TAU)
  g.stroke()
  bgCanvas = c
}

function drawClouds(g: CanvasRenderingContext2D) {
  const rows = [
    { y: 236, amp: 34, speed: 4, alpha: 0.07 },
    { y: 392, amp: 40, speed: -3, alpha: 0.06 },
    { y: 548, amp: 30, speed: 2.4, alpha: 0.045 },
  ]
  for (const row of rows) {
    g.beginPath()
    const off = (time * row.speed) % 240
    g.moveTo(-120, row.y)
    for (let x = -120; x <= W + 240; x += 120) {
      g.quadraticCurveTo(x + 60 + off, row.y - row.amp, x + 120, row.y)
    }
    g.strokeStyle = `rgba(235, 203, 134, ${row.alpha})`
    g.lineWidth = 1.2
    g.stroke()
  }
}

function drawLegs(g: CanvasRenderingContext2D, s: Sheep, moving: number) {
  const hips: Array<[number, number, number]> = [
    [67, 90, 0],
    [85, 94, 1.7],
    [111, 90, 3.2],
    [127, 84, 4.6],
  ]
  g.lineWidth = 3.4
  g.lineCap = 'round'
  for (const [hx, hy, phase] of hips) {
    const swing = Math.sin(s.phase + phase) * 0.22 * moving
    g.beginPath()
    g.moveTo(hx, hy)
    g.lineTo(hx + Math.sin(swing) * 30, hy + Math.cos(swing) * 30)
    g.stroke()
  }
  g.lineCap = 'butt'
}

function drawSheep(g: CanvasRenderingContext2D, s: Sheep) {
  if (s.warmupOnly && props.stage !== 'warmup') return
  const walk = s.state === 'walk' ? 1 : 0
  const bob = Math.sin(s.bobPhase) * (1.1 + focus * 2.2) + (s.state === 'hop' ? s.hop : 0)
  g.save()
  g.translate(s.x, s.baseY + bob)
  g.scale(s.dir === 1 ? -s.scale : s.scale, s.scale)
  g.globalAlpha = s.alpha
  g.lineJoin = 'round'

  if (s.detail) {
    g.fillStyle = CREAM
    g.strokeStyle = GOLD_LINE
    g.lineWidth = 2.6
    g.fill(BODY)
    g.stroke(BODY)
    // 头
    g.beginPath()
    g.ellipse(45, 56 + s.graze * 8, 18, 16, 0, 0, TAU)
    g.fill()
    g.stroke()
    g.beginPath()
    g.ellipse(29, 62 + s.graze * 8, 11, 8, 0, 0, TAU)
    g.fill()
    g.stroke()
    g.beginPath()
    g.ellipse(47, 42 + s.graze * 6, 8, 4, -0.52, 0, TAU)
    g.fill()
    g.stroke()
    g.beginPath()
    g.arc(150, 72, 9, 0, TAU)
    g.fill()
    g.stroke()
    // 角
    g.save()
    g.translate(0, s.graze * 6)
    g.strokeStyle = GOLD_LINE
    g.lineWidth = 4
    g.stroke(HORN)
    g.restore()
    // 腿
    g.strokeStyle = GOLD_LINE
    drawLegs(g, s, walk)
    // 眼睛 / 笑
    g.fillStyle = '#3a2412'
    g.beginPath()
    g.arc(31, 57 + s.graze * 8, 2.4, 0, TAU)
    g.fill()
    g.strokeStyle = '#3a2412'
    g.lineWidth = 1.8
    g.beginPath()
    g.arc(25, 66 + s.graze * 8, 5, 0.2, Math.PI - 0.2)
    g.stroke()
  } else {
    g.strokeStyle = GOLD
    g.lineWidth = 2.8
    g.stroke(BODY)
    g.beginPath()
    g.ellipse(45, 56 + s.graze * 8, 18, 16, 0, 0, TAU)
    g.stroke()
    g.beginPath()
    g.ellipse(29, 62 + s.graze * 8, 11, 8, 0, 0, TAU)
    g.stroke()
    g.beginPath()
    g.ellipse(47, 42 + s.graze * 6, 8, 4, -0.52, 0, TAU)
    g.stroke()
    g.beginPath()
    g.arc(150, 72, 9, 0, TAU)
    g.stroke()
    g.save()
    g.translate(0, s.graze * 6)
    g.lineWidth = 3.6
    g.stroke(HORN)
    g.restore()
    drawLegs(g, s, walk)
  }
  g.restore()
}

function buildDustSprite() {
  const c = document.createElement('canvas')
  c.width = 32
  c.height = 32
  const g = c.getContext('2d')
  if (!g) return
  const grad = g.createRadialGradient(16, 16, 0, 16, 16, 16)
  grad.addColorStop(0, 'rgba(255, 246, 220, 1)')
  grad.addColorStop(0.22, 'rgba(255, 236, 190, 0.7)')
  grad.addColorStop(1, 'rgba(235, 203, 134, 0)')
  g.fillStyle = grad
  g.fillRect(0, 0, 32, 32)
  dustSprite = c
}

function drawDust(g: CanvasRenderingContext2D) {
  if (!dustSprite) return
  for (const d of dust) {
    const size = d.r * 9
    g.globalAlpha = Math.min(0.9, d.a)
    g.drawImage(dustSprite, d.x - size / 2, d.y - size / 2, size, size)
  }
  g.globalAlpha = 1
}

function drawRipples(g: CanvasRenderingContext2D) {
  for (const r of ripples) {
    g.strokeStyle = `rgba(243, 215, 154, ${r.a})`
    g.lineWidth = r.w
    g.beginPath()
    g.arc(W / 2, 540, r.r, 0, TAU)
    g.stroke()
  }
}

function addRipple(strength = 1) {
  ripples.push({ r: 80, a: 0.5 * strength, w: 2.4 })
  if (ripples.length > 6) ripples.shift()
  for (const s of sheep) {
    if (Math.abs(s.x - W / 2) < 420) {
      s.state = 'hop'
      s.hop = -10 - Math.random() * 10
    }
  }
}

function update(dt: number) {
  time += dt
  const target = Math.max(0, Math.min(1, props.chargePct / 100))
  focus += (target - focus) * Math.min(1, dt * 3.2)

  for (const s of sheep) {
    s.phase += dt * (s.depth === 'near' ? 3.2 : s.depth === 'mid' ? 2.6 : 2.2) * (1 + focus * 0.6)
    s.bobPhase += dt * (2.4 + focus * 3.6)
    s.graze += ((s.state === 'graze' ? 1 : 0) - s.graze) * Math.min(1, dt * 3)

    if (s.state === 'hop') {
      s.hop += 60 * dt
      if (s.hop >= 0) {
        s.hop = 0
        s.state = 'walk'
      }
    } else {
      s.timer -= dt
      if (s.timer <= 0) {
        s.timer = 2 + Math.random() * 4
        if (s.state === 'walk' && Math.random() < 0.35) {
          s.state = 'graze'
        } else {
          s.state = 'walk'
        }
      }
    }

    if (s.warmupOnly) {
      s.x += s.dir * s.speed * dt * 0.45
      if (s.x < 1080) s.dir = 1
      if (s.x > 1430) s.dir = -1
    } else if (focus > 0.02) {
      // 蓄力：全体抬头、转向中心，停下脚步
      s.dir = s.x < W / 2 ? 1 : -1
      if (s.state === 'graze') s.state = 'walk'
    } else if (s.state === 'walk') {
      s.x += s.dir * s.speed * dt
      if (s.x < -120) s.dir = 1
      if (s.x > W + 120) s.dir = -1
    }
  }

  for (const d of dust) {
    if (focus > 0.02) {
      d.x += (W / 2 - d.x) * 0.012 * focus
      d.y += (540 - d.y) * 0.012 * focus
    } else {
      d.y -= d.vy * dt
      d.x += Math.sin(time * 0.6 + d.phase) * 2.2 * dt
      if (d.y < 80) {
        d.y = 1000 + Math.random() * 80
        d.x = Math.random() * W
      }
    }
  }

  for (const r of ripples) {
    r.r += 190 * dt
    r.a *= Math.pow(0.35, dt)
  }
  ripples = ripples.filter((r) => r.a > 0.01)
  if (ripples.length > 6) ripples = ripples.slice(-6)
}

function frame(now: number) {
  if (stopped) return
  const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
  last = now
  update(dt)
  const g = ctx
  if (!g) return
  g.clearRect(0, 0, W, H)
  if (bgCanvas) g.drawImage(bgCanvas, 0, 0)
  drawClouds(g)
  drawDust(g)
  drawRipples(g)
  for (const s of sheep) drawSheep(g, s)
  if (props.stage === 'warmup') {
    // 暖场签到墙会盖住下半屏，把背景羊压暗，保证名单可读
    const scrim = g.createLinearGradient(0, 400, 0, 1080)
    scrim.addColorStop(0, 'rgba(66, 12, 10, 0)')
    scrim.addColorStop(0.32, 'rgba(66, 12, 10, 0.5)')
    scrim.addColorStop(1, 'rgba(66, 12, 10, 0.64)')
    g.fillStyle = scrim
    g.fillRect(0, 400, W, 680)
  }
  raf = requestAnimationFrame(frame)
}

let onVisibility = () => {
  if (document.hidden) {
    stopped = true
    cancelAnimationFrame(raf)
  } else if (ctx) {
    stopped = false
    last = performance.now()
    raf = requestAnimationFrame(frame)
  }
}

onMounted(() => {
  const el = canvasEl.value
  if (!el) return
  el.width = W
  el.height = H
  ctx = el.getContext('2d')
  buildBackdrop()
  buildDustSprite()
  sheep = makeSheep()
  dust = makeDust()
  last = performance.now()
  raf = requestAnimationFrame(frame)
  document.addEventListener('visibilitychange', onVisibility)
})

onBeforeUnmount(() => {
  stopped = true
  cancelAnimationFrame(raf)
  document.removeEventListener('visibilitychange', onVisibility)
})

watch(
  () => props.slamSeq,
  (v) => {
    if (v) addRipple(1)
  },
)

watch(
  () => props.celebrateSeq,
  (v) => {
    if (!v) return
    addRipple(1.4)
    window.setTimeout(() => addRipple(1.0), 220)
    window.setTimeout(() => addRipple(0.7), 480)
  },
)
</script>

<template>
  <canvas
    ref="canvasEl"
    class="ambient"
    :style="{ opacity: sceneOpacity }"
    aria-hidden="true"
  ></canvas>
</template>

<style scoped>
.ambient {
  position: absolute;
  inset: 0;
  z-index: 0;
  width: 1920px;
  height: 1080px;
  pointer-events: none;
  transition: opacity 0.8s ease;
}
</style>
