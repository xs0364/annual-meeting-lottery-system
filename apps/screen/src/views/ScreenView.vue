<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import CelebrationOverlay from '../components/CelebrationOverlay.vue'
import DanmakuLayer from '../components/DanmakuLayer.vue'
import CrownSheep from '../components/CrownSheep.vue'
import HostBar from '../components/HostBar.vue'
import LotteryScene from '../components/LotteryScene.vue'
import QrPanel from '../components/QrPanel.vue'
import RaceTrack from '../components/RaceTrack.vue'
import RankPanel from '../components/RankPanel.vue'
import SheepAmbient from '../components/SheepAmbient.vue'
import SheepDoor from '../components/SheepDoor.vue'
import SigninWall from '../components/SigninWall.vue'
import SpecialSettlement from '../components/SpecialSettlement.vue'
import SheepIcon from '../components/SheepIcon.vue'
import { api } from '../lib/api'
import { Realtime } from '../lib/realtime'
import {
  emptyRace,
  type ChargeDone,
  type ChargeState,
  type Danmaku,
  type EventConfig,
  type LiveDanmaku,
  type LotteryParticipant,
  type CheerMsg,
  type LotteryState,
  type Participant,
  type Race,
  type RacePlayer,
  type ScreenState,
} from '../lib/types'

const config = ref<EventConfig | null>(null)
const participants = ref<Participant[]>([])
const stage = ref('warmup')
const race = ref<Race>(emptyRace())
const count = ref(0)
const clock = ref('')
const countdownEnd = ref(0)
const nowTick = ref(Date.now())
const resultTop = ref<RacePlayer[]>([])
const resultElapsed = ref(0)
const canvasEl = ref<HTMLElement | null>(null)
const danmakuMessages = ref<LiveDanmaku[]>([])
const lottery = ref<LotteryState | null>(null)
const charge = ref<ChargeState | null>(null)
const chargeDoneSeq = ref(0)
const cheerMsg = ref<CheerMsg | null>(null)
let cheerKey = 0
const lastChargeDone = ref<ChargeDone | null>(null)
const slamSeq = ref(0)
const celebrateSeq = ref(0)
const celebration = ref<{
  winners: LotteryParticipant[]
  prizeName: string
  prizeKey: string
} | null>(null)
const isFullscreen = ref(false)
// 特等奖第 3、4 个字母之间的「2027 羊门」环节：LotteryLetters 触发 → SheepDoor 播放 → 回传 doorDone
const doorActive = ref(false)
const doorDone = ref(false)

function onDoor() {
  doorActive.value = true
  doorDone.value = false
}

function onDoorDone() {
  // 白场过渡开始：先让下层特等奖界面进入第 4 关待开始，羊门继续盖在上面淡出
  doorDone.value = true
}

function onDoorGone() {
  doorActive.value = false
}

watch(stage, (s) => {
  if (s !== 'lottery') {
    doorActive.value = false
    doorDone.value = false
  }
})

function syncFullscreen() {
  isFullscreen.value = !!document.fullscreenElement
}

async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) {
      await document.exitFullscreen()
    } else {
      await document.documentElement.requestFullscreen()
    }
  } catch (error) {
    console.warn('fullscreen failed', error)
  }
}

function onFullscreenKey(e: KeyboardEvent) {
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const target = e.target as HTMLElement | null
  if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
  if (e.key.toLowerCase() === 'f') {
    e.preventDefault()
    void toggleFullscreen()
  }
}

let rt: Realtime | null = null
let clockTimer = 0
let tickTimer = 0
let danmakuCursor = 0
let celebrationTimer = 0
const danmakuTimers = new Map<string, number>()

const avatars = computed(() => config.value?.avatars ?? [])
const avatarMap = computed(() => Object.fromEntries(avatars.value.map((a) => [a.key, a])))
const slogans = computed(() => config.value?.event.slogans ?? ['祥羊献瑞', '灵羊启运', '羊气冲天'])
const h5Url = computed(() => config.value?.h5Url ?? '')
const eventCode = computed(() => config.value?.event.code ?? 'NH2027')
const company = computed(
  () => config.value?.event.companyName ?? '示例科技有限公司',
)

const heroLede = computed(() =>
  count.value === 0
    ? '扫码签到，成为今晚第一位上墙的同事。'
    : `扫码签到，领走你的小羊。今晚，和 ${count.value} 位同事一起跑进新的一年。`,
)

const countdownLeft = computed(() => {
  nowTick.value
  if (race.value.state !== 'countdown') return 0
  return Math.max(0, Math.ceil((countdownEnd.value - Date.now()) / 1000))
})

const podium = computed(() => {
  const source = resultTop.value.length ? resultTop.value : race.value.players
  return [...source].sort((a, b) => a.rank - b.rank).slice(0, 3)
})

const rest = computed(() => {
  const source = resultTop.value.length ? resultTop.value : race.value.players
  return [...source].sort((a, b) => a.rank - b.rank).slice(3, 10)
})

const qrSrc = computed(
  () => `/api/qr?url=${encodeURIComponent(`${h5Url.value}/?e=${encodeURIComponent(eventCode.value)}`)}`,
)

const chargePct = computed(() => {
  const c = charge.value
  if (!c?.open || !c.target) return 0
  return Math.min(100, Math.round((c.taps / c.target) * 100))
})

function placementStat(p?: RacePlayer) {
  if (!p) return ''
  return p.ms != null ? `${(p.ms / 1000).toFixed(1)}s` : `${Math.round(p.p / 10)}%`
}

const elapsedText = computed(() => {
  const ms = resultElapsed.value || race.value.elapsedMs || 0
  const total = Math.floor(ms / 1000)
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`
})

function applyConfig(cfg: EventConfig) {
  config.value = cfg
  stage.value = cfg.stage
  race.value = cfg.race
  count.value = cfg.counts.signin
  if (cfg.race.state === 'countdown') {
    countdownEnd.value = Date.now() + (cfg.race.countdownMs ?? 5000)
  }
}

function fit() {
  if (!canvasEl.value) return
  const scale = Math.min(window.innerWidth / 1920, window.innerHeight / 1080)
  canvasEl.value.style.transform = `scale(${scale})`
}

function onRaceState(data: Partial<Race>) {
  race.value = { ...race.value, ...data }
  if (data.state === 'countdown' && data.countdownMs) {
    countdownEnd.value = Date.now() + data.countdownMs
  }
  if (data.state === 'idle') {
    resultTop.value = []
    resultElapsed.value = 0
  }
}

function onRaceFinish(data: { top: RacePlayer[]; elapsedMs: number }) {
  resultTop.value = data.top ?? []
  resultElapsed.value = data.elapsedMs ?? 0
  race.value = { ...race.value, state: 'result' }
}

function removeDanmaku(key: string) {
  danmakuMessages.value = danmakuMessages.value.filter((m) => m.key !== key)
  const timer = danmakuTimers.get(key)
  if (timer) {
    window.clearTimeout(timer)
    danmakuTimers.delete(key)
  }
}

function resetDanmaku() {
  for (const timer of danmakuTimers.values()) window.clearTimeout(timer)
  danmakuTimers.clear()
  danmakuMessages.value = []
}

function onDanmaku(data: unknown) {
  const d = data as Danmaku
  if (!d?.content) return
  const warm = stage.value === 'warmup'
  const tracks = warm ? 4 : 10
  const gap = warm ? 96 : 88
  const top = (danmakuCursor++ % tracks) * gap
  const duration = Math.min(14, 10 + d.content.length * 0.12)
  const key = `dm-${d.id}-${Date.now()}-${danmakuCursor}`
  danmakuMessages.value.push({ ...d, key, top, duration })
  if (danmakuMessages.value.length > 24) {
    removeDanmaku(danmakuMessages.value[0].key)
  }
  const timer = window.setTimeout(() => removeDanmaku(key), duration * 1000 + 800)
  danmakuTimers.set(key, timer)
}

onMounted(async () => {
  fit()
  window.addEventListener('resize', fit)
  document.addEventListener('fullscreenchange', syncFullscreen)
  window.addEventListener('keydown', onFullscreenKey)
  syncFullscreen()

  clock.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  clockTimer = window.setInterval(() => {
    clock.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  }, 1000)
  tickTimer = window.setInterval(() => {
    nowTick.value = Date.now()
  }, 200)

  try {
    const state = await api<ScreenState>('/api/screen/state')
    applyConfig(state.config)
    participants.value = state.participants
    lottery.value = state.lottery
  } catch (error) {
    console.error('screen state failed', error)
  }

  rt = new Realtime('/ws?role=screen')
  rt.on('hello', (data) => {
    const hello = data as { config: EventConfig; lottery?: LotteryState }
    if (hello?.config) {
      applyConfig(hello.config)
    }
    if (hello?.lottery) {
      lottery.value = hello.lottery
      charge.value = hello.lottery.charge ?? null
    }
  })
  rt.on('signin.new', (data) => {
    const p = data as Participant
    if (!participants.value.some((x) => x.id === p.id)) participants.value.push(p)
    count.value = Math.max(count.value, participants.value.length)
  })
  rt.on('signin.reset', () => {
    participants.value = []
    count.value = 0
  })
  rt.on('signin.count', (data) => {
    count.value = (data as { count: number }).count
  })
  rt.on('stage.changed', (data) => {
    stage.value = (data as { stage: string }).stage
  })
  rt.on('mode.changed', () => {
    // 总控台切换现场模式 / 测试模式：整页重连到新环境，加载对应快照
    window.location.reload()
  })
  rt.on('race.state', (data) => onRaceState(data as Partial<Race>))
  rt.on('race.tick', (data) => {
    race.value = data as Race
  })
  rt.on('race.finish', (data) => onRaceFinish(data as { top: RacePlayer[]; elapsedMs: number }))
  rt.on('danmaku.new', onDanmaku)
  rt.on('danmaku.reset', resetDanmaku)
  rt.on('lottery.started', (data) => {
    const d = data as LotteryState
    lottery.value = d
    charge.value = d.charge ?? null
  })
  rt.on('lottery.drawn', (data) => {
    lottery.value = data as LotteryState
  })
  rt.on('lottery.cheer', (data) => {
    cheerKey += 1
    cheerMsg.value = { ...(data as CheerMsg), key: cheerKey }
  })
  rt.on('lottery.charge', (data) => {
    charge.value = data as ChargeState
  })
  rt.on('lottery.chargeDone', (data) => {
    const d = data as ChargeDone
    lastChargeDone.value = d
    charge.value = d
    chargeDoneSeq.value += 1
  })
  rt.on('lottery.lucky', (data) => {
    const d = data as { snapshot: LotteryState }
    if (d?.snapshot) lottery.value = d.snapshot
  })
  rt.on('lottery.finished', (data) => {
    const d = data as LotteryState
    lottery.value = d
    if (d.status === 'done' && d.prizeKey === 'special' && d.currentWinners?.[0]) {
      const w = d.currentWinners[0]
      celebrate(w, w.item || d.prize?.name || '特等奖', 'special')
    }
  })
  rt.on('lottery.reset', (data) => {
    lottery.value = data as LotteryState
    charge.value = null
    lastChargeDone.value = null
    cheerMsg.value = null
    doorActive.value = false
    doorDone.value = false
    window.clearTimeout(revealTimer)
    revealQueue.clear()
    revealKey = ''
  })
  rt.connect()
})

function celebrateMany(winners: LotteryParticipant[], prizeName: string, prizeKey = '') {
  if (!winners.length) return
  celebration.value = { winners, prizeName, prizeKey }
  celebrateSeq.value += 1
  window.clearTimeout(celebrationTimer)
  // 特等奖用专属结算画面，多停留一会儿让全场看清；其余奖项保持 3.8 秒
  celebrationTimer = window.setTimeout(
    () => {
      celebration.value = null
    },
    prizeKey === 'special' ? 15000 : 3800,
  )
}

function celebrate(winner: LotteryParticipant, prizeName: string, prizeKey = '') {
  celebrateMany([winner], prizeName, prizeKey)
}

function closeCelebration() {
  celebration.value = null
  window.clearTimeout(celebrationTimer)
}

function onCelebrate(winner: LotteryParticipant) {
  const key = lottery.value?.prizeKey || ''
  celebrate(winner, winner.item || lottery.value?.prize?.name || '', key)
  onReveal(winner)
}

function onCelebrateMany(payload: { winners: LotteryParticipant[]; prizeName: string }) {
  celebrateMany(payload.winners, payload.prizeName, lottery.value?.prizeKey || '')
}

// ---------- 大屏正式揭晓 → 通知后端只给中奖者本人手机推全屏中奖页 ----------
let revealTimer = 0
let revealKey = ''
const revealQueue = new Set<number>()

function onReveal(winner: LotteryParticipant | null | undefined) {
  if (!winner || !winner.id) return
  const key = lottery.value?.prizeKey || ''
  if (!key) return
  if (revealKey && revealKey !== key) revealQueue.clear()
  revealKey = key
  revealQueue.add(winner.id)
  window.clearTimeout(revealTimer)
  // 同一瞬间揭晓多位（如阳光普照一批 3 位）时合并成一次请求
  revealTimer = window.setTimeout(() => {
    const ids = [...revealQueue]
    revealQueue.clear()
    if (!ids.length) return
    void api('/api/control/lottery/reveal', {
      method: 'POST',
      body: JSON.stringify({ prizeKey: revealKey, participantIds: ids }),
    }).catch((error) => console.error('reveal report failed', error))
  }, 120)
}

// 二等奖自动命中：不弹全屏庆祝（不打断 10 秒一波的节奏），只触发背景烟花涟漪，同时通知后端推手机
function onSpark(winner?: LotteryParticipant) {
  celebrateSeq.value += 1
  if (winner) onReveal(winner)
}

function onSlam() {
  slamSeq.value += 1
}

function onLotteryLeap() {
  rt?.send({ type: 'lottery.leap' })
}

async function onChargeOpen(payload: { no: number; total: number; final: boolean }) {
  try {
    await api('/api/control/lottery/charge', {
      method: 'POST',
      body: JSON.stringify({ action: 'open', ...payload }),
    })
  } catch (error) {
    console.error('charge open failed', error)
  }
}

function onLetter(data: { letter: string; no: number; total: number }) {
  rt?.send({ type: 'lottery.letter', data })
}

async function onLotteryFinished(pairs?: { participantId: number; item: string }[]) {
  if (lottery.value?.status !== 'active') return
  try {
    if (Array.isArray(pairs) && pairs.length) {
      await api('/api/control/lottery/connect_result', {
        method: 'POST',
        body: JSON.stringify({ pairs }),
      })
    } else {
      await api('/api/control/lottery/finish', { method: 'POST' })
    }
  } catch (error) {
    console.error('lottery finish failed', error)
  }
}

onBeforeUnmount(() => {
  rt?.close()
  window.clearInterval(clockTimer)
  window.clearInterval(tickTimer)
  window.removeEventListener('resize', fit)
  document.removeEventListener('fullscreenchange', syncFullscreen)
  window.removeEventListener('keydown', onFullscreenKey)
  resetDanmaku()
  window.clearTimeout(celebrationTimer)
  window.clearTimeout(revealTimer)
})
</script>

<template>
  <div class="viewport">
    <div ref="canvasEl" class="canvas">
      <SheepAmbient
        :stage="stage"
        :charge-pct="chargePct"
        :slam-seq="slamSeq"
        :celebrate-seq="celebrateSeq"
      />

      <div v-if="config?.systemMode === 'test'" class="test-ribbon">测试模式 · 仅供彩排 · 不计入正式抽奖</div>

      <header class="topbar">
        <div class="brand">
          <div class="brand-text">
            <b>{{ company }}</b>
            <span>{{ config?.event.name || '2027 企业年会' }} · {{ config?.event.theme || '丁未羊年' }}</span>
          </div>
        </div>
        <div class="slogans">
          <span v-for="(s, i) in slogans" :key="s"><i v-if="i"></i>{{ s }}</span>
        </div>
        <div class="top-meta">
          <span class="clock">{{ clock }}</span>
          <span class="signed">已签到 <b>{{ count }}</b></span>
          <button
            class="fs-btn"
            type="button"
            :title="isFullscreen ? '退出全屏（Esc）' : '浏览器全屏（快捷键 F）'"
            :aria-label="isFullscreen ? '退出全屏' : '进入浏览器全屏'"
            @click="toggleFullscreen"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path v-if="isFullscreen" d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" />
              <path v-else d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
            </svg>
            <span>{{ isFullscreen ? '退出全屏' : '全屏' }}</span>
          </button>
        </div>
      </header>

      <main v-if="stage === 'warmup'" class="scene warmup">
        <div class="warmup-qr">
          <QrPanel :h5-url="h5Url" :event-code="eventCode" :count="count" />
        </div>
        <section class="wall-section warmup-wall">
          <div class="wall-head">
            <h2>签到墙</h2>
            <span>已有 <b>{{ count }}</b> 位同事上墙</span>
          </div>
          <SigninWall :participants="participants" :avatars="avatars" />
        </section>
      </main>

      <main v-else-if="stage === 'game'" class="scene game">
        <RaceTrack :race="race" :avatars="avatars" />
        <RankPanel :race="race" :avatars="avatars" :h5-url="h5Url" :event-code="eventCode" />
      </main>

      <main v-else class="scene lottery">
        <LotteryScene
          :lottery="lottery"
          :avatars="avatars"
          :charge="charge"
          :charge-done-seq="chargeDoneSeq"
          :charge-done="lastChargeDone"
          :cheer="cheerMsg"
          :door-done="doorDone"
          @finished="onLotteryFinished"
          @reveal="onReveal"
          @celebrate="onCelebrate"
          @celebrate-many="onCelebrateMany"
          @spark="onSpark"
          @leap="onLotteryLeap"
          @charge="onChargeOpen"
          @letter="onLetter"
          @slam="onSlam"
          @door="onDoor"
        />
      </main>

      <DanmakuLayer
        v-if="stage !== 'lottery'"
        :messages="danmakuMessages"
        :avatars="avatars"
        :stage="stage"
        @done="removeDanmaku"
      />

      <footer class="ticker">
        <span v-for="s in slogans" :key="s">{{ s }}</span>
        <span class="ticker-hint">微信扫码签到 · 发弹幕上大屏</span>
      </footer>

      <div v-if="stage === 'game' && race.state === 'ready'" class="ready-banner">
        <b>选手入场中</b>
        <span>{{ race.total }} 只小羊已加入 · 请打开手机进入比赛页面，等待主持人确认后开始 5 秒倒计时</span>
      </div>

      <div v-if="stage === 'game' && race.state === 'countdown'" class="overlay countdown">
        <div class="count-num">{{ countdownLeft > 0 ? countdownLeft : 'GO' }}</div>
        <p>灵羊启运 · 各就各位</p>
        <span>点击模式 · {{ race.total }} 只小羊</span>
      </div>

      <div v-if="stage === 'game' && race.state === 'result'" class="overlay result">
        <p class="result-eyebrow">本场魁首</p>
        <h2>{{ podium[0]?.name || '——' }}</h2>
        <p class="result-sub">祥羊献瑞 · 羊气冲天</p>

        <div class="podium">
          <div class="place second">
            <CrownSheep class="place-crown" medal="silver" :size="60" />
            <SheepIcon :avatar="avatarMap[podium[1]?.avatar || '']" :size="104" />
            <b>{{ podium[1]?.name || '——' }}</b>
            <small>{{ placementStat(podium[1]) }}</small>
          </div>
          <div class="place first">
            <CrownSheep class="place-crown" medal="gold" :size="76" />
            <SheepIcon :avatar="avatarMap[podium[0]?.avatar || '']" :size="136" />
            <b>{{ podium[0]?.name || '——' }}</b>
            <small>{{ placementStat(podium[0]) }}</small>
          </div>
          <div class="place third">
            <CrownSheep class="place-crown" medal="bronze" :size="60" />
            <SheepIcon :avatar="avatarMap[podium[2]?.avatar || '']" :size="96" />
            <b>{{ podium[2]?.name || '——' }}</b>
            <small>{{ placementStat(podium[2]) }}</small>
          </div>
        </div>

        <div v-if="rest.length" class="rest">
          <span v-for="p in rest" :key="p.pid"><b>{{ p.rank }}</b>{{ p.name }}</span>
        </div>

        <div class="result-foot">用时 {{ elapsedText }} · 共 {{ race.total }} 只小羊</div>

        <div v-if="h5Url" class="result-qr">
          <img :src="qrSrc" alt="扫码进入" />
          <div>
            <b>扫码进入</b>
            <span>签到 / 回到赛道</span>
          </div>
        </div>
      </div>

      <HostBar :stage="stage" :race="race" :lottery="lottery" :charge="charge" />

      <SheepDoor v-if="doorActive" @done="onDoorDone" @gone="onDoorGone" />

      <SpecialSettlement
        v-if="celebration && celebration.prizeKey === 'special' && celebration.winners[0]"
        :winner="celebration.winners[0]"
        :prize-name="celebration.prizeName"
        :avatars="avatars"
        @close="closeCelebration"
      />
      <CelebrationOverlay
        v-else-if="celebration"
        :winners="celebration.winners"
        :prize-name="celebration.prizeName"
        @close="closeCelebration"
      />
    </div>
  </div>
</template>

<style scoped>
.viewport {
  position: fixed;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: #3a0907;
}

.canvas {
  position: relative;
  width: 1920px;
  height: 1080px;
  flex: none;
  display: flex;
  flex-direction: column;
  transform-origin: center center;
  overflow: hidden;
  background:
    radial-gradient(1200px 620px at 72% -14%, rgba(235, 203, 134, 0.24), transparent 62%),
    radial-gradient(1000px 560px at 18% -8%, rgba(255, 96, 72, 0.22), transparent 66%),
    radial-gradient(900px 520px at 4% 108%, rgba(214, 44, 34, 0.5), transparent 70%),
    linear-gradient(158deg, #b82a22 0%, #961a15 52%, #74120f 100%);
}

.canvas::before {
  z-index: 0;
  content: '羊';
  position: absolute;
  right: -30px;
  top: 110px;
  font-family: var(--serif);
  font-size: 540px;
  font-weight: 900;
  line-height: 1;
  color: transparent;
  -webkit-text-stroke: 1.5px rgba(235, 203, 134, 0.07);
  pointer-events: none;
}

.canvas > .topbar,
.canvas > .scene,
.canvas > .ticker,
.canvas > :deep(.sheep-ambient) {
  position: relative;
  z-index: 1;
}

/* 弹幕组件自身已是 absolute 定位（z-index:4），这里只保留层级，不能覆盖 position，否则会变成 relative 被 overflow 裁掉 */
.canvas > :deep(.danmaku-layer) {
  z-index: 4;
}

.topbar,
.ticker {
  background-color: rgba(54, 9, 7, 0.42);
  backdrop-filter: blur(6px);
}

.topbar {
  height: 84px;
  flex: none;
  display: flex;
  align-items: center;
  gap: 30px;
  padding: 0 56px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.28);
  background: rgba(64, 10, 8, 0.3);
}

.brand {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}



.brand-text b {
  display: block;
  font-family: var(--serif);
  font-size: 25.2px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: #fbf0da;
  white-space: nowrap;
}

.brand-text span {
  display: block;
  margin-top: 2px;
  font-size: 13.2px;
  letter-spacing: 0.16em;
  color: var(--gold-2);
  text-shadow: 0 1px 6px rgba(255, 196, 96, 0.32);
}

.slogans {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 16px;
  font-family: var(--serif);
  font-size: 20.4px;
  letter-spacing: 0.16em;
  color: var(--gold-2);
  white-space: nowrap;
}

.slogans span {
  display: inline-flex;
  align-items: center;
  gap: 16px;
}

.slogans i {
  width: 4px;
  height: 4px;
  background: var(--gold);
  transform: rotate(45deg);
}

.top-meta {
  display: flex;
  align-items: center;
  gap: 24px;
  padding-left: 24px;
  border-left: 1px solid rgba(201, 150, 60, 0.28);
}

.clock {
  font-family: var(--serif);
  font-size: 31.2px;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.signed {
  font-size: 15.6px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.signed b {
  font-family: var(--serif);
  font-size: 28.8px;
  color: var(--paper);
  font-variant-numeric: tabular-nums;
}

.fs-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background: rgba(72, 13, 11, 0.35);
  color: var(--gold-2);
  font-family: var(--sans);
  font-size: 13.2px;
  letter-spacing: 0.08em;
  cursor: pointer;
  transition: background 0.2s ease, border-color 0.2s ease;
}

.fs-btn:hover {
  background: rgba(201, 150, 60, 0.2);
  border-color: rgba(255, 238, 200, 0.85);
}

.fs-btn svg {
  width: 16px;
  height: 16px;
  display: block;
}

.scene {
  flex: 1;
  min-height: 0;
  padding: 24px 56px 12px;
}

.warmup {
  position: relative;
  display: block;
}

.warmup-qr {
  position: absolute;
  top: 18px;
  right: 56px;
  z-index: 4;
  transform: scale(0.82);
  transform-origin: top right;
}

.warmup-wall {
  position: absolute !important;
  left: 56px;
  right: 56px;
  bottom: 12px;
  width: auto;
  height: 352px;
  z-index: 4;
  flex: none !important;
  padding: 10px 14px 12px !important;
  border: 1px solid rgba(235, 203, 134, 0.42) !important;
  border-radius: 4px;
  background: linear-gradient(180deg, rgba(46, 9, 7, 0.66), rgba(24, 4, 3, 0.86)) !important;
  backdrop-filter: blur(8px);
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
}

.warmup-wall .wall-head {
  padding-bottom: 6px;
}

.warmup-wall .wall-head h2 {
  font-size: 26.4px;
}

/* 暖场主视觉：签到二维码 */
.hero-video-row {
  flex: none;
  height: 562px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 30px;
}

.hero-video {
  position: relative;
  flex: none;
  width: 1320px;
  height: 562px;
  overflow: hidden;
  border: 1px solid rgba(235, 203, 134, 0.55);
  border-radius: 4px;
  background: #7a130f;
  box-shadow:
    0 24px 60px rgba(0, 0, 0, 0.45),
    0 0 46px rgba(255, 196, 96, 0.16),
    inset 0 0 0 1px rgba(255, 238, 200, 0.12);
}

.warmup-video {
  width: 100%;
  height: 100%;
  display: block;
  object-fit: cover;
  background: #7a130f;
}

.hero-video-glow {
  position: absolute;
  inset: 0;
  pointer-events: none;
  box-shadow:
    inset 0 0 0 1px rgba(255, 238, 200, 0.16),
    inset 0 -40px 70px rgba(56, 8, 6, 0.18);
  border-radius: 3px;
}

.hero {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 40px;
  height: 438px;
}

.hero-copy {
  max-width: 1060px;
}

.eyebrow {
  margin: 0 0 8px;
  font-size: 16.8px;
  letter-spacing: 0.28em;
  color: var(--gold);
}

.hero h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: 170.4px;
  line-height: 1.04;
  letter-spacing: 0.1em;
  color: #fbf1dc;
  text-shadow: 0 3px 0 rgba(0, 0, 0, 0.18);
}

.hero-sub {
  margin: 10px 0 0;
  font-family: var(--serif);
  font-size: 40.8px;
  letter-spacing: 0.2em;
  color: var(--gold-2);
}

.hero-lede {
  max-width: 760px;
  margin: 20px 0 0;
  font-size: 19.2px;
  line-height: 1.9;
  letter-spacing: 0.04em;
  color: rgba(247, 239, 223, 0.74);
}

.hero-tags {
  display: flex;
  gap: 10px;
  margin-top: 20px;
}

.hero-tags span {
  padding: 4px 12px;
  border: 1px solid rgba(201, 150, 60, 0.38);
  font-size: 13.2px;
  letter-spacing: 0.12em;
  color: var(--gold-2);
}

.wall-section {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding-top: 10px;
  border-top: 1px solid rgba(201, 150, 60, 0.22);
}

.wall-head {
  flex: none;
  display: flex;
  align-items: baseline;
  gap: 18px;
  padding-bottom: 10px;
}

.wall-head h2 {
  margin: 0;
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.14em;
  color: var(--paper);
}

.wall-head span {
  font-size: 14.4px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.wall-head b {
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.wall-section > :last-child {
  flex: 1;
  min-height: 0;
}

.game {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 380px;
  gap: 22px;
  padding-bottom: 16px;
}

.ticker {
  height: 42px;
  flex: none;
  display: flex;
  align-items: center;
  gap: 30px;
  padding: 0 56px;
  border-top: 1px solid rgba(201, 150, 60, 0.2);
  font-family: var(--serif);
  font-size: 14.4px;
  letter-spacing: 0.16em;
  color: rgba(235, 203, 134, 0.6);
  background: rgba(56, 10, 8, 0.28);
}

.ticker-hint {
  margin-left: auto;
  font-family: var(--sans);
  font-size: 12px;
  letter-spacing: 0.08em;
  color: rgba(196, 174, 145, 0.5);
}

.test-ribbon {
  position: absolute;
  right: 56px;
  top: 92px;
  z-index: 6;
  padding: 4px 16px;
  border: 1px solid #ffd27a;
  background: rgba(72, 30, 4, 0.82);
  color: #ffe3a8;
  font-family: var(--sans);
  font-size: 15.6px;
  font-weight: 600;
  letter-spacing: 0.12em;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
  pointer-events: none;
}

.overlay {
  position: absolute;
  inset: 84px 0 42px;
  z-index: 5;
  display: grid;
  place-content: center;
  text-align: center;
  background:
    radial-gradient(720px 400px at 50% 24%, rgba(201, 150, 60, 0.18), transparent 70%),
    linear-gradient(160deg, #9a1a15 0%, #5c0f0c 72%);
}

.ready-banner {
  position: absolute;
  left: 50%;
  top: 98px;
  /* keep above test ribbon */
  transform: translateX(-50%);
  z-index: 4;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 24px;
  white-space: nowrap;
  border: 1px solid #fff0c8;
  background: linear-gradient(180deg, #fff3d6, #f0d296);
  color: #6f110e;
  box-shadow:
    0 10px 26px rgba(0, 0, 0, 0.4),
    0 0 26px rgba(255, 214, 130, 0.45);
}

.ready-banner b {
  font-family: var(--serif);
  font-size: 25.2px;
  letter-spacing: 0.14em;
}

.ready-banner span {
  font-size: 14.4px;
  letter-spacing: 0.06em;
  color: #7a3a14;
}

.countdown p {
  margin: 20px 0 4px;
  font-family: var(--serif);
  font-size: 48px;
  letter-spacing: 0.2em;
  color: var(--gold-2);
}

.countdown span {
  font-size: 16.8px;
  letter-spacing: 0.16em;
  color: var(--muted);
}

.count-num {
  font-family: var(--serif);
  font-size: 300px;
  font-weight: 900;
  line-height: 1;
  color: var(--gold-2);
  text-shadow: 0 0 70px rgba(235, 203, 134, 0.35);
}

.result {
  place-content: center;
}

.result-eyebrow {
  margin: 0;
  font-size: 16.8px;
  letter-spacing: 0.4em;
  color: var(--gold);
}

.result h2 {
  margin: 8px 0 0;
  font-family: var(--serif);
  font-size: 103.2px;
  line-height: 1.1;
  letter-spacing: 0.12em;
  color: #fbf1dc;
}

.result-sub {
  margin: 8px 0 0;
  font-family: var(--serif);
  font-size: 26.4px;
  letter-spacing: 0.24em;
  color: var(--gold-2);
}

.podium {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 54px;
  margin-top: 34px;
}

.place {
  position: relative;
  width: 220px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 18px 10px 14px;
  border: 1px solid rgba(201, 150, 60, 0.32);
  background: rgba(255, 239, 213, 0.05);
}

.place.first {
  width: 250px;
  padding-top: 26px;
  border-color: rgba(235, 203, 134, 0.6);
  background: rgba(235, 203, 134, 0.08);
}

.place-crown {
  margin: -6px auto -4px;
}

.place b {
  font-family: var(--serif);
  font-size: 28.8px;
  font-weight: 600;
  letter-spacing: 0.06em;
}

.place small {
  font-size: 14.4px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.rest {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px 20px;
  max-width: 900px;
  margin-top: 22px;
  font-size: 14.4px;
  letter-spacing: 0.06em;
  color: rgba(247, 239, 223, 0.62);
}

.rest b {
  margin-right: 4px;
  font-family: var(--serif);
  font-weight: 600;
  color: var(--gold);
}

.result-qr {
  position: absolute;
  left: 56px;
  bottom: 46px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px 8px 8px;
  background: linear-gradient(170deg, #fbf3e2, #f1e3c8);
  border: 1px solid rgba(201, 150, 60, 0.9);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.3);
}

.result-qr img {
  width: 86px;
  height: 86px;
  background: #fff;
  padding: 2px;
}

.result-qr b {
  display: block;
  font-family: var(--serif);
  font-size: 20.4px;
  letter-spacing: 0.08em;
  color: var(--red);
}

.result-qr span {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  color: #8a5a1e;
}

.result-foot {
  margin-top: 22px;
  font-size: 15.6px;
  letter-spacing: 0.12em;
  color: var(--muted);
}
</style>
