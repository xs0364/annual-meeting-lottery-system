<script setup lang="ts">
import { computed } from 'vue'
import LotteryConnect from './LotteryConnect.vue'
import LotteryEggs from './LotteryEggs.vue'
import LotteryLeap from './LotteryLeap.vue'
import LotteryLetters from './LotteryLetters.vue'
import LotteryRace from './LotteryRace.vue'
import LotterySunshine from './LotterySunshine.vue'
import LotteryReels from './LotteryReels.vue'
import LotteryScratch from './LotteryScratch.vue'
import LotterySheep from './LotterySheep.vue'
import type {
  Avatar,
  ChargeDone,
  ChargeState,
  CheerMsg,
  LotteryParticipant,
  LotteryState,
} from '../lib/types'

const props = defineProps<{
  lottery: LotteryState | null
  avatars: Avatar[]
  charge: ChargeState | null
  chargeDoneSeq: number
  chargeDone: ChargeDone | null
  cheer?: CheerMsg | null
  doorDone?: boolean
}>()

defineEmits<{
  (e: 'finished', pairs?: { participantId: number; item: string }[]): void
  (e: 'reveal', winner: LotteryParticipant): void
  (e: 'celebrate', winner: LotteryParticipant): void
  (e: 'celebrateMany', payload: { winners: LotteryParticipant[]; prizeName: string }): void
  (e: 'spark', winner: LotteryParticipant): void
  (e: 'leap'): void
  (e: 'charge', payload: { no: number; total: number; final: boolean }): void
  (e: 'letter', payload: { letter: string; no: number; total: number }): void
  (e: 'slam'): void
  (e: 'door'): void
}>()

const prize = computed(() => props.lottery?.prize ?? null)
const done = computed(() => props.lottery?.status === 'done')
const methodLabel = computed(() => {
  return (
    {
      letters: '字母逐个亮',
      connect: '先连线后开盒',
      scratch: '仿真刮刮卡',
      reels: '双列滚动',
      eggs: '敲羊蛋',
      sheep: '小羊送礼',
      race: '小羊赛跑',
      sunshine: '阳光普照',
      claw: '祥羊跃羊门',
    } as Record<string, string>
  )[prize.value?.method ?? ''] || ''
})
const firstWinner = computed(() => props.lottery?.currentWinners?.[0])
const connectItems = computed(() => {
  const out: string[] = []
  for (const it of prize.value?.items || []) {
    for (let k = 0; k < it.qty; k++) out.push(it.name)
  }
  return out
})
</script>

<template>
  <div class="lottery-scene">
    <div v-if="!lottery || lottery.status === 'idle' || !prize" class="idle">
      <p class="idle-eyebrow">2027 · 丁未羊年 · 年会抽奖</p>
      <h2>等待主持人开启抽奖</h2>
      <div class="prize-row">
        <div v-for="p in lottery?.prizes || []" :key="p.key" class="prize-chip">
          <b>{{ p.name }}</b>
          <span>{{ p.count }} 位</span>
          <em v-if="p.done">已抽完</em>
        </div>
      </div>
    </div>

    <template v-else>
      <header class="lottery-head">
        <div>
          <p class="eyebrow">2027 · 丁未羊年 · 年会抽奖</p>
          <h1>
            {{ prize.name }}
            <span v-if="prize.key === 'special' && doorDone" class="prize-dji">大疆 Osmo Pocket 4</span>
          </h1>
        </div>
        <div class="meta">
          <span class="method">{{ methodLabel }}</span>
          <b>{{ prize.count }} 位</b>
          <span v-if="done" class="done">本轮完成</span>
        </div>
      </header>

      <div class="lottery-body">
        <LotteryLetters
          v-if="prize.method === 'letters' && firstWinner"
          :winner="firstWinner"
          :pool-names="lottery.poolNames || []"
          :done="done"
          :avatars="avatars"
          :prize-name="prize.name"
          :charge="charge"
          :charge-done-seq="chargeDoneSeq"
          :charge-done="chargeDone"
          :door-done="doorDone"
          @finished="$emit('finished')"
          @charge="$emit('charge', $event)"
          @letter="$emit('letter', $event)"
          @slam="$emit('slam')"
          @reveal="$emit('reveal', $event)"
          @door="$emit('door')"
        />
        <LotteryConnect
          v-else-if="prize.method === 'connect'"
          :winners="lottery.currentWinners"
          :items="connectItems"
          :done="done"
          :avatars="avatars"
          :prize-name="prize.name"
          @finished="$emit('finished', $event)"
          @celebrate="$emit('celebrate', $event)"
        />
        <LotteryReels
          v-else-if="prize.method === 'reels'"
          :winners="lottery.currentWinners"
          :pool="lottery.pool || []"
          :remaining-items="lottery.remainingItems || []"
          :all-items="connectItems"
          :done="done"
          :prize-count="prize.count"
          @finished="$emit('finished')"
          @spark="$emit('spark', $event)"
        />
        <LotteryScratch
          v-else-if="prize.method === 'scratch'"
          :winners="lottery.currentWinners"
          :done="done"
          :prize-count="prize.count"
          @finished="$emit('finished')"
          @celebrate="$emit('celebrate', $event)"
        />
        <LotteryRace
          v-else-if="prize.method === 'race'"
          :race="lottery.thirdRace || null"
          :winners="lottery.currentWinners"
          :done="done"
          :prize-count="prize.count"
          :avatars="avatars"
          :cheer="cheer || null"
          @finished="$emit('finished')"
          @reveal="$emit('reveal', $event)"
        />
        <LotterySheep
          v-else-if="prize.method === 'sheep'"
          :winners="lottery.currentWinners"
          :done="done"
          :prize-count="prize.count"
          :avatars="avatars"
          @finished="$emit('finished')"
          @celebrate="$emit('celebrate', $event)"
          @celebrate-many="$emit('celebrateMany', $event)"
        />
        <LotteryEggs
          v-else-if="prize.method === 'eggs'"
          :winners="lottery.currentWinners"
          :done="done"
          :prize-count="prize.count"
          @finished="$emit('finished')"
          @celebrate="$emit('celebrate', $event)"
        />
        <LotterySunshine
          v-else-if="prize.method === 'sunshine'"
          :winners="lottery.currentWinners"
          :done="done"
          :prize-count="prize.count"
          :avatars="avatars"
          :hosts="lottery.hosts || null"
          @finished="$emit('finished')"
          @reveal="$emit('reveal', $event)"
        />
        <LotteryLeap
          v-else-if="prize.method === 'claw'"
          :pool="lottery.pool || []"
          :winners="lottery.currentWinners"
          :done="done"
          :prize-count="prize.count"
          :avatars="avatars"
          @leap="$emit('leap')"
        />
      </div>
    </template>
  </div>
</template>

<style scoped>
.lottery-scene {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.idle {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 18px;
}

.idle-eyebrow {
  margin: 0;
  font-size: 14.4px;
  letter-spacing: 0.34em;
  color: var(--gold);
}

.idle h2 {
  margin: 0;
  font-family: var(--serif);
  font-size: 55.2px;
  letter-spacing: 0.14em;
  color: #fbf1dc;
}

.prize-row {
  display: flex;
  gap: 14px;
  margin-top: 10px;
}

.prize-chip {
  min-width: 170px;
  padding: 14px 18px;
  border: 1px solid rgba(201, 150, 60, 0.35);
  background: rgba(255, 239, 213, 0.05);
  text-align: center;
}

.prize-chip b {
  display: block;
  font-family: var(--serif);
  font-size: 26.4px;
  letter-spacing: 0.08em;
  color: var(--gold-2);
}

.prize-chip span {
  display: block;
  margin-top: 2px;
  font-size: 13.2px;
  color: var(--muted);
}

.prize-chip em {
  display: block;
  margin-top: 4px;
  font-style: normal;
  font-size: 12px;
  color: var(--gold);
}

.lottery-head {
  flex: none;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  padding-bottom: 10px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.3);
}

.eyebrow {
  margin: 0 0 2px;
  font-size: 12px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.lottery-head h1 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 18px;
  font-family: var(--serif);
  font-size: 55.2px;
  letter-spacing: 0.14em;
  line-height: 1.1;
  color: #fbf1dc;
}

.prize-dji {
  padding: 4px 14px;
  border: 1px solid rgba(255, 226, 166, 0.55);
  border-radius: 8px;
  background: linear-gradient(180deg, rgba(255, 233, 179, 0.18), rgba(120, 20, 16, 0.4));
  font-family: var(--serif);
  font-size: 24px;
  font-weight: 700;
  letter-spacing: 0.1em;
  line-height: 1.2;
  color: #ffe2a6;
  white-space: nowrap;
  box-shadow: inset 0 0 14px rgba(255, 214, 130, 0.12);
}

.meta {
  display: flex;
  align-items: center;
  gap: 16px;
  padding-bottom: 5px;
}

.method {
  padding: 4px 10px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  font-size: 13.2px;
  letter-spacing: 0.1em;
  color: var(--gold-2);
}

.meta b {
  font-family: var(--serif);
  font-size: 26.4px;
  color: var(--gold-2);
}

.done {
  font-size: 13.2px;
  letter-spacing: 0.12em;
  color: #9fc27f;
}

.lottery-body {
  flex: 1;
  min-height: 0;
  padding-top: 10px;
}
</style>
