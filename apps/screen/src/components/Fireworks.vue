<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const canvas = ref<HTMLCanvasElement | null>(null)
const W = 1920
const H = 1080

type Particle = {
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
let lastBurst = 0
let particles: Particle[] = []
const COLORS = ['#f7efdf', '#e8c98e', '#c9963c', '#d24b3f', '#f2d9a4', '#ebcb86']

function burst(x: number, y: number) {
  const count = 72 + Math.floor(Math.random() * 50)
  const color = COLORS[Math.floor(Math.random() * COLORS.length)]
  for (let i = 0; i < count; i++) {
    const angle = Math.random() * Math.PI * 2
    const speed = 1.4 + Math.random() * 5.8
    particles.push({
      x,
      y,
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed,
      life: 0,
      max: 55 + Math.random() * 55,
      color,
      size: 1.4 + Math.random() * 2.4,
    })
  }
}

function loop(now: number) {
  if (!ctx) return
  ctx.clearRect(0, 0, W, H)
  if (now - lastBurst > 430) {
    lastBurst = now
    burst(W * (0.12 + Math.random() * 0.76), H * (0.1 + Math.random() * 0.42))
  }

  ctx.globalCompositeOperation = 'lighter'
  particles = particles.filter((p) => p.life < p.max)
  for (const p of particles) {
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
  raf = requestAnimationFrame(loop)
}

onMounted(() => {
  const c = canvas.value
  if (!c) return
  c.width = W
  c.height = H
  ctx = c.getContext('2d')
  if (!ctx) return
  burst(W * 0.5, H * 0.32)
  burst(W * 0.26, H * 0.2)
  burst(W * 0.74, H * 0.24)
  lastBurst = performance.now()
  raf = requestAnimationFrame(loop)
})

onBeforeUnmount(() => cancelAnimationFrame(raf))
</script>

<template>
  <canvas ref="canvas" class="fireworks" aria-hidden="true"></canvas>
</template>

<style scoped>
.fireworks {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
</style>
