<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import CrownSheep from '../components/CrownSheep.vue'
import SheepIcon from '../components/SheepIcon.vue'
import { sendTap, store } from '../lib/store'

const router = useRouter()

const now = ref(Date.now())
const countdownEnd = ref(0)
const hitKey = ref(0)
const tapCount = ref(0)
const tps = ref(0)
const tapTimes: number[] = []

let flushTimer = 0
let clockTimer = 0
let pending = 0
let seq = 0

const state = computed(() => store.race?.state ?? 'idle')
const me = computed(() => store.me)
const inRace = computed(() => !!store.me?.inRace)
const pct = computed(() => Math.min(100, Math.round((store.me?.p ?? 0) / 10)))
const rank = computed(() => store.me?.rank ?? 0)
const total = computed(() => store.me?.total ?? store.race?.total ?? 0)
const myAvatar = computed(() =>
  store.config?.avatars.find((a) => a.key === store.participant?.avatarKey),
)

const countdownLeft = computed(() => {
  now.value
  if (state.value !== 'countdown') return 0
  return Math.max(0, Math.ceil((countdownEnd.value - Date.now()) / 1000))
})

const canTap = computed(() => state.value === 'running' && inRace.value)

const speedLabel = computed(() => {
  if (state.value === 'result') return inRace.value ? '完赛' : '—'
  if (state.value !== 'running' || !inRace.value) return '—'
  const v = store.me?.speed ?? 0
  if (v >= 3) return '飞'
  if (v >= 2.4) return '快'
  if (v >= 1.5) return '稳'
  return '慢'
})

const speedValue = computed(() => (store.me?.speed ?? 0).toFixed(1))

function medalOf(rank: number): 'gold' | 'silver' | 'bronze' {
  return rank === 1 ? 'gold' : rank === 2 ? 'silver' : 'bronze'
}

function medalWord(rank: number): string {
  return rank === 1 ? 'GOLD' : rank === 2 ? 'SILVER' : 'BRONZE'
}

const elapsedText = computed(() => {
  const ms = store.me?.ms ?? 0
  return ms ? (ms / 1000).toFixed(1) : ''
})

const statusText = computed(() => {
  if (!store.connected) return '连接中…'
  if (state.value === 'ready') return '已进入比赛页面 · 等待主持人发令'
  if (state.value === 'countdown') return '灵羊启运 · 各就各位'
  if (state.value === 'running') return '点击越快，小羊跑得越快'
  if (state.value === 'settling') return '冲线中…'
  if (state.value === 'result') return '祥羊献瑞 · 感谢每一位同事'
  return '等待主持人开始'
})

watch(
  () => store.race?.state,
  (s) => {
    if (s === 'countdown') {
      countdownEnd.value = Date.now() + (store.race?.countdownMs ?? 5000)
    }
  },
  { immediate: true },
)

watch(
  () => store.race?.sessionId,
  () => {
    pending = 0
    tapCount.value = 0
  },
)

function recordPulse() {
  tapTimes.push(performance.now())
}

function tap() {
  if (!canTap.value) return
  pending += 1
  tapCount.value += 1
  recordPulse()
  hitKey.value += 1
  ;(navigator as Navigator & { vibrate?: (ms: number) => boolean }).vibrate?.(8)
}

function flush() {
  while (pending > 0) {
    const n = Math.min(4, pending)
    pending -= n
    seq = Math.max(seq + 1, Date.now())
    sendTap(seq, n)
  }
}

onMounted(() => {
  clockTimer = window.setInterval(() => {
    now.value = Date.now()
    const cutoff = performance.now() - 1000
    while (tapTimes.length && tapTimes[0] < cutoff) tapTimes.shift()
    tps.value = tapTimes.length
  }, 200)
  flushTimer = window.setInterval(flush, 100)
})

onBeforeUnmount(() => {
  flush()
  window.clearInterval(clockTimer)
  window.clearInterval(flushTimer)
})
</script>

<template>
  <div class="h5-page game-page">
    <header class="game-top">
      <button class="back" aria-label="返回" @click="router.push('/home')">‹</button>
      <div class="top-title">
        小羊竞速
        <span>点击</span>
      </div>
      <div class="top-total">{{ total }} 只</div>
    </header>

    <div class="stats">
      <div>
        <span>我的名次</span>
        <b>{{ inRace && state !== 'ready' && state !== 'countdown' ? rank : '—' }}<small v-if="inRace && state !== 'ready' && state !== 'countdown'">/{{ total }}</small></b>
      </div>
      <div>
        <span>进度</span>
        <b>{{ pct }}<small>%</small></b>
      </div>
      <div>
        <span>速度</span>
        <b class="word">{{ speedLabel }}</b>
        <small v-if="state === 'running' && inRace">{{ speedValue }} m/s</small>
      </div>
    </div>
    <div class="progress"><i :style="{ width: pct + '%' }"></i></div>

    <main class="stage">
      <div v-if="state === 'idle'" class="wait-card">
        <p class="eyebrow">等待开赛</p>
        <div class="wait-sheep"><SheepIcon :avatar="myAvatar" :size="150" /></div>
        <h2>{{ store.participant?.englishName || store.participant?.lotteryName || '同事' }}</h2>
        <p>主持人开始后，这里会变成你的控制器。</p>
        <button class="btn" @click="router.push('/home')">返回会场</button>
      </div>

      <div v-else-if="state === 'ready'" class="wait-card ready-card">
        <template v-if="inRace">
          <p class="eyebrow">已进入比赛页面</p>
          <div class="wait-sheep"><SheepIcon :avatar="myAvatar" :size="150" /></div>
          <h2>已就位 · 等待发令</h2>
          <p>请拿好手机不要退出，主持人确认大家都进来后，会开始 5 秒倒计时。</p>
        </template>
        <template v-else>
          <p class="eyebrow">本场进行中</p>
          <div class="wait-sheep"><SheepIcon :avatar="myAvatar" :size="130" muted /></div>
          <h2>你在下一场参赛</h2>
          <p>本场选手正在进入比赛页面，下一场轮到你。</p>
        </template>
      </div>

      <div v-else-if="state === 'countdown'" class="countdown-card">
        <div class="count-num">{{ countdownLeft > 0 ? countdownLeft : 'GO' }}</div>
        <p>灵羊启运 · 各就各位</p>
        <SheepIcon :avatar="myAvatar" :size="120" />
      </div>

      <div v-else-if="state === 'settling'" class="wait-card">
        <p class="eyebrow">冲线</p>
        <div class="wait-sheep"><SheepIcon :avatar="myAvatar" :size="140" /></div>
        <h2>正在结算…</h2>
        <p>看看是哪只小羊最先撞线。</p>
      </div>

      <div v-else-if="state === 'result'" class="result-card">
        <p class="eyebrow">本场成绩</p>
        <template v-if="inRace">
          <div v-if="rank >= 1 && rank <= 3" class="rank-crown">
            <CrownSheep :medal="medalOf(rank)" :size="140" />
            <span class="medal-word">{{ medalWord(rank) }}</span>
          </div>
          <div v-else class="rank-big">{{ rank }}<small>/{{ total }}</small></div>
          <p class="result-line">
            {{ me?.fin ? `用时 ${elapsedText} 秒` : `跑完 ${pct}%` }}
          </p>
          <p class="result-quote">祥羊献瑞 · 羊气冲天</p>
        </template>
        <template v-else>
          <div class="rank-big">—</div>
          <p class="result-line">本场未参赛，下一场再来</p>
        </template>
        <button class="btn primary" @click="router.push('/home')">返回会场</button>
      </div>

      <div v-else-if="state === 'running' && !inRace" class="wait-card">
        <p class="eyebrow">本场进行中</p>
        <div class="wait-sheep"><SheepIcon :avatar="myAvatar" :size="130" muted /></div>
        <h2>你在下一场参赛</h2>
        <p>本场已经开跑，先看看大家的成绩，下一场轮到你。</p>
        <button class="btn" @click="router.push('/home')">返回会场</button>
      </div>

      <div v-else-if="canTap" class="tap-stage">
        <div class="tap-meta">
          <span>连续点击小羊 · {{ tps }} 次/秒</span>
          <b>{{ tapCount }} 次</b>
        </div>
        <button
          class="tap-btn"
          type="button"
          @pointerdown.prevent="tap"
          @contextmenu.prevent
        >
          <span :key="'r' + hitKey" class="tap-ring"></span>
          <SheepIcon :avatar="myAvatar" :size="220" />
          <span :key="'p' + hitKey" class="plus">+1</span>
        </button>
        <p class="tap-tip">点得越快，小羊跑得越快</p>
      </div>

    </main>

    <footer class="game-foot">
      <span><i class="conn-dot" :class="{ on: store.connected }"></i>{{ store.connected ? '已连接现场' : '连接中…' }}</span>
      <span>{{ statusText }}</span>
    </footer>
  </div>
</template>

<style scoped>
.game-page {
  display: flex;
  flex-direction: column;
}

.game-top {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 42px;
  flex: none;
}

.back {
  width: 34px;
  height: 34px;
  border: 1px solid rgba(201, 150, 60, 0.35);
  border-radius: 50%;
  background: transparent;
  color: var(--gold-2);
  font-size: 24px;
  line-height: 1;
  padding: 0 0 3px;
}

.top-title {
  font-family: var(--serif);
  font-size: 17px;
  letter-spacing: 0.1em;
  color: var(--paper);
}

.top-title span {
  margin-left: 6px;
  font-family: var(--sans);
  font-size: 9px;
  letter-spacing: 0.1em;
  color: var(--gold);
  border: 1px solid rgba(201, 150, 60, 0.4);
  padding: 1px 5px;
}

.top-total {
  margin-left: auto;
  font-size: 10px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1px;
  margin-top: 12px;
  background: rgba(201, 150, 60, 0.24);
  border: 1px solid rgba(201, 150, 60, 0.24);
}

.stats div {
  background: rgba(92, 16, 13, 0.55);
  padding: 7px 11px;
}

.stats span {
  display: block;
  font-size: 9px;
  letter-spacing: 0.12em;
  color: var(--muted);
}

.stats b {
  display: block;
  margin-top: 1px;
  font-family: var(--serif);
  font-size: 24px;
  line-height: 1.2;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.stats b.word {
  font-size: 20px;
  letter-spacing: 0.1em;
}

.stats small {
  font-family: var(--sans);
  font-size: 10px;
  color: var(--muted);
}

.progress {
  height: 5px;
  margin-top: 8px;
  background: rgba(201, 150, 60, 0.16);
  border-radius: 3px;
  overflow: hidden;
}

.progress i {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, #a9761f, #e6c17c);
  border-radius: 3px;
  transition: width 0.3s linear;
}

.stage {
  flex: 1;
  min-height: 0;
  display: grid;
  place-items: center;
  padding: 14px 0 8px;
}

.wait-card,
.countdown-card,
.result-card {
  width: 100%;
  max-width: 340px;
  text-align: center;
}

.wait-card {
  padding: 24px 20px;
  border: 1px solid rgba(201, 150, 60, 0.34);
  background: rgba(255, 239, 213, 0.05);
}

.eyebrow {
  margin: 0;
  font-size: 10px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.wait-sheep {
  display: grid;
  place-items: center;
  margin: 10px 0 4px;
}

.wait-card h2 {
  margin: 0;
  font-family: var(--serif);
  font-size: 30px;
  letter-spacing: 0.08em;
  color: #fbf1dc;
}

.wait-card p {
  margin: 8px 0 18px;
  font-size: 12px;
  line-height: 1.8;
  color: rgba(247, 239, 223, 0.66);
}

.countdown-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.count-num {
  font-family: var(--serif);
  font-size: 148px;
  font-weight: 900;
  line-height: 1;
  color: var(--gold-2);
  text-shadow: 0 0 50px rgba(235, 203, 134, 0.35);
}

.countdown-card p {
  margin: 0 0 12px;
  font-family: var(--serif);
  font-size: 17px;
  letter-spacing: 0.16em;
  color: var(--gold-2);
}

.result-card {
  padding: 24px 20px;
  border: 1px solid rgba(235, 203, 134, 0.5);
  background: linear-gradient(170deg, rgba(255, 239, 213, 0.12), rgba(255, 239, 213, 0.03));
}

.rank-big {
  margin: 8px 0 2px;
  font-family: var(--serif);
  font-size: 92px;
  line-height: 1;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.rank-crown {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  margin: 4px 0 0;
}

.medal-word {
  font-family: var(--serif);
  font-size: 13px;
  letter-spacing: 0.32em;
  color: var(--gold-2);
}

.rank-big small {
  font-family: var(--sans);
  font-size: 16px;
  color: var(--muted);
}

.result-line {
  margin: 4px 0 0;
  font-size: 13px;
  letter-spacing: 0.08em;
  color: rgba(247, 239, 223, 0.78);
}

.result-quote {
  margin: 16px 0 20px;
  font-family: var(--serif);
  font-size: 14px;
  letter-spacing: 0.2em;
  color: var(--gold);
}

.tap-stage {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.tap-meta {
  width: 100%;
  display: flex;
  justify-content: space-between;
  padding: 0 2px;
  font-size: 10px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.tap-meta b {
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.tap-btn {
  position: relative;
  width: min(78vw, 320px);
  aspect-ratio: 1;
  display: grid;
  place-items: center;
  margin: 4px 0;
  border: 1px solid rgba(235, 203, 134, 0.55);
  border-radius: 50%;
  background:
    radial-gradient(circle at 50% 38%, rgba(235, 203, 134, 0.22), transparent 58%),
    radial-gradient(circle at 50% 50%, #c22a22, #6e120f 72%);
  box-shadow: 0 18px 50px rgba(0, 0, 0, 0.4), inset 0 0 40px rgba(235, 203, 134, 0.08);
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  transition: transform 0.08s ease;
}

.tap-btn:active {
  transform: scale(0.965);
}

.tap-ring {
  position: absolute;
  inset: -7px;
  border: 2px solid rgba(235, 203, 134, 0.55);
  border-radius: 50%;
  animation: ring 0.45s ease-out forwards;
  pointer-events: none;
}

@keyframes ring {
  from {
    transform: scale(0.94);
    opacity: 0.9;
  }
  to {
    transform: scale(1.1);
    opacity: 0;
  }
}

.plus {
  position: absolute;
  top: 18%;
  left: 50%;
  transform: translateX(-50%);
  font-family: var(--serif);
  font-size: 26px;
  color: var(--gold-2);
  animation: floatUp 0.6s ease-out forwards;
  pointer-events: none;
}

@keyframes floatUp {
  from {
    opacity: 1;
    transform: translate(-50%, 0);
  }
  to {
    opacity: 0;
    transform: translate(-50%, -46px);
  }
}

.tap-tip {
  margin: 2px 0 0;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--muted);
}


.game-foot {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-top: 10px;
  border-top: 1px solid rgba(201, 150, 60, 0.18);
  font-size: 9px;
  letter-spacing: 0.06em;
  color: var(--muted);
}
</style>
