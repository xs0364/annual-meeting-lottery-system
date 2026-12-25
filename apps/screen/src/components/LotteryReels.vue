<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import SheepIcon from './SheepIcon.vue'
import NyangPillar from './NyangPillar.vue'
import { chime, thud, tick } from '../lib/sound'
import type { LotteryParticipant } from '../lib/types'

const props = defineProps<{
  winners: LotteryParticipant[]
  pool: LotteryParticipant[]
  remainingItems: string[]
  allItems: string[]
  done: boolean
  prizeCount: number
}>()

const emit = defineEmits<{
  (e: 'finished'): void
  (e: 'spark', winner: LotteryParticipant): void
}>()

const ITEM_H = 100
const VIEW_H = 560
const BAR_OFFSET = VIEW_H / 2 - ITEM_H / 2 // 230
// 待机时两列都是慢速滚动；点「开始」后迅猛加速到高速，再逐渐慢下来
const LEFT_IDLE_SPEED = 200
const RIGHT_IDLE_SPEED = 420
const LEFT_SPEED = 1700
const RIGHT_SPEED = 13000
const ACCEL_MS = 600 // 迅猛加速
const BURST_MS = 450 // 高速冲刺
// 每次命中：两列同时滚动 → 左列先缓慢落定锁定奖品 → 右列继续滚直到人名选中
const LEFT_LOCK_MS = 4300
const LEFT_HOLD_MS = 350
// 右侧保持最高速「快速滚动」的阶段缩短 3 秒：提前开始减速（此时左侧继续收尾锁定）
const RIGHT_FAST_CUT_MS = 3000
// 抽完第 7 个后：奖品列慢慢滑到最后一个剩余奖品并锁定
const LAST_LEFT_SLIDE_MS = 3800
// 右侧落定的「悬念」速度曲线（全程平滑、速度只减不增、各段衔接处加速度为 0，无顿挫）：
// ① 刹车：从 13000 px/s 平滑刹到中速（时长按落点对齐自动微调，约 1.5 秒）
// ② 悬念慢滚：约 10 秒里从 ~11 个名字/秒缓缓降到 ~2.8 个名字/秒，名字不断从命中栏溜走，
//    人人都有机会看到自己的名字滑过又离开（比原 12 秒减少 2 秒）
// ③ 收尾：约 2.8 秒从 ~2.8 个名字/秒柔顺滑入命中栏停稳
const RIGHT_BRAKE_MS = 1500
const RIGHT_DRIFT_START = 1100
const RIGHT_DRIFT_END = 280
const RIGHT_DRIFT_MS = 10000
const RIGHT_SETTLE_MS = 2800
// 人名落定后的呼吸停顿与闪现（紧凑一点）
const BREATHE_MS = 750
const FLY_MS = 440

// 最后两对的「小羊捣乱」演出参数
// 倒数第二对（第 7 对）：左列快落到干扰奖品 A 时被小羊绊一下，滑到真实奖品 B
const KNOCK_P = 0.86 // 在接近停稳的 86% 进度处被绊
const KNOCK_HOLD_MS = 110
const KNOCK_SLIDE_MS = 1600
const SHEEP_RUN_IN_MS = 900
// 最后一对（第 8 对）：还剩 2 秒结束时小羊跳上去当跑步机踩，踩完后按和前几轮完全相同的
// 「刹车 → 悬念慢滚 → 收尾」三段曲线慢慢减速，落回真实中奖人
const TRICK_CUT_BEFORE_MS = 2000 // 原定落定前 2 秒，小羊跳上人名列
const TRICK_RAMP_MS = 650
const TRICK_SPEED = 3000
const TRICK_HOLD_MIN_MS = 1400
const SHEEP_JUMP_MS = 520

const BANNER_MS = 2400
const FRESH_MS = 1300
const DRAW_URL = '/api/control/lottery/draw'

type Pair = {
  winner: LotteryParticipant
  item: string
  name: string
  cn: string
}
type PoolPerson = { id: number; name: string; cn: string }
type Flying = { item: string; name: string; cn: string }
type Phase = 'idle' | 'accel' | 'burst' | 'left' | 'right' | 'breathe' | 'fly'

const leftTrack = ref<HTMLElement | null>(null)
const rightTrack = ref<HTMLElement | null>(null)

// 左侧奖品列 = 剩余奖品条目（抽出一个少一个）；右侧人名列 = 未中奖的剩余名单（抽出一人少一人）
const leftBase = ref<string[]>([])
const rightBase = ref<PoolPerson[]>([])
// 已揭晓的结果（右侧榜单）
const completed = ref(0)
const donePairs = ref<Pair[]>([])

const phase = ref<Phase>('idle')
const starting = ref(false)
const flying = ref<Flying | null>(null)
const flashKey = ref(0)
const freshIdx = ref(0)
const banner = ref('')
const bannerKey = ref(0)

let leftOffset = 0
let rightOffset = 0
let raf = 0
let last = 0
let rafMode: 'idleSpin' | 'lastGlide' | 'hit' | 'idle' = 'idle'
let hitStart = 0
let leftLockStart = 0
let leftLockActive = false
let rightLockStart = 0
type RightPlan = { t1Ms: number; totalMs: number; D: number }
let rightPlan: RightPlan = {
  t1Ms: RIGHT_BRAKE_MS,
  totalMs: RIGHT_BRAKE_MS + RIGHT_DRIFT_MS + RIGHT_SETTLE_MS,
  D: 1,
}
let startL = 0
let endL = 0
let startR = 0
let endR = 0
let targetLeftIdx = 0
let targetRightIdx = 0
let currentPair: Pair | null = null
let finished = false
let bannerTimer = 0
const timers: number[] = []
// 最后一件奖品：抽完第 7 个后，奖品列在待机时慢慢滑到最后一件并锁定；第 8 次「开始」只抽人名
const lastDraw = ref(false)
const lastLeftDone = ref(false)
const lastGlide = ref(false)
const leftLockedDone = ref(false)
let lastLeftStart = 0
let lastLeftFrom = 0
let lastLeftTo = 0

// 倒数第二对：左列奖品「快命中 A → 被羊绊倒 → 滑到 B」
type LeftTrick = {
  active: boolean
  stage: 'fake' | 'knocked' | 'slide'
  startAbs: number
  D1: number
  T1ms: number
  knockMs: number
  knockPos: number
  targetAbs: number
  T2ms: number
  knockAt: number
  slideAt: number
}
const leftTrick: LeftTrick = {
  active: false,
  stage: 'fake',
  startAbs: 0,
  D1: 0,
  T1ms: 0,
  knockMs: 0,
  knockPos: 0,
  targetAbs: 0,
  T2ms: KNOCK_SLIDE_MS,
  knockAt: 0,
  slideAt: 0,
}
let pendingLeftTrick = false
const leftKnocked = ref(false)

// 最后一对：右列人名「还剩2秒 → 羊踩跑步机加速滚一段 → 和前几轮一样慢慢减速落回真实中奖人」
type RightTrick = {
  active: boolean
  stage: 'approach' | 'ramp' | 'decel'
  approachPlan: RightPlan | null
  decelPlan: RightPlan | null
  tCut: number
  cutPos: number
  v0: number
  rampMs: number
  rampDist: number
  holdMs: number
  holdDist: number
  Vt: number
  endPos: number
  decelStartPos: number
}
const rightTrick: RightTrick = {
  active: false,
  stage: 'approach',
  approachPlan: null,
  decelPlan: null,
  tCut: 0,
  cutPos: 0,
  v0: 0,
  rampMs: TRICK_RAMP_MS,
  rampDist: 0,
  holdMs: 0,
  holdDist: 0,
  Vt: TRICK_SPEED,
  endPos: 0,
  decelStartPos: 0,
}
const rightTreadmill = ref(false)

// 同一只捣蛋小羊：左侧绊倒奖品列 / 右侧把名单当跑步机踩
type TrickSheep = {
  act: 'knockLeft' | 'treadmillIn' | 'treadmill' | 'treadmillExit'
  key: number
  text: string
}
const trickSheep = ref<TrickSheep | null>(null)
let sheepKey = 0

function setTrickSheep(act: TrickSheep['act'], text: string) {
  trickSheep.value = { act, key: ++sheepKey, text }
}
function clearTrickSheep(act?: TrickSheep['act']) {
  if (!trickSheep.value) return
  if (act && trickSheep.value.act !== act) return
  trickSheep.value = null
}
function resetTricks() {
  leftTrick.active = false
  rightTrick.active = false
  pendingLeftTrick = false
  leftKnocked.value = false
  rightTreadmill.value = false
  trickSheep.value = null
}

function later(fn: () => void, ms: number) {
  const t = window.setTimeout(fn, ms)
  timers.push(t)
  return t
}

const total = computed(() => props.prizeCount)
const remaining = computed(() => Math.max(0, total.value - completed.value))
const allDone = computed(() => props.done || completed.value >= total.value)

const loopL = computed(() => Math.max(1, leftBase.value.length) * ITEM_H)
const loopR = computed(() => Math.max(1, rightBase.value.length) * ITEM_H)
const leftCopies = computed(() => Math.max(3, Math.ceil(VIEW_H / loopL.value) + 1))
const rightCopies = computed(() => Math.max(3, Math.ceil(VIEW_H / loopR.value) + 1))

const leftCells = computed(() => {
  const out: string[] = []
  for (let r = 0; r < leftCopies.value; r++) for (const s of leftBase.value) out.push(s)
  return out
})
const rightCells = computed(() => {
  const out: PoolPerson[] = []
  for (let r = 0; r < rightCopies.value; r++) for (const p of rightBase.value) out.push(p)
  return out
})

// 左侧奖品清单：按奖品聚合，显示总数量与当前剩余数量
const prizeGroups = computed(() => {
  const order: string[] = []
  const map = new Map<string, { name: string; total: number; drawn: number }>()
  const source = props.allItems?.length ? props.allItems : props.remainingItems
  for (const name of source) {
    let row = map.get(name)
    if (!row) {
      row = { name, total: 0, drawn: 0 }
      map.set(name, row)
      order.push(name)
    }
    row.total += 1
  }
  for (const p of donePairs.value) {
    const row = map.get(p.item)
    if (row) row.drawn += 1
  }
  return order.map((name) => {
    const row = map.get(name)!
    return { name, total: row.total, remaining: Math.max(0, row.total - row.drawn) }
  })
})

const locked = computed(() => phase.value === 'breathe' || phase.value === 'fly')
const leftLocked = computed(() => {
  if (lastDraw.value) {
    return lastLeftDone.value || phase.value === 'breathe' || phase.value === 'fly'
  }
  return leftLockedDone.value || phase.value === 'breathe' || phase.value === 'fly'
})
const spinningNow = computed(
  () =>
    phase.value === 'idle' ||
    phase.value === 'accel' ||
    phase.value === 'burst' ||
    phase.value === 'left' ||
    phase.value === 'right',
)
const busy = computed(() => phase.value !== 'idle' || starting.value)
const leftLockTag = computed(() => {
  if (lastDraw.value) {
    if (!lastLeftDone.value) return ''
    return phase.value === 'right' ? '最后奖品锁定 · 仅抽人名' : '奖品锁定'
  }
  if (phase.value === 'right' && leftLockedDone.value) return '奖品锁定 · 人名滚动中'
  return ''
})
const btnText = computed(() => {
  if (allDone.value) return '本轮完成'
  if (starting.value) return '抽取中…'
  if (busy.value) return '滚动中…'
  return '开 始'
})
const canHit = computed(() => phase.value === 'idle' && !starting.value && !allDone.value && !props.done)
const hintText = computed(() => {
  if (allDone.value) return '本轮揭晓完成'
  if (starting.value) return '正在从没中奖的剩余名单中抽取…'
  const p = phase.value
  if (p === 'idle') {
    if (lastDraw.value) {
      return lastLeftDone.value
        ? '最后一件奖品已锁定，点「开始」仅抽取中奖人'
        : '最后一件奖品正在慢慢滑出并锁定中…'
    }
    return '点「开始」，两列迅猛加速，左侧先锁奖品，右侧再逐渐慢下来选中人名'
  }
  if (lastDraw.value && (p === 'accel' || p === 'burst')) {
    return '最后一件奖品已确定，奖品列缓慢就位，仅抽取中奖人…'
  }
  if (lastDraw.value && p === 'right') {
    return lastLeftDone.value ? '最后一件奖品已锁定，仅抽取中奖人…' : '最后一件奖品缓慢就位中，仅抽取中奖人…'
  }
  if (p === 'accel') return '迅猛加速中…'
  if (p === 'burst') return '高速冲刺中…'
  if (p === 'left') return '左侧逐渐慢下来，锁定奖品中…'
  if (p === 'right') {
    return leftLockedDone.value ? '奖品已锁定，右侧人名逐渐慢下来…' : '左侧即将锁定，右侧人名逐渐慢下来…'
  }
  if (p === 'breathe') return '人名落定，留住呼吸感…'
  if (p === 'fly') return '揭晓闪现到右侧榜单…'
  return ''
})

function toPair(w: LotteryParticipant): Pair {
  return {
    winner: w,
    item: w.item || '',
    name: w.lotteryName || w.englishName || '',
    cn: w.nickname || '',
  }
}
function toPerson(p: LotteryParticipant): PoolPerson {
  return { id: p.id, name: p.lotteryName || p.englishName || '', cn: p.nickname || '' }
}

function shuffleArr<T>(arr: T[]): T[] {
  const out = [...arr]
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[out[i], out[j]] = [out[j], out[i]]
  }
  return out
}

function alignL(idx: number) {
  const L = loopL.value
  return (((idx * ITEM_H - BAR_OFFSET) % L) + L) % L
}
function alignR(idx: number) {
  const L = loopR.value
  return (((idx * ITEM_H - BAR_OFFSET) % L) + L) % L
}
function easeOut(p: number) {
  return 1 - Math.pow(1 - Math.min(1, Math.max(0, p)), 3)
}
// 按起始位置与目标对齐位规划右侧落定：三段速度曲线、距离恰好等于对齐所需距离，初速度精确等于最高速
function makeRightPlan(startPos: number, align: number, L: number): RightPlan {
  const Va = RIGHT_DRIFT_START
  const Vb = RIGHT_DRIFT_END
  const Td = RIGHT_DRIFT_MS / 1000
  const Ts = RIGHT_SETTLE_MS / 1000
  const brakeMean = (RIGHT_SPEED + Va) / 2
  const fixed = ((Va + Vb) / 2) * Td + Vb * 0.5 * Ts
  const want = fixed + brakeMean * (RIGHT_BRAKE_MS / 1000)
  const k = Math.max(1, Math.round((startPos + want - align) / L))
  const D = align + k * L - startPos
  const t1 = Math.max(0.4, Math.min(2.8, (D - fixed) / brakeMean))
  return { t1Ms: t1 * 1000, totalMs: t1 * 1000 + RIGHT_DRIFT_MS + RIGHT_SETTLE_MS, D }
}

// 右列落定进度 0..1（el 为落定已进行的毫秒数）：对三段速度曲线做解析积分
// V0 为进入落定时的初速度：常规轮次为最高速 13000；第 8 对小羊踩完后的慢减速为 3000，曲线形状与时长参数完全相同
function rightProgressFor(plan: RightPlan, el: number, V0 = RIGHT_SPEED) {
  const Va = RIGHT_DRIFT_START
  const Vb = RIGHT_DRIFT_END
  const t1 = plan.t1Ms / 1000
  const Td = RIGHT_DRIFT_MS / 1000
  const Ts = RIGHT_SETTLE_MS / 1000
  const t = Math.min(t1 + Td + Ts, Math.max(0, el / 1000))
  let dist = 0
  if (t < t1) {
    const u = t / t1
    const i = u - Math.pow(u, 3) + Math.pow(u, 4) / 2
    dist = t1 * (Va * u + (V0 - Va) * i)
  } else if (t < t1 + Td) {
    const u = (t - t1) / Td
    const i = Math.pow(u, 3) - Math.pow(u, 4) / 2
    dist = (t1 * (V0 + Va)) / 2 + Td * (Va * u + (Vb - Va) * i)
  } else {
    const u = Math.min(1, (t - t1 - Td) / Ts)
    const i = u - Math.pow(u, 3) + Math.pow(u, 4) / 2
    dist = (t1 * (V0 + Va)) / 2 + (Td * (Va + Vb)) / 2 + Ts * Vb * i
  }
  return Math.min(1, Math.max(0, dist / plan.D))
}
function rightProgress(el: number) {
  return rightProgressFor(rightPlan, el)
}

function easeInOut(p: number) {
  const t = Math.min(1, Math.max(0, p))
  return t * t * (3 - 2 * t)
}
function normL(v: number) {
  const L = loopL.value
  return ((v % L) + L) % L
}
function normR(v: number) {
  const L = loopR.value
  return ((v % L) + L) % L
}

function applyTransforms() {
  if (leftTrack.value) leftTrack.value.style.transform = `translate3d(0, ${-leftOffset}px, 0)`
  if (rightTrack.value) rightTrack.value.style.transform = `translate3d(0, ${-rightOffset}px, 0)`
}

function advanceLastLeft(now: number) {
  if (!lastDraw.value || lastLeftDone.value) return
  const el = now - lastLeftStart
  const k = easeInOut(el / LAST_LEFT_SLIDE_MS)
  leftOffset = normL(lastLeftFrom + (lastLeftTo - lastLeftFrom) * k)
  if (el >= LAST_LEFT_SLIDE_MS) {
    leftOffset = normL(lastLeftTo)
    lastLeftDone.value = true
    lastGlide.value = false
    thud()
  }
}

/** 倒数第二对：准备左侧「快命中 A → 被羊绊倒 → 滑到 B」的路径 */
function setupLeftTrick(): boolean {
  const L = loopL.value
  const bName = leftBase.value[targetLeftIdx]
  if (leftBase.value.length < 2 || bName === undefined) return false
  let decoyIdx = -1
  // 优先选一个和真实奖品不同名的干扰奖品 A；若最后两件恰好是同款（同名），也用另一格做「A→B」滑行，保证演出照常发生
  for (let i = 0; i < leftBase.value.length; i++) {
    if (i !== targetLeftIdx && leftBase.value[i] !== bName) {
      decoyIdx = i
      break
    }
  }
  if (decoyIdx < 0) {
    for (let i = 0; i < leftBase.value.length; i++) {
      if (i !== targetLeftIdx) {
        decoyIdx = i
        break
      }
    }
  }
  if (decoyIdx < 0) return false
  const alignA = alignL(decoyIdx)
  const alignB = alignL(targetLeftIdx)
  const fwdA = (((alignA - startL) % L) + L) % L
  // 以 easeOutCubic 从最高速减速，约 3 秒走完，眼看停在干扰奖品 A 上
  const wantD = (LEFT_SPEED * 3.0) / 3
  let loopsA = Math.max(2, Math.round((wantD - fwdA) / L))
  let D1 = fwdA + loopsA * L
  if (D1 < 600) {
    loopsA += 2
    D1 = fwdA + loopsA * L
  }
  const T1ms = (3 * D1 * 1000) / LEFT_SPEED
  const knockMs = T1ms * KNOCK_P
  const p = knockMs / T1ms
  const knockPos = startL + D1 * (1 - Math.pow(1 - p, 3))
  const fwdB = (((alignB - startL) % L) + L) % L
  let loopsB = Math.ceil((knockPos - startL - fwdB + 180) / L)
  let targetAbs = startL + fwdB + loopsB * L
  if (targetAbs - knockPos < 140) {
    loopsB += 1
    targetAbs = startL + fwdB + loopsB * L
  }
  leftTrick.active = true
  leftTrick.stage = 'fake'
  leftTrick.startAbs = startL
  leftTrick.D1 = D1
  leftTrick.T1ms = T1ms
  leftTrick.knockMs = knockMs
  leftTrick.knockPos = knockPos
  leftTrick.targetAbs = targetAbs
  leftTrick.T2ms = KNOCK_SLIDE_MS
  leftTrick.knockAt = 0
  leftTrick.slideAt = 0
  return true
}

function advanceLeftTrick(now: number) {
  const tr = leftTrick
  const el = now - leftLockStart
  if (tr.stage === 'fake') {
    if (el < tr.knockMs) {
      // 越滚越慢，几乎停在干扰奖品 A 上（还剩几像素没对齐）
      const p = Math.min(1, el / tr.T1ms)
      const k = 1 - Math.pow(1 - p, 3)
      leftOffset = normL(tr.startAbs + tr.D1 * k)
      return
    }
    // 小羊撞上奖品列：绊了一下
    tr.stage = 'knocked'
    tr.knockAt = now
    leftOffset = normL(tr.knockPos)
    leftKnocked.value = true
    thud()
    if (trickSheep.value?.act === 'knockLeft') {
      trickSheep.value = { ...trickSheep.value, text: '哎哟！绊倒啦！' }
    }
    later(() => {
      leftKnocked.value = false
    }, 560)
    return
  }
  if (tr.stage === 'knocked') {
    if (now - tr.knockAt < KNOCK_HOLD_MS) {
      leftOffset = normL(tr.knockPos)
      return
    }
    tr.stage = 'slide'
    tr.slideAt = now
  }
  // 被绊后继续往前滑，最终锁定在真实奖品 B 上
  const e = now - tr.slideAt
  const p = Math.min(1, e / tr.T2ms)
  const k = 1 - Math.pow(1 - p, 3)
  leftOffset = normL(tr.knockPos + (tr.targetAbs - tr.knockPos) * k)
  if (p >= 1) {
    leftOffset = normL(tr.targetAbs)
    leftLockActive = false
    leftLockedDone.value = true
    tr.active = false
    thud()
    clearTrickSheep('knockLeft')
  }
}

/** 左列奖品逐渐慢下来锁定（可与右列的缓慢落定同时进行） */
function advanceLeftLock(now: number) {
  if (!leftLockActive) return
  if (leftTrick.active) {
    advanceLeftTrick(now)
    return
  }
  const el = now - leftLockStart
  const k = easeOut(el / LEFT_LOCK_MS)
  leftOffset = normL(startL + (endL - startL) * k)
  if (el >= LEFT_LOCK_MS) {
    leftOffset = normL(endL)
    leftLockActive = false
    leftLockedDone.value = true
    thud()
  }
}

/** 最后一对：规划右列人名「快落到干扰名 → 羊踩跑步机加速再滚 → 落回真实中奖人」 */
function setupRightTrick(): boolean {
  const L = loopR.value
  const n = rightBase.value.length
  if (n < 2) return false
  const realId = rightBase.value[targetRightIdx]?.id
  if (realId === undefined) return false
  let decoyIdx = -1
  for (let step = 3; step < n + 3; step++) {
    const idx = (((targetRightIdx + step) % n) + n) % n
    if (idx !== targetRightIdx && rightBase.value[idx]?.id !== realId) {
      decoyIdx = idx
      break
    }
  }
  if (decoyIdx < 0) return false
  const alignDecoy = alignR(decoyIdx)
  const plan = makeRightPlan(startR, alignDecoy, L)
  const tCut = Math.max(300, plan.totalMs - TRICK_CUT_BEFORE_MS)
  const kCut = rightProgressFor(plan, tCut)
  const cutPos = startR + plan.D * kCut
  // 切入瞬间的瞬时速度（差分）
  const kPrev = rightProgressFor(plan, Math.max(0, tCut - 30))
  const v0 = Math.max(8, (plan.D * (kCut - kPrev)) / 0.03)
  const Vt = TRICK_SPEED
  const Tr = TRICK_RAMP_MS / 1000
  const rampDist = v0 * Tr + ((Vt - v0) * Tr) / 3
  // 踩完后的减速：与常规轮次同一套三段曲线（刹车 1.5s → 悬念慢滚 10s → 收尾 2.8s），初速度为 Vt
  const Va = RIGHT_DRIFT_START
  const Vb = RIGHT_DRIFT_END
  const Tb = RIGHT_BRAKE_MS / 1000
  const Td = RIGHT_DRIFT_MS / 1000
  const Ts = RIGHT_SETTLE_MS / 1000
  const decelDist = ((Vt + Va) / 2) * Tb + ((Va + Vb) / 2) * Td + Vb * 0.5 * Ts
  const alignB = alignR(targetRightIdx)
  const fwdB = (((alignB - startR) % L) + L) % L
  // 选择跑步机保持时长（1.4 秒起，最多多转一整圈的时间），使「踩完位置 + 慢减速距离」正好对齐真实中奖人
  const holdMinS = TRICK_HOLD_MIN_MS / 1000
  const periodS = L / Vt
  const baseHoldS = (startR + fwdB - cutPos - rampDist - decelDist) / Vt
  const holdExtraLoops = Math.max(0, Math.ceil((holdMinS - baseHoldS) / periodS))
  const holdS = Math.max(holdMinS, baseHoldS + holdExtraLoops * periodS)
  const holdDist = Vt * holdS
  const endPos = cutPos + rampDist + holdDist + decelDist
  const decelStartPos = cutPos + rampDist + holdDist
  rightTrick.active = true
  rightTrick.stage = 'approach'
  rightTrick.approachPlan = plan
  rightTrick.decelPlan = {
    t1Ms: RIGHT_BRAKE_MS,
    totalMs: RIGHT_BRAKE_MS + RIGHT_DRIFT_MS + RIGHT_SETTLE_MS,
    D: decelDist,
  }
  rightTrick.tCut = tCut
  rightTrick.cutPos = cutPos
  rightTrick.v0 = v0
  rightTrick.rampMs = TRICK_RAMP_MS
  rightTrick.rampDist = rampDist
  rightTrick.holdMs = holdS * 1000
  rightTrick.holdDist = holdDist
  rightTrick.Vt = Vt
  rightTrick.endPos = endPos
  rightTrick.decelStartPos = decelStartPos
  return true
}

/** 推进右列最后一段特殊路径；返回 true 表示彻底落定到真实中奖人 */
function advanceRightTrick(now: number): boolean {
  const rt = rightTrick
  const plan = rt.approachPlan
  if (!plan) return true
  const el = now - rightLockStart
  if (el < rt.tCut) {
    const k = rightProgressFor(plan, el)
    rightOffset = normR(startR + plan.D * k)
    return false
  }
  if (rt.stage === 'approach') {
    // 还剩 2 秒结束时：小羊跳上中奖人列开始踩跑步机，名单重新加速滚动
    rt.stage = 'ramp'
    rightTreadmill.value = true
    setTrickSheep('treadmill', '嘿咻嘿咻！')
    tick()
  }
  const t = el - rt.tCut
  if (t < rt.rampMs) {
    const s = t / 1000
    const Tr = rt.rampMs / 1000
    const dist = rt.v0 * s + ((rt.Vt - rt.v0) * s * s * s) / (3 * Tr * Tr)
    rightOffset = normR(rt.cutPos + dist)
    return false
  }
  const afterRamp = t - rt.rampMs
  if (afterRamp < rt.holdMs) {
    const s = afterRamp / 1000
    rightOffset = normR(rt.cutPos + rt.rampDist + rt.Vt * s)
    return false
  }
  if (rt.stage === 'ramp') {
    rt.stage = 'decel'
    rightTreadmill.value = false
    setTrickSheep('treadmillExit', '不玩啦！')
    later(() => {
      clearTrickSheep('treadmillExit')
    }, 900)
  }
  // 踩完后：和常规轮次完全相同的三段慢减速（刹车 → 悬念慢滚 → 收尾），最终落到真实中奖人
  const decelEl = afterRamp - rt.holdMs
  const dplan = rt.decelPlan
  if (!dplan) return true
  const k = rightProgressFor(dplan, decelEl, rt.Vt)
  rightOffset = normR(rt.decelStartPos + dplan.D * k)
  if (decelEl >= dplan.totalMs) {
    rightOffset = normR(rt.endPos)
    rt.active = false
    rightTreadmill.value = false
    return true
  }
  return false
}

function frame(now: number) {
  const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
  last = now
  if (rafMode === 'lastGlide') {
    // 抽完第 7 个后的待机：左列慢慢滑到最后一件奖品并锁定（锁定后停住不动），右列保持慢速滚动
    advanceLastLeft(now)
    rightOffset = (rightOffset + RIGHT_IDLE_SPEED * dt) % loopR.value
    applyTransforms()
  } else if (rafMode === 'idleSpin') {
    // 待机：两列都慢速滚动
    leftOffset = (leftOffset + LEFT_IDLE_SPEED * dt) % loopL.value
    rightOffset = (rightOffset + RIGHT_IDLE_SPEED * dt) % loopR.value
    applyTransforms()
  } else if (rafMode === 'hit') {
    const p = phase.value
    if (p === 'accel') {
      // 迅猛加速：从待机慢速快速冲到最高速
      const el = now - hitStart
      const k = easeOut(el / ACCEL_MS)
      const vR = RIGHT_IDLE_SPEED + (RIGHT_SPEED - RIGHT_IDLE_SPEED) * k
      if (lastDraw.value) {
        advanceLastLeft(now)
        rightOffset = normR(rightOffset + vR * dt)
      } else {
        const vL = LEFT_IDLE_SPEED + (LEFT_SPEED - LEFT_IDLE_SPEED) * k
        leftOffset = normL(leftOffset + vL * dt)
        rightOffset = normR(rightOffset + vR * dt)
      }
      applyTransforms()
      if (el >= ACCEL_MS) phase.value = 'burst'
    } else if (p === 'burst') {
      if (lastDraw.value) {
        advanceLastLeft(now)
        rightOffset = normR(rightOffset + RIGHT_SPEED * dt)
        applyTransforms()
        if (now - hitStart >= ACCEL_MS + BURST_MS) startRightLock()
      } else {
        leftOffset = normL(leftOffset + LEFT_SPEED * dt)
        rightOffset = normR(rightOffset + RIGHT_SPEED * dt)
        applyTransforms()
        if (now - hitStart >= ACCEL_MS + BURST_MS) startLeftLock()
      }
    } else if (p === 'left' || p === 'right') {
      // 左列（普通命中）或最后一件奖品的左列滑动，独立推进
      if (lastDraw.value) advanceLastLeft(now)
      else advanceLeftLock(now)
      if (p === 'right') {
        // 右列从最高速平滑慢下来，直到人名落定
        const el = now - rightLockStart
        if (rightTrick.active) {
          const done = advanceRightTrick(now)
          applyTransforms()
          if (done) finishRightLock()
        } else {
          const k = rightProgress(el)
          rightOffset = normR(startR + (endR - startR) * k)
          applyTransforms()
          if (el >= rightPlan.totalMs) finishRightLock()
        }
      } else {
        // 右侧仍在最高速滚动
        rightOffset = normR(rightOffset + RIGHT_SPEED * dt)
        applyTransforms()
      }
    }
  }
  raf = requestAnimationFrame(frame)
}

function showBanner(text: string, ms = BANNER_MS) {
  banner.value = text
  bannerKey.value += 1
  window.clearTimeout(bannerTimer)
  const key = bannerKey.value
  bannerTimer = window.setTimeout(() => {
    if (bannerKey.value === key) banner.value = ''
  }, ms)
}

/** 抽完第 7 个后：左列慢慢滑向最后一件奖品对齐位并锁定 */
function startLastLeftGlide() {
  const L = loopL.value
  const start = leftOffset % L
  const align = alignL(0)
  const forward = ((align - start) % L + L) % L
  const loops = Math.max(1, Math.ceil(160 / L))
  lastDraw.value = true
  lastLeftDone.value = false
  lastGlide.value = true
  lastLeftFrom = start
  lastLeftTo = start + forward + loops * L
  lastLeftStart = performance.now()
}

/** 点「开始」：先向服务端现抽一对（从未中奖剩余名单里抽人、从剩余奖品里抽奖品），再播放滚动落定 */
async function hit() {
  if (!canHit.value) return
  if (completed.value >= total.value) return
  starting.value = true
  let payload: { winner: LotteryParticipant; item: string } | null = null
  try {
    const res = await fetch(DRAW_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    })
    const json = await res.json()
    if (json?.ok && json.data?.winner) {
      payload = { winner: json.data.winner as LotteryParticipant, item: String(json.data.item || '') }
    }
  } catch {
    payload = null
  }
  starting.value = false
  if (!payload) {
    showBanner('抽取失败，请再点一次「开始」')
    return
  }
  if (completed.value >= total.value) return
  const w = payload.winner
  // 每次「开始」前把中奖人列的展示顺序随机打乱（只打乱滚动展示顺序，中奖人仍以后端现抽结果为准）
  rightBase.value = shuffleArr(rightBase.value)
  const li = leftBase.value.indexOf(payload.item)
  targetLeftIdx = li >= 0 ? li : 0
  let ri = rightBase.value.findIndex((p) => p.id === w.id)
  if (ri < 0) {
    rightBase.value.unshift(toPerson(w))
    ri = 0
  }
  targetRightIdx = ri
  currentPair = {
    winner: w,
    item: payload.item,
    name: w.lotteryName || w.englishName || '',
    cn: w.nickname || '',
  }
  const isLast = completed.value >= total.value - 1
  leftLockActive = false
  leftLockedDone.value = false
  lastDraw.value = isLast
  leftTrick.active = false
  rightTrick.active = false
  leftKnocked.value = false
  rightTreadmill.value = false
  trickSheep.value = null
  // 倒数第二对（第 7 对）触发左侧「快命中 A → 被羊绊倒 → 滑到 B」
  pendingLeftTrick = completed.value === total.value - 2 && !isLast
  if (isLast) {
    // 第 8 次：奖品列已在待机时慢慢滑到最后一件并锁定；若主持人提前点「开始」，滑动在后台继续直到锁定
    if (!lastLeftDone.value && !lastGlide.value) startLastLeftGlide()
  } else {
    lastLeftDone.value = false
    lastGlide.value = false
  }
  hitStart = performance.now()
  last = hitStart
  rafMode = 'hit'
  phase.value = 'accel'
  tick()
}

function startLeftLock() {
  const L = loopL.value
  const align = alignL(targetLeftIdx)
  startL = leftOffset % L
  const need = (LEFT_SPEED * LEFT_LOCK_MS) / 1000 / 3
  endL = align + Math.max(1, Math.round((startL + need - align) / L)) * L
  leftLockStart = performance.now()
  leftLockActive = true
  leftLockedDone.value = false
  leftTrick.active = false
  if (pendingLeftTrick && setupLeftTrick()) {
    // 小羊提前 0.9 秒从左侧跑进来，正好在快停稳时绊到奖品列
    const leadIn = Math.max(0, leftTrick.knockMs - SHEEP_RUN_IN_MS)
    later(() => {
      if (leftTrick.active && leftTrick.stage === 'fake') setTrickSheep('knockLeft', '咩——！')
    }, leadIn)
    later(() => {
      clearTrickSheep('knockLeft')
    }, leftTrick.knockMs + 1500)
  }
  pendingLeftTrick = false
  phase.value = 'left'
  // 右侧快速滚动阶段缩短 2 秒：提前开始缓慢落定，此时左侧仍在收尾锁定（左侧仍先锁定，右列落定在这之后）
  const lead = Math.max(0, LEFT_LOCK_MS + LEFT_HOLD_MS - RIGHT_FAST_CUT_MS)
  later(startRightLock, lead)
  tick()
}

function startRightLock() {
  // 常规：从 left 阶段（提前 2 秒）进入；最后一件奖品：左列不参与高速滚动，直接从 burst 进入右列落定
  if (phase.value !== 'left' && phase.value !== 'burst') return
  const L = loopR.value
  const align = alignR(targetRightIdx)
  startR = rightOffset % L
  rightPlan = makeRightPlan(startR, align, L)
  endR = startR + rightPlan.D
  rightLockStart = performance.now()
  rightTrick.active = false
  rightTreadmill.value = false
  if (lastDraw.value && setupRightTrick()) {
    // 最后一对：右列快落到干扰名字时，小羊跳上去踩跑步机
    endR = rightTrick.endPos
    const leadIn = Math.max(0, rightTrick.tCut - SHEEP_JUMP_MS)
    later(() => {
      if (rightTrick.active && rightTrick.stage === 'approach') setTrickSheep('treadmillIn', '咻——！')
    }, leadIn)
  }
  phase.value = 'right'
  tick()
}

/** 右列人名落定：这一对成立，呼吸后闪现到右侧榜单 */
function finishRightLock() {
  if (lastDraw.value && !lastLeftDone.value) {
    leftOffset = normL(lastLeftTo)
    lastLeftDone.value = true
    lastGlide.value = false
  }
  rightOffset = normR(endR)
  rightTrick.active = false
  rightTreadmill.value = false
  trickSheep.value = null
  applyTransforms()
  rafMode = 'idle'
  flashKey.value += 1
  const pair = currentPair
  if (!pair) return
  phase.value = 'breathe'
  thud()
  showBanner(`恭喜 ${pair.name} 中了 ${pair.item}`, BREATHE_MS + FLY_MS + 1500)
  later(() => {
    phase.value = 'fly'
    flying.value = { item: pair.item, name: pair.name, cn: pair.cn }
    chime()
    later(() => {
      flying.value = null
      completeHit(pair)
    }, FLY_MS)
  }, BREATHE_MS)
}

function completeHit(pair: Pair) {
  if (completed.value >= total.value) return
  leftLockActive = false
  leftLockedDone.value = false
  completed.value += 1
  donePairs.value.push(pair)
  const idxNow = completed.value
  freshIdx.value = idxNow
  emit('spark', pair.winner)
  later(() => {
    if (freshIdx.value === idxNow) freshIdx.value = 0
  }, FRESH_MS)
  const isLast = completed.value >= total.value
  if (!isLast) {
    // 已揭晓的奖品和人从滚动池中移除：剩余奖品、未中奖名单各少一个
    if (leftBase.value[targetLeftIdx] === pair.item) leftBase.value.splice(targetLeftIdx, 1)
    else {
      const k = leftBase.value.indexOf(pair.item)
      if (k >= 0) leftBase.value.splice(k, 1)
    }
    if (rightBase.value[targetRightIdx]?.id === pair.winner.id) rightBase.value.splice(targetRightIdx, 1)
    else {
      const k = rightBase.value.findIndex((p) => p.id === pair.winner.id)
      if (k >= 0) rightBase.value.splice(k, 1)
    }
  }
  if (isLast) {
    phase.value = 'idle'
    rafMode = 'idle'
    lastDraw.value = false
    lastLeftDone.value = false
    lastGlide.value = false
    if (!props.done && !finished) {
      finished = true
      later(() => emit('finished'), 900)
    }
  } else if (completed.value === total.value - 1) {
    // 抽完第 7 个：左列在待机中慢慢滑到最后一件奖品并锁定
    startLastLeftGlide()
    phase.value = 'idle'
    rafMode = 'lastGlide'
  } else {
    resumeIdle()
  }
}

/** 回到待机慢速滚动，等待下一次点「开始」 */
function resumeIdle() {
  if (props.done || completed.value >= total.value) return
  rafMode = 'idleSpin'
  phase.value = 'idle'
}

function applyDone() {
  leftLockActive = false
  leftLockedDone.value = false
  lastDraw.value = false
  lastLeftDone.value = false
  lastGlide.value = false
  resetTricks()
  rafMode = 'idle'
  phase.value = 'idle'
  const lastPair = donePairs.value[donePairs.value.length - 1]
  if (lastPair) {
    if (!leftBase.value.length) leftBase.value = [lastPair.item]
    if (!rightBase.value.length) rightBase.value = [{ id: lastPair.winner.id, name: lastPair.name, cn: lastPair.cn }]
    const li = leftBase.value.lastIndexOf(lastPair.item)
    const ri = rightBase.value.findIndex((p) => p.id === lastPair.winner.id)
    leftOffset = alignL(li >= 0 ? li : 0)
    rightOffset = alignR(ri >= 0 ? ri : 0)
    applyTransforms()
  }
  finished = true
}

onMounted(() => {
  donePairs.value = (props.winners || []).map(toPair)
  completed.value = donePairs.value.length
  if (props.remainingItems?.length) leftBase.value = [...props.remainingItems]
  if (props.pool?.length) rightBase.value = props.pool.map(toPerson)
  if (props.done || completed.value >= total.value) {
    if (!leftBase.value.length && donePairs.value.length) {
      leftBase.value = [donePairs.value[donePairs.value.length - 1].item]
    }
    if (!rightBase.value.length && donePairs.value.length) {
      const w = donePairs.value[donePairs.value.length - 1]
      rightBase.value = [{ id: w.winner.id, name: w.name, cn: w.cn }]
    }
    applyDone()
  } else if (completed.value === total.value - 1 && leftBase.value.length) {
    // 刷新恢复到「已抽 7 个」的阶段：继续让左列滑出最后一件并锁定
    startLastLeftGlide()
    phase.value = 'idle'
    rafMode = 'lastGlide'
  } else {
    resumeIdle()
  }
  last = performance.now()
  raf = requestAnimationFrame(frame)
})

onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  for (const t of timers) window.clearTimeout(t)
  window.clearTimeout(bannerTimer)
})

watch(
  () => props.done,
  (d) => {
    if (d && !finished) applyDone()
  },
)

// 待机时与最新快照同步（抽奖过程中由本组件本地维护清单，避免动画中途被刷新）
watch(
  () => props.pool,
  (pool) => {
    if (!pool) return
    if (phase.value === 'idle' && !starting.value && !lastDraw.value && !lastGlide.value && !allDone.value) {
      rightBase.value = pool.map(toPerson)
    }
  },
)
watch(
  () => props.remainingItems,
  (items) => {
    if (!items) return
    if (phase.value === 'idle' && !starting.value && !lastDraw.value && !lastGlide.value && !allDone.value) {
      leftBase.value = [...items]
    }
  },
)
</script>

<template>
  <div class="reels-game">
    <div class="reels-pillars" aria-hidden="true">
      <NyangPillar class="year-pillar left" />
      <NyangPillar class="year-pillar right" />
    </div>
    <aside class="prize-panel">
      <div class="rp-head">
        <div>
          <p class="eyebrow">二等奖</p>
          <h2>奖品</h2>
        </div>
        <div class="remain">
          剩余 <b>{{ remaining }}</b> 件
        </div>
      </div>
      <ul class="pp-list">
        <li
          v-for="g in prizeGroups"
          :key="g.name"
          :class="{ done: g.remaining <= 0, last: remaining === 1 && g.remaining === 1 }"
        >
          <span class="pp-name">{{ g.name }}</span>
          <span class="pp-count">剩余 {{ g.remaining }} 件</span>
        </li>
      </ul>
    </aside>

    <div class="reels-left">
      <div class="reels-area" :class="{ locked, leftLocked, spinning: spinningNow }">
        <div class="reel-col prize-col" :class="{ knocked: leftKnocked }">
          <div class="reel-label">奖品列</div>
          <div class="reel-viewport">
            <div ref="leftTrack" class="reel-track">
              <div v-for="(c, i) in leftCells" :key="'l' + i" class="reel-item item-prize">
                <span>{{ c }}</span>
              </div>
            </div>
            <div class="reel-shade top"></div>
            <div class="reel-shade bottom"></div>
          </div>
        </div>

        <div class="reel-col name-col" :class="{ treadmill: rightTreadmill }">
          <div class="reel-label">中奖人列</div>
          <div class="reel-viewport">
            <div ref="rightTrack" class="reel-track">
              <div v-for="(c, i) in rightCells" :key="'r' + i" class="reel-item item-name">
                <span>{{ c.name }}</span>
              </div>
            </div>
            <div class="reel-shade top"></div>
            <div class="reel-shade bottom"></div>
          </div>
        </div>

        <div v-if="flashKey" :key="'flash' + flashKey" class="payline-flash"></div>
        <div class="payline" :class="{ hot: locked, breathe: phase === 'breathe' }">
          <i class="corner tl"></i>
          <i class="corner tr"></i>
          <i class="corner bl"></i>
          <i class="corner br"></i>
        </div>
        <div v-if="leftLocked" class="lock-zone">
          <span v-if="leftLockTag">{{ leftLockTag }}</span>
        </div>
        <div v-if="banner" :key="'banner' + bannerKey" class="hit-banner">
          {{ banner }}
        </div>

        <!-- 捣蛋小羊：倒数第二对绊倒左侧奖品列；最后一对跑到右侧人名列踩跑步机 -->
        <div
          v-if="trickSheep"
          :key="trickSheep.key"
          class="trick-sheep"
          :class="'act-' + trickSheep.act"
          aria-hidden="true"
        >
          <span class="trick-bubble">{{ trickSheep.text }}</span>
          <div class="trick-sheep-body">
            <SheepIcon :size="116" />
          </div>
          <i class="trick-dust d1"></i>
          <i class="trick-dust d2"></i>
        </div>
      </div>

      <div class="reels-controls">
        <div class="controls-row">
          <button class="hit-btn" type="button" :disabled="!canHit" @click="hit">
            {{ btnText }}
          </button>
          <p class="reels-hint">{{ hintText }}</p>
        </div>
      </div>
    </div>

    <aside class="result-panel">
      <div class="rp-head">
        <div>
          <p class="eyebrow">二等奖</p>
          <h2>开奖结果</h2>
        </div>
        <div class="remain">
          剩余奖品 <b>{{ remaining }}</b> 件
        </div>
      </div>
      <ol class="rp-list">
        <li
          v-for="i in prizeCount"
          :key="i"
          :class="{
            on: i <= completed && donePairs[i - 1],
            fresh: i === freshIdx,
            current: i === completed && !!flying,
          }"
        >
          <span class="rp-no">{{ String(i).padStart(2, '0') }}</span>
          <template v-if="donePairs[i - 1] && i <= completed">
            <div class="rp-item">{{ donePairs[i - 1].item }}</div>
            <div class="rp-who">
              <b>{{ donePairs[i - 1].name }}</b>
              <em>{{ donePairs[i - 1].cn }}</em>
            </div>
          </template>
          <template v-else>
            <div class="rp-item dim">待命中</div>
            <div class="rp-who"><em>· · ·</em></div>
          </template>
        </li>
      </ol>
    </aside>

    <div v-if="flying" :key="'fly' + completed" class="fly-chip">
      <span>{{ flying.item }}</span>
      <b>{{ flying.name }}</b>
    </div>
  </div>
</template>

<style scoped>
.reels-game {
  position: relative;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 34px;
  padding: 6px 24px;
}

/* 二等奖两侧年羊柱：仿真金色羊首立柱，左右对称，置于内容面板之后 */
.reels-pillars {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: visible;
}

.year-pillar {
  position: absolute;
  bottom: -8px;
  width: 242px;
  height: auto;
  user-select: none;
  pointer-events: none;
}

.year-pillar.left {
  left: -56px;
}

.year-pillar.right {
  right: -56px;
  transform: scaleX(-1);
}

.reels-game > .prize-panel,
.reels-game > .reels-left,
.reels-game > .result-panel {
  position: relative;
  z-index: 1;
}

.reels-left {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.reels-area {
  position: relative;
  display: flex;
  gap: 22px;
}

.reel-col {
  display: flex;
  flex-direction: column;
  width: 400px;
}

.name-col {
  width: 280px;
}

/* 倒数第二对：奖品列被小羊绊了一下 */
.reel-col.prize-col.knocked {
  animation: col-knock 0.56s cubic-bezier(0.36, 0.07, 0.19, 0.97);
}

@keyframes col-knock {
  0% {
    transform: none;
  }
  16% {
    transform: translate(-12px, 4px) rotate(-1.8deg);
  }
  38% {
    transform: translate(9px, -3px) rotate(1.3deg);
  }
  60% {
    transform: translate(-6px, 2px) rotate(-0.8deg);
  }
  80% {
    transform: translate(3px, 0) rotate(0.4deg);
  }
  100% {
    transform: none;
  }
}

/* 最后一对：人名列被小羊当跑步机踩得震动发光 */
.reel-col.name-col.treadmill {
  animation: col-buzz 0.11s linear infinite alternate;
}

@keyframes col-buzz {
  from {
    transform: translateY(-1.5px);
  }
  to {
    transform: translateY(1.5px);
  }
}

.reel-col.name-col.treadmill .reel-viewport {
  border-color: #fff0c8;
  box-shadow:
    0 0 34px rgba(255, 214, 130, 0.6),
    inset 0 0 36px rgba(255, 214, 130, 0.24);
}

/* ---------- 捣蛋小羊 ---------- */
.trick-sheep {
  position: absolute;
  left: 0;
  top: 0;
  width: 126px;
  height: 98px;
  z-index: 9;
  pointer-events: none;
  will-change: transform;
  opacity: 0;
}

.trick-sheep-body {
  width: 126px;
  height: 98px;
  display: grid;
  place-items: center;
  transform-origin: 50% 78%;
  filter: drop-shadow(0 10px 14px rgba(0, 0, 0, 0.45));
}

.trick-sheep-body svg {
  width: 126px;
  height: auto;
}

.trick-bubble {
  position: absolute;
  left: 50%;
  bottom: calc(100% - 6px);
  transform: translateX(-50%);
  z-index: 2;
  padding: 3px 11px;
  border-radius: 12px;
  background: #fff6dc;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 18px;
  font-weight: 700;
  line-height: 24px;
  letter-spacing: 0.04em;
  white-space: nowrap;
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.35);
}

.trick-bubble::after {
  content: '';
  position: absolute;
  left: 50%;
  bottom: -4px;
  width: 8px;
  height: 8px;
  margin-left: -4px;
  transform: rotate(45deg);
  background: #fff6dc;
}

.trick-dust {
  position: absolute;
  bottom: 6px;
  left: 6px;
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: rgba(255, 236, 196, 0.85);
  opacity: 0;
}

.trick-dust.d2 {
  left: 28px;
}

/* 左侧：从画面左下角冲到奖品列前绊倒，撞一下后翻滚摔走 */
.act-knockLeft {
  animation: sheep-knock-left 2s cubic-bezier(0.3, 0.6, 0.4, 1) forwards;
}

@keyframes sheep-knock-left {
  0% {
    transform: translate(-180px, 540px) rotate(0deg);
    opacity: 0;
  }
  8% {
    opacity: 1;
  }
  45% {
    transform: translate(118px, 286px) rotate(-8deg);
    opacity: 1;
  }
  52% {
    transform: translate(164px, 252px) rotate(-88deg);
  }
  64% {
    transform: translate(214px, 292px) rotate(-168deg);
  }
  82% {
    transform: translate(248px, 432px) rotate(-310deg);
    opacity: 1;
  }
  100% {
    transform: translate(330px, 650px) rotate(-440deg);
    opacity: 0;
  }
}

/* 右侧：从右下角跃上人名列 */
.act-treadmillIn {
  animation: sheep-tread-in 0.52s cubic-bezier(0.22, 1.2, 0.36, 1) forwards;
}

@keyframes sheep-tread-in {
  0% {
    transform: translate(780px, 630px) rotate(16deg) scale(0.92);
    opacity: 0;
  }
  25% {
    opacity: 1;
  }
  72% {
    transform: translate(468px, 190px) rotate(-7deg) scale(1.05);
    opacity: 1;
  }
  100% {
    transform: translate(500px, 232px) rotate(0deg) scale(1);
    opacity: 1;
  }
}

/* 右侧：站在人名列上原地狂奔（跑步机），人名列被踩得加速滚 */
.act-treadmill {
  transform: translate(500px, 232px);
  opacity: 1;
}

.act-treadmill .trick-sheep-body {
  animation: tread-run 0.16s ease-in-out infinite alternate;
}

@keyframes tread-run {
  from {
    transform: translateY(0) rotate(-5deg) scaleY(1);
  }
  to {
    transform: translateY(-7px) rotate(5deg) scaleY(0.94);
  }
}

.act-treadmill .trick-dust {
  animation: dust-puff 0.34s linear infinite;
}

.act-treadmill .d2 {
  animation-delay: 0.17s;
}

@keyframes dust-puff {
  0% {
    transform: translate(0, 0) scale(0.6);
    opacity: 0.9;
  }
  100% {
    transform: translate(-54px, -10px) scale(1.6);
    opacity: 0;
  }
}

/* 右侧：踩够了跳下来摔走 */
.act-treadmillExit {
  animation: sheep-tread-out 0.86s cubic-bezier(0.4, 0, 0.7, 0.5) forwards;
}

@keyframes sheep-tread-out {
  0% {
    transform: translate(500px, 232px) rotate(0deg) scale(1);
    opacity: 1;
  }
  28% {
    transform: translate(566px, 164px) rotate(44deg) scale(1.05);
    opacity: 1;
  }
  56% {
    transform: translate(656px, 304px) rotate(164deg);
    opacity: 1;
  }
  100% {
    transform: translate(840px, 630px) rotate(386deg);
    opacity: 0;
  }
}

.reel-label {
  height: 34px;
  display: grid;
  place-items: center;
  font-family: var(--serif);
  font-size: 18px;
  letter-spacing: 0.24em;
  color: var(--gold-2);
  border: 1px solid rgba(201, 150, 60, 0.45);
  border-bottom: 0;
  background: rgba(255, 239, 213, 0.06);
}

.reel-viewport {
  position: relative;
  height: 560px;
  overflow: hidden;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background:
    linear-gradient(180deg, rgba(255, 239, 213, 0.07), rgba(255, 239, 213, 0.02)),
    rgba(30, 6, 5, 0.5);
}

.reel-track {
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  will-change: transform;
}

.reel-item {
  height: 100px;
  display: grid;
  place-items: center;
  padding: 0 16px;
  text-align: center;
  border-bottom: 1px solid rgba(201, 150, 60, 0.12);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.item-prize span {
  font-family: var(--serif);
  font-size: 30px;
  letter-spacing: 0.03em;
  color: #fbf1dc;
}

.item-name span {
  font-family: var(--serif);
  font-size: 43.2px;
  font-weight: 900;
  letter-spacing: 0.06em;
  color: var(--gold-2);
}

.reel-shade {
  position: absolute;
  left: 0;
  right: 0;
  height: 150px;
  pointer-events: none;
  z-index: 2;
  transition: height 0.35s ease;
}

.reel-shade.top {
  top: 0;
  background: linear-gradient(180deg, rgba(30, 6, 5, 0.94), transparent);
}

.reel-shade.bottom {
  bottom: 0;
  background: linear-gradient(0deg, rgba(30, 6, 5, 0.94), transparent);
}

.reels-area.locked .reel-shade {
  height: 235px;
}

.payline {
  position: absolute;
  left: -16px;
  right: -16px;
  top: calc(34px + 230px);
  height: 100px;
  z-index: 4;
  border-top: 2px solid #f3d79a;
  border-bottom: 2px solid #f3d79a;
  background: linear-gradient(
    90deg,
    rgba(243, 215, 154, 0.1),
    rgba(243, 215, 154, 0.03) 50%,
    rgba(243, 215, 154, 0.1)
  );
  box-shadow:
    0 0 26px rgba(243, 215, 154, 0.28),
    inset 0 0 30px rgba(243, 215, 154, 0.08);
  pointer-events: none;
  transition: box-shadow 0.2s ease, background 0.2s ease;
}

.payline.hot {
  border-top-color: #fff0c8;
  border-bottom-color: #fff0c8;
  background: linear-gradient(
    90deg,
    rgba(255, 220, 140, 0.32),
    rgba(255, 236, 190, 0.18) 50%,
    rgba(255, 220, 140, 0.32)
  );
  box-shadow:
    0 0 46px rgba(255, 214, 130, 0.85),
    0 0 90px rgba(255, 190, 90, 0.45),
    inset 0 0 46px rgba(255, 224, 150, 0.4);
}

/* 落定后的呼吸感：光晕缓慢一张一合 */
.payline.hot.breathe {
  animation: bar-breathe 1.1s ease-in-out infinite;
}

@keyframes bar-breathe {
  0%,
  100% {
    box-shadow:
      0 0 34px rgba(255, 214, 130, 0.55),
      0 0 70px rgba(255, 190, 90, 0.28),
      inset 0 0 34px rgba(255, 224, 150, 0.25);
    background: linear-gradient(
      90deg,
      rgba(255, 220, 140, 0.22),
      rgba(255, 236, 190, 0.12) 50%,
      rgba(255, 220, 140, 0.22)
    );
  }
  50% {
    box-shadow:
      0 0 58px rgba(255, 220, 145, 0.95),
      0 0 120px rgba(255, 190, 90, 0.5),
      inset 0 0 56px rgba(255, 228, 160, 0.48);
    background: linear-gradient(
      90deg,
      rgba(255, 224, 150, 0.38),
      rgba(255, 240, 200, 0.22) 50%,
      rgba(255, 224, 150, 0.38)
    );
  }
}

.payline .corner {
  position: absolute;
  width: 16px;
  height: 16px;
  border: 2px solid #f3d79a;
}

.payline.hot .corner {
  border-color: #fff0c8;
}

.payline .corner.tl {
  left: -5px;
  top: -7px;
  border-right: 0;
  border-bottom: 0;
}

.payline .corner.tr {
  right: -5px;
  top: -7px;
  border-left: 0;
  border-bottom: 0;
}

.payline .corner.bl {
  left: -5px;
  bottom: -7px;
  border-right: 0;
  border-top: 0;
}

.payline .corner.br {
  right: -5px;
  bottom: -7px;
  border-left: 0;
  border-top: 0;
}

/* 左列奖品锁定框：只罩住奖品列的命中区域 */
.lock-zone {
  position: absolute;
  left: -16px;
  top: calc(34px + 230px);
  width: 427px;
  height: 100px;
  z-index: 5;
  pointer-events: none;
  border: 2px solid rgba(255, 240, 200, 0.95);
  background: linear-gradient(180deg, rgba(255, 226, 150, 0.3), rgba(255, 226, 150, 0.1));
  box-shadow:
    0 0 34px rgba(255, 214, 130, 0.65),
    inset 0 0 30px rgba(255, 228, 160, 0.3);
  animation: lock-pop 0.24s cubic-bezier(0.22, 1.4, 0.36, 1);
}

.lock-zone span {
  position: absolute;
  left: 10px;
  top: -13px;
  padding: 2px 10px;
  background: linear-gradient(180deg, #fff3d6, #f3d79a);
  border: 1px solid #fff0c8;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 14.4px;
  font-weight: 700;
  letter-spacing: 0.12em;
  white-space: nowrap;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);
}

@keyframes lock-pop {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.payline-flash {
  position: absolute;
  left: -16px;
  right: -16px;
  top: calc(34px + 230px);
  height: 100px;
  z-index: 6;
  background: radial-gradient(ellipse at center, #fff6dc 0%, #ffd678 55%, rgba(255, 190, 90, 0) 100%);
  pointer-events: none;
  animation: payline-flash 0.42s ease-out forwards;
}

@keyframes payline-flash {
  from {
    opacity: 0.95;
    transform: scaleY(1.35);
  }
  to {
    opacity: 0;
    transform: scaleY(1);
  }
}

.hit-banner {
  position: absolute;
  left: 50%;
  top: 196px;
  z-index: 7;
  transform: translateX(-50%);
  padding: 8px 26px;
  white-space: nowrap;
  font-family: var(--serif);
  font-size: 26.4px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: #6f110e;
  background: linear-gradient(180deg, #fff3d6, #f3d79a);
  border: 1px solid #fff0c8;
  box-shadow:
    0 10px 30px rgba(0, 0, 0, 0.45),
    0 0 26px rgba(255, 214, 130, 0.6);
  animation: banner-pop 0.28s cubic-bezier(0.22, 1.5, 0.36, 1);
  pointer-events: none;
}

@keyframes banner-pop {
  from {
    opacity: 0;
    transform: translateX(-50%) translateY(10px) scale(0.86);
  }
  to {
    opacity: 1;
    transform: translateX(-50%) translateY(0) scale(1);
  }
}

.reels-controls {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.controls-row {
  display: flex;
  align-items: center;
  gap: 16px;
}

.hit-btn {
  min-width: 230px;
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

.hit-btn:hover:not(:disabled) {
  filter: brightness(1.12);
}

.hit-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.reels-hint {
  margin: 0;
  font-size: 14.4px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.prize-panel {
  width: 280px;
  height: 610px;
  display: flex;
  flex-direction: column;
  padding: 18px 16px 14px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background:
    linear-gradient(180deg, rgba(255, 239, 213, 0.07), rgba(255, 239, 213, 0.02)),
    linear-gradient(180deg, rgba(70, 13, 11, 0.94), rgba(48, 8, 8, 0.97));
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.28);
}

.pp-list {
  list-style: none;
  margin: 10px 0 0;
  padding: 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
  overflow: hidden;
}

.pp-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 6px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.14);
  background: rgba(255, 239, 213, 0.03);
}

.pp-list li.done {
  opacity: 0.4;
}

.pp-list li.last {
  border-color: rgba(243, 215, 154, 0.7);
  background: rgba(255, 224, 150, 0.16);
  box-shadow: inset 0 0 18px rgba(255, 214, 130, 0.12);
}

.pp-name {
  min-width: 0;
  flex: 1;
  font-family: var(--serif);
  font-size: 18px;
  line-height: 1.25;
  color: #fbf1dc;
  overflow-wrap: anywhere;
}

.pp-count {
  flex: none;
  font-family: var(--serif);
  font-size: 15.6px;
  white-space: nowrap;
  color: var(--gold-2);
}

.pp-list li.last .pp-count {
  color: #fff0c8;
  font-weight: 700;
}

.result-panel {
  width: 460px;
  height: 610px;
  display: flex;
  flex-direction: column;
  padding: 18px 20px 14px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background:
    linear-gradient(180deg, rgba(255, 239, 213, 0.07), rgba(255, 239, 213, 0.02)),
    linear-gradient(180deg, rgba(70, 13, 11, 0.94), rgba(48, 8, 8, 0.97));
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.28);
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
  font-size: 31.2px;
  letter-spacing: 0.14em;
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
  padding: 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  overflow: hidden;
}

.rp-list li {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) 118px;
  align-items: center;
  gap: 6px;
  padding: 8px 4px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.12);
  opacity: 0.42;
}

.rp-list li.on {
  opacity: 1;
  background: rgba(255, 239, 213, 0.05);
}

.rp-list li.fresh {
  animation: row-fresh 1.1s ease-out;
}

@keyframes row-fresh {
  0% {
    background: rgba(255, 224, 150, 0.65);
    box-shadow: 0 0 26px rgba(255, 214, 130, 0.8);
  }
  40% {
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

.rp-item {
  font-family: var(--serif);
  font-size: 20.4px;
  letter-spacing: 0.01em;
  color: #fbf1dc;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rp-item.dim {
  color: var(--muted);
  font-size: 15.6px;
  letter-spacing: 0.14em;
}

.rp-who {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.15;
}

.rp-who b {
  font-family: var(--serif);
  font-size: 26.4px;
  letter-spacing: 0.05em;
  color: var(--gold-2);
}

.rp-who em {
  font-style: normal;
  font-size: 12px;
  color: var(--muted);
}

.fly-chip {
  position: absolute;
  left: 36%;
  top: 50%;
  z-index: 8;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 12px 24px;
  border: 1px solid #fff0c8;
  background: linear-gradient(170deg, #fff6dc, #f1d99f);
  box-shadow:
    0 18px 44px rgba(0, 0, 0, 0.45),
    0 0 34px rgba(255, 214, 130, 0.75);
  transform: translate(-50%, -50%);
  animation: fly-to-result 0.44s cubic-bezier(0.3, 0.7, 0.3, 1) forwards;
  pointer-events: none;
}

.fly-chip span {
  font-family: var(--serif);
  font-size: 21.6px;
  color: #8a5a1e;
}

.fly-chip b {
  font-family: var(--serif);
  font-size: 36px;
  color: var(--red);
}

@keyframes fly-to-result {
  from {
    transform: translate(-50%, -50%) scale(0.86);
    opacity: 1;
  }
  25% {
    transform: translate(-30%, -50%) scale(1.06);
    opacity: 1;
  }
  to {
    transform: translate(470px, -80px) scale(0.48);
    opacity: 0;
  }
}
</style>
