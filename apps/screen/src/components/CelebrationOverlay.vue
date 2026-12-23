<script setup lang="ts">
import { computed } from 'vue'
import Fireworks from './Fireworks.vue'
import type { LotteryParticipant } from '../lib/types'

const props = defineProps<{
  winners: LotteryParticipant[]
  prizeName: string
}>()

defineEmits<{ (e: 'close'): void }>()

const multi = computed(() => props.winners.length > 1)
const namesText = computed(() => props.winners.map((w) => w.lotteryName).join(' · '))
</script>

<template>
  <div class="celebration" @click="$emit('close')">
    <Fireworks />
    <div class="celebration-card">
      <span class="seal">喜</span>
      <p class="congrats">恭 喜</p>
      <h2 :class="{ multi }">{{ namesText }}</h2>
      <p class="prize">中了 {{ prizeName }}</p>
      <p class="hint">点击继续</p>
    </div>
  </div>
</template>

<style scoped>
.celebration {
  position: absolute;
  inset: 0;
  z-index: 20;
  display: grid;
  place-items: center;
  overflow: hidden;
  background:
    radial-gradient(900px 500px at 50% 42%, rgba(201, 150, 60, 0.2), transparent 70%),
    rgba(16, 3, 2, 0.82);
  cursor: pointer;
  animation: fade-in 0.25s ease-out;
}

@keyframes fade-in {
  from {
    opacity: 0;
  }
}

.celebration-card {
  position: relative;
  z-index: 2;
  min-width: 640px;
  padding: 34px 80px 26px;
  border: 1px solid rgba(235, 203, 134, 0.9);
  background: linear-gradient(170deg, #fbf3e2, #f1e3c8);
  box-shadow: 0 30px 90px rgba(0, 0, 0, 0.55);
  text-align: center;
  animation: card-in 0.5s cubic-bezier(0.22, 1.4, 0.36, 1);
}

@keyframes card-in {
  from {
    transform: scale(0.7) translateY(20px);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

.seal {
  position: absolute;
  left: 26px;
  top: 24px;
  width: 58px;
  height: 58px;
  display: grid;
  place-items: center;
  background: var(--red);
  color: var(--paper);
  font-family: var(--serif);
  font-size: 43.2px;
  font-weight: 900;
  transform: rotate(-6deg);
  box-shadow: inset 0 0 0 1px rgba(247, 239, 223, 0.3);
}

.congrats {
  margin: 0;
  font-family: var(--serif);
  font-size: 24px;
  letter-spacing: 0.5em;
  color: #a9761f;
}

.celebration-card h2 {
  margin: 4px 0 2px;
  font-family: var(--serif);
  font-size: 124.8px;
  line-height: 1.05;
  letter-spacing: 0.08em;
  color: var(--red);
}

.celebration-card h2.multi {
  font-size: 74.4px;
  letter-spacing: 0.04em;
}

.prize {
  margin: 4px 0 0;
  font-family: var(--serif);
  font-size: 33.6px;
  letter-spacing: 0.16em;
  color: #6f4512;
}

.hint {
  margin: 20px 0 0;
  font-size: 13.2px;
  letter-spacing: 0.2em;
  color: #a58c6b;
}
</style>
