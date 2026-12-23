<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ScratchCard from './ScratchCard.vue'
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
const revealed = ref<Set<number>>(new Set())
let finished = false

watch(
  () => props.done,
  (done) => {
    if (done) revealed.value = new Set(props.winners.map((_, i) => i))
  },
  { immediate: true },
)

function onRevealed(index: number) {
  if (revealed.value.has(index)) return
  const next = new Set(revealed.value)
  next.add(index)
  revealed.value = next
  const winner = props.winners[index]
  if (winner) emit('celebrate', winner)
}

const allRevealed = computed(
  () => props.done || revealed.value.size >= props.winners.length,
)

watch(allRevealed, (value) => {
  if (value && !props.done && !finished && props.winners.length) {
    finished = true
    emit('finished')
  }
})
</script>

<template>
  <div class="scratch-game">
    <div class="cards">
      <ScratchCard
        v-for="(w, i) in winners"
        :key="w.id"
        :winner="w"
        :index="i"
        :done="done"
        @revealed="onRevealed"
      />
    </div>
    <p class="scratch-hint">
      {{ allRevealed ? '本轮揭晓完成' : `主持人用鼠标 / 触摸屏刮开涂层 · ${winners.length} 张` }}
    </p>
  </div>
</template>

<style scoped>
.scratch-game {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 20px;
}

.cards {
  display: grid;
  grid-template-columns: repeat(4, 300px);
  gap: 16px 18px;
  justify-content: center;
}

.scratch-hint {
  margin: 0;
  font-size: 15.6px;
  letter-spacing: 0.14em;
  color: var(--muted);
}
</style>
