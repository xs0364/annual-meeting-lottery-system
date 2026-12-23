<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from '../lib/api'
import type { ChargeState, LotteryPrize, LotteryState, Race } from '../lib/types'

const props = defineProps<{
  stage: string
  race: Race
  lottery: LotteryState | null
  charge: ChargeState | null
}>()

const open = ref(false)
const busy = ref(false)
const message = ref('')
const botTarget = ref(12)
const pendingPrize = ref<string | null>(null)
const pendingReset = ref(false)

const raceReady = computed(() => props.race.state === 'ready')
const canStartRace = computed(
  () =>
    !busy.value &&
    (props.race.state === 'idle' || props.race.state === 'result') &&
    props.lottery?.status !== 'active',
)
const canStartGo = computed(
  () => !busy.value && raceReady.value && props.lottery?.status !== 'active',
)
const canWarmup = computed(
  () =>
    !busy.value &&
    props.lottery?.status !== 'active' &&
    !['countdown', 'running', 'settling'].includes(props.race.state),
)
const stageLabel = computed(() => {
  if (props.lottery?.status === 'active') return props.lottery.prize?.name || '抽奖'
  if (props.stage === 'warmup') return '暖场'
  if (props.stage === 'game') return '竞速'
  return '抽奖'
})
const activePrize = computed(
  () => props.lottery?.prizes.find((p) => p.active) ?? null,
)
const firstPrizeActive = computed(
  () => props.lottery?.status === 'active' && props.lottery?.prizeKey === 'special',
)
const chargePct = computed(() => {
  const c = props.charge
  if (!c?.target) return 0
  return Math.min(100, Math.round((c.taps / c.target) * 100))
})

function canStartPrize(p: LotteryPrize) {
  return (
    !busy.value &&
    props.lottery?.status !== 'active' &&
    !p.done &&
    !['countdown', 'running', 'settling'].includes(props.race.state)
  )
}

function prizeName(key: string) {
  return props.lottery?.prizes.find((p) => p.key === key)?.name || key
}

async function call(path: string, body?: unknown) {
  busy.value = true
  message.value = ''
  try {
    await api(path, {
      method: 'POST',
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (e) {
    message.value = e instanceof Error ? e.message : '操作失败'
  } finally {
    busy.value = false
  }
}

async function startRace() {
  await call('/api/control/race/start', {
    botTarget: Number(botTarget.value) || 0,
  })
}

async function startCountdown() {
  await call('/api/control/race/go')
}

async function doResetRace() {
  pendingReset.value = false
  await call('/api/control/race/reset')
}

function askLottery(key: string) {
  pendingPrize.value = key
  message.value = ''
}

async function doStartLottery() {
  const key = pendingPrize.value
  pendingPrize.value = null
  if (!key) return
  await call('/api/control/lottery/start', { prizeKey: key })
}

async function warmup() {
  await call('/api/control/stage', { stage: 'warmup' })
}

async function skipCharge() {
  await call('/api/control/lottery/charge', { action: 'skip' })
}

function toggle() {
  open.value = !open.value
  if (open.value) message.value = ''
}

function onKey(e: KeyboardEvent) {
  const target = e.target as HTMLElement | null
  if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
  if (e.key.toLowerCase() === 'h') {
    e.preventDefault()
    toggle()
  }
}

onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div class="hostbar">
    <button class="host-tab" :class="{ open }" type="button" @click="toggle">
      <i></i>主持<span>{{ stageLabel }}</span>
    </button>

    <div v-if="open" class="host-panel">
      <header class="host-head">
        <div>
          <b>现场控制</b>
          <span>{{ stageLabel }}</span>
        </div>
        <button class="host-close" type="button" aria-label="收起" @click="open = false">×</button>
      </header>

      <div class="host-row">
        <span class="host-label">竞速</span>
        <span class="host-mode">点击竞速</span>
        <label class="host-bots">
          陪跑
          <input v-model.number="botTarget" type="number" min="0" max="40" />
        </label>
        <button
          v-if="!raceReady"
          class="host-act primary"
          type="button"
          :disabled="!canStartRace"
          @click="startRace"
        >
          开始竞速
        </button>
        <button
          v-else
          class="host-act primary go"
          type="button"
          :disabled="!canStartGo"
          @click="startCountdown"
        >
          开始倒计时（5 秒）
        </button>
        <button class="host-act" type="button" :disabled="busy" @click="pendingReset = true">
          {{ raceReady ? '取消入场' : '重置本场' }}
        </button>
      </div>

      <p v-if="raceReady" class="host-live">
        选手入场中：{{ race.total }} 只小羊已加入并自动进入比赛页面 · 问完“大家都进来了没有”，再点「开始倒计时（5 秒）」；也可直接点「暖场」或任一奖项，会自动取消入场
      </p>

      <div v-if="pendingReset" class="host-confirm">
        <span>重置本场？当前成绩清空，签到保留。</span>
        <button class="host-act danger" type="button" :disabled="busy" @click="doResetRace">
          确认重置
        </button>
        <button class="host-act" type="button" @click="pendingReset = false">取消</button>
      </div>

      <div class="host-row">
        <span class="host-label">抽奖</span>
        <button
          v-for="p in lottery?.prizes || []"
          :key="p.key"
          class="host-act prize"
          :class="{ done: p.done, active: p.active }"
          type="button"
          :disabled="!canStartPrize(p)"
          @click="askLottery(p.key)"
        >
          {{ p.name }}
          <small v-if="p.done">已抽完</small>
          <small v-else-if="p.active">开奖中</small>
        </button>
        <button class="host-act" type="button" :disabled="!canWarmup" @click="warmup">
          暖场
        </button>
      </div>

      <div v-if="firstPrizeActive" class="host-row host-charge-row">
        <span class="host-label">特等奖</span>
        <span class="host-charge">
          按大屏提示操作
          <small>蓄力亮字 → 钥匙开宝箱 → 天降英文名/拼音/域名入羊羊福气洞 → 小羊背字(10s) → 点击显示全名</small>
        </span>
      </div>

      <p v-if="activePrize" class="host-live">
        当前：{{ activePrize.name }} · 开奖中，揭晓完成后自动记录
      </p>

      <div v-if="pendingPrize" class="host-confirm">
        <span>开始{{ prizeName(pendingPrize) }}？结果会立即锁存，大屏揭晓前不显示名单。</span>
        <button class="host-act danger" type="button" :disabled="busy" @click="doStartLottery">
          确认开始
        </button>
        <button class="host-act" type="button" @click="pendingPrize = null">取消</button>
      </div>

      <p v-if="message" class="host-msg">{{ message }}</p>
    </div>
  </div>
</template>

<style scoped>
.hostbar {
  position: absolute;
  right: 56px;
  bottom: 52px;
  z-index: 9;
  font-family: var(--sans);
}

.host-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border: 1px solid rgba(201, 150, 60, 0.35);
  background: rgba(72, 13, 11, 0.45);
  color: rgba(235, 203, 134, 0.55);
  font-size: 14.4px;
  letter-spacing: 0.12em;
  cursor: pointer;
  opacity: 0.55;
  transition: opacity 0.2s ease;
}

.host-tab:hover,
.host-tab.open {
  opacity: 1;
  color: var(--gold-2);
  background: rgba(72, 13, 11, 0.8);
}

.host-tab i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--gold);
}

.host-tab span {
  font-size: 12px;
  color: var(--muted);
  letter-spacing: 0.06em;
}

.host-panel {
  position: absolute;
  right: 0;
  bottom: 52px;
  width: 900px;
  padding: 16px 18px 14px;
  border: 1px solid rgba(201, 150, 60, 0.66);
  background:
    radial-gradient(500px 200px at 50% 0%, rgba(201, 150, 60, 0.12), transparent 70%),
    rgba(66, 12, 10, 0.95);
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.5);
}

.host-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  border-bottom: 1px solid rgba(201, 150, 60, 0.26);
  padding-bottom: 10px;
  margin-bottom: 10px;
}

.host-head b {
  font-family: var(--serif);
  font-size: 24px;
  letter-spacing: 0.1em;
  color: var(--gold-2);
}

.host-head span {
  margin-left: 10px;
  font-size: 13.2px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.host-close {
  border: 0;
  background: transparent;
  color: var(--muted);
  font-size: 26.4px;
  line-height: 1;
  cursor: pointer;
}

.host-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 6px 0;
}

.host-label {
  width: 46px;
  flex: none;
  font-size: 14.4px;
  letter-spacing: 0.12em;
  color: var(--gold);
}

.host-mode {
  padding: 7px 12px;
  border: 1px solid rgba(201, 150, 60, 0.3);
  font-size: 14.4px;
  letter-spacing: 0.06em;
  color: var(--gold-2);
}

.seg {
  display: flex;
  border: 1px solid rgba(201, 150, 60, 0.3);
}

.seg button {
  padding: 7px 12px;
  border: 0;
  background: transparent;
  color: var(--muted);
  font-size: 14.4px;
  cursor: pointer;
}

.seg button.on {
  background: rgba(201, 150, 60, 0.2);
  color: var(--gold-2);
}

.seg button:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.host-bots {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13.2px;
  color: var(--muted);
}

.host-bots input {
  width: 52px;
  padding: 6px 7px;
  border: 1px solid rgba(201, 150, 60, 0.3);
  background: rgba(255, 239, 213, 0.06);
  color: var(--gold-2);
  font-size: 14.4px;
  text-align: center;
}

.host-act {
  padding: 7px 12px;
  border: 1px solid rgba(201, 150, 60, 0.42);
  background: rgba(255, 239, 213, 0.05);
  color: var(--gold-2);
  font-size: 14.4px;
  letter-spacing: 0.06em;
  cursor: pointer;
}

.host-act:hover:not(:disabled) {
  background: rgba(201, 150, 60, 0.16);
}

.host-act:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.host-act.primary {
  background: var(--red);
  border-color: #7c1512;
  color: var(--paper);
}

.host-act.primary.go {
  background: linear-gradient(180deg, #ffe3a3, #d9a94e);
  border-color: #fff0c8;
  color: #5c120e;
  font-weight: 700;
  animation: host-go-pulse 1.2s ease-in-out infinite;
}

@keyframes host-go-pulse {
  0%,
  100% {
    box-shadow: 0 0 0 0 rgba(255, 220, 150, 0.55);
  }
  50% {
    box-shadow: 0 0 0 7px rgba(255, 220, 150, 0);
  }
}

.host-act.danger {
  border-color: rgba(196, 106, 90, 0.7);
  color: #f0b3a6;
}

.host-act.prize {
  min-width: 104px;
}

.host-act.prize small {
  display: block;
  margin-top: 1px;
  font-size: 10.8px;
  color: inherit;
  opacity: 0.65;
}

.host-act.prize.active {
  border-color: var(--gold);
  color: #fbf1dc;
}

.host-act.prize.done {
  opacity: 0.4;
}

.host-confirm {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin: 6px 0;
  padding: 9px 11px;
  border: 1px dashed rgba(201, 150, 60, 0.55);
  background: rgba(201, 150, 60, 0.08);
  font-size: 14.4px;
  color: #f0dcb8;
}

.host-charge {
  flex: 1;
  min-width: 240px;
  font-family: var(--serif);
  font-size: 16.8px;
  letter-spacing: 0.08em;
  color: var(--gold-2);
}

.host-charge small {
  display: block;
  margin-top: 2px;
  font-family: var(--sans);
  font-size: 12px;
  letter-spacing: 0.06em;
  color: var(--muted);
}

.host-live {
  margin: 6px 0 0;
  font-size: 13.2px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.host-msg {
  margin: 6px 0 0;
  font-size: 13.2px;
  color: #f0b3a6;
}
</style>
