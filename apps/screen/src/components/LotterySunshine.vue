<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import SheepIcon from './SheepIcon.vue'
import { chime, tick } from '../lib/sound'
import type { Avatar, LotteryParticipant, ThirdHost } from '../lib/types'

const props = defineProps<{
  winners: LotteryParticipant[]
  done: boolean
  prizeCount: number
  avatars: Avatar[]
  hosts: Record<string, ThirdHost> | null
}>()

const emit = defineEmits<{
  (e: 'finished'): void
  (e: 'reveal', winner: LotteryParticipant): void
}>()

type HostWho = 'host' | 'presenter'
type Line = { who: HostWho; text: string }

// 主持人与颁奖嘉宾对没中奖同事的安慰与祝福（自动气泡播放）
const LINES: Line[] = [
  { who: 'presenter', text: '恭喜二等奖、一等奖、三等奖、特等奖的所有得主！没中奖的同学也别灰心～' },
  {
    who: 'host',
    text: '对！我们也同样给大家准备了一份精美礼物——天气这么热，我们送上羽博冰感手持制冷风扇！',
  },
  { who: 'presenter', text: '祝大家羊年快乐，事业有成、步步高升！' },
  { who: 'host', text: '剩下的每一位小羊都有份，请看大屏阳光普照名单！' },
]

type Phase = 'speech' | 'reveal' | 'finished'
const phase = ref<Phase>('speech')
const speaker = ref<HostWho | null>(null)
const speechText = ref('')
const speechKey = ref(0)
const shown = ref(0)

let speechTimer = 0
let disposed = false
let emitted = false
const timers: number[] = []

const total = computed(() => props.winners.length || props.prizeCount)
const prizeName = computed(() => props.winners[0]?.item || '羽博冰感手持制冷风扇')

function avatarOf(key: string): Avatar | undefined {
  return props.avatars.find((a) => a.key === key)
}
function hostAvatar(who: HostWho): Avatar | undefined {
  return avatarOf(props.hosts?.[who]?.avatarKey || '')
}
function hostName(who: HostWho): string {
  return props.hosts?.[who]?.lotteryName || (who === 'host' ? 'HOST' : 'GUEST')
}

function speechMs(text: string) {
  return Math.min(7800, Math.max(3800, 3600 + text.length * 80))
}
function showSpeech(who: HostWho, text: string) {
  window.clearTimeout(speechTimer)
  speaker.value = who
  speechText.value = text
  speechKey.value += 1
  speechTimer = window.setTimeout(() => {
    if (speaker.value === who && speechText.value === text) {
      speaker.value = null
      speechText.value = ''
    }
  }, speechMs(text))
}
function clearSpeech() {
  window.clearTimeout(speechTimer)
  speaker.value = null
  speechText.value = ''
}
function sleep(ms: number) {
  return new Promise<void>((resolve) => {
    const t = window.setTimeout(resolve, ms)
    timers.push(t)
  })
}

function revealAll() {
  shown.value = props.winners.length
  phase.value = 'finished'
}

async function playReveal() {
  phase.value = 'reveal'
  const n = props.winners.length
  const batch = 3
  for (let i = 0; i < n; i += batch) {
    if (disposed) return
    shown.value = Math.min(n, i + batch)
    // 这一批卡片在大屏揭晓后，逐位通知后端只给对应中奖者本人手机推全屏中奖页
    for (let k = i; k < Math.min(n, i + batch); k++) {
      const w = props.winners[k]
      if (w) emit('reveal', w)
    }
    chime()
    await sleep(230)
  }
  if (disposed) return
  await sleep(1200)
  if (disposed) return
  phase.value = 'finished'
  if (!emitted && !props.done) {
    emitted = true
    emit('finished')
  }
}

async function playSpeech() {
  phase.value = 'speech'
  shown.value = 0
  for (const line of LINES) {
    if (disposed) return
    const dur = speechMs(line.text)
    showSpeech(line.who, line.text, dur + 700)
    await sleep(dur)
  }
  if (disposed) return
  clearSpeech()
  tick()
  await playReveal()
}

onMounted(() => {
  if (props.done || !props.winners.length) {
    revealAll()
    emitted = true
    return
  }
  nextTick(() => {
    void playSpeech()
  })
})

watch(
  () => props.winners.length,
  (n) => {
    if (disposed || props.done) return
    if (n > 0 && phase.value === 'speech' && shown.value === 0 && !timers.length) {
      nextTick(() => {
        if (!disposed) void playSpeech()
      })
    }
  },
)

watch(
  () => props.done,
  (d) => {
    if (!d) return
    disposed = true
    for (const t of timers) window.clearTimeout(t)
    clearSpeech()
    revealAll()
  },
)

onBeforeUnmount(() => {
  disposed = true
  window.clearTimeout(speechTimer)
  for (const t of timers) window.clearTimeout(t)
})
</script>

<template>
  <div class="sun-game">
    <div class="sun-top">
      <div class="hosts">
        <div class="host" :class="{ talking: speaker === 'host' }">
          <div class="host-face"><SheepIcon :avatar="hostAvatar('host')" :size="54" /></div>
          <div class="host-id">
            <b>{{ hostName('host') }}</b>
            <span>主持人</span>
          </div>
        </div>
        <div class="host" :class="{ talking: speaker === 'presenter' }">
          <div class="host-face"><SheepIcon :avatar="hostAvatar('presenter')" :size="54" /></div>
          <div class="host-id">
            <b>{{ hostName('presenter') }}</b>
            <span>赛事颁奖人</span>
          </div>
        </div>
        <div v-if="speaker && speechText" class="host-bubble" :class="speaker">
          <span class="host-bubble-who">{{ speaker === 'host' ? '主持人' : '赛事颁奖人' }}</span>
          <p>{{ speechText }}</p>
        </div>
      </div>
      <p class="disclaimer">阳光普照 · 没中奖的同事人人有份</p>
    </div>

    <div class="sun-body">
      <div class="sun-head">
        <div>
          <p class="eyebrow">幸运奖 · 阳光普照</p>
          <h2>未中奖的同事 · 每人一份 <em>{{ prizeName }}</em></h2>
        </div>
        <div class="sun-count">
          已发放 <b>{{ shown }}</b> / {{ total }} 份
        </div>
      </div>
      <div class="sun-grid">
        <div
          v-for="(w, i) in winners"
          :key="w.id"
          class="sun-card"
          :class="{ on: i < shown, fresh: i === shown - 1 }"
        >
          <div class="sun-face"><SheepIcon :avatar="avatarOf(w.avatarKey)" :size="46" /></div>
          <div class="sun-text">
            <b>{{ w.lotteryName }}</b>
            <em>{{ w.nickname }}<template v-if="w.dept"> · {{ w.dept }}</template></em>
          </div>
          <span class="sun-gift">{{ prizeName }} ×1</span>
        </div>
        <p v-if="!winners.length" class="sun-empty">暂无待发放名单</p>
      </div>
      <div class="sun-foot">
        <span class="foot-tag">幸运奖 · 阳光普照 · 人人有份</span>
        <b class="foot-prize">{{ prizeName }}</b>
        <span class="foot-bless">祝全体同事羊年快乐 · 事业有成 · 步步高升</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sun-game {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 2px 6px 0;
  min-height: 0;
}

.sun-top {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 2px 8px;
  min-height: 64px;
}

.hosts {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
  flex: 1;
}

.host {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
  padding: 4px 10px 4px 4px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background: rgba(255, 239, 213, 0.06);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.host.talking {
  border-color: #fff0c8;
  box-shadow: 0 0 22px rgba(255, 214, 130, 0.5);
}

.host-face {
  filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.35));
}

.host-id {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
}

.host-id b {
  font-family: var(--serif);
  font-size: 24px;
  letter-spacing: 0.06em;
  color: var(--gold-2);
}

.host-id span {
  font-size: 12px;
  letter-spacing: 0.14em;
  color: var(--muted);
}

.host-bubble {
  position: relative;
  margin-left: 8px;
  max-width: 1080px;
  padding: 9px 18px;
  border-radius: 14px;
  animation: host-bubble-in 0.25s cubic-bezier(0.22, 1.4, 0.36, 1);
}

.host-bubble::after {
  content: '';
  position: absolute;
  left: -8px;
  top: 50%;
  width: 14px;
  height: 14px;
  transform: translateY(-50%) rotate(45deg);
}

.host-bubble.host {
  background: linear-gradient(170deg, #fff6dc, #f1d99f);
  color: #6f110e;
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.35);
}

.host-bubble.host::after {
  background: #fff6dc;
}

.host-bubble.presenter {
  background: linear-gradient(170deg, #ffe9e6, #f6c9c2);
  color: #7a1410;
  border: 1px solid rgba(255, 240, 200, 0.9);
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.35);
}

.host-bubble.presenter::after {
  background: #ffe9e6;
}

.host-bubble-who {
  display: block;
  margin-bottom: 1px;
  font-size: 12px;
  letter-spacing: 0.2em;
  color: #a9761f;
}

.host-bubble p {
  margin: 0;
  font-family: var(--serif);
  font-size: 24px;
  line-height: 1.4;
  letter-spacing: 0.02em;
}

@keyframes host-bubble-in {
  from {
    opacity: 0;
    transform: translateX(-8px) scale(0.94);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.bubble-enter-active,
.bubble-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.bubble-enter-from,
.bubble-leave-to {
  opacity: 0;
  transform: translateX(-8px) scale(0.94);
}

.disclaimer {
  flex: none;
  margin: 0;
  font-size: 14.4px;
  letter-spacing: 0.12em;
  color: rgba(255, 239, 213, 0.72);
  white-space: nowrap;
}

.sun-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 14px 22px 12px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background:
    radial-gradient(900px 320px at 50% 10%, rgba(255, 224, 150, 0.12), transparent 72%),
    linear-gradient(180deg, rgba(255, 239, 213, 0.06), rgba(255, 239, 213, 0.02));
}

.sun-head {
  flex: none;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.28);
}

.eyebrow {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.sun-head h2 {
  margin: 2px 0 0;
  font-family: var(--serif);
  font-size: 33.6px;
  letter-spacing: 0.1em;
  color: #fbf1dc;
}

.sun-head h2 em {
  font-style: normal;
  color: var(--gold-2);
}

.sun-count {
  font-size: 14.4px;
  letter-spacing: 0.08em;
  color: var(--muted);
  white-space: nowrap;
}

.sun-count b {
  font-family: var(--serif);
  font-size: 36px;
  color: var(--gold-2);
  margin: 0 3px;
}

.sun-grid {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px 12px;
  align-content: start;
  margin-top: 12px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: rgba(201, 150, 60, 0.5) transparent;
  padding-right: 4px;
}

.sun-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 10px 8px 8px;
  border: 1px solid rgba(201, 150, 60, 0.28);
  background: rgba(30, 6, 5, 0.28);
  opacity: 0.22;
  transition: opacity 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
}

.sun-card.on {
  opacity: 1;
  border-color: rgba(243, 215, 154, 0.75);
  background: linear-gradient(180deg, rgba(255, 239, 213, 0.12), rgba(255, 239, 213, 0.03));
}

.sun-card.fresh {
  animation: card-pop 0.5s cubic-bezier(0.22, 1.5, 0.36, 1);
}

@keyframes card-pop {
  0% {
    transform: scale(1.14);
    box-shadow: 0 0 30px rgba(255, 214, 130, 0.85);
  }
  100% {
    transform: scale(1);
    box-shadow: none;
  }
}

.sun-face {
  filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.4));
}

.sun-text {
  display: flex;
  flex-direction: column;
  align-items: center;
  line-height: 1.15;
}

.sun-text b {
  font-family: var(--serif);
  font-size: 27.6px;
  letter-spacing: 0.04em;
  color: var(--gold-2);
}

.sun-text em {
  font-style: normal;
  font-size: 12px;
  color: var(--muted);
}

.sun-gift {
  margin-top: 2px;
  padding: 2px 8px;
  border: 1px solid rgba(243, 215, 154, 0.6);
  background: rgba(243, 215, 154, 0.14);
  font-size: 13.2px;
  letter-spacing: 0.04em;
  color: #fbf1dc;
}

.sun-empty {
  grid-column: 1 / -1;
  margin: 30px 0 0;
  text-align: center;
  color: var(--muted);
  font-size: 16.8px;
  letter-spacing: 0.1em;
}

.sun-foot {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 22px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid rgba(201, 150, 60, 0.28);
}

.foot-tag {
  padding: 3px 14px;
  border: 1px solid rgba(243, 215, 154, 0.65);
  background: rgba(243, 215, 154, 0.12);
  font-size: 14.4px;
  letter-spacing: 0.18em;
  color: var(--gold-2);
  white-space: nowrap;
}

.foot-prize {
  font-family: var(--serif);
  font-size: 31.2px;
  font-weight: 900;
  letter-spacing: 0.08em;
  color: var(--gold-2);
  text-shadow: 0 0 18px rgba(255, 214, 130, 0.45);
  white-space: nowrap;
}

.foot-bless {
  font-family: var(--serif);
  font-size: 19.2px;
  letter-spacing: 0.08em;
  color: #fbf1dc;
  white-space: nowrap;
}
</style>
