<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { chime, scratch } from '../lib/sound'
import type { LotteryParticipant } from '../lib/types'

const props = defineProps<{
  winner: LotteryParticipant
  index: number
  done: boolean
}>()

const emit = defineEmits<{ (e: 'revealed', index: number): void }>()

const canvas = ref<HTMLCanvasElement | null>(null)
const revealed = ref(false)
let drawing = false
let last: { x: number; y: number } | null = null
let lastSound = 0
let lastCheck = 0
let ctx: CanvasRenderingContext2D | null = null

const W = 300
const H = 360

function drawFoil() {
  const c = canvas.value
  if (!c) return
  c.width = W
  c.height = H
  ctx = c.getContext('2d')
  if (!ctx) return
  const g = ctx.createLinearGradient(0, 0, W, H)
  g.addColorStop(0, '#8a5a1e')
  g.addColorStop(0.18, '#e8c98e')
  g.addColorStop(0.42, '#b8862f')
  g.addColorStop(0.66, '#f2d9a4')
  g.addColorStop(0.86, '#a9761f')
  g.addColorStop(1, '#d9b46c')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, W, H)

  // 金属拉丝
  ctx.globalAlpha = 0.18
  for (let i = 0; i < 90; i++) {
    ctx.strokeStyle = i % 2 ? '#fff3d6' : '#6f4512'
    ctx.lineWidth = Math.random() * 1.6 + 0.4
    const y = Math.random() * H
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.lineTo(W, y + (Math.random() * 30 - 15))
    ctx.stroke()
  }
  // 细闪
  for (let i = 0; i < 520; i++) {
    ctx.fillStyle = Math.random() > 0.5 ? 'rgba(255,246,220,.8)' : 'rgba(90,55,10,.55)'
    const r = Math.random() * 1.8 + 0.4
    ctx.beginPath()
    ctx.arc(Math.random() * W, Math.random() * H, r, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.globalAlpha = 1

  // 朱砂印与“刮开”
  ctx.strokeStyle = 'rgba(120,20,16,.55)'
  ctx.lineWidth = 3
  ctx.strokeRect(16, 16, W - 32, H - 32)
  ctx.fillStyle = 'rgba(120,20,16,.78)'
  ctx.font = '700 22px "Noto Serif SC", serif'
  ctx.textAlign = 'center'
  ctx.fillText(props.done ? '' : '刮开揭晓', W / 2, H / 2 - 6)
  ctx.font = '12px "Noto Sans SC", sans-serif'
  ctx.fillStyle = 'rgba(70,40,8,.65)'
  ctx.fillText('2027 · 二等奖', W / 2, H / 2 + 22)
  ctx.textAlign = 'left'
}

function pos(e: PointerEvent) {
  const c = canvas.value!
  const r = c.getBoundingClientRect()
  return {
    x: ((e.clientX - r.left) / r.width) * W,
    y: ((e.clientY - r.top) / r.height) * H,
  }
}

function erasePoint(p: { x: number; y: number }) {
  if (!ctx) return
  ctx.globalCompositeOperation = 'destination-out'
  ctx.fillStyle = 'rgba(0, 0, 0, 1)'
  ctx.lineWidth = 38
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.beginPath()
  ctx.arc(p.x, p.y, 19, 0, Math.PI * 2)
  ctx.fill()
}

function eraseLine(a: { x: number; y: number }, b: { x: number; y: number }) {
  if (!ctx) return
  ctx.globalCompositeOperation = 'destination-out'
  ctx.strokeStyle = 'rgba(0, 0, 0, 1)'
  ctx.lineWidth = 38
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(a.x, a.y)
  ctx.lineTo(b.x, b.y)
  ctx.stroke()
}

function down(e: PointerEvent) {
  if (revealed.value) return
  drawing = true
  last = pos(e)
  erasePoint(last)
  try {
    canvas.value?.setPointerCapture(e.pointerId)
  } catch {
    // synthetic pointer events have no active pointer to capture
  }
}

function move(e: PointerEvent) {
  if (!drawing || revealed.value) return
  const p = pos(e)
  if (last) eraseLine(last, p)
  last = p
  const now = performance.now()
  if (now - lastSound > 80) {
    lastSound = now
    scratch()
  }
  check(now)
}

function up() {
  drawing = false
  check(performance.now(), true)
}

function check(now: number, force = false) {
  if (revealed.value || !ctx) return
  if (!force && now - lastCheck < 120) return
  lastCheck = now
  if (!ctx) return
  const data = ctx.getImageData(0, 0, W, H).data
  let total = 0
  let clear = 0
  for (let y = 0; y < H; y += 26) {
    for (let x = 0; x < W; x += 26) {
      total++
      if (data[(y * W + x) * 4 + 3] < 40) clear++
    }
  }
  if (clear / total > 0.6) reveal()
}

function reveal() {
  if (revealed.value) return
  revealed.value = true
  emit('revealed', props.index)
  chime()
}

onMounted(() => {
  if (props.done) {
    revealed.value = true
    return
  }
  drawFoil()
})
</script>

<template>
  <div class="scratch-card" :class="{ done: revealed }">
    <div class="card-face">
      <p class="prize">二等奖</p>
      <div class="rule"></div>
      <p class="name">{{ winner.lotteryName }}</p>
      <p v-if="winner.item" class="item">{{ winner.item }}</p>
      <div class="rule"></div>
      <p class="year">2027 · 丁未羊年</p>
    </div>

    <canvas
      v-show="!revealed"
      ref="canvas"
      class="foil"
      @pointerdown.prevent="down"
      @pointermove.prevent="move"
      @pointerup.prevent="up"
      @pointerleave="up"
    ></canvas>

    <div v-if="revealed" class="stamp">已揭晓</div>
  </div>
</template>

<style scoped>
.scratch-card {
  position: relative;
  width: 300px;
  height: 360px;
  flex: none;
  border: 1px solid rgba(201, 150, 60, 0.85);
  background: #f7efdf;
  box-shadow: 0 20px 46px rgba(0, 0, 0, 0.35);
}

.card-face {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 14px;
  color: var(--ink);
}

.prize {
  margin: 0;
  font-family: var(--serif);
  font-size: 18px;
  letter-spacing: 0.28em;
  color: var(--red);
}

.rule {
  width: 110px;
  height: 1px;
  background: linear-gradient(90deg, transparent, #b8862f, transparent);
}

.name {
  margin: 0;
  font-family: var(--serif);
  font-size: 43.2px;
  font-weight: 900;
  letter-spacing: 0.05em;
  line-height: 1.1;
  color: var(--red);
}

.item {
  margin: 0;
  max-width: 260px;
  font-size: 18px;
  line-height: 1.35;
  letter-spacing: 0.02em;
  color: #8a5a1e;
  text-align: center;
}

.year {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.2em;
  color: #8a5a1e;
}

.foil {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
  cursor: crosshair;
  touch-action: none;
  transition: opacity 0.5s ease;
}

.stamp {
  position: absolute;
  right: 16px;
  top: 16px;
  padding: 4px 9px;
  background: var(--red);
  color: var(--paper);
  font-family: var(--serif);
  font-size: 14.4px;
  letter-spacing: 0.12em;
  transform: rotate(4deg);
}
</style>
