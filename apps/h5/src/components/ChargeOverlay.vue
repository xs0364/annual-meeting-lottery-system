<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { sendCharge, store } from '../lib/store'

const pending = ref(0)
const hitKey = ref(0)
const doneUntil = ref(0)
const nowTick = ref(Date.now())
const pressed = ref(false)

let flushTimer = 0
let tickTimer = 0
let pressTimer = 0

const charge = computed(() => store.charge)
const done = computed(() => store.chargeDone)
const doneActive = computed(() => nowTick.value < doneUntil.value)
const visible = computed(() => !!charge.value?.open || doneActive.value)
const doneMode = computed(() => !charge.value?.open && doneActive.value)

const tappedLetter = computed(() => {
  const d = done.value
  const l = store.letter
  if (!d || !l || l.no !== d.no) return null
  return l
})

const shownTaps = computed(() => (charge.value?.taps ?? 0) + pending.value)
const pct = computed(() => {
  const target = charge.value?.target || 0
  if (!target) return 0
  return Math.min(100, Math.round((shownTaps.value / target) * 100))
})

watch(
  () => store.chargeDone,
  (d) => {
    if (!d) return
    pending.value = 0
    doneUntil.value = Date.now() + 3000
    nowTick.value = Date.now()
    vibrate(d.final ? [40, 60, 120] : [24, 40, 60])
  },
)

watch(
  () => store.letter,
  (l) => {
    if (l && doneActive.value) {
      doneUntil.value = Math.max(doneUntil.value, Date.now() + 2200)
      vibrate(30)
    }
  },
)

function vibrate(pattern: number | number[]) {
  try {
    ;(navigator as Navigator & { vibrate?: (p: number | number[]) => boolean }).vibrate?.(pattern)
  } catch {
    // ignore
  }
}

function hit() {
  if (!charge.value?.open) return
  pending.value += 1
  hitKey.value += 1
  pressed.value = true
  window.clearTimeout(pressTimer)
  pressTimer = window.setTimeout(() => {
    pressed.value = false
  }, 90)
  vibrate(7)
}

function flush() {
  if (pending.value > 0) {
    const n = Math.min(20, pending.value)
    pending.value -= n
    sendCharge(n)
  }
}

onMounted(() => {
  flushTimer = window.setInterval(flush, 110)
  tickTimer = window.setInterval(() => {
    nowTick.value = Date.now()
  }, 200)
})

onBeforeUnmount(() => {
  flush()
  window.clearInterval(flushTimer)
  window.clearInterval(tickTimer)
  window.clearTimeout(pressTimer)
})
</script>

<template>
  <Transition name="charge-drop">
    <div
      v-if="visible"
      class="charge-overlay"
      :class="{ final: charge?.final, done: doneMode }"
    >
      <div class="charge-halo"></div>

      <div class="charge-card">
        <template v-if="!doneMode">
          <p class="eyebrow">2027 · 丁未羊年 · 特等奖</p>
          <h2>全场蓄力</h2>
          <p class="sub">全场同力 · 一起震出一个字</p>

          <button
            class="drum"
            :class="{ pressed }"
            type="button"
            @pointerdown.prevent="hit"
            @contextmenu.prevent
          >
            <span :key="'ring' + hitKey" class="drum-ring"></span>
            <span class="drum-face">
              <span class="drum-seal">羊</span>
              <span class="drum-word">敲</span>
            </span>
          </button>

          <div class="gauge">
            <i :style="{ width: pct + '%' }"></i>
          </div>
          <div class="meta">
            <span>羊气 {{ shownTaps }} / {{ charge?.target || 0 }}</span>
            <span>{{ charge?.people || 0 }} 人正在敲</span>
          </div>
          <p class="tip">每一下都算数，把字震出来</p>
        </template>

        <template v-else>
          <p class="eyebrow">字 落</p>
          <div class="letter-big">{{ tappedLetter?.letter || '✦' }}</div>
          <h2>{{ tappedLetter ? '字 落' : '看向大屏' }}</h2>
          <p class="sub">看看谁还留在羊群里</p>
        </template>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.charge-overlay {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background:
    radial-gradient(600px 500px at 50% 38%, rgba(160, 34, 24, 0.35), transparent 70%),
    rgba(60, 10, 8, 0.95);
  overflow: hidden;
}

.charge-halo {
  position: absolute;
  width: 620px;
  height: 620px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(243, 215, 154, 0.16), transparent 64%);
  animation: halo 2.6s ease-in-out infinite;
  pointer-events: none;
}

.charge-overlay.final .charge-halo {
  background: radial-gradient(circle, rgba(255, 118, 88, 0.22), transparent 64%);
  animation-duration: 1.4s;
}

@keyframes halo {
  50% {
    transform: scale(1.12);
    opacity: 0.75;
  }
}

.charge-card {
  position: relative;
  width: 100%;
  max-width: 380px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.eyebrow {
  margin: 0;
  font-size: 10px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.charge-card h2 {
  margin: 6px 0 0;
  font-family: var(--serif);
  font-size: 34px;
  letter-spacing: 0.1em;
  color: #fbf1dc;
}

.charge-overlay.final .charge-card h2 {
  color: #ffd6bd;
}

.sub {
  margin: 4px 0 0;
  font-size: 12px;
  letter-spacing: 0.14em;
  color: var(--muted);
}

.drum {
  position: relative;
  width: min(64vw, 260px);
  aspect-ratio: 1;
  display: grid;
  place-items: center;
  margin: 26px 0 24px;
  border: 3px solid rgba(235, 203, 134, 0.7);
  border-radius: 50%;
  background:
    repeating-conic-gradient(
      from 0deg,
      rgba(235, 203, 134, 0.55) 0deg 3deg,
      transparent 3deg 45deg
    ),
    radial-gradient(circle at 50% 42%, #a3241d, #4c0b08 74%);
  box-shadow:
    0 0 0 8px rgba(76, 11, 8, 0.85),
    0 0 0 9px rgba(201, 150, 60, 0.4),
    0 26px 60px rgba(0, 0, 0, 0.55),
    inset 0 0 42px rgba(0, 0, 0, 0.5);
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  -webkit-tap-highlight-color: transparent;
  transition: transform 0.07s ease;
}

.drum.pressed {
  transform: scale(0.94);
}

.drum-face {
  width: 72%;
  height: 72%;
  display: grid;
  place-items: center;
  border: 2px solid rgba(201, 150, 60, 0.75);
  border-radius: 50%;
  background:
    radial-gradient(circle at 50% 36%, #f8ecd2, #e2c99b 78%);
  box-shadow: inset 0 0 28px rgba(140, 78, 22, 0.35);
  color: var(--red);
}

.drum-seal {
  font-family: var(--serif);
  font-size: 64px;
  font-weight: 900;
  line-height: 1;
  transform: rotate(-4deg);
}

.drum-word {
  position: absolute;
  bottom: 22%;
  font-size: 12px;
  letter-spacing: 0.3em;
  color: #a9761f;
}

.drum-ring {
  position: absolute;
  inset: -10px;
  border: 2px solid rgba(255, 240, 200, 0.75);
  border-radius: 50%;
  animation: drum-ring 0.5s ease-out forwards;
  pointer-events: none;
}

@keyframes drum-ring {
  from {
    transform: scale(0.92);
    opacity: 0.95;
  }
  to {
    transform: scale(1.16);
    opacity: 0;
  }
}

.gauge {
  width: 100%;
  height: 12px;
  overflow: hidden;
  border: 1px solid rgba(201, 150, 60, 0.45);
  border-radius: 6px;
  background: rgba(255, 239, 213, 0.07);
}

.gauge i {
  display: block;
  height: 100%;
  border-radius: 6px;
  background: linear-gradient(90deg, #a9761f, #f3d79a 66%, #fff3cf);
  box-shadow: 0 0 18px rgba(243, 215, 154, 0.65);
  transition: width 0.16s linear;
}

.meta {
  width: 100%;
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: rgba(235, 203, 134, 0.7);
  font-variant-numeric: tabular-nums;
}

.tip {
  margin: 12px 0 0;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: rgba(196, 174, 145, 0.6);
}

.letter-big {
  margin: 18px 0 6px;
  font-family: var(--serif);
  font-size: 150px;
  font-weight: 900;
  line-height: 1;
  color: #fbe3ac;
  text-shadow: 0 0 60px rgba(243, 215, 154, 0.55);
  animation: letter-in 0.5s cubic-bezier(0.15, 1.5, 0.4, 1);
}

@keyframes letter-in {
  from {
    transform: scale(2);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

.charge-drop-enter-active,
.charge-drop-leave-active {
  transition: opacity 0.28s ease;
}

.charge-drop-enter-from,
.charge-drop-leave-to {
  opacity: 0;
}

.charge-drop-enter-active .charge-card {
  animation: card-in 0.4s cubic-bezier(0.2, 1.4, 0.4, 1);
}

@keyframes card-in {
  from {
    transform: translateY(18px) scale(0.96);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}
</style>
