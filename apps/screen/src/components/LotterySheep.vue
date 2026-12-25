<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { chime, crack, thud, tick } from '../lib/sound'
import SheepIcon from './SheepIcon.vue'
import type { Avatar, LotteryParticipant, SheepLine, SheepScript } from '../lib/types'

const props = defineProps<{
  winners: LotteryParticipant[] // 第一阶段敲羊蛋已抽出的 22 位中奖人（配置人设/奖品后带 persona/script/item）
  done: boolean
  prizeCount: number
  avatars: Avatar[]
}>()

const emit = defineEmits<{
  (e: 'finished'): void
  (e: 'celebrate', winner: LotteryParticipant): void
  (e: 'celebrateMany', payload: { winners: LotteryParticipant[]; prizeName: string }): void
}>()

type Assignment = { persona: string; prize: string; scriptId: string }

// ---------- 阶段：① 敲羊蛋抽出 22 位中奖人 → ② 小羊送礼，从 22 人列抽名字赋给形容词 ----------
const phase = ref<'eggs' | 'sheep'>('eggs')
const revealed = ref<Record<number, Assignment>>({})
const lastDrawnIds = ref<number[]>([])

const playing = ref(false)
const starting = ref(false)
const lineIdx = ref(0)
const script = ref<SheepScript | null>(null)
const group = ref<LotteryParticipant[]>([])
const finished = ref(false)

let lineTimer = 0
let finishTimer = 0
let phaseTimer = 0
const listEl = ref<HTMLElement | null>(null)

const total = computed(() => props.prizeCount)
const assignedCount = computed(() => Object.keys(revealed.value).length)
const remaining = computed(() => Math.max(0, total.value - assignedCount.value))
const allDone = computed(() => props.done || assignedCount.value >= total.value)

const currentLine = computed<SheepLine | null>(() => {
  if (!script.value) return null
  if (!playing.value) return script.value.lines[script.value.lines.length - 1] || null
  return script.value.lines[lineIdx.value] || null
})

// 当前舞台上的奖品卡：取当前（或最近一次）带奖品的台词；结束后显示为「已收下」
const giftInfo = computed(() => {
  if (!script.value) return null
  const lines = script.value.lines
  const at = playing.value ? lineIdx.value : lines.length - 1
  for (let i = Math.min(at, lines.length - 1); i >= 0; i -= 1) {
    const ln = lines[i]
    if (ln.gift) {
      return { gift: ln.gift, decoy: !!ln.decoy, accepted: !playing.value }
    }
  }
  return null
})

const sheepNo = computed(() => currentLine.value?.sheep || 1)
const stagePersona = computed(() => script.value?.persona || '')

const btnText = computed(() => {
  if (starting.value) return '抽名字中…'
  if (allDone.value) return '本轮完成'
  if (playing.value) return '下一句 ▸'
  return assignedCount.value === 0 ? '开始送礼' : '下一只羊'
})
const btnDisabled = computed(() => starting.value || (allDone.value && !playing.value))

const hintText = computed(() => {
  if (allDone.value) return '三等奖 22 位全部送出'
  if (starting.value) return '正在从 22 人列里抽名字，赋给这位形容词…'
  if (playing.value) return '点「下一句」可快进；播完自动弹出恭喜'
  if (script.value) return '这一段已送出，点「下一只羊」继续抽名字'
  return '22 位中奖人已抽出：点「开始送礼」，从右侧 22 人列抽名字赋给下一位形容词'
})

// ---------- ① 敲羊蛋 ----------
const hits = ref<number[]>([])
const broken = ref<boolean[]>([])
const shaking = ref<boolean[]>([])

function resetEggState(n = props.winners.length) {
  hits.value = Array(n).fill(0)
  broken.value = Array(n).fill(false)
  shaking.value = Array(n).fill(false)
}

const brokenCount = computed(() => broken.value.filter(Boolean).length)
const allBroken = computed(
  () => broken.value.length > 0 && broken.value.every(Boolean),
)

function eggHit(index: number) {
  if (phase.value !== 'eggs' || broken.value[index]) return
  hits.value[index] = (hits.value[index] || 0) + 1
  thud()
  shaking.value[index] = true
  window.setTimeout(() => {
    shaking.value[index] = false
  }, 280)
  if (hits.value[index] >= 3) {
    broken.value[index] = true
    crack()
    window.setTimeout(chime, 260)
  }
}

watch(allBroken, (v) => {
  if (v && phase.value === 'eggs') {
    phaseTimer = window.setTimeout(() => {
      phase.value = 'sheep'
    }, 1300)
  }
})

function avatarOf(w: LotteryParticipant): Avatar | undefined {
  return props.avatars.find((a) => a.key === w.avatarKey)
}
const sheepAvatar = computed<Avatar | undefined>(() => props.avatars.find((a) => a.key === 'xiangxi'))

// ---------- ② 小羊送礼 ----------
function clearTimer() {
  if (lineTimer) {
    window.clearTimeout(lineTimer)
    lineTimer = 0
  }
}

function scheduleLine() {
  clearTimer()
  const ln = currentLine.value
  if (!ln) return
  const dur = Math.min(2600, Math.max(1000, 900 + ln.text.length * 55))
  lineTimer = window.setTimeout(() => advanceLine(), dur)
}

/** 点「开始送礼 / 下一只羊」：向服务端取一套人设形容词 + 从 22 人列抽到的名字，再播放小羊送礼 */
async function start() {
  if (playing.value || starting.value || props.done || assignedCount.value >= total.value) return
  starting.value = true
  let payload: { winners: LotteryParticipant[]; script: SheepScript } | null = null
  try {
    const res = await fetch('/api/control/lottery/third_draw', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    })
    const json = await res.json()
    if (json?.ok && json.data?.script && Array.isArray(json.data.winners)) {
      payload = {
        winners: json.data.winners as LotteryParticipant[],
        script: json.data.script as SheepScript,
      }
    }
  } catch {
    payload = null
  }
  starting.value = false
  if (!payload) return
  script.value = payload.script
  group.value = payload.winners
  lineIdx.value = 0
  playing.value = true
  tick()
  scheduleLine()
}

function advanceLine() {
  if (!playing.value || !script.value) return
  clearTimer()
  if (lineIdx.value + 1 < script.value.lines.length) {
    lineIdx.value += 1
    scheduleLine()
  } else {
    completeGroup()
  }
}

function skipLine() {
  if (!playing.value) return
  advanceLine()
}

function completeGroup() {
  if (!script.value || !group.value.length) return
  playing.value = false
  clearTimer()
  const winners = group.value.slice()
  const prizeName = script.value.prize
  const next = { ...revealed.value }
  for (const w of winners) {
    next[w.id] = { persona: script.value.persona, prize: prizeName, scriptId: script.value.id }
  }
  revealed.value = next
  lastDrawnIds.value = winners.map((w) => w.id)
  chime()
  if (winners.length > 1) emit('celebrateMany', { winners, prizeName })
  else emit('celebrate', winners[0])
  if (Object.keys(next).length >= total.value && !props.done && !finished.value) {
    finished.value = true
    finishTimer = window.setTimeout(() => emit('finished'), 900)
  }
}

function onBtn() {
  if (starting.value) return
  if (playing.value) skipLine()
  else void start()
}

function syncRevealedFromProps() {
  const map: Record<number, Assignment> = {}
  for (const w of props.winners) {
    if (w.persona && w.scriptId && w.item) {
      map[w.id] = { persona: w.persona, prize: w.item, scriptId: w.scriptId }
    }
  }
  revealed.value = map
}

watch(
  () => lastDrawnIds.value,
  async () => {
    await nextTick()
    const el = listEl.value?.querySelector('li.chosen') as HTMLElement | null
    if (el) el.scrollIntoView({ block: 'nearest' })
  },
)

watch(
  () => props.done,
  (d) => {
    if (d) {
      clearTimer()
      playing.value = false
      phase.value = 'sheep'
      syncRevealedFromProps()
    }
  },
)

watch(
  () => props.winners.length,
  (n) => {
    if (phase.value === 'eggs' && hits.value.length !== n) resetEggState(n)
  },
)

onMounted(() => {
  resetEggState(props.winners.length)
  syncRevealedFromProps()
  if (props.done || Object.keys(revealed.value).length > 0) {
    phase.value = 'sheep'
  } else {
    phase.value = 'eggs'
  }
})

onBeforeUnmount(() => {
  clearTimer()
  if (finishTimer) window.clearTimeout(finishTimer)
  if (phaseTimer) window.clearTimeout(phaseTimer)
})
</script>

<template>
  <div class="sheep-game">
    <!-- 阶段一：敲羊蛋 · 先抽出 22 位中奖人 -->
    <div v-if="phase === 'eggs'" class="eggs-view">
      <div class="stage-head eggs-head">
        <span class="stage-step">第一阶段 · 敲羊蛋抽出中奖人</span>
        <span class="eggs-progress">已敲开 {{ brokenCount }} / {{ winners.length }} 位</span>
      </div>
      <div class="eggs">
        <div
          v-for="(w, i) in winners"
          :key="w.id"
          class="egg-slot"
          :class="{ broken: broken[i], shaking: shaking[i] }"
          @click="eggHit(i)"
        >
          <svg v-if="!broken[i]" class="egg-art" viewBox="0 0 140 180" aria-hidden="true">
            <defs>
              <linearGradient :id="'sheepEggGrad' + i" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stop-color="#f6dfa8" />
                <stop offset="0.38" stop-color="#d9b46c" />
                <stop offset="0.7" stop-color="#b8862f" />
                <stop offset="1" stop-color="#8a5a1e" />
              </linearGradient>
            </defs>
            <ellipse cx="70" cy="166" rx="50" ry="9" fill="rgba(30,6,5,.35)" />
            <path d="M48 31 C33 13 41 3 52 9" fill="none" stroke="#e8c98e" stroke-width="6" stroke-linecap="round" />
            <path d="M92 31 C107 13 99 3 88 9" fill="none" stroke="#e8c98e" stroke-width="6" stroke-linecap="round" />
            <ellipse cx="36" cy="54" rx="12" ry="6" fill="#c9963c" stroke="#6f4512" stroke-width="1.5" transform="rotate(-28 36 54)" />
            <ellipse cx="104" cy="54" rx="12" ry="6" fill="#c9963c" stroke="#6f4512" stroke-width="1.5" transform="rotate(28 104 54)" />
            <path
              d="M70 12 C104 12 120 70 120 112 C120 148 98 166 70 166 C42 166 20 148 20 112 C20 70 36 12 70 12Z"
              :fill="'url(#sheepEggGrad' + i + ')'"
              stroke="#f2d9a4"
              stroke-width="2"
            />
            <path d="M36 128 q10 -9 20 0 q10 -9 20 0" fill="none" stroke="rgba(255,244,214,.28)" stroke-width="2" />
            <path d="M56 142 q10 -9 20 0 q10 -9 20 0" fill="none" stroke="rgba(255,244,214,.22)" stroke-width="2" />
            <rect x="52" y="88" width="36" height="36" rx="2" fill="#a3231f" stroke="#f2d9a4" stroke-width="1.6" />
            <text x="70" y="114" text-anchor="middle" font-size="28" font-family="'Noto Serif SC', serif" font-weight="700" fill="#f7efdf">羊</text>
            <path d="M22 148 Q70 170 118 148" fill="none" stroke="#8e1b17" stroke-width="7" stroke-linecap="round" />
            <g v-if="(hits[i] || 0) >= 1" stroke="rgba(52,24,8,.75)" stroke-width="2.4" fill="none" stroke-linecap="round">
              <path d="M52 34 l10 18 l-8 14" />
            </g>
            <g v-if="(hits[i] || 0) >= 2" stroke="rgba(52,24,8,.8)" stroke-width="2.6" fill="none" stroke-linecap="round">
              <path d="M86 40 l-12 22 l10 16" />
              <path d="M34 78 l16 8 l-6 16" />
            </g>
          </svg>

          <div v-if="broken[i]" class="name-slip">
            <span>三等奖 · 中奖人</span>
            <b>{{ w.lotteryName }}</b>
            <em>{{ w.nickname }}</em>
          </div>

          <div v-if="broken[i]" class="shards" aria-hidden="true">
            <i v-for="n in 6" :key="n" :style="{ '--n': n }"></i>
          </div>
        </div>
      </div>
      <p class="eggs-hint">
        {{ allBroken ? '22 位中奖人已全部抽出，小羊们准备送礼…' : `主持人点击羊蛋，三下敲破 · 共 ${winners.length} 枚` }}
      </p>
    </div>

    <!-- 阶段二：小羊送礼 · 从 22 人列抽名字赋给形容词 -->
    <template v-else>
      <div class="sheep-stage">
        <div class="stage-head">
          <span class="stage-step">第二阶段 · 小羊送礼　已送出 {{ assignedCount }} / {{ total }} 位</span>
          <span v-if="stagePersona" class="persona-tag">{{ stagePersona }}</span>
        </div>

        <div class="stage-body" :class="{ resting: !script }">
          <template v-if="script">
            <div class="sheep-side">
              <div v-if="currentLine && currentLine.who === 'sheep'" :key="'sb' + lineIdx + '-' + playing" class="bubble sheep-bubble">
                <span class="bubble-who">羊 {{ sheepNo }}</span>
                <p>{{ currentLine.text }}</p>
              </div>
              <div class="sheep-actor" :class="{ talking: currentLine && currentLine.who === 'sheep' }">
                <SheepIcon :avatar="sheepAvatar" :size="190" />
              </div>
            </div>

            <div class="winner-area">
              <div
                v-for="(w, j) in group"
                :key="w.id"
                class="winner-card"
                :class="{ speaking: currentLine && ((currentLine.who === 'winner' && (currentLine.slot ?? 0) === j) || (currentLine.who === 'all' && group.length > 1)) }"
              >
                <div
                  v-if="currentLine && ((currentLine.who === 'winner' && (currentLine.slot ?? 0) === j) || (currentLine.who === 'all' && group.length > 1))"
                  :key="'wb' + j + '-' + lineIdx + '-' + playing"
                  class="bubble winner-bubble"
                >
                  <p>{{ currentLine.text }}</p>
                </div>
                <div class="winner-face">
                  <SheepIcon :avatar="avatarOf(w)" :size="86" />
                </div>
                <b class="winner-name">{{ w.lotteryName }}</b>
                <span class="winner-cn">{{ w.nickname }}<template v-if="w.dept"> · {{ w.dept }}</template></span>
              </div>
            </div>

            <div v-if="giftInfo" class="gift-spot">
              <div class="gift-card" :class="{ decoy: giftInfo.decoy, accepted: giftInfo.accepted }">
                <span class="gift-tag">{{ giftInfo.decoy ? '小羊递出' : giftInfo.accepted ? '已收下' : '小羊递出' }}</span>
                <b>{{ giftInfo.gift }}</b>
                <i v-if="giftInfo.accepted" class="gift-stamp">收下</i>
              </div>
            </div>
          </template>

          <div v-else class="resting-box">
            <div class="sheep-actor">
              <SheepIcon :avatar="sheepAvatar" :size="210" />
            </div>
            <p class="resting-text">
              {{ allDone ? '三等奖全部送出' : '22 位中奖人已抽出，点「开始送礼」让小羊从右侧 22 人列抽名字' }}
            </p>
          </div>
        </div>

        <div class="stage-controls">
          <button class="sheep-btn" type="button" :disabled="btnDisabled" @click="onBtn">
            {{ btnText }}
          </button>
          <p class="sheep-hint">{{ hintText }}</p>
        </div>
      </div>

      <aside class="result-panel">
        <div class="rp-head">
          <div>
            <p class="eyebrow">三等奖</p>
            <h2>22 位中奖人</h2>
          </div>
          <div class="remain">
            待送礼 <b>{{ remaining }}</b> 位
          </div>
        </div>
        <ol ref="listEl" class="rp-list">
          <li
            v-for="(w, idx) in winners"
            :key="w.id"
            :class="{ on: !!revealed[w.id], chosen: lastDrawnIds.includes(w.id) }"
          >
            <span class="rp-no">{{ String(idx + 1).padStart(2, '0') }}</span>
            <div class="rp-person">
              <b>{{ w.lotteryName }}</b>
              <em>{{ w.nickname }}</em>
            </div>
            <div class="rp-assign">
              <template v-if="revealed[w.id]">
                <span class="rp-persona">{{ revealed[w.id].persona }}</span>
                <i class="rp-prize">{{ revealed[w.id].prize }}</i>
              </template>
              <span v-else class="rp-wait">待小羊送礼</span>
            </div>
          </li>
        </ol>
      </aside>
    </template>
  </div>
</template>

<style scoped>
.sheep-game {
  position: relative;
  height: 100%;
  display: flex;
  align-items: stretch;
  justify-content: center;
  gap: 30px;
  padding: 4px 24px;
}

/* ---------- 阶段一：羊蛋 ---------- */
.eggs-view {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.eggs-head {
  width: 1118px;
  max-width: 100%;
  padding: 0 6px;
}

.eggs-progress {
  font-family: var(--serif);
  font-size: 21.6px;
  letter-spacing: 0.08em;
  color: var(--gold-2);
}

.eggs {
  display: flex;
  flex-wrap: wrap;
  align-content: center;
  justify-content: center;
  gap: 6px 10px;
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
  letter-spacing: 0.2em;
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

/* ---------- 阶段二：小羊送礼 ---------- */
.sheep-stage {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.stage-head {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px;
}

.stage-step {
  font-size: 14.4px;
  letter-spacing: 0.12em;
  color: var(--muted);
}

.persona-tag {
  padding: 3px 12px;
  border: 1px solid rgba(243, 215, 154, 0.65);
  background: rgba(255, 239, 213, 0.08);
  font-family: var(--serif);
  font-size: 16.8px;
  letter-spacing: 0.1em;
  color: var(--gold-2);
}

.stage-body {
  position: relative;
  flex: 1;
  min-height: 0;
  width: 100%;
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  align-items: center;
  gap: 18px;
  padding: 18px 22px;
  border: 1px solid rgba(201, 150, 60, 0.42);
  background:
    radial-gradient(600px 320px at 28% 40%, rgba(255, 224, 150, 0.12), transparent 70%),
    linear-gradient(180deg, rgba(255, 239, 213, 0.06), rgba(255, 239, 213, 0.02));
}

.stage-body.resting {
  grid-template-columns: 1fr;
}

.resting-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
}

.resting-text {
  margin: 0;
  font-size: 16.8px;
  letter-spacing: 0.12em;
  color: var(--muted);
}

.sheep-side {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.sheep-actor {
  filter: drop-shadow(0 14px 22px rgba(0, 0, 0, 0.4));
  animation: sheep-idle 2.6s ease-in-out infinite;
}

.sheep-actor.talking {
  animation: sheep-hop 0.5s ease-in-out infinite;
}

@keyframes sheep-idle {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-4px);
  }
}

@keyframes sheep-hop {
  0%,
  100% {
    transform: translateY(0) rotate(-2deg);
  }
  50% {
    transform: translateY(-9px) rotate(2deg);
  }
}

.winner-area {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 22px;
  min-width: 0;
}

.winner-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 210px;
  padding: 14px 20px 12px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background: linear-gradient(180deg, rgba(255, 239, 213, 0.1), rgba(255, 239, 213, 0.03));
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.winner-card.speaking {
  border-color: #fff0c8;
  box-shadow: 0 0 30px rgba(255, 214, 130, 0.45);
}

.winner-face {
  filter: drop-shadow(0 8px 14px rgba(0, 0, 0, 0.4));
}

.winner-name {
  font-family: var(--serif);
  font-size: 45.6px;
  font-weight: 900;
  letter-spacing: 0.06em;
  color: var(--gold-2);
  line-height: 1.1;
}

.winner-cn {
  font-size: 14.4px;
  color: var(--muted);
  letter-spacing: 0.08em;
}

.bubble {
  position: relative;
  max-width: 520px;
  padding: 12px 18px;
  border-radius: 14px;
  font-family: var(--serif);
  font-size: 26.4px;
  line-height: 1.45;
  letter-spacing: 0.02em;
  animation: bubble-pop 0.22s cubic-bezier(0.22, 1.4, 0.36, 1);
}

.bubble p {
  margin: 0;
}

.bubble::after {
  content: '';
  position: absolute;
  bottom: -9px;
  width: 16px;
  height: 16px;
  transform: rotate(45deg);
}

.sheep-bubble {
  background: linear-gradient(170deg, #fff6dc, #f1d99f);
  color: #6f110e;
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.35);
}

.sheep-bubble::after {
  left: 46px;
  background: #f1d99f;
}

.sheep-bubble .bubble-who {
  display: block;
  margin-bottom: 2px;
  font-size: 13.2px;
  letter-spacing: 0.2em;
  color: #a9761f;
}

.winner-bubble {
  position: absolute;
  left: 50%;
  bottom: calc(100% + 12px);
  transform: translateX(-50%);
  width: max-content;
  max-width: 360px;
  background: #fbf3e2;
  color: #2b1d15;
  border: 1px solid rgba(201, 150, 60, 0.75);
  box-shadow: 0 12px 26px rgba(0, 0, 0, 0.4);
  animation-name: bubble-pop-w;
}

.winner-bubble::after {
  left: 50%;
  margin-left: -8px;
  background: #fbf3e2;
  border-right: 1px solid rgba(201, 150, 60, 0.75);
  border-bottom: 1px solid rgba(201, 150, 60, 0.75);
}

@keyframes bubble-pop {
  from {
    opacity: 0;
    transform: translateY(8px) scale(0.94);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@keyframes bubble-pop-w {
  from {
    opacity: 0;
    transform: translateX(-50%) translateY(8px) scale(0.94);
  }
  to {
    opacity: 1;
    transform: translateX(-50%) translateY(0) scale(1);
  }
}

.gift-spot {
  grid-column: 1 / -1;
  display: flex;
  justify-content: center;
  margin-top: 4px;
}

.gift-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 300px;
  padding: 12px 26px;
  border: 2px solid rgba(243, 215, 154, 0.9);
  background: linear-gradient(170deg, #fff6dc, #efd08f);
  box-shadow:
    0 14px 34px rgba(0, 0, 0, 0.4),
    0 0 30px rgba(255, 214, 130, 0.5);
  animation: bubble-pop 0.25s cubic-bezier(0.22, 1.4, 0.36, 1);
}

.gift-card.decoy {
  border: 2px dashed rgba(255, 239, 213, 0.55);
  background: linear-gradient(170deg, rgba(255, 239, 213, 0.22), rgba(255, 239, 213, 0.08));
  box-shadow: 0 10px 22px rgba(0, 0, 0, 0.3);
}

.gift-card.decoy .gift-tag {
  color: var(--muted);
}

.gift-card.decoy b {
  color: #f4e4c6;
}

.gift-card.accepted {
  border-color: #fff0c8;
  box-shadow:
    0 14px 34px rgba(0, 0, 0, 0.45),
    0 0 40px rgba(255, 214, 130, 0.85);
}

.gift-tag {
  font-size: 13.2px;
  letter-spacing: 0.24em;
  color: #a9761f;
}

.gift-card b {
  font-family: var(--serif);
  font-size: 33.6px;
  font-weight: 900;
  color: #8a2519;
  letter-spacing: 0.04em;
}

.gift-stamp {
  position: absolute;
  right: -18px;
  top: -16px;
  width: 52px;
  height: 52px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: #c92a24;
  color: #fbf1dc;
  font-style: normal;
  font-family: var(--serif);
  font-size: 19.2px;
  font-weight: 700;
  transform: rotate(-12deg);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.45);
}

.stage-controls {
  display: flex;
  align-items: center;
  gap: 16px;
}

.sheep-btn {
  min-width: 220px;
  padding: 11px 30px;
  border: 1px solid rgba(243, 215, 154, 0.9);
  background: linear-gradient(180deg, #c92a24, #8f1713);
  color: #fbf1dc;
  font-family: var(--serif);
  font-size: 26.4px;
  font-weight: 700;
  letter-spacing: 0.2em;
  cursor: pointer;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.35);
}

.sheep-btn:hover:not(:disabled) {
  filter: brightness(1.12);
}

.sheep-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.sheep-hint {
  margin: 0;
  font-size: 14.4px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.result-panel {
  width: 470px;
  height: 610px;
  display: flex;
  flex-direction: column;
  padding: 18px 16px 12px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background: linear-gradient(180deg, rgba(255, 239, 213, 0.07), rgba(255, 239, 213, 0.02));
}

.rp-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  padding-bottom: 10px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.28);
}

.eyebrow {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.rp-head h2 {
  margin: 2px 0 0;
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.12em;
  color: var(--paper);
}

.remain {
  font-size: 14.4px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.remain b {
  font-family: var(--serif);
  font-size: 33.6px;
  color: var(--gold-2);
  margin: 0 3px;
  font-variant-numeric: tabular-nums;
}

.rp-list {
  list-style: none;
  margin: 8px 0 0;
  padding: 0 4px 0 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: rgba(201, 150, 60, 0.5) transparent;
}

.rp-list li {
  display: grid;
  grid-template-columns: 22px 108px minmax(0, 1fr);
  align-items: center;
  gap: 6px;
  padding: 4px 4px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.1);
  opacity: 0.62;
}

.rp-list li.on {
  opacity: 1;
  background: rgba(255, 239, 213, 0.05);
}

.rp-list li.chosen {
  opacity: 1;
  animation: row-fresh 1.4s ease-out;
}

@keyframes row-fresh {
  0% {
    background: rgba(255, 224, 150, 0.7);
    box-shadow: 0 0 22px rgba(255, 214, 130, 0.8);
  }
  45% {
    background: rgba(255, 224, 150, 0.3);
  }
  100% {
    background: rgba(255, 239, 213, 0.05);
    box-shadow: none;
  }
}

.rp-no {
  font-family: var(--mono, monospace);
  font-size: 12px;
  color: var(--gold);
}

.rp-person {
  display: flex;
  flex-direction: column;
  line-height: 1.12;
  min-width: 0;
}

.rp-person b {
  font-family: var(--serif);
  font-size: 19.2px;
  letter-spacing: 0.03em;
  color: var(--gold-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rp-person em {
  font-style: normal;
  font-size: 10.8px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rp-assign {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.15;
  min-width: 0;
}

.rp-persona {
  font-family: var(--serif);
  font-size: 13.2px;
  letter-spacing: 0.04em;
  color: #fbf1dc;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.rp-prize {
  font-style: normal;
  font-size: 14.4px;
  color: var(--gold-2);
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.rp-wait {
  font-size: 13.2px;
  letter-spacing: 0.08em;
  color: var(--muted);
}
</style>
