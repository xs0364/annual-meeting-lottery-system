<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { chime, thud, whoosh } from '../lib/sound'
import type { Avatar, LotteryParticipant } from '../lib/types'

const props = defineProps<{
  pool: LotteryParticipant[]
  winners: LotteryParticipant[]
  done: boolean
  prizeCount: number
  avatars: Avatar[]
}>()

const emit = defineEmits<{ (e: 'grab', participantId: number): void }>()

const canvas = ref<HTMLCanvasElement | null>(null)
const phase = ref<'idle' | 'down' | 'grab' | 'up' | 'reveal'>('idle')
const target = ref<LotteryParticipant | null>(null)

const W = 1400
const H = 700

type SheepState = {
  p: LotteryParticipant
  u: number
  v: number
  du: number
  dv: number
  hop: number
  phase: number
  avatar: Avatar
}

const sheepStates = new Map<number, SheepState>()
const claw = { u: 0.5, v: 0.32 }
const targetUV = { u: 0.5, v: 0.3 }
const grabbedId = ref<number | null>(null)

let ctx: CanvasRenderingContext2D | null = null
let raf = 0
let last = 0
let phaseStart = 0
let dragging = false

const avatarMap = computed(() =>
  Object.fromEntries(props.avatars.map((a) => [a.key, a])),
)
const winnerIds = computed(() => new Set(props.winners.map((w) => w.id)))
const remaining = computed(() =>
  props.pool.filter((p) => !winnerIds.value.has(p.id)),
)

function initSheep() {
  sheepStates.clear()
  for (const p of props.pool) {
    const avatar =
      avatarMap.value[p.avatarKey] || props.avatars[0] || {
        key: 'fuxi',
        char: '福',
        name: '福羊',
        c1: '#a3231f',
        c2: '#e8b45a',
      }
    const angle = Math.random() * Math.PI * 2
    const speed = 0.032 + Math.random() * 0.042
    sheepStates.set(p.id, {
      p,
      u: 0.08 + Math.random() * 0.84,
      v: 0.08 + Math.random() * 0.84,
      du: Math.cos(angle) * speed,
      dv: Math.sin(angle) * speed * 0.72,
      hop: Math.random() * Math.PI * 2,
      phase: Math.random() * 6,
      avatar,
    })
  }
}

function project(u: number, v: number) {
  const left = 80 + (340 - 80) * v
  const right = 1320 - (1320 - 1060) * v
  const y = 640 - (640 - 250) * v
  return { x: left + (right - left) * u, y, s: 1 - 0.45 * v }
}

function pointerFloor(e: PointerEvent) {
  const c = canvas.value
  if (!c) return { u: 0.5, v: 0.3 }
  const r = c.getBoundingClientRect()
  const x = ((e.clientX - r.left) / r.width) * W
  const y = ((e.clientY - r.top) / r.height) * H
  const v = Math.max(0, Math.min(1, (640 - y) / 390))
  const left = 80 + 260 * v
  const right = 1320 - 260 * v
  const u = Math.max(0, Math.min(1, (x - left) / (right - left)))
  return { u, v }
}

function startDrag(e: PointerEvent) {
  if (phase.value !== 'idle' || props.done) return
  dragging = true
  const p = pointerFloor(e)
  claw.u = p.u
  claw.v = p.v
  try {
    canvas.value?.setPointerCapture(e.pointerId)
  } catch {
    // synthetic pointer events have no active pointer to capture
  }
}

function moveDrag(e: PointerEvent) {
  if (!dragging) return
  const p = pointerFloor(e)
  claw.u = p.u
  claw.v = p.v
}

function endDrag() {
  dragging = false
}

function grab() {
  if (phase.value !== 'idle' || props.done) return
  const rem = [...sheepStates.values()].filter(
    (s) => !winnerIds.value.has(s.p.id) && s.p.id !== grabbedId.value,
  )
  if (!rem.length) return
  let best = rem[0]
  let bestD = Infinity
  for (const s of rem) {
    const d = Math.hypot(s.u - claw.u, (s.v - claw.v) * 1.2)
    if (d < bestD) {
      bestD = d
      best = s
    }
  }
  target.value = best.p
  targetUV.u = best.u
  targetUV.v = best.v
  claw.u = best.u
  claw.v = best.v
  phase.value = 'down'
  phaseStart = performance.now()
  whoosh()
}

function updateSheep(dt: number) {
  for (const s of sheepStates.values()) {
    if (winnerIds.value.has(s.p.id) || s.p.id === grabbedId.value) continue
    s.u += s.du * dt
    s.v += s.dv * dt
    if (s.u < 0.05) {
      s.u = 0.05
      s.du = Math.abs(s.du)
    } else if (s.u > 0.95) {
      s.u = 0.95
      s.du = -Math.abs(s.du)
    }
    if (s.v < 0.06) {
      s.v = 0.06
      s.dv = Math.abs(s.dv)
    } else if (s.v > 0.94) {
      s.v = 0.94
      s.dv = -Math.abs(s.dv)
    }
    s.phase += dt * 7
  }
}

function updatePhase(now: number) {
  if (phase.value === 'idle') return
  const t = now - phaseStart
  if (phase.value === 'down' && t > 520) {
    phase.value = 'grab'
    phaseStart = now
    thud()
    if (target.value) {
      grabbedId.value = target.value.id
      emit('grab', target.value.id)
    }
  } else if (phase.value === 'grab' && t > 260) {
    phase.value = 'up'
    phaseStart = now
  } else if (phase.value === 'up' && t > 540) {
    phase.value = 'reveal'
    phaseStart = now
    chime()
  } else if (phase.value === 'reveal' && t > 1600) {
    phase.value = 'idle'
    target.value = null
    grabbedId.value = null
  }
}

function roundRect(x: number, y: number, w: number, h: number, r: number) {
  if (!ctx) return
  ctx.beginPath()
  ctx.moveTo(x + r, y)
  ctx.arcTo(x + w, y, x + w, y + h, r)
  ctx.arcTo(x + w, y + h, x, y + h, r)
  ctx.arcTo(x, y + h, x, y, r)
  ctx.arcTo(x, y, x + w, y, r)
  ctx.closePath()
}

function drawCabinet() {
  if (!ctx) return
  const bg = ctx.createLinearGradient(0, 0, 0, H)
  bg.addColorStop(0, '#3a0b09')
  bg.addColorStop(1, '#170403')
  ctx.fillStyle = bg
  ctx.fillRect(0, 0, W, H)

  const wall = ctx.createLinearGradient(0, 60, 0, 300)
  wall.addColorStop(0, '#7c1512')
  wall.addColorStop(1, '#3d0a08')
  ctx.fillStyle = wall
  ctx.fillRect(60, 60, 1280, 230)

  ctx.fillStyle = 'rgba(124,21,18,.82)'
  ctx.beginPath()
  ctx.moveTo(60, 60)
  ctx.lineTo(340, 250)
  ctx.lineTo(80, 640)
  ctx.lineTo(60, 640)
  ctx.closePath()
  ctx.fill()
  ctx.beginPath()
  ctx.moveTo(1340, 60)
  ctx.lineTo(1060, 250)
  ctx.lineTo(1320, 640)
  ctx.lineTo(1340, 640)
  ctx.closePath()
  ctx.fill()

  // top sign
  ctx.fillStyle = '#8e1b17'
  roundRect(560, 76, 280, 48, 3)
  ctx.fill()
  ctx.strokeStyle = 'rgba(232,201,142,.85)'
  ctx.lineWidth = 1.5
  ctx.stroke()
  ctx.fillStyle = '#e8c98e'
  ctx.font = '700 24px "Noto Serif SC", serif'
  ctx.textAlign = 'center'
  ctx.fillText('幸运奖', 670, 108)
  ctx.font = '11px "Noto Sans SC", sans-serif'
  ctx.fillStyle = 'rgba(232,201,142,.75)'
  ctx.fillText('2027', 770, 104)
  ctx.textAlign = 'left'
}

function drawFloor() {
  if (!ctx) return
  const floor = ctx.createLinearGradient(0, 250, 0, 640)
  floor.addColorStop(0, '#4a0c0a')
  floor.addColorStop(0.6, '#330a08')
  floor.addColorStop(1, '#250706')
  ctx.fillStyle = floor
  ctx.beginPath()
  ctx.moveTo(340, 250)
  ctx.lineTo(1060, 250)
  ctx.lineTo(1320, 640)
  ctx.lineTo(80, 640)
  ctx.closePath()
  ctx.fill()

  ctx.strokeStyle = 'rgba(232,201,142,.1)'
  ctx.lineWidth = 1
  for (let i = 0; i <= 14; i++) {
    const u = i / 14
    const a = project(u, 0)
    const b = project(u, 1)
    ctx.beginPath()
    ctx.moveTo(a.x, a.y)
    ctx.lineTo(b.x, b.y)
    ctx.stroke()
  }
  for (let j = 0; j <= 7; j++) {
    const v = j / 7
    const a = project(0, v)
    const b = project(1, v)
    ctx.beginPath()
    ctx.moveTo(a.x, a.y)
    ctx.lineTo(b.x, b.y)
    ctx.stroke()
  }

  // back edge light
  const glow = ctx.createLinearGradient(0, 250, 0, 320)
  glow.addColorStop(0, 'rgba(232,201,142,.35)')
  glow.addColorStop(1, 'rgba(232,201,142,0)')
  ctx.fillStyle = glow
  ctx.fillRect(340, 250, 720, 70)

  // front gold edge
  ctx.strokeStyle = 'rgba(232,201,142,.5)'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.moveTo(80, 640)
  ctx.lineTo(1320, 640)
  ctx.stroke()
}

function drawSheep(
  x: number,
  y: number,
  scale: number,
  dir: number,
  hop: number,
  avatar: Avatar,
  alpha = 1,
) {
  if (!ctx) return
  const yy = y - hop

  ctx.save()
  ctx.globalAlpha = 0.3 * alpha
  ctx.fillStyle = '#000'
  ctx.beginPath()
  ctx.ellipse(x, y, 26 * scale, 6.5 * scale, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.restore()

  ctx.save()
  ctx.translate(x, yy)
  ctx.scale(scale * dir, scale)
  ctx.globalAlpha = alpha

  ctx.strokeStyle = '#3a2418'
  ctx.lineWidth = 3
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(-16, -12)
  ctx.lineTo(-18, 0)
  ctx.moveTo(-4, -12)
  ctx.lineTo(-4, 0)
  ctx.moveTo(8, -12)
  ctx.lineTo(8, 0)
  ctx.moveTo(18, -14)
  ctx.lineTo(20, 0)
  ctx.stroke()

  ctx.fillStyle = '#f7efdf'
  ctx.strokeStyle = '#c9963c'
  ctx.lineWidth = 1.5
  for (const [cx, cy, r] of [
    [-16, -36, 12],
    [0, -44, 14],
    [16, -36, 12],
  ] as const) {
    ctx.beginPath()
    ctx.arc(cx, cy, r, 0, Math.PI * 2)
    ctx.fill()
    ctx.stroke()
  }
  roundRect(-20, -44, 40, 18, 9)
  ctx.fill()
  ctx.stroke()

  // head
  ctx.fillStyle = '#f7efdf'
  ctx.beginPath()
  ctx.ellipse(30, -38, 11, 10, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()

  // ears
  ctx.fillStyle = avatar.c2
  ctx.strokeStyle = '#3a2418'
  ctx.lineWidth = 1.2
  ctx.beginPath()
  ctx.ellipse(20, -48, 7, 4, -0.45, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()
  ctx.beginPath()
  ctx.ellipse(40, -48, 7, 4, 0.45, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()

  // horns
  ctx.strokeStyle = '#c9963c'
  ctx.lineWidth = 3
  ctx.beginPath()
  ctx.moveTo(25, -47)
  ctx.bezierCurveTo(18, -58, 20, -64, 28, -63)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(36, -47)
  ctx.bezierCurveTo(43, -58, 41, -64, 33, -63)
  ctx.stroke()

  // eyes
  ctx.fillStyle = '#241a14'
  ctx.beginPath()
  ctx.arc(27, -38, 1.8, 0, Math.PI * 2)
  ctx.arc(35, -38, 1.8, 0, Math.PI * 2)
  ctx.fill()

  // saddle
  ctx.fillStyle = avatar.c1
  ctx.strokeStyle = '#c9963c'
  ctx.lineWidth = 1.4
  roundRect(-10, -40, 20, 15, 4)
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = '#fdf3e2'
  ctx.font = '700 9px "Noto Serif SC", serif'
  ctx.textAlign = 'center'
  ctx.save()
  ctx.scale(dir, 1)
  ctx.fillText(avatar.char || '羊', 0, -29)
  ctx.restore()
  ctx.textAlign = 'left'

  ctx.restore()
}

function drawSheepAll() {
  if (!ctx) return
  const list = [...sheepStates.values()]
    .filter(
      (s) => !winnerIds.value.has(s.p.id) && s.p.id !== grabbedId.value,
    )
    .sort((a, b) => b.v - a.v)
  for (const s of list) {
    const p = project(s.u, s.v)
    const hop = Math.abs(Math.sin(s.phase)) * 5 * p.s
    const dir = s.du < 0 ? -1 : 1
    drawSheep(p.x, p.y, p.s * 1.15, dir, hop, s.avatar)
  }
}

function drawClaw() {
  if (!ctx) return
  const pr = project(claw.u, claw.v)
  const now = performance.now()
  const t = Math.min(1, (now - phaseStart) / 520)
  let tipY = 170

  if (phase.value === 'down') {
    tipY = 170 + (pr.y - 40 - 170) * t
  } else if (phase.value === 'grab') {
    tipY = pr.y - 40
  } else if (phase.value === 'up' || phase.value === 'reveal') {
    tipY = 170
  }

  const x = pr.x
  ctx.strokeStyle = 'rgba(232,201,142,.85)'
  ctx.lineWidth = 3.5
  ctx.beginPath()
  ctx.moveTo(x, 104)
  ctx.lineTo(x, tipY - 46)
  ctx.stroke()

  // claw head
  const headY = tipY - 46
  ctx.fillStyle = '#e8c98e'
  ctx.strokeStyle = '#6f4512'
  ctx.lineWidth = 1.6
  ctx.beginPath()
  ctx.moveTo(x, headY - 16)
  ctx.lineTo(x + 20, headY)
  ctx.lineTo(x + 8, headY + 8)
  ctx.lineTo(x + 8, headY + 20)
  ctx.lineTo(x, headY + 30)
  ctx.lineTo(x - 8, headY + 20)
  ctx.lineTo(x - 8, headY + 8)
  ctx.lineTo(x - 20, headY)
  ctx.closePath()
  ctx.fill()
  ctx.stroke()

  // prongs
  ctx.strokeStyle = '#e8c98e'
  ctx.lineWidth = 5
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(x - 14, headY + 16)
  ctx.quadraticCurveTo(x - 30, headY + 40, x - 20, headY + 60)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(x + 14, headY + 16)
  ctx.quadraticCurveTo(x + 30, headY + 40, x + 20, headY + 60)
  ctx.stroke()

  if (
    target.value &&
    (phase.value === 'grab' || phase.value === 'up' || phase.value === 'reveal')
  ) {
    drawSheep(x, tipY + 44, 1.05, 1, 0, {
      ...(avatarMap.value[target.value.avatarKey] || props.avatars[0]),
    })
    if (phase.value === 'reveal') {
      ctx.save()
      ctx.fillStyle = '#fbf3e2'
      ctx.strokeStyle = '#c9963c'
      ctx.lineWidth = 1.4
      roundRect(x - 70, tipY - 20, 140, 40, 4)
      ctx.fill()
      ctx.stroke()
      ctx.fillStyle = '#9d211c'
      ctx.font = '700 22px "Noto Serif SC", serif'
      ctx.textAlign = 'center'
      ctx.fillText(target.value.lotteryName, x, tipY + 7)
      ctx.textAlign = 'left'
      ctx.restore()
    }
  }
}

function drawGlassAndFrame() {
  if (!ctx) return

  // front glass sheen
  const glass = ctx.createLinearGradient(0, 60, W, H)
  glass.addColorStop(0, 'rgba(255,255,255,.09)')
  glass.addColorStop(0.25, 'rgba(255,255,255,0)')
  glass.addColorStop(0.55, 'rgba(255,255,255,.035)')
  glass.addColorStop(0.8, 'rgba(255,255,255,0)')
  ctx.fillStyle = glass
  ctx.fillRect(60, 60, 1280, 590)

  ctx.strokeStyle = 'rgba(255,255,255,.08)'
  ctx.lineWidth = 1
  ctx.beginPath()
  ctx.moveTo(100, 80)
  ctx.lineTo(260, 620)
  ctx.stroke()

  // frame
  ctx.strokeStyle = '#c9963c'
  ctx.lineWidth = 4
  roundRect(58, 58, 1284, 594, 8)
  ctx.stroke()

  ctx.fillStyle = '#2a0908'
  ctx.fillRect(50, 652, 1300, 40)
  ctx.strokeStyle = 'rgba(201,150,60,.55)'
  ctx.lineWidth = 1.5
  ctx.beginPath()
  ctx.moveTo(50, 652)
  ctx.lineTo(1350, 652)
  ctx.stroke()
}

function draw() {
  if (!ctx) return
  ctx.clearRect(0, 0, W, H)
  drawCabinet()
  drawFloor()
  drawSheepAll()
  drawClaw()
  drawGlassAndFrame()
}

function loop(now: number) {
  const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
  last = now
  updateSheep(dt)
  updatePhase(now)
  draw()
  raf = requestAnimationFrame(loop)
}

onMounted(() => {
  const c = canvas.value
  if (!c) return
  c.width = W
  c.height = H
  ctx = c.getContext('2d')
  initSheep()
  last = performance.now()
  raf = requestAnimationFrame(loop)
})

watch(
  () => props.done,
  (done) => {
    if (done) {
      cancelAnimationFrame(raf)
      raf = 0
    }
  },
)

onBeforeUnmount(() => cancelAnimationFrame(raf))
</script>

<template>
  <div class="claw-game">
    <div v-if="done" class="final">
      <p class="eyebrow">幸运奖</p>
      <h2>10 位幸运羊</h2>
      <div class="final-grid">
        <div v-for="(w, i) in winners" :key="w.id" class="final-card">
          <span>{{ i + 1 }}</span>
          <b>{{ w.lotteryName }}</b>
        </div>
      </div>
    </div>

    <div v-else class="machine">
      <canvas
        ref="canvas"
        class="stage"
        @pointerdown.prevent="startDrag"
        @pointermove.prevent="moveDrag"
        @pointerup="endDrag"
        @pointerleave="endDrag"
      ></canvas>

      <aside class="side">
        <div class="count">
          <b>{{ winners.length }}</b><span>/ {{ prizeCount }}</span>
        </div>
        <p class="side-hint">拖动爪子，点“抓”</p>
        <button class="grab-btn" :disabled="phase !== 'idle'" @click="grab">抓</button>
        <p class="side-note">小羊在柜内跑动 · 抓住哪只算哪只</p>
        <div class="grabbed">
          <div v-for="(w, i) in winners" :key="w.id">
            <span>{{ i + 1 }}</span>
            <b>{{ w.lotteryName }}</b>
          </div>
          <p v-if="!winners.length" class="empty">还没抓到羊</p>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.claw-game {
  height: 100%;
  display: grid;
  place-items: center;
}

.machine {
  display: flex;
  align-items: stretch;
  gap: 24px;
}

.stage {
  display: block;
  width: 1400px;
  height: 700px;
  flex: none;
  border-radius: 8px;
  box-shadow: 0 30px 70px rgba(0, 0, 0, 0.45);
  cursor: grab;
  touch-action: none;
  user-select: none;
}

.stage:active {
  cursor: grabbing;
}

.side {
  width: 300px;
  flex: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 20px 18px;
  border: 1px solid rgba(201, 150, 60, 0.42);
  background: rgba(255, 239, 213, 0.05);
}

.count {
  display: flex;
  align-items: baseline;
  gap: 6px;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.count b {
  font-family: var(--serif);
  font-size: 76.8px;
  line-height: 1;
}

.count span {
  font-size: 19.2px;
  color: var(--muted);
}

.side-hint {
  margin: 0;
  font-size: 13.2px;
  letter-spacing: 0.1em;
  color: var(--muted);
  text-align: center;
}

.side-note {
  margin: 0;
  font-size: 12px;
  color: rgba(196, 174, 145, 0.65);
  text-align: center;
  line-height: 1.6;
}

.grab-btn {
  width: 116px;
  height: 116px;
  border-radius: 50%;
  border: 2px solid #e8c98e;
  background: radial-gradient(circle at 40% 32%, #d24b3f, #7c1512 70%);
  color: #fbf1dc;
  font-family: var(--serif);
  font-size: 45.6px;
  font-weight: 900;
  letter-spacing: 0.1em;
  box-shadow: 0 14px 30px rgba(0, 0, 0, 0.4);
  cursor: pointer;
}

.grab-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.grabbed {
  width: 100%;
  flex: 1;
  min-height: 0;
  overflow: auto;
  margin-top: 6px;
  border-top: 1px solid rgba(201, 150, 60, 0.2);
  padding-top: 8px;
}

.grabbed div {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding: 5px 0;
  border-bottom: 1px solid rgba(201, 150, 60, 0.12);
}

.grabbed span {
  font-family: var(--mono, monospace);
  font-size: 10.8px;
  color: var(--muted);
}

.grabbed b {
  font-family: var(--serif);
  font-size: 19.2px;
  letter-spacing: 0.06em;
  color: var(--gold-2);
}

.empty {
  margin: 10px 0;
  font-size: 13.2px;
  color: var(--muted);
  text-align: center;
}

.final {
  text-align: center;
}

.eyebrow {
  margin: 0;
  font-size: 14.4px;
  letter-spacing: 0.36em;
  color: var(--gold);
}

.final h2 {
  margin: 4px 0 22px;
  font-family: var(--serif);
  font-size: 62.4px;
  letter-spacing: 0.12em;
  color: #fbf1dc;
}

.final-grid {
  display: grid;
  grid-template-columns: repeat(5, 210px);
  gap: 14px;
}

.final-card {
  padding: 16px 12px;
  border: 1px solid rgba(235, 203, 134, 0.45);
  background: rgba(255, 239, 213, 0.07);
}

.final-card span {
  display: block;
  font-family: var(--mono, monospace);
  font-size: 12px;
  color: var(--muted);
}

.final-card b {
  display: block;
  margin-top: 2px;
  font-family: var(--serif);
  font-size: 33.6px;
  letter-spacing: 0.06em;
  color: var(--gold-2);
}
</style>
