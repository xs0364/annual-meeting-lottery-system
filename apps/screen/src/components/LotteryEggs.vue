<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { chime, crack, thud } from '../lib/sound'
import type { LotteryParticipant } from '../lib/types'

const props = defineProps<{
  winners: LotteryParticipant[]
  done: boolean
  prizeCount: number
}>()

const emit = defineEmits<{
  (e: 'finished'): void
  (e: 'celebrate', winner: LotteryParticipant): void
}>()
let finished = false

const hits = ref<number[]>([])
const broken = ref<boolean[]>([])
const shaking = ref<boolean[]>([])

function resetState() {
  const n = props.winners.length
  hits.value = Array(n).fill(0)
  broken.value = Array(n).fill(props.done)
  shaking.value = Array(n).fill(false)
}

onMounted(resetState)
watch(() => props.done, (done) => {
  if (done) broken.value = props.winners.map(() => true)
})

const allBroken = computed(
  () => props.done || (broken.value.length > 0 && broken.value.every(Boolean)),
)

watch(allBroken, (value) => {
  if (value && !props.done && !finished && props.winners.length) {
    finished = true
    emit('finished')
  }
})

function hit(index: number) {
  if (broken.value[index]) return
  hits.value[index] = (hits.value[index] || 0) + 1
  thud()
  shaking.value[index] = true
  window.setTimeout(() => {
    shaking.value[index] = false
  }, 280)
  if (hits.value[index] >= 3) {
    broken.value[index] = true
    crack()
    const winner = props.winners[index]
    if (winner) emit('celebrate', winner)
    window.setTimeout(chime, 260)
  }
}
</script>

<template>
  <div class="eggs-game">
    <div class="eggs">
      <div
        v-for="(w, i) in winners"
        :key="w.id"
        class="egg-slot"
        :class="{ broken: broken[i], shaking: shaking[i] }"
        @click="hit(i)"
      >
        <svg v-if="!broken[i]" class="egg-art" viewBox="0 0 140 180" aria-hidden="true">
          <defs>
            <linearGradient :id="'eggGrad' + i" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#f6dfa8" />
              <stop offset="0.38" stop-color="#d9b46c" />
              <stop offset="0.7" stop-color="#b8862f" />
              <stop offset="1" stop-color="#8a5a1e" />
            </linearGradient>
          </defs>

          <ellipse cx="70" cy="166" rx="50" ry="9" fill="rgba(30,6,5,.35)" />

          <!-- 羊角 -->
          <path d="M48 31 C33 13 41 3 52 9" fill="none" stroke="#e8c98e" stroke-width="6" stroke-linecap="round" />
          <path d="M92 31 C107 13 99 3 88 9" fill="none" stroke="#e8c98e" stroke-width="6" stroke-linecap="round" />
          <!-- 羊耳 -->
          <ellipse cx="36" cy="54" rx="12" ry="6" fill="#c9963c" stroke="#6f4512" stroke-width="1.5" transform="rotate(-28 36 54)" />
          <ellipse cx="104" cy="54" rx="12" ry="6" fill="#c9963c" stroke="#6f4512" stroke-width="1.5" transform="rotate(28 104 54)" />

          <!-- 蛋身 -->
          <path
            d="M70 12 C104 12 120 70 120 112 C120 148 98 166 70 166 C42 166 20 148 20 112 C20 70 36 12 70 12Z"
            :fill="'url(#eggGrad' + i + ')'"
            stroke="#f2d9a4"
            stroke-width="2"
          />

          <!-- 祥云暗纹 -->
          <path d="M36 128 q10 -9 20 0 q10 -9 20 0" fill="none" stroke="rgba(255,244,214,.28)" stroke-width="2" />
          <path d="M56 142 q10 -9 20 0 q10 -9 20 0" fill="none" stroke="rgba(255,244,214,.22)" stroke-width="2" />

          <!-- 羊字金印 -->
          <rect x="52" y="88" width="36" height="36" rx="2" fill="#a3231f" stroke="#f2d9a4" stroke-width="1.6" />
          <text x="70" y="114" text-anchor="middle" font-size="28" font-family="'Noto Serif SC', serif" font-weight="700" fill="#f7efdf">羊</text>

          <!-- 朱砂缎带 -->
          <path d="M22 148 Q70 170 118 148" fill="none" stroke="#8e1b17" stroke-width="7" stroke-linecap="round" />

          <!-- 裂纹 -->
          <g v-if="(hits[i] || 0) >= 1" stroke="rgba(52,24,8,.75)" stroke-width="2.4" fill="none" stroke-linecap="round">
            <path d="M52 34 l10 18 l-8 14" />
          </g>
          <g v-if="(hits[i] || 0) >= 2" stroke="rgba(52,24,8,.8)" stroke-width="2.6" fill="none" stroke-linecap="round">
            <path d="M86 40 l-12 22 l10 16" />
            <path d="M34 78 l16 8 l-6 16" />
          </g>
        </svg>

        <div v-if="broken[i]" class="name-slip">
          <span>三等奖</span>
          <b>{{ w.lotteryName }}</b>
          <em v-if="w.item">{{ w.item }}</em>
        </div>

        <div v-if="broken[i]" class="shards" aria-hidden="true">
          <i v-for="n in 6" :key="n" :style="{ '--n': n }"></i>
        </div>
      </div>
    </div>
    <p class="eggs-hint">
      {{ allBroken ? '本轮揭晓完成' : `主持人点击羊蛋，三下敲破 · 共 ${winners.length} 枚` }}
    </p>
  </div>
</template>

<style scoped>
.eggs-game {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
}

.eggs {
  display: flex;
  flex-wrap: wrap;
  align-content: center;
  justify-content: center;
  gap: 8px 10px;
  width: 1118px;
}

.egg-slot {
  position: relative;
  width: 176px;
  height: 160px;
  display: grid;
  place-items: center;
  cursor: pointer;
  user-select: none;
  touch-action: manipulation;
}

.egg-art {
  width: 94px;
  height: 121px;
  filter: drop-shadow(0 10px 14px rgba(0, 0, 0, 0.32));
  transition: transform 0.2s ease;
}

.egg-slot.shaking .egg-art {
  animation: egg-shake 0.28s ease-in-out;
}

@keyframes egg-shake {
  0%,
  100% {
    transform: translateX(0) rotate(0);
  }
  25% {
    transform: translateX(-7px) rotate(-2deg);
  }
  75% {
    transform: translateX(7px) rotate(2deg);
  }
}

.egg-slot.broken {
  cursor: default;
}

.name-slip {
  width: 166px;
  padding: 8px 4px;
  border: 1px solid rgba(201, 150, 60, 0.9);
  background: linear-gradient(170deg, #fbf3e2, #f1e3c8);
  box-shadow: 0 20px 44px rgba(0, 0, 0, 0.35);
  text-align: center;
  animation: slip-in 0.45s cubic-bezier(0.22, 1.4, 0.36, 1);
}

@keyframes slip-in {
  from {
    transform: scale(0.7) rotate(-3deg);
    opacity: 0;
  }
  to {
    transform: scale(1) rotate(0);
    opacity: 1;
  }
}

.name-slip span {
  display: block;
  font-family: var(--serif);
  font-size: 12px;
  letter-spacing: 0.24em;
  color: #8a5a1e;
}

.name-slip b {
  display: block;
  margin-top: 2px;
  font-family: var(--serif);
  font-size: 28.8px;
  line-height: 1.15;
  letter-spacing: 0.02em;
  color: var(--red);
  white-space: nowrap;
}

.name-slip em {
  display: block;
  margin-top: 3px;
  font-style: normal;
  font-size: 12px;
  line-height: 1.3;
  color: #8a5a1e;
  overflow-wrap: anywhere;
}

.shards {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.shards i {
  position: absolute;
  left: 50%;
  top: 45%;
  width: 0;
  height: 0;
  border-left: 10px solid transparent;
  border-right: 10px solid transparent;
  border-top: 18px solid #d9b46c;
  transform: rotate(calc(var(--n) * 60deg)) translateY(-10px);
  animation: shard 0.7s ease-out forwards;
  animation-delay: calc(var(--n) * 18ms);
}

@keyframes shard {
  to {
    transform: rotate(calc(var(--n) * 60deg)) translateY(-170px) rotate(220deg);
    opacity: 0;
  }
}

.eggs-hint {
  margin: 0;
  font-size: 15.6px;
  letter-spacing: 0.14em;
  color: var(--muted);
}
</style>
