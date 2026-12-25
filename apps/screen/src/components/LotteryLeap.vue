<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { chime, whoosh } from '../lib/sound'
import type { Avatar, LotteryParticipant } from '../lib/types'

const props = defineProps<{
  pool: LotteryParticipant[]
  winners: LotteryParticipant[]
  done: boolean
  prizeCount: number
  avatars: Avatar[]
}>()

const emit = defineEmits<{ (e: 'leap'): void }>()

const canvas = ref<HTMLCanvasElement | null>(null)
const leapWinner = ref<LotteryParticipant | null>(null)
const leapActive = ref(false)
const bannerName = ref('')
const bannerItem = ref('幸运奖')
const boardEl = ref<HTMLElement | null>(null)

const W = 1500
const H = 720

type Star = { x: number; y: number; r: number; a: number; tw: number }
type Spark = {
  x: number
  y: number
  vx: number
  vy: number
  life: number
  max: number
  color: string
  size: number
}

let ctx: CanvasRenderingContext2D | null = null
let raf = 0
let leapStart = 0
let bannerUntil = 0
let stars: Star[] = []
const sparks: Spark[] = []
let burstAt = 0

const avatarMap = computed(() =>
  Object.fromEntries(props.avatars.map((a) => [a.key, a])),
)
const winnerIds = computed(() => new Set(props.winners.map((w) => w.id)))
const remaining = computed(() =>
  props.pool.filter((p) => !winnerIds.value.has(p.id)),
)
const canLeap = computed(
  () => !props.done && !leapActive.value && remaining.value.length > 0,
)

watch(
  () => props.winners.length,
  (n, prev) => {
    if (n > prev) {
      const winner = props.winners[n - 1]
      if (winner) startLeap(winner)
      nextTick(() => {
        const el = boardEl.value
        if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
      })
    }
  },
)

function startLeap(winner: LotteryParticipant) {
  leapWinner.value = winner
  leapActive.value = true
  leapStart = performance.now()
  bannerName.value = winner.lotteryName
  bannerItem.value = winner.item || '幸运奖'
  bannerUntil = performance.now() + 2800
  whoosh()
  window.setTimeout(chime, 760)
}

function burst(x: number, y: number, count = 90) {
  const colors = ['#f7efdf', '#e8c98e', '#c9963c', '#d24b3f', '#f2d9a4']
  for (let i = 0; i < count; i++) {
    const angle = Math.random() * Math.PI * 2
    const speed = 1.2 + Math.random() * 5.4
    sparks.push({
      x,
      y,
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed,
      life: 0,
      max: 55 + Math.random() * 55,
      color: colors[Math.floor(Math.random() * colors.length)],
      size: 1.2 + Math.random() * 2.2,
    })
  }
}

function drawSky() {
  if (!ctx) return
  const sky = ctx.createLinearGradient(0, 0, 0, H)
  sky.addColorStop(0, '#4c0d0b')
  sky.addColorStop(0.55, '#a01b16')
  sky.addColorStop(1, '#4c0d0b')
  ctx.fillStyle = sky
  ctx.fillRect(0, 0, W, H)

  for (const s of stars) {
    ctx.globalAlpha = s.a * (0.65 + 0.35 * Math.sin(performance.now() * 0.001 * s.tw + s.x))
    ctx.fillStyle = '#f7efdf'
    ctx.beginPath()
    ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.globalAlpha = 1

  // moon
  const moon = ctx.createRadialGradient(1230, 118, 8, 1230, 118, 92)
  moon.addColorStop(0, 'rgba(247,239,223,.95)')
  moon.addColorStop(0.35, 'rgba(235,203,134,.55)')
  moon.addColorStop(1, 'rgba(235,203,134,0)')
  ctx.fillStyle = moon
  ctx.beginPath()
  ctx.arc(1230, 118, 92, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = '#fbf3e2'
  ctx.beginPath()
  ctx.arc(1230, 118, 34, 0, Math.PI * 2)
  ctx.fill()

  // cloud bands
  for (let i = 0; i < 5; i++) {
    const y = 250 + i * 72
    const alpha = 0.05 + i * 0.015
    ctx.fillStyle = `rgba(235,203,134,${alpha})`
    ctx.beginPath()
    ctx.ellipse(750, y, 700 - i * 60, 34 + i * 8, 0, 0, Math.PI * 2)
    ctx.fill()
  }
}

function drawGate() {
  if (!ctx) return
  const gold = '#c9963c'
  const goldLight = '#e8c98e'
  const red = '#8e1b17'

  // pillars
  for (const x of [780, 1080]) {
    const pillar = ctx.createLinearGradient(x - 26, 0, x + 26, 0)
    pillar.addColorStop(0, '#5b2c0c')
    pillar.addColorStop(0.4, gold)
    pillar.addColorStop(0.62, goldLight)
    pillar.addColorStop(1, '#5b2c0c')
    ctx.fillStyle = pillar
    ctx.fillRect(x - 26, 230, 52, 330)
    ctx.fillStyle = red
    ctx.fillRect(x - 32, 550, 64, 22)
    ctx.fillRect(x - 34, 226, 68, 18)
  }

  // top beam
  const beam = ctx.createLinearGradient(0, 198, 0, 262)
  beam.addColorStop(0, goldLight)
  beam.addColorStop(0.5, gold)
  beam.addColorStop(1, '#6f4512')
  ctx.fillStyle = beam
  ctx.fillRect(744, 198, 392, 64)
  ctx.fillStyle = red
  ctx.fillRect(744, 198, 392, 10)

  // plaque
  ctx.fillStyle = '#8f1713'
  ctx.strokeStyle = goldLight
  ctx.lineWidth = 2
  ctx.fillRect(872, 210, 136, 42)
  ctx.strokeRect(872, 210, 136, 42)
  ctx.fillStyle = goldLight
  ctx.font = '700 26px "Noto Serif SC", serif'
  ctx.textAlign = 'center'
  ctx.fillText('羊 门', 940, 241)
  ctx.textAlign = 'left'

  // sheep horns on top of the gate
  ctx.strokeStyle = '#e8c98e'
  ctx.lineWidth = 5
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(742, 200)
  ctx.bezierCurveTo(712, 176, 716, 148, 740, 154)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(1138, 200)
  ctx.bezierCurveTo(1168, 176, 1164, 148, 1140, 154)
  ctx.stroke()

  // hanging lanterns
  for (const x of [768, 1112]) {
    ctx.strokeStyle = 'rgba(235,203,134,.55)'
    ctx.beginPath()
    ctx.moveTo(x, 262)
    ctx.lineTo(x, 296)
    ctx.stroke()
    ctx.fillStyle = red
    ctx.beginPath()
    ctx.ellipse(x, 312, 12, 16, 0, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = gold
    ctx.beginPath()
    ctx.ellipse(x, 312, 12, 16, 0, 0, Math.PI * 2)
    ctx.stroke()
  }

  // cloud base
  ctx.fillStyle = 'rgba(235,203,134,.08)'
  ctx.beginPath()
  ctx.ellipse(940, 572, 470, 46, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = 'rgba(235,203,134,.06)'
  ctx.beginPath()
  ctx.ellipse(940, 584, 360, 34, 0, 0, Math.PI * 2)
  ctx.fill()
}

function drawSheep(
  x: number,
  y: number,
  s: number,
  avatar: Avatar,
  golden = false,
  alpha = 1,
) {
  if (!ctx) return
  ctx.save()
  ctx.globalAlpha = 0.3 * alpha
  ctx.fillStyle = '#000'
  ctx.beginPath()
  ctx.ellipse(x, y, 20 * s, 5 * s, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.restore()

  ctx.save()
  ctx.translate(x, y)
  ctx.scale(s, s)
  ctx.globalAlpha = alpha

  ctx.strokeStyle = golden ? '#6f4512' : '#3a2418'
  ctx.lineWidth = 3
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(-14, -10)
  ctx.lineTo(-16, 0)
  ctx.moveTo(-4, -10)
  ctx.lineTo(-4, 0)
  ctx.moveTo(8, -10)
  ctx.lineTo(8, 0)
  ctx.moveTo(18, -12)
  ctx.lineTo(20, 0)
  ctx.stroke()

  ctx.fillStyle = golden ? '#f7e3b0' : '#f7efdf'
  ctx.strokeStyle = golden ? '#e8c98e' : '#c9963c'
  ctx.lineWidth = 1.4
  for (const [cx, cy, r] of [
    [-14, -34, 11],
    [0, -42, 13],
    [14, -34, 11],
  ] as const) {
    ctx.beginPath()
    ctx.arc(cx, cy, r, 0, Math.PI * 2)
    ctx.fill()
    ctx.stroke()
  }
  ctx.beginPath()
  ctx.roundRect(-18, -42, 36, 17, 8)
  ctx.fill()
  ctx.stroke()

  ctx.fillStyle = golden ? '#f7e3b0' : '#f7efdf'
  ctx.beginPath()
  ctx.ellipse(28, -36, 10, 9, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()

  ctx.fillStyle = avatar.c2
  ctx.strokeStyle = '#3a2418'
  ctx.lineWidth = 1.1
  ctx.beginPath()
  ctx.ellipse(19, -45, 6, 3.5, -0.45, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()
  ctx.beginPath()
  ctx.ellipse(37, -45, 6, 3.5, 0.45, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()

  ctx.strokeStyle = golden ? '#e8c98e' : '#c9963c'
  ctx.lineWidth = 2.6
  ctx.beginPath()
  ctx.moveTo(24, -44)
  ctx.bezierCurveTo(17, -55, 19, -60, 26, -59)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(34, -44)
  ctx.bezierCurveTo(41, -55, 39, -60, 32, -59)
  ctx.stroke()

  ctx.fillStyle = '#241a14'
  ctx.beginPath()
  ctx.arc(26, -35, 1.6, 0, Math.PI * 2)
  ctx.arc(33, -35, 1.6, 0, Math.PI * 2)
  ctx.fill()

  ctx.fillStyle = golden ? '#9d211c' : avatar.c1
  ctx.strokeStyle = gold()
  ctx.lineWidth = 1.2
  ctx.beginPath()
  ctx.roundRect(-9, -37, 18, 13, 3)
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = '#fdf3e2'
  ctx.font = '700 8px "Noto Serif SC", serif'
  ctx.textAlign = 'center'
  ctx.fillText(avatar.char || '羊', 0, -27)
  ctx.textAlign = 'left'

  ctx.restore()
}

function gold() {
  return '#c9963c'
}

function drawHerd() {
  if (!ctx) return

  // meadow cloud
  const meadow = ctx.createLinearGradient(0, 560, 0, 700)
  meadow.addColorStop(0, 'rgba(235,203,134,.1)')
  meadow.addColorStop(1, 'rgba(235,203,134,.02)')
  ctx.fillStyle = meadow
  ctx.beginPath()
  ctx.ellipse(340, 636, 300, 74, 0, 0, Math.PI * 2)
  ctx.fill()

  const herd = remaining.value
  const cols = 8
  herd.forEach((p, i) => {
    const col = i % cols
    const row = Math.floor(i / cols)
    const x = 100 + col * 66 + (row % 2) * 14
    const y = 596 + row * 40
    const bob = Math.sin(performance.now() * 0.002 + i) * 2
    const avatar = avatarMap.value[p.avatarKey] || props.avatars[0]
    if (avatar) drawSheep(x, y + bob, 0.52, avatar, false, 0.9)
  })

  ctx.fillStyle = 'rgba(235,203,134,.6)'
  ctx.font = '12px "Noto Sans SC", sans-serif'
  ctx.textAlign = 'center'
  ctx.fillText('羊群 · 还有 ' + herd.length + ' 只', 340, 700)
  ctx.textAlign = 'left'
}

function leapPoint(t: number) {
  const p0 = { x: 380, y: 600 }
  const p1 = { x: 780, y: 90 }
  const p2 = { x: 1260, y: 360 }
  const u = 1 - t
  return {
    x: u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
    y: u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
  }
}

function drawLeap() {
  if (!ctx || !leapWinner.value || !leapActive.value) return
  const t = Math.min(1, (performance.now() - leapStart) / 2400)
  const pt = leapPoint(t)
  const avatar = avatarMap.value[leapWinner.value.avatarKey] || props.avatars[0]
  if (!avatar) return

  // trail
  for (let i = 1; i <= 14; i++) {
    const tt = Math.max(0, t - i * 0.022)
    const q = leapPoint(tt)
    ctx.globalAlpha = 0.32 * (1 - i / 14)
    ctx.fillStyle = '#e8c98e'
    ctx.beginPath()
    ctx.arc(q.x, q.y, 4 - i * 0.2, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.globalAlpha = 1

  drawSheep(pt.x, pt.y, 0.92, avatar, true)

  // name follows the sheep
  ctx.save()
  ctx.fillStyle = '#fbf3e2'
  ctx.strokeStyle = '#c9963c'
  ctx.lineWidth = 1.2
  ctx.beginPath()
  ctx.roundRect(pt.x - 54, pt.y - 88, 108, 32, 4)
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = '#9d211c'
  ctx.font = '700 18px "Noto Serif SC", serif'
  ctx.textAlign = 'center'
  ctx.fillText(leapWinner.value.lotteryName, pt.x, pt.y - 66)
  ctx.textAlign = 'left'
  ctx.restore()

  if (t > 0.45 && performance.now() - burstAt > 400) {
    burstAt = performance.now()
    burst(pt.x, pt.y - 20, 70)
  }
}

function drawSparks() {
  if (!ctx) return
  ctx.globalCompositeOperation = 'lighter'
  for (const p of sparks) {
    p.life += 1
    p.x += p.vx
    p.y += p.vy
    p.vy += 0.045
    p.vx *= 0.988
    p.vy *= 0.988
    ctx.globalAlpha = Math.max(0, 1 - p.life / p.max)
    ctx.fillStyle = p.color
    ctx.beginPath()
    ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.globalAlpha = 1
  ctx.globalCompositeOperation = 'source-over'
  if (sparks.length > 900) sparks.splice(0, sparks.length - 900)
}

function drawBanner() {
  if (!ctx || performance.now() > bannerUntil) return
  const text = `恭喜 ${bannerName.value} 中了 ${bannerItem.value}`
  ctx.save()
  ctx.font = '700 34px "Noto Serif SC", serif'
  const width = ctx.measureText(text).width + 70
  ctx.fillStyle = 'rgba(251,243,226,.95)'
  ctx.strokeStyle = '#c9963c'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.roundRect(W / 2 - width / 2, 26, width, 58, 6)
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = '#9d211c'
  ctx.textAlign = 'center'
  ctx.fillText(text, W / 2, 64)
  ctx.textAlign = 'left'
  ctx.restore()
}

function drawFinal() {
  if (!ctx || !props.done) return
  ctx.fillStyle = 'rgba(20,3,2,.55)'
  ctx.fillRect(0, 0, W, H)
  ctx.fillStyle = '#e8c98e'
  ctx.font = '700 76px "Noto Serif SC", serif'
  ctx.textAlign = 'center'
  ctx.fillText('金榜题名', W / 2, 300)
  ctx.font = '22px "Noto Serif SC", serif'
  ctx.fillStyle = 'rgba(247,239,223,.8)'
  ctx.fillText('祥羊献瑞 · 羊气冲天', W / 2, 344)
  ctx.textAlign = 'left'

  if (performance.now() - burstAt > 650) {
    burstAt = performance.now()
    burst(W * (0.2 + Math.random() * 0.6), H * (0.12 + Math.random() * 0.3), 60)
  }
}

function draw() {
  if (!ctx) return
  ctx.clearRect(0, 0, W, H)
  drawSky()
  drawGate()
  drawHerd()
  drawLeap()
  drawSparks()
  drawBanner()
  drawFinal()
}

function loop(now: number) {
  if (leapActive.value && now - leapStart > 2400) {
    leapActive.value = false
    leapWinner.value = null
  }
  draw()
  raf = requestAnimationFrame(loop)
}

onMounted(() => {
  const c = canvas.value
  if (!c) return
  c.width = W
  c.height = H
  ctx = c.getContext('2d')
  stars = Array.from({ length: 90 }, () => ({
    x: Math.random() * W,
    y: Math.random() * 360,
    r: 0.6 + Math.random() * 1.4,
    a: 0.3 + Math.random() * 0.6,
    tw: 0.5 + Math.random() * 1.5,
  }))
  raf = requestAnimationFrame(loop)
})

onBeforeUnmount(() => cancelAnimationFrame(raf))
</script>

<template>
  <div class="leap-game">
    <div class="machine">
      <canvas ref="canvas" class="stage"></canvas>

      <aside class="scroll-panel">
        <p class="eyebrow">幸运奖</p>
        <h2>金榜</h2>
        <p class="count">{{ winners.length }} / {{ prizeCount }}</p>

        <div ref="boardEl" class="board">
          <div
            v-for="i in prizeCount"
            :key="i"
            class="slot"
            :class="{ on: winners[i - 1] }"
          >
            <span>{{ String(i).padStart(2, '0') }}</span>
            <b v-if="winners[i - 1]">{{ winners[i - 1].lotteryName }}</b>
            <em v-else>待跃羊门</em>
          </div>
        </div>

        <button
          v-if="!done"
          class="leap-btn"
          :disabled="!canLeap"
          @click="emit('leap')"
        >
          {{ leapActive ? '跃羊门中…' : '放 羊' }}
        </button>
        <p v-else class="final-note">金榜题名 · 羊气冲天</p>
        <p class="hint">点“放羊”，下一只祥羊跃过羊门</p>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.leap-game {
  height: 100%;
  display: grid;
  place-items: center;
}

.machine {
  display: flex;
  align-items: stretch;
  gap: 24px;
  height: 720px;
  max-height: 100%;
}

.stage {
  display: block;
  width: 1500px;
  height: 720px;
  flex: none;
  border-radius: 8px;
  box-shadow: 0 30px 70px rgba(0, 0, 0, 0.45);
}

.scroll-panel {
  width: 310px;
  flex: none;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 18px 16px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background: linear-gradient(180deg, rgba(255, 239, 213, 0.07), rgba(255, 239, 213, 0.02));
}

.eyebrow {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.scroll-panel h2 {
  margin: 0;
  font-family: var(--serif);
  font-size: 36px;
  letter-spacing: 0.2em;
  color: var(--gold-2);
}

.count {
  margin: 0;
  font-family: var(--serif);
  font-size: 18px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.board {
  width: 100%;
  flex: 1;
  min-height: 0;
  overflow: auto;
  margin-top: 6px;
  border-top: 1px solid rgba(201, 150, 60, 0.25);
}

.slot {
  display: grid;
  grid-template-columns: 26px minmax(0, 1fr);
  align-items: baseline;
  gap: 8px;
  padding: 6px 2px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.12);
  opacity: 0.45;
}

.slot.on {
  opacity: 1;
}

.slot span {
  font-family: var(--mono, monospace);
  font-size: 10.8px;
  color: var(--muted);
}

.slot b {
  font-family: var(--serif);
  font-size: 20.4px;
  letter-spacing: 0.06em;
  color: var(--gold-2);
}

.slot em {
  grid-column: 2;
  font-style: normal;
  font-size: 12px;
  color: var(--muted);
}

.leap-btn {
  width: 100%;
  padding: 12px;
  border: 1px solid #7c1512;
  background: radial-gradient(circle at 50% 30%, #b12b24, #7c1512);
  color: #fbf1dc;
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.3em;
  cursor: pointer;
  box-shadow: 0 12px 26px rgba(0, 0, 0, 0.35);
}

.leap-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.final-note {
  margin: 8px 0;
  font-family: var(--serif);
  font-size: 16.8px;
  letter-spacing: 0.12em;
  color: var(--gold-2);
}

.hint {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.04em;
  color: var(--muted);
  text-align: center;
}
</style>
