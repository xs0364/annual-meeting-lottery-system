<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import SheepIcon from './SheepIcon.vue'
import { chime, gong, thud, tick } from '../lib/sound'
import type {
  Avatar,
  ChargeDone,
  ChargeState,
  LotteryParticipant,
} from '../lib/types'

const props = defineProps<{
  winner: LotteryParticipant
  poolNames: string[]
  done: boolean
  avatars: Avatar[]
  prizeName: string
  charge: ChargeState | null
  chargeDoneSeq: number
  chargeDone: ChargeDone | null
  /** 第 3 个字母后「2027 羊门」环节（由 ScreenView 的 SheepDoor 呈现）播放完毕 */
  doorDone?: boolean
}>()

const emit = defineEmits<{
  (e: 'finished'): void
  (e: 'charge', payload: { no: number; total: number; final: boolean }): void
  (e: 'letter', payload: { letter: string; no: number; total: number }): void
  (e: 'slam'): void
  (e: 'reveal', winner: LotteryParticipant): void
  (e: 'door'): void
}>()

// 特等奖新玩法（手机端不再参与蓄力，全部在大屏完成）：
// 1) 第一字：假蓄力进度条自动上涨（≥20 秒）→ 砸出第 1 个字母
// 2) 第二字：主持人点击钥匙旋转开锁、宝箱打开 → 亮出第 2 个字母
// 3) 第三字：73 个员工英文名 + 4 个域名从天而降落入黄金洞 → 随机滚字亮出第 3 个字母
// 4) 第四字：小羊背着字母高速乱窜，主持人 10 秒内点中则被抓后送过去归位；没点中则第 11 秒自动送过去
// 名字不足 4 个字母时只播放对应数量的特效；完成最后一个特效后，再点击一次直接显示完整全名并公布中奖
type Stage = 'charge' | 'key' | 'fall' | 'door' | 'sheep' | 'awaitClick' | 'deliver' | 'sort' | 'done'
type KeyState = 'idle' | 'turning' | 'unlocked' | 'opening' | 'done'
type FallStage = 'ready' | 'raining' | 'drawing' | 'done'

const CHARGE_MS = 20500 // 假蓄力自动进行，至少 20 秒
const DOMAINS = ['example.com', 'mail.example.com', 'hr.example.com', 'intranet.example.com']
const FALL_NAMES_REPEAT = 2 // 福气洞素材：每个员工英文名 / 拼音各出现 2 次
const FALL_DOMAINS_REPEAT = 3 // 福气洞素材：4 个公司域名各出现 3 次
const FALL_SPREAD_MS = 10000 // 天降素材铺开的总时长，素材在时间上均匀错开，整体更从容
const FALL_COL_LANES = 12 // 横向分道数：让同一时段的素材分散到全屏宽度，不扎堆
const SHEEP_CATCH_MS = 10000 // 10 秒内可抓
const SHEEP_AUTO_MS = 11000 // 第 11 秒自动送字母归位

const rootEl = ref<HTMLElement | null>(null)
const holeEl = ref<HTMLElement | null>(null)

const name = computed(() => props.winner.lotteryName || '')
// 特等奖 3 字母短名会补上姓氏（如 ALEX LI）：显示保留空格，字母槽/特效只按字母计算，不把空格算作一个字母
const letters = computed(() => Array.from(name.value.replace(/\s+/g, '')))
const effectCount = computed(() => Math.min(letters.value.length, 4))
const sheepAvatar = computed(
  () => props.avatars.find((a) => a.key === 'fuxi') || props.avatars[0],
)
const nameLong = computed(() => letters.value.length > 6)

// 字母揭示顺序：随机打乱，每次点亮的不一定是首字母（观众事先不知道位置）
const order = ref<number[]>([])
const stage = ref<Stage>('charge')
const revealedCount = ref(0)
const freshIndex = ref(-1)
const shaker = ref(false)

// 第二个字母亮起时：第一个字母上方出现小羊说「嘿嘿，我蹲在第 X 位」
const showTease = ref(false)
const teaseIndex = ref(-1)
let teaseTimer = 0

const revealedSet = computed(() => new Set(order.value.slice(0, revealedCount.value)))
const fourthLetter = computed(() => {
  const idx = order.value[3]
  return idx === undefined ? '' : letters.value[idx] || ''
})

/**
 * 大屏画布 .canvas 固定 1920×1080 后用 transform: scale() 适配窗口，
 * getBoundingClientRect() 拿到的是缩放后的视觉尺寸；而组件内所有绝对定位都用画布逻辑坐标。
 * 所以计算尺寸和相对坐标时必须换算回逻辑坐标，否则窗口缩小显示时素材会挤在左侧/上方。
 */
function rootSize(root: HTMLElement | null): { W: number; H: number } {
  return { W: root?.clientWidth || 1600, H: root?.clientHeight || 760 }
}

function rectInRoot(
  el: HTMLElement,
  root: HTMLElement,
): { x: number; y: number; w: number; h: number } {
  const rr = root.getBoundingClientRect()
  const r = el.getBoundingClientRect()
  const scale = rr.width > 0 && root.clientWidth > 0 ? rr.width / root.clientWidth : 1
  return {
    x: (r.left - rr.left) / scale,
    y: (r.top - rr.top) / scale,
    w: r.width / scale,
    h: r.height / scale,
  }
}

// ---------- 右侧字母篮与干扰字母 ----------
// 中奖人的 N 个字母 + 3 个干扰字母（第二关新增小羊叼走 1 个、第四关两只干扰小羊各叼 1 个）
// 全部掉进右侧篮子里用轻量 2D 物理堆叠摆放；之后由排序小羊全部取出来排序。
type BasketItem = {
  id: string // 中奖字母 w{位置下标}；干扰字母 d0 / d1 / d2
  ch: string
  isWinner: boolean
  winnerIndex: number
  x: number
  y: number
  vx: number
  vy: number
  r: number
  inBasket: boolean
}
type RowItem = {
  id: string
  ch: string
  isWinner: boolean
  winnerIndex: number
  rowIndex: number
}

const BASKET_W = 290
const BASKET_H = 240
const BASKET_PAD_L = 16
const BASKET_PAD_T = 18
const BASKET_FIELD_W = 258
const BASKET_FIELD_H = 188
const BASKET_TILE = 40
const BASKET_R = 21

const basketItems = ref<BasketItem[]>([])
const decoyChars = ref<string[]>([])
const placedItems = ref<RowItem[]>([])
const litIds = ref<string[]>([])
const leavingIds = ref<string[]>([])
const sortSequence = ref<RowItem[]>([])

const rowTotal = computed(() => letters.value.length + 3)
// 名字里有空格（如 ALEX LI）时，中奖字母最终跃到中屏时在第二段开始前留一点间隔（不把空格当字母）
const gapBeforeIndex = computed(() => {
  const parts = (name.value || '').trim().split(/\s+/).filter(Boolean)
  if (parts.length < 2) return -1
  return Array.from(parts[0]).length
})

/** 3 个干扰字母：随机 A–Z，避开中奖人名字里已有的字母，且三者互不相同 */
function initDecoyChars() {
  const used = new Set(letters.value.map((c) => c.toUpperCase()))
  const pool = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('').filter((c) => !used.has(c))
  decoyChars.value = shuffleList(pool).slice(0, 3)
  while (decoyChars.value.length < 3) decoyChars.value.push('X')
}

/** 右侧篮子「投放口」中心坐标（root 内逻辑坐标）：四种特效/小羊都把字母送到这里掉进篮子 */
function basketDropCenter(): { x: number; y: number } {
  const root = rootEl.value
  const { W, H } = rootSize(root)
  return {
    x: W - 24 - BASKET_W + BASKET_PAD_L + BASKET_FIELD_W / 2,
    y: H - 30 - BASKET_H + 22,
  }
}

/** 把字母从篮子上方丢进去，触发物理掉落与堆叠 */
function addBasketLetter(def: { id: string; ch: string; isWinner: boolean; winnerIndex: number }) {
  if (basketItems.value.some((it) => it.id === def.id)) return
  const x = BASKET_R + 6 + Math.random() * Math.max(1, BASKET_FIELD_W - 2 * BASKET_R - 12)
  basketItems.value.push({
    ...def,
    x,
    y: -36 - Math.random() * 14,
    vx: (Math.random() - 0.5) * 110,
    vy: 40,
    r: BASKET_R,
    inBasket: true,
  })
  wakeBasket()
}

let basketRaf = 0
let basketLastTs = 0

function wakeBasket() {
  if (basketRaf || unmounted) return
  basketLastTs = 0
  basketRaf = requestAnimationFrame(basketTick)
}

/** 轻量 2D 物理：重力 + 篮子四壁反弹 + 字母两两碰撞堆叠（不引入第三方依赖） */
function basketTick(ts: number) {
  basketRaf = 0
  if (unmounted || disposed) return
  const dt = Math.min(0.032, basketLastTs ? (ts - basketLastTs) / 1000 : 0.016)
  basketLastTs = ts
  const items = basketItems.value
  const gravity = 1900
  for (const it of items) {
    if (!it.inBasket) continue
    it.vy += gravity * dt
    it.x += it.vx * dt
    it.y += it.vy * dt
    if (it.x < it.r) {
      it.x = it.r
      it.vx = Math.abs(it.vx) * 0.35
    } else if (it.x > BASKET_FIELD_W - it.r) {
      it.x = BASKET_FIELD_W - it.r
      it.vx = -Math.abs(it.vx) * 0.35
    }
    const floor = BASKET_FIELD_H - it.r
    if (it.y > floor) {
      it.y = floor
      if (it.vy > 0) it.vy = -it.vy * 0.22
      it.vx *= 0.82
      if (Math.abs(it.vy) < 35) it.vy = 0
    }
  }
  for (let pass = 0; pass < 3; pass++) {
    for (let i = 0; i < items.length; i++) {
      const a = items[i]
      if (!a.inBasket) continue
      for (let j = i + 1; j < items.length; j++) {
        const b = items[j]
        if (!b.inBasket) continue
        let dx = b.x - a.x
        let dy = b.y - a.y
        let d = Math.hypot(dx, dy)
        const minD = a.r + b.r
        if (d >= minD) continue
        if (d < 0.001) {
          dx = Math.random() - 0.5
          dy = -1
          d = Math.hypot(dx, dy)
        }
        const nx = dx / d
        const ny = dy / d
        const overlap = minD - d
        a.x -= nx * overlap * 0.5
        a.y -= ny * overlap * 0.5
        b.x += nx * overlap * 0.5
        b.y += ny * overlap * 0.5
        const rvx = b.vx - a.vx
        const rvy = b.vy - a.vy
        const vn = rvx * nx + rvy * ny
        if (vn < 0) {
          const imp = (-(1 + 0.18) * vn) / 2
          a.vx -= imp * nx
          a.vy -= imp * ny
          b.vx += imp * nx
          b.vy += imp * ny
        }
      }
    }
  }
  let active = false
  for (const it of items) {
    if (!it.inBasket) continue
    it.x = Math.max(it.r, Math.min(BASKET_FIELD_W - it.r, it.x))
    const floor = BASKET_FIELD_H - it.r
    if (it.y > floor) it.y = floor
    // 只要有明显速度就继续模拟；堆叠静止（速度很小）时停掉 rAF，避免一直空转抖动
    if (Math.abs(it.vy) > 45 || Math.abs(it.vx) > 45) active = true
  }
  if (active) basketRaf = requestAnimationFrame(basketTick)
  else basketLastTs = 0
}

/** 顶部排序槽位中心坐标（按本场总字母数 N+3 排一行；空槽位不显示） */
function slotCenter(pos: number, total = rowTotal.value): { x: number; y: number; w: number; h: number } {
  const root = rootEl.value
  const W = root?.clientWidth || 1600
  const n = Math.max(1, total)
  const many = n > 6
  const w = many ? 66 : 84
  const h = many ? 76 : 92
  const gap = many ? 8 : 12
  const sum = n * w + (n - 1) * gap
  const left = W / 2 - sum / 2
  return { x: left + pos * (w + gap) + w / 2, y: 70 + h / 2, w, h }
}

/** 右侧字母篮可见阶段：字母收集全程显示；排序排完后（点亮 / 跃字阶段）隐藏 */
const basketVisible = computed(() => {
  if (stage.value === 'done' || stage.value === 'door') return false
  if (stage.value === 'sort' && (sortPhase.value === 'lighting' || sortPhase.value === 'leaping')) return false
  return true
})

function shuffleOrder() {
  const arr = letters.value.map((_, i) => i)
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[arr[i], arr[j]] = [arr[j], arr[i]]
  }
  order.value = arr
}

// 砸字特效
const slamVisible = ref(false)
const slamKey = ref(0)
const slamLetterText = ref('')

// 效果 1：假蓄力（主持人每点击一下小羊/羊字球，蓄力 +1%）
const CHARGE_BOOST_MS = CHARGE_MS / 100
const BOOST_LINES = ['哎哟，别戳啦～', '咩！涨 1% 啦～', '一下一下来，别急～', '好好好，又涨 1%！']
const chargePct = ref(0)
const chargeBoostMs = ref(0)
const boostCount = ref(0)
const prankLine = ref('嘿嘿，羊气偷偷往上涨～')

function boostCharge() {
  if (unmounted || disposed || stage.value !== 'charge') return
  chargeBoostMs.value += CHARGE_BOOST_MS
  boostCount.value += 1
  prankLine.value = BOOST_LINES[(boostCount.value - 1) % BOOST_LINES.length]
  tick()
  const p = Math.min(100, ((performance.now() - chargeStart + chargeBoostMs.value) / CHARGE_MS) * 100)
  chargePct.value = p
  if (p >= 100) {
    window.clearInterval(chargeTimer)
    chargeTimer = 0
    slamStep(0, 1500)
  }
}

// 效果 2：钥匙开宝箱 → 开出一地英文字母 → 小羊找回中奖者的字母补进槽位
const keyState = ref<KeyState>('idle')
type KeyTile = {
  id: number
  nameId: number
  ch: string
  x: number
  y: number
  rot: number
  size: number
  tone: number
  delay: number
  dur: number
  arcX: number
  arcY: number
  z: number
}
type KeyName = {
  id: number
  text: string
  cx: number
  cy: number
  rot: number
  delay: number
  dur: number
  arcX: number
  arcY: number
  z: number
}
const keyNames = ref<KeyName[]>([])
const keyNameEls = new Map<number, HTMLElement>()
const brokenKeyNames = new Set<number>()
const keyTiles = ref<KeyTile[]>([])
const keyTileEls = new Map<number, HTMLElement>()
const keyBurst = ref(false)
const keySheepVisible = ref(false)
const keySheepState = ref<'searching' | 'carrying' | 'placed'>('searching')
const keyPickedId = ref(-1)
const keyCarryCh = ref('')
const keySheepLine = ref('')
const keySheepEl = ref<HTMLElement | null>(null)
const secondLetter = computed(() => {
  const p = order.value[1]
  return p === undefined ? '' : letters.value[p] || ''
})
let keySheepX = 0
let keySheepY = 0
const KEY_SHEEP_W = 170
const KEY_SHEEP_H = 150
let keyTargetTileId = -1
let keyMaxEnd = 0
let keyRevealedGuard = false

// 第二关新增：另一只小羊同时在场，从字母堆里叼走一个干扰字母放进字母篮
const keyDecoySheepVisible = ref(false)
const keyDecoySheepEl = ref<HTMLElement | null>(null)
const keyDecoySheepState = ref<'searching' | 'carrying' | 'dropped'>('searching')
const keyDecoyPickedId = ref(-1)
const keyDecoyCh = ref('')
const keyDecoyLine = ref('')
let keyDecoySheepX = 0
let keyDecoySheepY = 0
const KEY_DECOY_W = 170
const KEY_DECOY_H = 150

// 四个字母已揭晓后：名字超过 4 个字母时，点「开始揭晓」，剩余字母由小羊随机从屏幕四个方向送来
const DELIVER_SHEEP_W = 170
const DELIVER_SHEEP_H = 150
const DELIVER_LINES = [
  '咩～还有一个字母，本羊送来啦！',
  '让一让，字母来咯～',
  '还有我！从这个方向送来～',
  '最后一个字母，包在我身上！',
]
const deliverTargetPos = ref<number | null>(null)
const deliverSheepVisible = ref(false)
const deliverCarrying = ref(false)
const deliverCh = ref('')
const deliverLine = ref('')
const deliverSheepEl = ref<HTMLElement | null>(null)
const remainingCount = computed(() => Math.max(0, letters.value.length - revealedCount.value))
let deliverPositions: number[] = []
let deliverIndex = 0
let deliverLastDir = -1
let deliverNextSpawnAt = 0
let deliverSheepX = 0
let deliverSheepY = 0

// 效果 3：天降黄金洞
type FallKind = 'name' | 'pinyin' | 'domain'
type FallItem = { text: string; kind: FallKind }
const fallStage = ref<FallStage>('ready')
const fallTexts = ref<FallItem[]>([])
const fallRoll = ref('')
const fallTarget = ref('')
const dropPhase = ref<'' | 'tease' | 'drop' | 'settle'>('')
const softFresh = ref(false)
const fallEls = new Map<number, HTMLElement>()
const employees = ref<{ en: string; pinyin: string }[]>([])
let fallRevealTimer = 0
let rollTimer = 0

// 效果 4：三只小羊背字母高速乱窜（1 只背中奖人的第 4 个字母 + 2 只背干扰字母；背上的字母抓住后才显示）
const CHASE_CATCH_MS = 15000 // 15 秒内主持人需抓完三只；否则剩余小羊自动把字母送回右侧篮子
const CHASE_SHEEP_W = 190
const CHASE_SHEEP_H = 150
const SHEEP_TAUNTS = [
  '来抓我呀～',
  '略略略～',
  '抓不到抓不到～',
  '咩哈哈哈！',
  '这字母我先背会儿～',
  '追我呀，追到就给你！',
]
const SHEEP_PANIC_LINES = ['咩啊！别碰我——！', '哇！差点被摸到！', '溜了溜了！', '你别过来啊！']
type ChaseSheep = {
  key: number
  id: string
  ch: string
  isWinner: boolean
  winnerIndex: number
  x: number
  y: number
  vx: number
  vy: number
  rot: number
  nextTurn: number
  panicUntil: number
  hovered: boolean
  state: 'running' | 'caught' | 'waiting' | 'delivering' | 'done'
  showLetter: boolean
  panic: boolean
  bubble: string
  bubbleUntil: number
}
const sheepPhase = ref<'ready' | 'chasing'>('ready')
const chaseSheep = ref<ChaseSheep[]>([])
const chaseSheepEls = new Map<number, HTMLElement>()
const sheepRemaining = ref(15)
const sheepHint = ref('')
const sheepCaughtCount = computed(
  () => chaseSheep.value.filter((s) => s.state === 'caught' || s.state === 'delivering' || s.state === 'done').length,
)
let chaseRaf = 0
let chaseHudTimer = 0
let chaseTauntTimer = 0
let chaseStartAt = 0
let chaseLastTs = 0
let chaseEnding = false
let chaseFinished = false
let chaseDeliveredCount = 0
let pointerX = 0
let pointerY = 0
let pointerInside = false

let disposed = false
let finished = false
let revealEmitted = false
let unmounted = false
let chargeRaf = 0
let chargeTimer = 0
let chargeStart = 0
let shakeTimer = 0
let slamTimer = 0
const timers: number[] = []

function later(fn: () => void, ms: number) {
  const t = window.setTimeout(() => {
    if (!unmounted) fn()
  }, ms)
  timers.push(t)
  return t
}

function clearTimers() {
  for (const t of timers) window.clearTimeout(t)
  timers.length = 0
  window.clearInterval(rollTimer)
  window.clearTimeout(rollTimer)
  window.clearInterval(chargeTimer)
  window.clearInterval(chaseHudTimer)
  window.clearInterval(chaseTauntTimer)
  cancelAnimationFrame(chaseRaf)
  cancelAnimationFrame(basketRaf)
  chargeTimer = 0
  chaseHudTimer = 0
  chaseTauntTimer = 0
  chaseRaf = 0
  basketRaf = 0
  window.clearTimeout(fallRevealTimer)
  fallRevealTimer = 0
  rollTimer = 0
}

function shake() {
  shaker.value = false
  window.clearTimeout(shakeTimer)
  nextTick(() => {
    if (unmounted) return
    shaker.value = true
    shakeTimer = window.setTimeout(() => {
      shaker.value = false
    }, 520)
  })
}

/** 把第 step 个被揭示的字母砸进它所在的位置，并触发后续流程 */
function slamStep(step: number, afterMs = 1500) {
  const pos = order.value[step]
  const ch = pos === undefined ? '' : letters.value[pos] || ''
  revealedCount.value = Math.max(revealedCount.value, step + 1)
  // 中奖字母掉进右侧字母篮（物理堆叠摆放）
  if (pos !== undefined) {
    addBasketLetter({ id: `w${pos}`, ch, isWinner: true, winnerIndex: pos })
  }
  slamLetterText.value = ch
  slamKey.value += 1
  slamVisible.value = true
  freshIndex.value = pos ?? -1
  gong()
  shake()
  emit('letter', { letter: ch, no: step + 1, total: letters.value.length })
  emit('slam')
  window.clearTimeout(slamTimer)
  slamTimer = window.setTimeout(() => {
    slamVisible.value = false
    freshIndex.value = -1
  }, 760)
  // 第二个字母亮起：第一个字母上方探出一只得意的小羊报位置
  if (step === 1 && pos !== undefined) {
    teaseIndex.value = order.value[0] ?? -1
    showTease.value = true
    window.clearTimeout(teaseTimer)
    teaseTimer = window.setTimeout(() => {
      showTease.value = false
    }, 5000)
  }
  later(() => {
    freshIndex.value = -1
    afterLetterRevealed()
  }, afterMs)
}

function afterLetterRevealed() {
  if (unmounted || disposed || stage.value === 'done') return
  if (revealedCount.value >= effectCount.value || revealedCount.value >= letters.value.length) {
    if (revealedCount.value >= letters.value.length) {
      // 字母已经全部揭晓（如正好 4 个字母的名字）：不再直接揭晓，先请排序小羊出场把乱放的字母排好
      enterSortReady()
    } else {
      // 名字超过 4 个字母：等待主持人点击「开始揭晓」
      stage.value = 'awaitClick'
    }
    return
  }
  later(startNextEffect, 900)
}

function startNextEffect() {
  if (unmounted || disposed || stage.value === 'done') return
  const idx = revealedCount.value
  if (idx >= effectCount.value || idx >= letters.value.length) {
    stage.value = 'awaitClick'
    return
  }
  if (idx === 0) startCharge()
  else if (idx === 1) startKey()
  else if (idx === 2) startFall()
  // 第 3 个字母揭晓后、第 4 个字母（抓小羊）前：先过 2027 羊门（敲门 → 开门白晕 → 大疆宣传片），播放完再进第 4 关
  else if (idx === 3) startDoor()
  else startSheep()
}

function startDoor() {
  if (unmounted || disposed || stage.value === 'done') return
  stage.value = 'door'
  emit('door')
}

watch(
  () => props.doorDone,
  (d) => {
    if (d && stage.value === 'door') startSheep()
  },
)

// ---------- 效果 1：假蓄力（自动，≥20 秒） ----------
function startCharge() {
  stage.value = 'charge'
  chargePct.value = 0
  chargeBoostMs.value = 0
  boostCount.value = 0
  prankLine.value = '嘿嘿，羊气偷偷往上涨～'
  chargeStart = performance.now()
  window.clearInterval(chargeTimer)
  // 用定时器驱动假蓄力（不依赖手机/观众，也不受页面切后台时 rAF 暂停影响）
  chargeTimer = window.setInterval(() => {
    if (unmounted || disposed || stage.value !== 'charge') {
      window.clearInterval(chargeTimer)
      return
    }
    const p = Math.min(100, ((performance.now() - chargeStart + chargeBoostMs.value) / CHARGE_MS) * 100)
    chargePct.value = p
    if (p >= 100) {
      chargePct.value = 100
      window.clearInterval(chargeTimer)
      chargeTimer = 0
      slamStep(0, 1500)
    }
  }, 80)
}

// ---------- 效果 2：钥匙旋转开宝箱 ----------
function setKeyTileRef(id: number, el: unknown) {
  if (el instanceof HTMLElement) keyTileEls.set(id, el)
  else keyTileEls.delete(id)
}

function setKeyNameRef(id: number, el: unknown) {
  if (el instanceof HTMLElement) keyNameEls.set(id, el)
  else keyNameEls.delete(id)
}

function startKey() {
  stage.value = 'key'
  keyState.value = 'idle'
  keyBurst.value = false
  keyNames.value = []
  keyNameEls.clear()
  brokenKeyNames.clear()
  keyTiles.value = []
  keyTileEls.clear()
  keySheepVisible.value = false
  keySheepState.value = 'searching'
  keyPickedId.value = -1
  keyCarryCh.value = ''
  keySheepLine.value = ''
  keyTargetTileId = -1
  keyRevealedGuard = false
  keyDecoySheepVisible.value = false
  keyDecoySheepState.value = 'searching'
  keyDecoyPickedId.value = -1
  keyDecoyCh.value = ''
  keyDecoyLine.value = ''
}

function turnKey() {
  if (stage.value !== 'key' || keyState.value !== 'idle') return
  keyState.value = 'turning'
  thud()
  later(() => {
    if (stage.value !== 'key') return
    keyState.value = 'unlocked'
    tick()
  }, 1150)
  later(() => {
    if (stage.value !== 'key') return
    keyState.value = 'opening'
  }, 1450)
  later(() => {
    if (stage.value !== 'key') return
    keyState.value = 'done'
    startKeyBurst()
  }, 1900)
}

function buildKeyNames(): string[] {
  let src: string[] = []
  if (employees.value.length) src = employees.value.map((e) => e.en.trim()).filter(Boolean)
  else if (props.poolNames.length) src = props.poolNames.map((s) => s.trim()).filter(Boolean)
  else src = [name.value || props.winner.englishName || props.winner.lotteryName || 'EXAMPLE']
  const tc = secondLetter.value.toUpperCase()
  if (tc && !src.join('').toUpperCase().includes(tc)) src.push(tc)
  return src
}

/** 宝箱打开：先完整地炸出所有员工英文名，名字摔到地上后再散开成一个个字母 */
function startKeyBurst() {
  if (unmounted || disposed || stage.value !== 'key') return
  const root = rootEl.value
  if (!root) return
  // 用画布逻辑尺寸，保证炸开的英文名和字母碎片铺满整屏宽度（窗口缩放时不会挤在左侧）
  const { W, H } = rootSize(root)
  let boxX = W / 2
  let boxY = H * 0.36
  const boxEl = root.querySelector<HTMLElement>('.lucky-box')
  if (boxEl) {
    const b = rectInRoot(boxEl, root)
    boxX = b.x + b.w / 2
    boxY = b.y + 92
  }
  const texts = shuffleList(buildKeyNames())
  const nameCount = texts.length
  const cols = Math.min(12, Math.max(6, Math.ceil(Math.sqrt(nameCount * 2.2))))
  const rows = Math.max(1, Math.ceil(nameCount / cols))
  const floorTop = Math.max(286, H * 0.42)
  const floorBottom = H - 54
  const colW = (W - 80) / cols
  const rowH = (floorBottom - floorTop) / rows
  brokenKeyNames.clear()
  keyMaxEnd = 0
  let tileId = 0
  const names: KeyName[] = []
  const tiles: KeyTile[] = []
  texts.forEach((text, ni) => {
    const col = ni % cols
    const row = Math.floor(ni / cols)
    const cx =
      40 +
      (col + 0.5) * colW +
      (Math.random() - 0.5) * Math.max(0, Math.min(46, colW * 0.32))
    const cy =
      floorTop +
      (row + 0.5) * rowH +
      (Math.random() - 0.5) * Math.max(0, Math.min(16, rowH * 0.28))
    const nDelay = Math.round(Math.random() * 240)
    const nDur = 820 + Math.round(Math.random() * 360)
    const nRot = Math.round((Math.random() - 0.5) * 30)
    const apexX = boxX + (cx - boxX) * 0.5 + (Math.random() - 0.5) * 160
    const apexY = 176 + Math.random() * 74
    names.push({
      id: ni,
      text,
      cx: Math.max(70, Math.min(W - 70, cx)),
      cy: Math.max(floorTop, Math.min(floorBottom, cy)),
      rot: nRot,
      delay: nDelay,
      dur: nDur,
      arcX: apexX,
      arcY: apexY,
      z: 2 + Math.floor(Math.random() * 4),
    })
    const chars = text.toUpperCase().match(/[A-Z]/g) || []
    chars.forEach((ch) => {
      const size = 32 + Math.round(Math.random() * 10)
      const ang = Math.random() * Math.PI * 2
      const rad = 20 + Math.random() * 46
      const fx = cx + Math.cos(ang) * rad - size / 2
      const fy = cy + Math.sin(ang) * rad * 0.62 - size / 2
      const x = Math.max(14, Math.min(W - 14 - size, fx))
      const y = Math.max(floorTop - 18, Math.min(H - 28 - size, fy))
      const rot = Math.round((Math.random() - 0.5) * 110)
      const delay = Math.round(Math.random() * 70)
      const dur = 430 + Math.round(Math.random() * 230)
      const t: KeyTile = {
        id: tileId,
        nameId: ni,
        ch,
        x,
        y,
        rot,
        size,
        tone: tileId % 4,
        delay,
        dur,
        arcX: cx + (x + size / 2 - cx) * 0.5 + (Math.random() - 0.5) * 50,
        arcY: Math.min(cy, y) - 24 - Math.random() * 28,
        z: 1 + Math.floor(Math.random() * 4),
      }
      tiles.push(t)
      tileId += 1
      keyMaxEnd = Math.max(keyMaxEnd, nDelay + nDur + delay + dur)
    })
  })
  // 随机挑一个“中奖者的字母”作为小羊要捡走的目标
  const tc = secondLetter.value
  const candidates = tiles.filter((t) => t.ch === tc)
  if (candidates.length) {
    const pick = candidates[Math.floor(Math.random() * candidates.length)]
    keyTargetTileId = pick.id
    pick.z = 4
  }
  keyNames.value = names
  keyTiles.value = tiles
  keyBurst.value = true
  gong()
  nextTick(() => {
    if (unmounted || stage.value !== 'key') return
    // 第一步：完整的英文名从箱口炸出、呈抛物线飞出、摔到地上
    names.forEach((n) => {
      const el = keyNameEls.get(n.id)
      if (!el) return
      const finalT = `translate3d(${n.cx}px, ${n.cy}px, 0) translate(-50%, -50%) rotate(${n.rot}deg)`
      el.style.transform = `translate3d(${boxX}px, ${boxY}px, 0) translate(-50%, -50%) scale(0.22)`
      el.style.opacity = '0'
      const anim = el.animate(
        [
          {
            transform: `translate3d(${boxX}px, ${boxY}px, 0) translate(-50%, -50%) scale(0.22) rotate(0deg)`,
            opacity: 0,
          },
          { opacity: 1, offset: 0.08 },
          {
            transform: `translate3d(${n.arcX}px, ${n.arcY}px, 0) translate(-50%, -50%) scale(1.16) rotate(${n.rot * 1.5}deg)`,
            opacity: 1,
            offset: 0.42,
          },
          {
            transform: `translate3d(${n.cx}px, ${n.cy}px, 0) translate(-50%, -50%) scale(1.04) rotate(${n.rot}deg)`,
            opacity: 1,
            offset: 0.82,
          },
          {
            transform: `translate3d(${n.cx}px, ${n.cy - 12}px, 0) translate(-50%, -50%) scale(0.99) rotate(${n.rot}deg)`,
            opacity: 1,
            offset: 0.91,
          },
          { transform: finalT, opacity: 1 },
        ],
        {
          duration: n.dur,
          delay: n.delay,
          easing: 'cubic-bezier(0.22, 0.72, 0.3, 1)',
          fill: 'both',
        },
      )
      const trigger = () => breakKeyName(n.id)
      anim.onfinish = trigger
      later(() => {
        anim.cancel()
        trigger()
      }, n.delay + n.dur + 90)
    })
    later(startKeySheepSearch, keyMaxEnd + 360)
  })
}

/** 名字摔到地上：名字消失，原地爆散成一个个字母落在一地 */
function breakKeyName(nameId: number) {
  if (brokenKeyNames.has(nameId) || unmounted || stage.value !== 'key') return
  brokenKeyNames.add(nameId)
  const nel = keyNameEls.get(nameId)
  if (nel) {
    nel.getAnimations().forEach((a) => a.cancel())
    nel.style.opacity = '0'
    nel.style.transform = 'translate3d(-9999px, -9999px, 0)'
  }
  const n = keyNames.value.find((x) => x.id === nameId)
  if (!n) return
  keyTiles.value.forEach((t) => {
    if (t.nameId !== nameId) return
    const el = keyTileEls.get(t.id)
    if (!el) return
    const sx = n.cx - t.size / 2
    const sy = n.cy - t.size / 2
    const finalT = `translate3d(${t.x}px, ${t.y}px, 0) rotate(${t.rot}deg)`
    el.style.transform = `translate3d(${sx}px, ${sy}px, 0) scale(0.86)`
    el.style.opacity = '1'
    el.animate(
      [
        {
          transform: `translate3d(${sx}px, ${sy}px, 0) scale(0.86) rotate(0deg)`,
          opacity: 1,
        },
        {
          transform: `translate3d(${t.arcX - t.size / 2}px, ${t.arcY - t.size / 2}px, 0) scale(1.12) rotate(${t.rot * 1.5}deg)`,
          opacity: 1,
          offset: 0.45,
        },
        {
          transform: `translate3d(${t.x}px, ${t.y - 12}px, 0) scale(1.02) rotate(${t.rot * 1.12}deg)`,
          opacity: 1,
          offset: 0.82,
        },
        { transform: finalT, opacity: 1 },
      ],
      {
        duration: t.dur,
        delay: t.delay,
        easing: 'cubic-bezier(0.22, 0.75, 0.3, 1)',
        fill: 'both',
      },
    )
  })
}

function hopKeySheep(toX: number, toY: number, dur: number, onDone?: () => void) {
  const el = keySheepEl.value
  const fromX = keySheepX
  const fromY = keySheepY
  keySheepX = toX
  keySheepY = toY
  if (!el) {
    onDone?.()
    return
  }
  const dist = Math.hypot(toX - fromX, toY - fromY)
  const midX = (fromX + toX) / 2
  const midY = Math.min(fromY, toY) - Math.min(92, 26 + dist * 0.08)
  const finalT = `translate3d(${toX}px, ${toY}px, 0)`
  const anim = el.animate(
    [
      { transform: `translate3d(${fromX}px, ${fromY}px, 0) rotate(0deg)` },
      { transform: `translate3d(${midX}px, ${midY}px, 0) rotate(${toX >= fromX ? -6 : 6}deg)`, offset: 0.5 },
      { transform: finalT },
    ],
    { duration: dur, easing: 'cubic-bezier(0.32, 0.02, 0.28, 1)', fill: 'both' },
  )
  let done = false
  const settle = () => {
    if (done) return
    done = true
    anim.cancel()
    el.style.transform = finalT
    onDone?.()
  }
  anim.onfinish = settle
  later(settle, dur + 150)
}

function keyHopDuration(fromX: number, fromY: number, toX: number, toY: number) {
  const d = Math.hypot(toX - fromX, toY - fromY)
  return Math.round(Math.max(400, Math.min(860, d * 0.62)))
}

function hopKeyDecoySheep(toX: number, toY: number, dur: number, onDone?: () => void) {
  const el = keyDecoySheepEl.value
  const fromX = keyDecoySheepX
  const fromY = keyDecoySheepY
  keyDecoySheepX = toX
  keyDecoySheepY = toY
  if (!el) {
    onDone?.()
    return
  }
  const dist = Math.hypot(toX - fromX, toY - fromY)
  const midX = (fromX + toX) / 2
  const midY = Math.min(fromY, toY) - Math.min(92, 26 + dist * 0.08)
  const finalT = `translate3d(${toX}px, ${toY}px, 0)`
  const anim = el.animate(
    [
      { transform: `translate3d(${fromX}px, ${fromY}px, 0) rotate(0deg)` },
      { transform: `translate3d(${midX}px, ${midY}px, 0) rotate(${toX >= fromX ? -6 : 6}deg)`, offset: 0.5 },
      { transform: finalT },
    ],
    { duration: dur, easing: 'cubic-bezier(0.32, 0.02, 0.28, 1)', fill: 'both' },
  )
  let done = false
  const settle = () => {
    if (done) return
    done = true
    anim.cancel()
    el.style.transform = finalT
    onDone?.()
  }
  anim.onfinish = settle
  later(settle, dur + 150)
}

/** 第二关新增小羊：和找中奖字母的小羊同时在场，叼走字母堆里的一个干扰字母放进右侧字母篮 */
function startKeyDecoySheep(pick: KeyTile | null, W: number, H: number) {
  if (!pick) return
  const fromLeft = keySheepX > W / 2
  keyDecoySheepX = fromLeft ? -40 : W - KEY_DECOY_W + 40
  keyDecoySheepY = H - KEY_DECOY_H - 96
  keyDecoySheepState.value = 'searching'
  keyDecoyPickedId.value = -1
  keyDecoyCh.value = ''
  keyDecoyLine.value = '咦？那边有个字母，我去看看～'
  keyDecoySheepVisible.value = true
  nextTick(() => {
    if (unmounted || stage.value !== 'key') return
    const el = keyDecoySheepEl.value
    if (el) el.style.transform = `translate3d(${keyDecoySheepX}px, ${keyDecoySheepY}px, 0)`
    later(() => {
      if (stage.value !== 'key') return
      const tx = pick.x + pick.size / 2 - KEY_DECOY_W / 2
      const ty = pick.y + pick.size / 2 - KEY_DECOY_H * 0.58
      keyDecoyLine.value = '咦，这个字母没人要？我叼走咯～'
      const dur = keyHopDuration(keyDecoySheepX, keyDecoySheepY, tx, ty)
      hopKeyDecoySheep(tx, ty, dur, () => {
        if (stage.value !== 'key') return
        keyDecoyPickedId.value = pick.id
        keyDecoyCh.value = pick.ch
        keyDecoySheepState.value = 'carrying'
        keyDecoyLine.value = '嘿咻嘿咻，送去篮子～'
        tick()
        later(() => {
          if (stage.value !== 'key') return
          const c = basketDropCenter()
          const destX = c.x - KEY_DECOY_W / 2
          const destY = c.y - 28
          const d2 = keyHopDuration(keyDecoySheepX, keyDecoySheepY, destX, destY)
          hopKeyDecoySheep(destX, destY, d2, () => {
            if (stage.value !== 'key') return
            addBasketLetter({ id: 'd0', ch: pick.ch, isWinner: false, winnerIndex: -1 })
            keyDecoyCh.value = ''
            keyDecoySheepState.value = 'dropped'
            keyDecoyLine.value = '放进篮子啦！'
            chime()
            later(() => {
              if (stage.value === 'key') keyDecoySheepVisible.value = false
            }, 900)
          })
        }, 280)
      })
    }, 500)
  })
}

/** 小羊在字母堆里翻找：先闻一个错的，再叼起中奖者的字母，送进右侧字母篮 */
function startKeySheepSearch() {
  if (unmounted || disposed || stage.value !== 'key') return
  const root = rootEl.value
  if (!root) return
  const { W, H } = rootSize(root)
  let targetTile = keyTiles.value.find((t) => t.id === keyTargetTileId)
  if (!targetTile) targetTile = keyTiles.value.find((t) => t.ch === secondLetter.value)
  if (!targetTile) {
    // 极端兜底：没有字母堆时直接亮出第二个字母
    revealSecondBySheep()
    return
  }
  const target: KeyTile = targetTile
  if (keyTargetTileId < 0) keyTargetTileId = target.id
  // 预先选好另一只小羊要叼走的干扰字母（字母堆里本来就有，且不是中奖字母）
  const sparePool = keyTiles.value.filter((t) => t.id !== target.id && t.ch !== target.ch)
  const decoyPick = sparePool.length ? sparePool[Math.floor(Math.random() * sparePool.length)] : null
  const fromLeft = Math.random() < 0.5
  keySheepX = fromLeft ? -40 : W - KEY_SHEEP_W + 40
  keySheepY = H - KEY_SHEEP_H - 44
  keySheepState.value = 'searching'
  keySheepLine.value = '咦？哪个才是你的字母呢…'
  keyPickedId.value = -1
  keyCarryCh.value = ''
  keySheepVisible.value = true
  nextTick(() => {
    if (unmounted || stage.value !== 'key') return
    const el = keySheepEl.value
    if (el) el.style.transform = `translate3d(${keySheepX}px, ${keySheepY}px, 0)`
    // 第二只小羊同时出场，叼走一个干扰字母放进篮子
    startKeyDecoySheep(decoyPick, W, H)
    const decoyPool = shuffleList(
      keyTiles.value.filter(
        (t) => t.id !== target.id && t.id !== decoyPick?.id && t.ch !== target.ch,
      ),
    )
    // 多找 3~5 秒：先翻 4 个错误字母，每个都小跳过去看看、再嗅一会儿（下方用时间兜底）
    const decoys = decoyPool.slice(0, Math.min(4, decoyPool.length))
    const DECOY_LINES = [
      '翻翻看…这个不是～',
      '不是这个…再找找～',
      '嗯？长得有点像…也不是！',
      '哎哟，你的字母藏哪儿去了…',
    ]
    const goDecoy = (i: number) => {
      if (stage.value !== 'key') return
      if (i >= decoys.length) {
        goTarget()
        return
      }
      const d = decoys[i]
      keySheepLine.value = DECOY_LINES[i % DECOY_LINES.length]
      const dx = d.x + d.size / 2 - KEY_SHEEP_W / 2 + 8
      const dy = d.y + d.size / 2 - KEY_SHEEP_H * 0.58
      const dist = Math.hypot(dx - keySheepX, dy - keySheepY)
      const dur = Math.round(Math.max(360, Math.min(620, dist * 0.55)))
      hopKeySheep(dx, dy, dur, () => {
        if (stage.value !== 'key') return
        keySheepLine.value = '不是这个…再找找～'
        later(() => goDecoy(i + 1), 640 + Math.round(Math.random() * 120))
      })
    }
    const goTarget = () => {
      if (stage.value !== 'key') return
      const tx = target.x + target.size / 2 - KEY_SHEEP_W / 2
      const ty = target.y + target.size / 2 - KEY_SHEEP_H * 0.58
      keySheepLine.value = '找到了找到了！'
      const dur = keyHopDuration(keySheepX, keySheepY, tx, ty)
      hopKeySheep(tx, ty, dur, () => {
        if (stage.value !== 'key') return
        keyPickedId.value = target.id
        keyCarryCh.value = target.ch
        keySheepState.value = 'carrying'
        keySheepLine.value = '就是它！叼走咯～'
        tick()
        later(() => {
          if (stage.value !== 'key') return
          // 第 2 个中奖字母送进右侧字母篮
          const c = basketDropCenter()
          const destX = c.x - KEY_SHEEP_W / 2
          const destY = c.y - 28
          keySheepLine.value = '叼进字母篮里去～'
          const d2 = keyHopDuration(keySheepX, keySheepY, destX, destY)
          hopKeySheep(destX, destY, d2, () => {
            if (stage.value !== 'key') return
            revealSecondBySheep()
          })
        }, 320)
      })
    }
    goDecoy(0)
  })
}

function revealSecondBySheep() {
  if (unmounted || disposed || stage.value !== 'key' || keyRevealedGuard) return
  keyRevealedGuard = true
  const pos = order.value[1]
  const ch = pos === undefined ? '' : letters.value[pos] || ''
  revealedCount.value = Math.max(revealedCount.value, 2)
  if (pos !== undefined) {
    addBasketLetter({ id: `w${pos}`, ch, isWinner: true, winnerIndex: pos })
  }
  freshIndex.value = pos ?? -1
  softFresh.value = true
  keyCarryCh.value = ''
  keySheepState.value = 'placed'
  keySheepLine.value = '放进篮子啦！'
  chime()
  emit('letter', { letter: ch, no: 2, total: letters.value.length })
  emit('slam')
  // 第二个字母亮起：第一个字母上方探出一只得意的小羊报位置
  if (pos !== undefined) {
    teaseIndex.value = order.value[0] ?? -1
    showTease.value = true
    window.clearTimeout(teaseTimer)
    teaseTimer = window.setTimeout(() => {
      showTease.value = false
    }, 5000)
  }
  // 放好字母后小羊往下跳开一点，别挡住槽位和“蹲在第 X 位”的得意小羊
  later(() => {
    if (stage.value !== 'key' || !keySheepVisible.value) return
    const H = rootEl.value?.clientHeight || 760
    const ny = Math.min(H - KEY_SHEEP_H, keySheepY + 112)
    hopKeySheep(keySheepX, ny, 300)
  }, 220)
  later(() => {
    if (stage.value === 'key') keySheepVisible.value = false
  }, 1400)
  later(() => {
    if (stage.value !== 'key') return
    freshIndex.value = -1
    softFresh.value = false
    afterLetterRevealed()
  }, 1500)
}

// ---------- 效果 3：天降英文名 + 域名入黄金洞 ----------
async function loadEmployees() {
  try {
    const res = await fetch('/api/employees')
    const j = await res.json()
    const list = j?.data?.employees || []
    employees.value = list
      .map((e: { en?: string; pinyin?: string }) => ({
        en: String(e.en || '').trim(),
        pinyin: String(e.pinyin || '').trim(),
      }))
      .filter((e: { en: string }) => e.en)
  } catch {
    employees.value = []
  }
}

function shuffleList<T>(arr: T[]): T[] {
  const out = [...arr]
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[out[i], out[j]] = [out[j], out[i]]
  }
  return out
}

function setFallRef(i: number, el: unknown) {
  if (el instanceof HTMLElement) fallEls.set(i, el)
  else fallEls.delete(i)
}

function startFall() {
  stage.value = 'fall'
  // 先停在「待开始」画面：主持人点按钮（或按空格 / 回车 / 翻页笔下一页）后才开始天降素材
  fallStage.value = 'ready'
  fallRoll.value = ''
  fallTarget.value = ''
  dropPhase.value = ''
  softFresh.value = false
  fallEls.clear()
  // 天降素材：员工英文名 ×2 + 中文名拼音 ×2 + 4 个公司域名 ×3 = 304 条（重复出现让天降过程更长更饱满）
  const repeat = (items: FallItem[], times: number): FallItem[] =>
    Array.from({ length: times }, () => items).flat()
  let list: FallItem[] = []
  if (employees.value.length) {
    list = [
      ...repeat(
        employees.value.map((e) => ({ text: e.en, kind: 'name' as FallKind })),
        FALL_NAMES_REPEAT,
      ),
      ...repeat(
        employees.value.map((e) => ({ text: e.pinyin || e.en, kind: 'pinyin' as FallKind })),
        FALL_NAMES_REPEAT,
      ),
      ...repeat(
        DOMAINS.map((d) => ({ text: d, kind: 'domain' as FallKind })),
        FALL_DOMAINS_REPEAT,
      ),
    ]
  } else {
    const names = props.poolNames.length
      ? props.poolNames
      : props.winner.englishName
        ? [props.winner.englishName]
        : []
    list = [
      ...repeat(
        names.map((n) => ({ text: n, kind: 'name' as FallKind })),
        FALL_NAMES_REPEAT,
      ),
      ...repeat(
        DOMAINS.map((d) => ({ text: d, kind: 'domain' as FallKind })),
        FALL_DOMAINS_REPEAT,
      ),
    ]
  }
  fallTexts.value = shuffleList(list)
}

function beginFallRain() {
  if (unmounted || disposed || stage.value !== 'fall' || fallStage.value !== 'ready') return
  fallStage.value = 'raining'
  tick()
  nextTick(() => {
    if (unmounted) return
    runFallAnimations()
  })
}

/** 第 3 / 4 关「待开始」画面：空格 / 回车 / 翻页笔下一页 也能触发开始 */
function onGateKey(e: KeyboardEvent) {
  if (e.repeat) return
  if (e.key !== ' ' && e.key !== 'Enter' && e.key !== 'PageDown') return
  if (stage.value === 'fall' && fallStage.value === 'ready') {
    e.preventDefault()
    beginFallRain()
  } else if (stage.value === 'sheep' && sheepPhase.value === 'ready') {
    e.preventDefault()
    beginSheepChase()
  } else if (stage.value === 'sort' && !sortStarted.value) {
    e.preventDefault()
    beginSorting()
  }
}

function runFallAnimations() {
  const root = rootEl.value
  if (!root) return
  // 用画布逻辑尺寸，让天降素材铺满整屏宽度（窗口缩放时不会挤在左侧）
  const { W, H } = rootSize(root)
  let holeX = W / 2
  let holeY = H * 0.2
  if (holeEl.value) {
    const hr = rectInRoot(holeEl.value, root)
    // 吸入口中心 = 漏斗上口椭圆中心（viewBox 中 cy=165 / 420）
    holeX = hr.x + hr.w / 2
    holeY = hr.y + hr.h * (165 / 420)
  }
  let maxEnd = 0
  const total = Math.max(1, fallTexts.value.length)
  // 横向分道：每 FALL_COL_LANES 条素材恰好各占一道（顺序随机），避免同一时刻扎堆在同一片区域
  const lanes = shuffleList(Array.from({ length: FALL_COL_LANES }, (_, k) => k))
  fallTexts.value.forEach((item, i) => {
    const el = fallEls.get(i)
    if (!el) return
    const isDomain = item.kind === 'domain'
    const isPinyin = item.kind === 'pinyin'
    const iw = el.offsetWidth || 160
    const laneFrac = (lanes[i % FALL_COL_LANES] + 0.15 + Math.random() * 0.7) / FALL_COL_LANES
    const startX = 16 + laneFrac * Math.max(20, W - iw - 32)
    // 时间分层：把整个天降过程均分成 total 段，每条素材落在自己那一段里随机起飞，整体铺满 FALL_SPREAD_MS
    const delay = ((i + Math.random()) / total) * FALL_SPREAD_MS
    const dur = 3100 + Math.random() * 1300
    const rot = (Math.random() - 0.5) * 44
    // 被福气洞缓缓吸进去的柔和螺旋轨迹
    const orbitA = Math.random() * Math.PI * 2
    const orbitRx = 110 + Math.random() * 230
    const orbitRy = 34 + Math.random() * 80
    const midX = startX * 0.55 + holeX * 0.45 + Math.cos(orbitA) * orbitRx * 0.55
    const midY = Math.min(holeY - 30, H * 0.11 + Math.sin(orbitA) * orbitRy * 0.5)
    const swX = holeX + Math.cos(orbitA + 1.5) * orbitRx
    const swY = holeY + Math.sin(orbitA + 1.5) * orbitRy
    maxEnd = Math.max(maxEnd, delay + dur)
    const anim = el.animate(
      [
        {
          transform: `translate3d(${startX}px, -70px, 0) rotate(${rot}deg) scale(${isDomain ? 1.1 : isPinyin ? 0.96 : 1})`,
          opacity: 0,
        },
        { opacity: isDomain ? 1 : 0.94, offset: 0.1 },
        {
          transform: `translate3d(${midX}px, ${midY}px, 0) rotate(${rot * 2}deg) scale(${isDomain ? 1.02 : 0.94})`,
          opacity: 1,
          offset: 0.42,
        },
        {
          transform: `translate3d(${swX}px, ${swY}px, 0) rotate(${rot * 3}deg) scale(${isDomain ? 0.68 : 0.6})`,
          opacity: 0.9,
          offset: 0.78,
        },
        {
          transform: `translate3d(${holeX}px, ${holeY}px, 0) rotate(${rot * 4.5}deg) scale(0.06)`,
          opacity: 0,
        },
      ],
      {
        duration: dur,
        delay,
        easing: 'cubic-bezier(0.28, 0.02, 0.62, 0.98)',
        fill: 'both',
      },
    )
    anim.onfinish = () => {
      // 落入洞中时的微小反馈（不影响整体节奏）
      if (holeEl.value) {
        // 只做缩放反馈，不能带平移（.gold-hole 是 left:0/right:0 满宽定位，translateX(-50%) 会把整个漏斗移偏左半屏）
        holeEl.value.animate(
          [
            { transform: 'scale(1)' },
            { transform: 'scale(1.05)' },
            { transform: 'scale(1)' },
          ],
          { duration: 220, easing: 'ease-out' },
        )
      }
    }
  })
  window.clearTimeout(fallRevealTimer)
  fallRevealTimer = window.setTimeout(() => {
    finishFallRain()
  }, maxEnd + 240)
}

function finishFallRain() {
  if (unmounted || disposed || stage.value !== 'fall') return
  fallStage.value = 'drawing'
  const tIdx = order.value[2]
  const target = (tIdx === undefined ? '' : letters.value[tIdx]) || 'A'
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
  // 先在上方出字口「要掉不掉」地探头/缩回好几秒，保持神秘；再掉下来定格成真实字母
  const TEASE_MS = 4300
  const DROP_MS = 1050
  dropPhase.value = 'tease'
  fallTarget.value = ''
  fallRoll.value = alphabet[Math.floor(Math.random() * alphabet.length)]
  window.clearTimeout(rollTimer)
  const cycle = () => {
    if (unmounted || disposed || stage.value !== 'fall' || fallStage.value !== 'drawing') return
    if (dropPhase.value === 'settle') return
    fallRoll.value = alphabet[Math.floor(Math.random() * alphabet.length)]
    rollTimer = window.setTimeout(cycle, dropPhase.value === 'tease' ? 240 : 110)
  }
  rollTimer = window.setTimeout(cycle, 160)
  later(() => {
    if (unmounted || disposed || stage.value !== 'fall' || dropPhase.value !== 'tease') return
    dropPhase.value = 'drop'
    tick()
  }, TEASE_MS)
  later(() => {
    if (unmounted || disposed || stage.value !== 'fall') return
    window.clearTimeout(rollTimer)
    dropPhase.value = 'settle'
    fallRoll.value = target
    fallTarget.value = target
    tick()
    later(() => {
      if (stage.value === 'fall') flyThirdLetterToSlot()
    }, 900)
  }, TEASE_MS + DROP_MS)
}

/** 第 3 个字母从福气洞下方的滚字盘缓缓飘进字母槽，不使用硬砸/强闪光 */
function flyThirdLetterToSlot() {
  if (unmounted || disposed || stage.value !== 'fall') return
  const root = rootEl.value
  const rollEl = root?.querySelector<HTMLElement>('.fall-roll .roll-letter')
  const pos = order.value[2]
  let done = false
  const finish = () => {
    if (done) return
    done = true
    finishThirdLetter()
  }
  if (!rollEl || !root || pos === undefined) {
    finish()
    return
  }
  const a = rectInRoot(rollEl, root)
  // 第 3 个字母从出字口飞进右侧字母篮（全部按画布逻辑坐标计算）
  const c = basketDropCenter()
  const dx = c.x - (a.x + a.w / 2)
  const dy = c.y - (a.y + a.h / 2)
  const scale = Math.max(0.3, Math.min(0.6, BASKET_TILE / a.h))
  const anim = rollEl.animate(
    [
      { transform: 'translate3d(0,0,0) scale(1)', opacity: 1, filter: 'brightness(1)' },
      {
        transform: `translate3d(${(dx * 0.45).toFixed(1)}px, ${(dy * 0.45 - 28).toFixed(1)}px, 0) scale(${((1 + scale) / 2).toFixed(3)})`,
        opacity: 0.92,
        filter: 'brightness(1.05)',
        offset: 0.55,
      },
      {
        transform: `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) scale(${scale.toFixed(3)})`,
        opacity: 0.2,
        filter: 'brightness(1.12)',
      },
    ],
    { duration: 1550, easing: 'cubic-bezier(0.38, 0.02, 0.3, 1)', fill: 'forwards' },
  )
  anim.onfinish = finish
  later(finish, 1780)
}

function finishThirdLetter() {
  if (unmounted || disposed || stage.value !== 'fall' || fallStage.value === 'done') return
  fallStage.value = 'done'
  softFresh.value = true
  gentleRevealStep(2, 1650)
}

/** 柔和的自然亮字：只做轻微呼吸高亮，不震屏、不硬砸 */
function gentleRevealStep(step: number, afterMs = 1600) {
  const pos = order.value[step]
  const ch = pos === undefined ? '' : letters.value[pos] || ''
  revealedCount.value = Math.max(revealedCount.value, step + 1)
  // 中奖字母掉进右侧字母篮（物理堆叠摆放）
  if (pos !== undefined) {
    addBasketLetter({ id: `w${pos}`, ch, isWinner: true, winnerIndex: pos })
  }
  freshIndex.value = pos ?? -1
  chime()
  emit('letter', { letter: ch, no: step + 1, total: letters.value.length })
  later(() => {
    freshIndex.value = -1
    softFresh.value = false
    afterLetterRevealed()
  }, afterMs)
}

// ---------- 效果 4：三只小羊背字母高速乱窜（背上的字母抓住后才显示；15 秒内抓完，否则自动送回篮子） ----------
function setChaseSheepRef(key: number, el: unknown) {
  if (el instanceof HTMLElement) chaseSheepEls.set(key, el)
  else chaseSheepEls.delete(key)
}

function setChaseSheepTransform(s: ChaseSheep) {
  const el = chaseSheepEls.get(s.key)
  if (!el) return
  el.style.transform = `translate3d(${s.x.toFixed(1)}px, ${s.y.toFixed(1)}px, 0) rotate(${s.rot.toFixed(1)}deg)`
}

function chaseBounds() {
  const root = rootEl.value
  const { W, H } = rootSize(root)
  return {
    minX: 40,
    maxX: Math.max(80, W - CHASE_SHEEP_W - 40),
    minY: 108,
    maxY: Math.max(150, H - CHASE_SHEEP_H - 56),
  }
}

function pickChaseVelocity(s: ChaseSheep, now: number) {
  const speed = 680 + Math.random() * 420 // 很快的速度随机乱窜
  const ang = Math.random() * Math.PI * 2
  s.vx = Math.cos(ang) * speed
  s.vy = Math.sin(ang) * speed * 0.72
  s.nextTurn = now + 430 + Math.random() * 460
}

function onPointerMove(e: MouseEvent) {
  if (stage.value !== 'sheep' || sheepPhase.value !== 'chasing') return
  const root = rootEl.value
  if (!root) return
  const rr = root.getBoundingClientRect()
  // 鼠标是窗口坐标，小羊位置是画布逻辑坐标；画布被缩放时要换算回逻辑坐标才能正确判断悬停
  const scale = rr.width > 0 && root.clientWidth > 0 ? rr.width / root.clientWidth : 1
  pointerX = (e.clientX - rr.left) / scale
  pointerY = (e.clientY - rr.top) / scale
  pointerInside = true
}

function onPointerLeave() {
  pointerInside = false
  for (const s of chaseSheep.value) s.hovered = false
}

/** 鼠标碰到羊但没点中：这只羊受惊，朝远离鼠标方向突然加速逃跑 */
function panicChaseSheep(s: ChaseSheep, now: number) {
  const cx = s.x + CHASE_SHEEP_W / 2
  const cy = s.y + CHASE_SHEEP_H / 2
  let angle = Math.atan2(cy - pointerY, cx - pointerX)
  if (!Number.isFinite(angle)) angle = Math.random() * Math.PI * 2
  angle += (Math.random() - 0.5) * 0.55 // 带点随机，不至于每次都是死直线
  const speed = 1580 + Math.random() * 520 // 明显比正常 680~1100 更快
  s.vx = Math.cos(angle) * speed
  s.vy = Math.sin(angle) * speed * 0.78
  s.nextTurn = now + 900
  s.panicUntil = now + 900
  s.panic = true
  s.bubble = SHEEP_PANIC_LINES[Math.floor(Math.random() * SHEEP_PANIC_LINES.length)]
  s.bubbleUntil = now + 950
  tick()
  window.setTimeout(() => {
    const target = chaseSheep.value.find((x) => x.key === s.key)
    if (target) target.panic = false
  }, 900)
}

function chaseFrame(now: number) {
  chaseRaf = 0
  if (unmounted || disposed || stage.value !== 'sheep' || sheepPhase.value !== 'chasing') return
  const dt = Math.min(0.05, chaseLastTs ? (now - chaseLastTs) / 1000 : 0.016)
  chaseLastTs = now
  const b = chaseBounds()
  let anyRunning = false
  for (const s of chaseSheep.value) {
    if (s.state !== 'running') continue
    anyRunning = true
    if (pointerInside) {
      const pad = 8
      const hovering =
        pointerX >= s.x - pad &&
        pointerX <= s.x + CHASE_SHEEP_W + pad &&
        pointerY >= s.y - pad &&
        pointerY <= s.y + CHASE_SHEEP_H + pad
      if (hovering && !s.hovered) {
        s.hovered = true
        panicChaseSheep(s, now)
      } else if (!hovering) {
        s.hovered = false
      }
    }
    if (now >= s.nextTurn && now >= s.panicUntil) pickChaseVelocity(s, now)
    s.x += s.vx * dt
    s.y += s.vy * dt
    if (s.x <= b.minX) {
      s.x = b.minX
      s.vx = Math.abs(s.vx)
    } else if (s.x >= b.maxX) {
      s.x = b.maxX
      s.vx = -Math.abs(s.vx)
    }
    if (s.y <= b.minY) {
      s.y = b.minY
      s.vy = Math.abs(s.vy)
    } else if (s.y >= b.maxY) {
      s.y = b.maxY
      s.vy = -Math.abs(s.vy)
    }
    s.rot += s.vx * dt * 0.035
    s.rot = Math.max(-16, Math.min(16, s.rot * 0.985))
    setChaseSheepTransform(s)
  }
  if (anyRunning) chaseRaf = requestAnimationFrame(chaseFrame)
}

function startSheep() {
  stage.value = 'sheep'
  // 先停在「待开始」画面：主持人点按钮（或按空格 / 回车 / 翻页笔下一页）后三只小羊才开跑、15 秒计时才开始
  sheepPhase.value = 'ready'
  sheepRemaining.value = 15
  sheepHint.value = ''
  chaseSheep.value = []
  chaseSheepEls.clear()
  chaseFinished = false
  chaseEnding = false
  chaseDeliveredCount = 0
  chaseLastTs = 0
  pointerInside = false
  cancelAnimationFrame(chaseRaf)
  window.clearInterval(chaseHudTimer)
  window.clearInterval(chaseTauntTimer)
}

function beginSheepChase() {
  if (unmounted || disposed || stage.value !== 'sheep' || sheepPhase.value !== 'ready') return
  const root = rootEl.value
  const { W, H } = rootSize(root)
  const pos4 = order.value[3]
  const winnerCh = pos4 === undefined ? '' : letters.value[pos4] || ''
  const defs = [
    { id: pos4 === undefined ? 'w3' : `w${pos4}`, ch: winnerCh, isWinner: true, winnerIndex: pos4 ?? 3 },
    { id: 'd1', ch: decoyChars.value[1] || 'X', isWinner: false, winnerIndex: -1 },
    { id: 'd2', ch: decoyChars.value[2] || 'Y', isWinner: false, winnerIndex: -1 },
  ]
  // 三只小羊分散在画面不同位置出发（顺序随机，观众看不出哪只是中奖字母羊）
  const startPoints = shuffleList([
    { fx: 0.16, fy: 0.28 },
    { fx: 0.52, fy: 0.56 },
    { fx: 0.28, fy: 0.74 },
  ])
  sheepPhase.value = 'chasing'
  chaseStartAt = performance.now()
  chaseLastTs = 0
  chaseEnding = false
  chaseFinished = false
  chaseDeliveredCount = 0
  sheepRemaining.value = 15
  sheepHint.value = '点击抓住三只小羊（背上的字母抓住后才显示），15 秒内没抓住的会自动把字母送回篮子'
  chaseSheep.value = defs.map((d, idx) => {
    const pt = startPoints[idx]
    const x = Math.max(40, Math.min(W - CHASE_SHEEP_W - 40, pt.fx * W))
    const y = Math.max(140, Math.min(H - CHASE_SHEEP_H - 70, pt.fy * H))
    return {
      key: idx,
      ...d,
      x,
      y,
      vx: 0,
      vy: 0,
      rot: 0,
      nextTurn: 0,
      panicUntil: 0,
      hovered: false,
      state: 'running',
      showLetter: false,
      panic: false,
      bubble: '',
      bubbleUntil: 0,
    } as ChaseSheep
  })
  tick()
  nextTick(() => {
    if (unmounted || stage.value !== 'sheep' || sheepPhase.value !== 'chasing') return
    const now = performance.now()
    for (const s of chaseSheep.value) {
      pickChaseVelocity(s, now)
      setChaseSheepTransform(s)
    }
    cancelAnimationFrame(chaseRaf)
    chaseRaf = requestAnimationFrame(chaseFrame)
  })
  // 15 秒倒计时
  window.clearInterval(chaseHudTimer)
  chaseHudTimer = window.setInterval(() => {
    if (stage.value !== 'sheep' || sheepPhase.value !== 'chasing') return
    sheepRemaining.value = Math.max(0, Math.ceil((CHASE_CATCH_MS - (performance.now() - chaseStartAt)) / 1000))
  }, 150)
  // 奔跑时不停说骚话逗主持人
  window.clearInterval(chaseTauntTimer)
  let tauntIdx = 0
  chaseTauntTimer = window.setInterval(() => {
    if (stage.value !== 'sheep' || sheepPhase.value !== 'chasing') return
    const now = performance.now()
    tauntIdx += 1
    for (const s of chaseSheep.value) {
      if (s.state !== 'running') continue
      if (now < s.panicUntil || now < s.bubbleUntil) continue
      if (Math.random() < 0.5) {
        s.bubble = SHEEP_TAUNTS[tauntIdx % SHEEP_TAUNTS.length]
        s.bubbleUntil = now + 1100
      }
    }
  }, 1150)
  // 15 秒到：还没抓住的小羊自动把字母送回篮子
  later(() => {
    if (stage.value !== 'sheep' || sheepPhase.value !== 'chasing' || chaseEnding) return
    chaseEnding = true
    sheepRemaining.value = 0
    sheepHint.value = '时间到！还没抓住的小羊自动把字母送回篮子…'
    for (const s of chaseSheep.value) {
      if (s.state === 'running') {
        // 没抓住的小羊先原地停住 1.5 秒，说一句自己送过去的话，再出发送回篮子
        s.state = 'waiting'
        s.panic = false
        s.hovered = false
        s.bubble = '时间到咯！我自己把字母送回篮子～'
        s.bubbleUntil = 0
        later(() => {
          if (stage.value === 'sheep' && s.state === 'waiting') deliverChaseSheep(s, true)
        }, 1500)
      }
    }
  }, CHASE_CATCH_MS)
}

function onChaseSheepClick(s: ChaseSheep) {
  if (unmounted || disposed || stage.value !== 'sheep' || sheepPhase.value !== 'chasing') return
  if (s.state !== 'running') return
  if (performance.now() - chaseStartAt > CHASE_CATCH_MS) return
  s.state = 'caught'
  s.showLetter = true // 抓住了才显示背上的字母
  s.panic = false
  s.bubble = '哎呀！被逮住了！'
  s.bubbleUntil = performance.now() + 900
  tick()
  later(() => {
    if (stage.value === 'sheep') deliverChaseSheep(s, false)
  }, 480)
}

function deliverChaseSheep(s: ChaseSheep, auto: boolean) {
  if (s.state === 'delivering' || s.state === 'done') return
  const wasWaiting = s.state === 'waiting'
  s.state = 'delivering'
  if (auto && !wasWaiting) {
    s.bubble = '到点啦，我自己送回篮子～'
    s.bubbleUntil = performance.now() + 1800
  }
  const el = chaseSheepEls.get(s.key)
  const c = basketDropCenter()
  const tx = c.x - CHASE_SHEEP_W / 2
  const ty = c.y - 28
  let finishedAnim = false
  const complete = () => {
    if (finishedAnim) return
    finishedAnim = true
    if (el) {
      el.getAnimations().forEach((a) => a.cancel())
      el.style.opacity = '0'
      el.style.pointerEvents = 'none'
    }
    completeChaseDelivery(s)
  }
  if (el) {
    const from = `translate3d(${s.x}px, ${s.y}px, 0) rotate(${s.rot}deg)`
    const to = `translate3d(${tx}px, ${ty}px, 0) rotate(0deg) scale(0.62)`
    const anim = el.animate(
      [
        { transform: from, opacity: 1 },
        { transform: to, opacity: 0.9 },
      ],
      { duration: auto ? 1000 : 1050, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', fill: 'forwards' },
    )
    anim.onfinish = complete
    // 兜底：不依赖动画事件（后台/低帧率下也保证归位流程继续）
    later(complete, 1250)
  } else {
    complete()
  }
}

function completeChaseDelivery(s: ChaseSheep) {
  if (s.state === 'done') return
  s.state = 'done'
  addBasketLetter({ id: s.id, ch: s.ch, isWinner: s.isWinner, winnerIndex: s.winnerIndex })
  if (s.isWinner) {
    // 中奖的第 4 个字母进篮子：亮出 + 大字母砸屏反馈（保持与其它关卡一致）
    revealedCount.value = Math.max(revealedCount.value, 4)
    slamLetterText.value = s.ch
    slamKey.value += 1
    slamVisible.value = true
    gong()
    shake()
    emit('letter', { letter: s.ch, no: 4, total: letters.value.length })
    emit('slam')
    window.clearTimeout(slamTimer)
    slamTimer = window.setTimeout(() => {
      slamVisible.value = false
    }, 760)
  }
  chaseDeliveredCount += 1
  if (chaseDeliveredCount >= chaseSheep.value.length && !chaseFinished) {
    chaseFinished = true
    chaseEnding = true
    window.clearInterval(chaseHudTimer)
    window.clearInterval(chaseTauntTimer)
    later(() => {
      if (stage.value === 'sheep') afterLetterRevealed()
    }, 1100)
  }
}

// ---------- 收尾：4 字母名自动揭晓；≥5 字母名点「开始揭晓」由小羊从四方送来剩余字母 ----------
function onRootClick() {
  if (stage.value === 'awaitClick') startFinalDelivery()
}

function startFinalDelivery() {
  if (unmounted || disposed || stage.value !== 'awaitClick') return
  const startIdx = revealedCount.value
  const remaining = order.value.slice(startIdx)
  if (!remaining.length || remainingCount.value <= 0) {
    enterSortReady()
    return
  }
  stage.value = 'deliver'
  deliverPositions = remaining
  deliverIndex = 0
  deliverLastDir = -1
  deliverTargetPos.value = null
  deliverSheepVisible.value = false
  deliverCarrying.value = false
  deliverCh.value = ''
  deliverLine.value = ''
  // 第一个剩余字母的小羊在点击开始后 3~4 秒才从屏幕外出现
  const firstDelay = 3000 + Math.round(Math.random() * 1000)
  deliverNextSpawnAt = performance.now() + firstDelay
  nextTick(() => {
    later(startNextDeliverSheep, firstDelay)
  })
}

function hopDeliverSheep(toX: number, toY: number, dur: number, onDone?: () => void) {
  const el = deliverSheepEl.value
  const fromX = deliverSheepX
  const fromY = deliverSheepY
  deliverSheepX = toX
  deliverSheepY = toY
  if (!el) {
    onDone?.()
    return
  }
  const midX = (fromX + toX) / 2
  const midY = (fromY + toY) / 2 - 34
  const finalT = `translate3d(${toX}px, ${toY}px, 0)`
  const anim = el.animate(
    [
      { transform: `translate3d(${fromX}px, ${fromY}px, 0) rotate(${toX >= fromX ? -5 : 5}deg)` },
      { transform: `translate3d(${midX}px, ${midY}px, 0) rotate(${toX >= fromX ? 4 : -4}deg)`, offset: 0.5 },
      { transform: finalT },
    ],
    { duration: dur, easing: 'cubic-bezier(0.3, 0.04, 0.26, 1)', fill: 'both' },
  )
  let done = false
  const settle = () => {
    if (done) return
    done = true
    anim.cancel()
    el.style.transform = finalT
    onDone?.()
  }
  anim.onfinish = settle
  later(settle, dur + 160)
}

function startNextDeliverSheep() {
  if (unmounted || disposed || stage.value !== 'deliver') return
  if (deliverIndex >= deliverPositions.length) {
    deliverTargetPos.value = null
    deliverSheepVisible.value = false
    later(() => {
      if (stage.value === 'deliver') enterSortReady()
    }, 420)
    return
  }
  const root = rootEl.value
  if (!root) {
    revealSecondFallbackFinal()
    return
  }
  const { W, H } = rootSize(root)
  const pos = deliverPositions[deliverIndex]
  // 下一只小羊在这一次出现后 4~5 秒才出现
  deliverNextSpawnAt = performance.now() + 4000 + Math.round(Math.random() * 1000)
  deliverTargetPos.value = pos
  deliverCh.value = letters.value[pos] || ''
  deliverCarrying.value = true
  deliverLine.value =
    deliverIndex === deliverPositions.length - 1 && deliverPositions.length > 1
      ? '最后一个字母，包在我身上！'
      : DELIVER_LINES[deliverIndex % DELIVER_LINES.length]
  deliverSheepVisible.value = true
  nextTick(() => {
    if (unmounted || stage.value !== 'deliver') return
    // 剩余中奖字母也送进右侧字母篮
    const c = basketDropCenter()
    const destX = c.x - DELIVER_SHEEP_W / 2
    const destY = c.y - 28
    // 随机从屏幕上 / 右 / 下 / 左四个方向之一进入（尽量不和上一只同方向）
    let dir = Math.floor(Math.random() * 4)
    if (dir === deliverLastDir) dir = (dir + 1 + Math.floor(Math.random() * 3)) % 4
    deliverLastDir = dir
    const jitterX = (Math.random() - 0.5) * 260
    const jitterY = (Math.random() - 0.5) * 160
    const clampX = (v: number) => Math.max(30, Math.min(W - DELIVER_SHEEP_W - 30, v))
    const clampY = (v: number) => Math.max(70, Math.min(H - DELIVER_SHEEP_H - 40, v))
    let sx = destX
    let sy = destY
    if (dir === 0) {
      // 左
      sx = -DELIVER_SHEEP_W - 12
      sy = clampY(destY + jitterY)
    } else if (dir === 1) {
      // 右
      sx = W + 12
      sy = clampY(destY + jitterY)
    } else if (dir === 2) {
      // 上
      sx = clampX(destX + jitterX)
      sy = -DELIVER_SHEEP_H - 12
    } else {
      // 下
      sx = clampX(destX + jitterX)
      sy = H + 12
    }
    deliverSheepX = sx
    deliverSheepY = sy
    const el = deliverSheepEl.value
    if (el) el.style.transform = `translate3d(${sx}px, ${sy}px, 0)`
    const dist = Math.hypot(destX - sx, destY - sy)
    const dur = Math.round(Math.max(820, Math.min(1450, dist * 0.62)))
    hopDeliverSheep(destX, destY, dur, () => {
      if (stage.value !== 'deliver') return
      const ch = letters.value[pos] || ''
      deliverCarrying.value = false
      deliverCh.value = ''
      deliverLine.value = '放进篮子啦！'
      addBasketLetter({ id: `w${pos}`, ch, isWinner: true, winnerIndex: pos })
      freshIndex.value = pos
      softFresh.value = true
      revealedCount.value = Math.min(letters.value.length, revealedCount.value + 1)
      chime()
      emit('letter', { letter: ch, no: revealedCount.value, total: letters.value.length })
      later(() => {
        if (stage.value !== 'deliver') return
        freshIndex.value = -1
        softFresh.value = false
        deliverSheepVisible.value = false
        deliverTargetPos.value = null
        deliverIndex += 1
        // 与上一只小羊的出现时刻保持 4~5 秒间隔（下一只出现 = 上一次出现 + 4~5s）
        const wait = Math.max(160, deliverNextSpawnAt - performance.now())
        later(startNextDeliverSheep, wait)
      }, 520)
    })
  })
}

function revealSecondFallbackFinal() {
  if (stage.value !== 'deliver') return
  enterSortReady()
}

// ---------- 排序小羊：把右侧篮子里的所有字母（N 个中奖字母 + 3 个干扰字母）叼出来排序 ----------
// 中奖字母相对顺序正确、3 个干扰字母随机插入排列；排好后从前往后逐个点亮中奖字母（干扰字母不点亮），
// 点亮到最后一个后干扰字母淡出消失、中奖字母跃到屏幕正中，随后弹出结算画面。
const SORT_SHEEP_W = 170
const SORT_SHEEP_H = 150
const BIG_TILE_W = 112
const BIG_TILE_H = 124
type SortPhase = 'idle' | 'ready' | 'sorting' | 'lighting' | 'leaping'
const sortPhase = ref<SortPhase>('idle')
const sortCarryCh = ref('')
const sortLine = ref('')
const sortSheepVisible = ref(false)
const sortSheepEl = ref<HTMLElement | null>(null)
let sortSheepX = 0
let sortSheepY = 0
const sortStarted = computed(() => sortPhase.value !== 'ready' && sortPhase.value !== 'idle')
const leapItems = ref<
  {
    id: string
    ch: string
    winnerIndex: number
    start: { x: number; y: number; w: number; h: number }
    end: { x: number; y: number }
  }[]
>([])
const leapEls = new Map<number, HTMLElement>()

function setLeapRef(i: number, el: unknown) {
  if (el instanceof HTMLElement) leapEls.set(i, el)
  else leapEls.delete(i)
}

function enterSortReady() {
  if (unmounted || disposed || stage.value === 'done') return
  clearTimers()
  stage.value = 'sort'
  sortPhase.value = 'ready'
  placedItems.value = []
  litIds.value = []
  leavingIds.value = []
  sortSequence.value = []
  leapItems.value = []
  leapEls.clear()
  sortCarryCh.value = ''
  sortLine.value = '咩？篮子里怎么多了几个陌生字母…'
  sortSheepVisible.value = true
  nextTick(() => {
    if (unmounted || stage.value !== 'sort') return
    const root = rootEl.value
    const W = root?.clientWidth || 1600
    const H = root?.clientHeight || 760
    sortSheepX = Math.max(40, Math.min(W - SORT_SHEEP_W - 40, W / 2 - SORT_SHEEP_W / 2))
    sortSheepY = Math.max(180, Math.min(H - SORT_SHEEP_H - 60, H * 0.56))
    const el = sortSheepEl.value
    if (el) el.style.transform = `translate3d(${sortSheepX}px, ${sortSheepY}px, 0)`
  })
}

function hopSortSheep(toX: number, toY: number, dur: number, onDone?: () => void) {
  const el = sortSheepEl.value
  const fromX = sortSheepX
  const fromY = sortSheepY
  sortSheepX = toX
  sortSheepY = toY
  const finalT = `translate3d(${toX}px, ${toY}px, 0)`
  let done = false
  const settle = () => {
    if (done) return
    done = true
    if (el) {
      el.getAnimations().forEach((a) => a.cancel())
      el.style.transform = finalT
    }
    onDone?.()
  }
  if (!el) {
    settle()
    return
  }
  const midX = (fromX + toX) / 2
  const midY = Math.min(fromY, toY) - 46
  const anim = el.animate(
    [
      { transform: `translate3d(${fromX}px, ${fromY}px, 0) rotate(${toX >= fromX ? -5 : 5}deg)` },
      { transform: `translate3d(${midX}px, ${midY}px, 0) rotate(${toX >= fromX ? 4 : -4}deg)`, offset: 0.5 },
      { transform: finalT },
    ],
    { duration: dur, easing: 'cubic-bezier(0.3, 0.04, 0.26, 1)', fill: 'both' },
  )
  anim.onfinish = settle
  later(settle, dur + 180)
}

function sortHopDuration(fromX: number, fromY: number, toX: number, toY: number) {
  const dist = Math.hypot(toX - fromX, toY - fromY)
  return Math.round(Math.max(360, Math.min(760, dist * 0.58)))
}

/** 生成排序序列：中奖字母按名字正确顺序 + 3 个干扰字母随机插入 */
function buildSortSequence(): RowItem[] {
  const winnerItems = letters.value.map((ch, i) => ({
    id: `w${i}`,
    ch,
    isWinner: true,
    winnerIndex: i,
  }))
  const decoys = ['d0', 'd1', 'd2']
    .map((id) => basketItems.value.find((it) => it.id === id))
    .filter((it): it is BasketItem => !!it)
    .map((it) => ({ id: it.id, ch: it.ch, isWinner: false, winnerIndex: -1 }))
  const seq: { id: string; ch: string; isWinner: boolean; winnerIndex: number }[] = [...winnerItems]
  for (const d of shuffleList(decoys)) {
    const pos = Math.floor(Math.random() * (seq.length + 1))
    seq.splice(pos, 0, d)
  }
  return seq.map((s, idx) => ({ ...s, rowIndex: idx }))
}

function beginSorting() {
  if (unmounted || disposed || stage.value !== 'sort' || sortPhase.value !== 'ready') return
  sortPhase.value = 'sorting'
  tick()
  sortLine.value = '收到！马上把篮子里的字母一个个叼出来排好～'
  sortSequence.value = buildSortSequence()
  placedItems.value = []
  litIds.value = []
  leavingIds.value = []
  sortLettersFrom(0)
}

/** 排序小羊按最终序列逐个去右侧篮子里叼字母，放到顶部对应的位置 */
function sortLettersFrom(i: number) {
  if (unmounted || disposed || stage.value !== 'sort') return
  const seq = sortSequence.value
  if (i >= seq.length) {
    sortCarryCh.value = ''
    sortLine.value = '排好啦！'
    later(() => {
      if (stage.value === 'sort') startLighting()
    }, 650)
    return
  }
  const item = seq[i]
  const root = rootEl.value
  const { W, H } = rootSize(root)
  // 篮子在 root 右下角（CSS right:24px; bottom:30px），field 内部再偏移 left:22px / top:26px
  const live = basketItems.value.find((it) => it.id === item.id)
  let pickX: number
  let pickY: number
  if (live && live.inBasket) {
    const bx = W - 24 - BASKET_W + BASKET_PAD_L
    const by = H - 30 - BASKET_H + BASKET_PAD_T
    pickX = bx + live.x - SORT_SHEEP_W / 2
    pickY = by + live.y - SORT_SHEEP_H * 0.62
  } else {
    const c = basketDropCenter()
    pickX = c.x - SORT_SHEEP_W / 2
    pickY = c.y - SORT_SHEEP_H * 0.62
  }
  pickX = Math.max(20, Math.min(W - SORT_SHEEP_W - 20, pickX))
  pickY = Math.max(130, Math.min(H - SORT_SHEEP_H - 30, pickY))
  sortLine.value = `第 ${i + 1} 个：去篮子里叼「${item.ch}」～`
  const d1 = sortHopDuration(sortSheepX, sortSheepY, pickX, pickY)
  hopSortSheep(pickX, pickY, d1, () => {
    if (stage.value !== 'sort') return
    if (live) live.inBasket = false
    sortCarryCh.value = item.ch
    sortLine.value = '叼到啦！排到上面去～'
    tick()
    later(() => {
      if (stage.value !== 'sort') return
      const slot = slotCenter(i)
      const putX = slot.x - SORT_SHEEP_W / 2
      const putY = slot.y - 28
      sortLine.value = `放到第 ${i + 1} 位～`
      const d2 = sortHopDuration(sortSheepX, sortSheepY, putX, putY)
      hopSortSheep(putX, putY, d2, () => {
        if (stage.value !== 'sort') return
        sortCarryCh.value = ''
        placedItems.value.push(item)
        chime()
        sortLine.value = i + 1 >= seq.length ? '全部排好啦！' : '放好啦，继续下一个～'
        later(() => {
          if (stage.value !== 'sort') return
          sortLettersFrom(i + 1)
        }, 300)
      })
    }, 220)
  })
}

/** 排好后：从前往后逐个点亮中奖字母（干扰字母不会被点亮） */
function startLighting() {
  if (unmounted || disposed || stage.value !== 'sort') return
  sortPhase.value = 'lighting'
  sortSheepVisible.value = false
  sortLine.value = ''
  const winners = placedItems.value
    .filter((it) => it.isWinner)
    .sort((a, b) => a.rowIndex - b.rowIndex)
  let k = 0
  const step = () => {
    if (unmounted || disposed || stage.value !== 'sort' || sortPhase.value !== 'lighting') return
    if (k >= winners.length) {
      later(() => startLeap(), 800)
      return
    }
    const it = winners[k]
    litIds.value = [...litIds.value, it.id]
    if (k === winners.length - 1) chime()
    else tick()
    k += 1
    // 中奖字母每隔 2.5 秒亮一个，节奏放慢给全场悬念
    later(step, 2500)
  }
  later(step, 1000)
}

/** 点亮到最后一个后：干扰字母淡出消失，中奖字母跃到屏幕正中组成完整名字 */
function startLeap() {
  if (unmounted || disposed || stage.value !== 'sort') return
  sortPhase.value = 'leaping'
  const root = rootEl.value
  const { W, H } = rootSize(root)
  const winners = placedItems.value
    .filter((it) => it.isWinner)
    .sort((a, b) => a.rowIndex - b.rowIndex)
  leavingIds.value = placedItems.value.filter((it) => !it.isWinner).map((it) => it.id)
  const n = winners.length
  const gapAfter = gapBeforeIndex.value
  const tileW = BIG_TILE_W
  const tileH = BIG_TILE_H
  const gap = 10
  const extraGap = 26
  let totalW = n * tileW + Math.max(0, n - 1) * gap
  if (gapAfter >= 0 && gapAfter < n) totalW += extraGap
  let x = W / 2 - totalW / 2 + tileW / 2
  const cy = H * 0.44
  const items = winners.map((it) => {
    const s = slotCenter(it.rowIndex)
    const target = { x, y: cy }
    x += tileW + gap
    if (gapAfter >= 0 && it.winnerIndex === gapAfter - 1) x += extraGap
    return {
      id: it.id,
      ch: it.ch,
      winnerIndex: it.winnerIndex,
      start: { x: s.x, y: s.y, w: s.w, h: s.h },
      end: target,
    }
  })
  leapItems.value = items
  leapEls.clear()
  nextTick(() => {
    if (unmounted || stage.value !== 'sort') return
    items.forEach((it, idx) => {
      const el = leapEls.get(idx)
      if (!el) return
      const from = `translate3d(${(it.start.x - tileW / 2).toFixed(1)}px, ${(it.start.y - tileH / 2).toFixed(1)}px, 0) scale(${(it.start.w / tileW).toFixed(3)})`
      const to = `translate3d(${(it.end.x - tileW / 2).toFixed(1)}px, ${(it.end.y - tileH / 2).toFixed(1)}px, 0) scale(1)`
      el.style.transform = from
      el.animate([{ transform: from }, { transform: to }], {
        duration: 900,
        delay: idx * 70,
        easing: 'cubic-bezier(0.3, 0.04, 0.24, 1)',
        fill: 'forwards',
      })
    })
    later(() => {
      if (stage.value === 'sort') revealFull()
    }, 900 + n * 70 + 1000)
  })
}

function revealFull() {
  if (stage.value === 'done') return
  clearTimers()
  cancelAnimationFrame(chargeRaf)
  revealedCount.value = letters.value.length
  stage.value = 'done'
  chime()
  if (!props.done) {
    if (!revealEmitted) {
      revealEmitted = true
      emit('reveal', props.winner)
    }
    later(() => {
      if (!finished && !unmounted) {
        finished = true
        emit('finished')
      }
    }, 950)
  }
}

function applyDone() {
  disposed = true
  clearTimers()
  window.clearTimeout(teaseTimer)
  showTease.value = false
  cancelAnimationFrame(chargeRaf)
  revealedCount.value = letters.value.length
  stage.value = 'done'
  slamVisible.value = false
  sheepPhase.value = 'ready'
  chaseSheep.value = []
  keySheepVisible.value = false
  keyCarryCh.value = ''
  keyDecoySheepVisible.value = false
  deliverSheepVisible.value = false
  deliverCarrying.value = false
  deliverTargetPos.value = null
  sortPhase.value = 'idle'
  sortSheepVisible.value = false
  sortCarryCh.value = ''
  placedItems.value = []
  litIds.value = []
  leavingIds.value = []
  leapItems.value = []
  leapEls.clear()
  finished = true
}

onMounted(() => {
  window.addEventListener('keydown', onGateKey)
  void loadEmployees()
  if (props.done) {
    order.value = letters.value.map((_, i) => i)
    applyDone()
    return
  }
  shuffleOrder()
  initDecoyChars()
  nextTick(() => {
    if (unmounted) return
    startNextEffect()
  })
})

watch(
  () => props.done,
  (d) => {
    if (d) applyDone()
  },
)

onBeforeUnmount(() => {
  unmounted = true
  window.removeEventListener('keydown', onGateKey)
  clearTimers()
  cancelAnimationFrame(chargeRaf)
  window.clearTimeout(shakeTimer)
  window.clearTimeout(slamTimer)
  window.clearTimeout(teaseTimer)
  rootEl.value?.querySelectorAll('.fall-item').forEach((el) => {
    el.getAnimations().forEach((a) => a.cancel())
  })
  rootEl.value?.querySelectorAll('.key-tile, .key-name').forEach((el) => {
    el.getAnimations().forEach((a) => a.cancel())
  })
  keySheepEl.value?.getAnimations().forEach((a) => a.cancel())
  keyDecoySheepEl.value?.getAnimations().forEach((a) => a.cancel())
  deliverSheepEl.value?.getAnimations().forEach((a) => a.cancel())
  chaseSheepEls.forEach((el) => el.getAnimations().forEach((a) => a.cancel()))
  leapEls.forEach((el) => el.getAnimations().forEach((a) => a.cancel()))
})
</script>

<template>
  <div
    ref="rootEl"
    class="letters-game"
    :class="{ shake: shaker, won: stage === 'done', 'key-open': stage === 'key' }"
    @click="onRootClick"
    @mousemove="onPointerMove"
    @mouseleave="onPointerLeave"
  >
    <div class="bg-ornament" aria-hidden="true"></div>

    <!-- 右侧字母篮：中奖字母（N 个）+ 3 个干扰字母都在这里物理堆叠摆放 -->
    <div v-if="basketVisible" class="basket" aria-label="字母篮">
      <div class="basket-back" aria-hidden="true"></div>
      <div class="basket-field">
        <div
          v-for="it in basketItems"
          :key="it.id"
          v-show="it.inBasket"
          class="basket-letter"
          :style="{
            transform: `translate3d(${(it.x - BASKET_R).toFixed(1)}px, ${(it.y - BASKET_R).toFixed(1)}px, 0)`,
          }"
        >
          {{ it.ch }}
        </div>
      </div>
      <div class="basket-front" aria-hidden="true"></div>
      <span class="basket-label">字母篮</span>
    </div>

    <!-- 排序小羊排好的一行（N 个中奖字母 + 3 个干扰字母随机插入；空槽位不显示，放一个出现一个） -->
    <div
      v-if="stage !== 'done' && placedItems.length > 0"
      class="slots placed-slots"
      :class="{ many: rowTotal > 6 }"
    >
      <div
        v-for="it in placedItems"
        :key="it.id"
        class="slot on fresh"
        :class="{
          lit: it.isWinner && litIds.includes(it.id),
          decoyHidden: leavingIds.includes(it.id),
          taken: sortPhase === 'leaping' && it.isWinner,
        }"
      >
        <span class="slot-ch">{{ it.ch }}</span>
      </div>
    </div>

    <!-- 中奖字母从排序行跃到屏幕正中 -->
    <div v-if="stage === 'sort' && sortPhase === 'leaping'" class="leap-layer" aria-hidden="true">
      <div
        v-for="(it, i) in leapItems"
        :key="it.id"
        :ref="(el) => setLeapRef(i, el)"
        class="leap-letter"
      >
        {{ it.ch }}
      </div>
    </div>

    <div class="stage-main">
      <!-- 最终完整全名 -->
      <div v-if="stage === 'done'" class="winner-card">
        <p class="eyebrow">{{ prizeName }} · 本场魁首</p>
        <div class="winner-row">
          <span class="winner-seal">羊</span>
          <div class="winner-name" :class="{ long: nameLong }">{{ name }}</div>
        </div>
        <p class="winner-sub">{{ winner.englishName || winner.lotteryName }} · {{ winner.dept }}</p>
      </div>

      <!-- 效果 1：假蓄力（自动，≥20秒） -->
      <div v-else-if="stage === 'charge'" class="charge-panel on">
        <div class="charge-top">
          <span class="charge-label">全场蓄力 · 第一个字</span>
          <span class="charge-pct">{{ Math.round(chargePct) }}%</span>
        </div>
        <div class="charge-bar">
          <i :style="{ width: chargePct + '%' }"></i>
          <span class="charge-shine" :style="{ opacity: 0.2 + chargePct / 130 }"></span>
        </div>
        <div class="charge-foot">
          <span>全场羊气汇聚中…</span>
          <span class="charge-hint">蓄满就亮出第一个字</span>
        </div>
        <div class="charge-orb" :style="{ '--pct': chargePct }" role="button" tabindex="0" title="点击加快蓄力" @click.stop="boostCharge">
          <span>羊</span>
        </div>
        <div class="prank-row" role="button" tabindex="0" title="点击小羊加快蓄力" @click.stop="boostCharge">
          <SheepIcon :avatar="sheepAvatar" :size="76" />
          <span class="prank-bubble">{{ prankLine }}</span>
          <span v-if="boostCount" :key="boostCount" class="boost-fly">+1%</span>
        </div>
      </div>

      <!-- 效果 2：钥匙旋转开宝箱 → 开出一地英文字母 → 小羊捡起中奖字母补上去 -->
      <div v-else-if="stage === 'key'" class="key-stage">
        <div class="key-zone">
          <div v-if="keyState !== 'done'" class="key-copy">
            <p class="eyebrow">第二个字 · 开宝箱</p>
            <h3>{{ keyState === 'idle' ? '点击钥匙旋转开锁' : '钥匙转动中…' }}</h3>
            <p class="key-tease">
              {{ keyState === 'idle' ? '锁：别看我锈，脾气还挺倔…' : '嘿咻嘿咻…钥匙转起来！' }}
            </p>
          </div>
          <div
            class="lucky-box"
            :class="{
              turning: keyState === 'turning',
              unlocked: keyState === 'unlocked' || keyState === 'opening' || keyState === 'done',
              opening: keyState === 'opening' || keyState === 'done',
              done: keyState === 'done',
            }"
          >
            <span class="box-halo"></span>
            <span class="box-lid"></span>
            <span class="box-body"><span class="box-seal">羊</span></span>
            <span class="box-lock">
              <svg viewBox="0 0 48 56" aria-hidden="true">
                <path d="M12 24 V16 a12 12 0 0 1 24 0 V24" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" />
                <rect x="6" y="23" width="36" height="28" rx="5" fill="currentColor" />
                <circle cx="24" cy="35" r="4" fill="#6f110e" />
              </svg>
            </span>
            <span v-if="keyState === 'opening' || keyState === 'done'" class="box-bubble">
              {{ keyBurst ? '哗啦——全撒出来啦！' : '憋死我啦！' }}
            </span>
          </div>
          <button
            v-if="!keyBurst"
            class="key-btn"
            type="button"
            :class="{ turning: keyState === 'turning' }"
            :disabled="keyState !== 'idle'"
            @click.stop="turnKey"
          >
            <svg viewBox="0 0 120 64" aria-hidden="true">
              <circle cx="24" cy="32" r="17" fill="none" stroke="currentColor" stroke-width="8" />
              <circle cx="24" cy="32" r="6" fill="currentColor" />
              <path d="M41 32 H106 M88 32 v14 M104 32 v17" fill="none" stroke="currentColor" stroke-width="8" stroke-linecap="round" />
            </svg>
            <span>点击旋转钥匙开锁</span>
          </button>
        </div>

        <!-- 宝箱爆开：先完整飞出所有英文名，再摔成一地字母 -->
        <div v-if="keyBurst" class="key-scatter" aria-hidden="true">
          <span
            v-for="n in keyNames"
            :key="'n' + n.id"
            :ref="(el) => setKeyNameRef(n.id, el)"
            class="key-name"
            :style="{ zIndex: n.z }"
            >{{ n.text }}</span
          >
          <span
            v-for="t in keyTiles"
            :key="t.id"
            :ref="(el) => setKeyTileRef(t.id, el)"
            class="key-tile"
            :class="['tone-' + t.tone, { picked: keyPickedId === t.id || keyDecoyPickedId === t.id }]"
            :style="{
              width: t.size + 'px',
              height: t.size + 'px',
              fontSize: Math.round(t.size * 0.62) + 'px',
              zIndex: t.z,
            }"
            >{{ t.ch }}</span
          >
        </div>

        <!-- 在字母堆里找中奖字母并送进字母篮的小羊 -->
        <div
          v-if="keySheepVisible"
          ref="keySheepEl"
          class="key-sheep"
          :class="keySheepState"
        >
          <span v-if="keyCarryCh" class="key-sheep-letter">{{ keyCarryCh }}</span>
          <span class="key-sheep-body"><SheepIcon :avatar="sheepAvatar" :size="140" /></span>
          <span v-if="keySheepLine" :key="keySheepLine" class="key-sheep-bubble">{{ keySheepLine }}</span>
        </div>

        <!-- 第二关新增：另一只小羊同时在场，叼走一个干扰字母放进字母篮 -->
        <div
          v-if="keyDecoySheepVisible"
          ref="keyDecoySheepEl"
          class="key-sheep key-decoy-sheep"
          :class="keyDecoySheepState"
        >
          <span v-if="keyDecoyCh" class="key-sheep-letter">{{ keyDecoyCh }}</span>
          <span class="key-sheep-body"><SheepIcon :avatar="sheepAvatar" :size="140" /></span>
          <span v-if="keyDecoyLine" :key="keyDecoyLine" class="key-sheep-bubble">{{ keyDecoyLine }}</span>
        </div>
      </div>

      <!-- 效果 3：单纯的羊羊福气洞（上层收集素材，洞下方慢慢汇聚开出字母） -->
      <div v-else-if="stage === 'fall'" class="hole-zone">
        <div
          ref="holeEl"
          class="gold-hole"
          :class="{ drawing: fallStage === 'drawing' || fallStage === 'done' }"
        >
          <!-- 国风金色漏斗：上宽口吸入素材，收窄到下方出字口，吸完后掉出一个字母 -->
          <svg class="funnel-svg" viewBox="0 0 1600 420" preserveAspectRatio="none" aria-hidden="true">
            <defs>
              <linearGradient id="funnelCone" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#a5241c" />
                <stop offset="32%" stop-color="#8f1713" />
                <stop offset="62%" stop-color="#9c3a24" />
                <stop offset="82%" stop-color="#bd7a42" />
                <stop offset="94%" stop-color="#e0b875" />
                <stop offset="100%" stop-color="#f6e3b4" />
              </linearGradient>
              <radialGradient id="funnelMouth" cx="50%" cy="42%" r="60%">
                <stop offset="0%" stop-color="#7a1511" />
                <stop offset="30%" stop-color="#8b1914" />
                <stop offset="55%" stop-color="#9b281c" />
                <stop offset="72%" stop-color="#b2663c" />
                <stop offset="85%" stop-color="#d4a461" />
                <stop offset="94%" stop-color="#efd5a3" />
                <stop offset="100%" stop-color="#f8e9c2" />
              </radialGradient>
              <linearGradient id="funnelGold" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stop-color="#c9963c" stop-opacity="0.25" />
                <stop offset="18%" stop-color="#f3d79a" />
                <stop offset="50%" stop-color="#fff1cc" />
                <stop offset="82%" stop-color="#e3c07d" />
                <stop offset="100%" stop-color="#c9963c" stop-opacity="0.25" />
              </linearGradient>
            </defs>
            <!-- 漏斗锥体 -->
            <path
              d="M 112 168 C 250 286 590 336 744 386 L 770 402 Q 800 415 830 402 L 856 386 C 1010 336 1350 286 1488 168 Z"
              fill="url(#funnelCone)"
              stroke="url(#funnelGold)"
              stroke-width="3"
            />
            <!-- 细金云纹 -->
            <path d="M 180 170 C 420 254 602 328 760 390" fill="none" stroke="rgba(255,228,170,0.26)" stroke-width="2" />
            <path d="M 1420 170 C 1180 254 998 328 840 390" fill="none" stroke="rgba(255,228,170,0.26)" stroke-width="2" />
            <path d="M 300 160 C 520 236 650 312 782 384" fill="none" stroke="rgba(255,228,170,0.14)" stroke-width="1.5" stroke-dasharray="5 9" />
            <path d="M 1300 160 C 1080 236 950 312 818 384" fill="none" stroke="rgba(255,228,170,0.14)" stroke-width="1.5" stroke-dasharray="5 9" />
            <!-- 漏斗上口 -->
            <ellipse cx="800" cy="165" rx="690" ry="125" fill="url(#funnelMouth)" stroke="url(#funnelGold)" stroke-width="3" />
            <ellipse cx="800" cy="165" rx="604" ry="98" fill="none" stroke="rgba(255,226,166,0.24)" stroke-width="1.5" stroke-dasharray="7 11" />
            <!-- 下方出字口 -->
            <ellipse cx="800" cy="403" rx="26" ry="9" fill="#3a0907" opacity="0.85" />
            <ellipse cx="800" cy="403" rx="40" ry="14" fill="none" stroke="rgba(255,226,166,0.7)" stroke-width="2.5" />
          </svg>
          <span class="hole-copy">羊羊福气洞</span>
          <span class="hole-bubble">
            {{
              fallStage === 'ready'
                ? '洞已备好，今天吃点什么好呢…'
                : fallStage === 'raining'
                  ? '咕噜咕噜…英文名、拼音、域名真香！'
                  : '嗝～吃饱了，掉个字母出来！'
            }}
          </span>
        </div>

        <!-- 福气洞「待开始」画面：主持人点按钮（或按空格 / 回车 / 翻页笔下一页）后才开始天降素材 -->
        <div v-if="fallStage === 'ready'" class="fall-ready">
          <p class="fall-ready-eyebrow">第 3 个字 · 羊羊福气洞</p>
          <button type="button" class="fall-start-btn" @click.stop="beginFallRain">
            开始 · 落下福气
          </button>
          <p class="fall-ready-hint">点击按钮，或按 空格 / 回车 / 翻页笔下一页 开始</p>
        </div>

        <div class="fall-items" aria-hidden="true">
          <span
            v-for="(t, i) in fallTexts"
            :key="i"
            :ref="(el) => setFallRef(i, el)"
            class="fall-item"
            :class="'kind-' + t.kind"
          >
            {{ t.text }}
          </span>
        </div>
        <div
          v-if="fallStage === 'drawing'"
          class="fall-roll"
          :class="'phase-' + dropPhase"
        >
          <div class="roll-letter" :class="{ settled: dropPhase === 'settle' }">{{ fallRoll || '?' }}</div>
          <p v-if="dropPhase === 'tease'">好像要掉出来了…又缩回去…</p>
          <p v-else-if="dropPhase === 'drop'">掉出来啦！</p>
          <p v-else>第三个字母，缓缓落入名字…</p>
        </div>
        <p v-if="fallStage === 'raining'" class="fall-tip">
          所有英文名、拼音与公司域名正从天而降，落入羊羊福气洞…
        </p>
      </div>

      <!-- 效果 4：三只小羊背字母高速乱窜（背上的字母抓住后才显示；15 秒内抓完，否则自动送回篮子） -->
      <div v-else-if="stage === 'sheep'" class="sheep-zone">
        <div v-if="sheepPhase === 'chasing'" class="sheep-hud">
          <span class="sheep-timer" :class="{ urgent: sheepRemaining <= 5 }">
            {{ sheepRemaining > 0 ? `剩余 ${sheepRemaining} 秒` : '时间到' }}
          </span>
          <span class="sheep-caught">已抓 {{ sheepCaughtCount }} / 3</span>
          <span class="sheep-hint">{{ sheepHint }}</span>
        </div>

        <!-- 第 4 关「待开始」画面：朱红描金按钮，和第 3 关的金色按钮作区分；点击后三只小羊才开跑并开始 15 秒计时 -->
        <template v-if="sheepPhase === 'ready'">
          <div class="sheep-ready">
            <p class="sheep-ready-eyebrow">第 4 个字 · 小羊背字乱窜</p>
            <button type="button" class="sheep-start-btn" @click.stop="beginSheepChase">
              开始 · 抓小羊
            </button>
            <p class="sheep-ready-hint">
              点击按钮，或按 空格 / 回车 / 翻页笔下一页 开始 · 15 秒内抓住三只小羊，否则它们会自动把字母送回篮子
            </p>
          </div>
          <div class="sheep-ready-flock" aria-hidden="true">
            <span v-for="n in 3" :key="n" class="flock-sheep">
              <SheepIcon :avatar="sheepAvatar" :size="116" />
            </span>
          </div>
        </template>

        <div
          v-for="s in chaseSheep"
          :key="s.key"
          :ref="(el) => setChaseSheepRef(s.key, el)"
          class="trick-sheep-run"
          :class="[s.state, { panicked: s.panic }]"
          role="button"
          tabindex="0"
          @click.stop="onChaseSheepClick(s)"
        >
          <span v-if="s.showLetter" class="carried-letter">{{ s.ch }}</span>
          <div class="sheep-body">
            <SheepIcon :avatar="sheepAvatar" :size="160" />
          </div>
          <span v-if="s.state === 'caught'" class="sheep-bubble">哎呀！被逮住了！</span>
          <span v-else-if="s.state === 'waiting' || s.state === 'delivering'" class="sheep-bubble">{{ s.bubble }}</span>
          <span v-else-if="s.state === 'running' && s.bubble" :key="s.bubble" class="sheep-bubble taunt">
            {{ s.bubble }}
          </span>
        </div>
      </div>

      <!-- 4 个字母已揭晓：名字超过 4 个字母时，点击开始揭晓，由小羊从四方送来剩余字母 -->
      <div v-else-if="stage === 'awaitClick'" class="await-click">
        <p class="await-eyebrow">前 {{ revealedCount }} 个字母已揭晓</p>
        <h3>点击开始揭晓</h3>
        <p class="await-sub">还有 {{ remainingCount }} 个字母，小羊会随机从屏幕四个方向送过来</p>
        <p class="await-tease">羊：剩下的字母，本羊从四面八方叼来～</p>
        <span class="await-pulse">点 击 开 始 揭 晓</span>
      </div>
    </div>

    <!-- 剩余字母：小羊背着字母随机从屏幕四个方向跑来补位 -->
    <div v-if="stage === 'deliver'" class="deliver-layer" aria-hidden="true">
      <p class="deliver-tip">
        {{
          remainingCount > 0
            ? `小羊正把剩余字母从四面八方送过来…（还差 ${remainingCount} 个）`
            : '全部字母到齐啦！马上揭晓…'
        }}
      </p>
      <div
        v-if="deliverSheepVisible"
        ref="deliverSheepEl"
        class="key-sheep final-sheep"
        :class="{ carrying: deliverCarrying }"
      >
        <span v-if="deliverCarrying" class="key-sheep-letter">{{ deliverCh }}</span>
        <span class="key-sheep-body"><SheepIcon :avatar="sheepAvatar" :size="140" /></span>
        <span v-if="deliverLine" :key="deliverLine" class="key-sheep-bubble">{{ deliverLine }}</span>
      </div>
    </div>

    <!-- 排序小羊：右侧篮子里的字母都到齐后出场，用弹幕提醒主持人点击小羊来排序 -->
    <div v-if="stage === 'sort'" class="sort-layer">
      <div v-if="sortPhase === 'ready'" class="sort-danmaku" aria-hidden="true">
        <span class="sort-danmaku-item d1">主持人请点击小羊，开始排序！</span>
        <span class="sort-danmaku-item d2">点击小羊（或按 空格 / 回车）把字母按顺序叼出来，中间还混着三个干扰字母～</span>
      </div>
      <div
        v-if="sortSheepVisible"
        ref="sortSheepEl"
        class="key-sheep sort-sheep"
        :class="{ carrying: !!sortCarryCh, placed: sortStarted }"
        role="button"
        tabindex="0"
        @click.stop="beginSorting"
      >
        <span v-if="sortCarryCh" class="key-sheep-letter">{{ sortCarryCh }}</span>
        <span class="key-sheep-body"><SheepIcon :avatar="sheepAvatar" :size="140" /></span>
        <span v-if="sortLine" :key="sortLine" class="key-sheep-bubble">{{ sortLine }}</span>
      </div>
      <p v-if="sortPhase === 'sorting'" class="sort-tip">
        排序小羊正在把字母排好…（{{ placedItems.length }} / {{ rowTotal }}）
      </p>
      <p v-else-if="sortPhase === 'lighting'" class="sort-tip">
        从前往后逐个点亮中奖字母…（{{ litIds.length }} / {{ letters.length }}）
      </p>
    </div>

    <span v-if="shaker" class="shock"></span>
    <span v-if="slamVisible" :key="'f' + slamKey" class="flash"></span>
    <span v-if="slamVisible" :key="'b' + slamKey" class="big-letter">{{ slamLetterText }}</span>
  </div>
</template>

<style scoped>
.letters-game {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  border: 1px solid rgba(201, 150, 60, 0.3);
  background:
    radial-gradient(900px 420px at 50% 0%, rgba(255, 214, 130, 0.14), transparent 70%),
    radial-gradient(700px 420px at 50% 108%, rgba(180, 40, 24, 0.25), transparent 72%),
    linear-gradient(180deg, rgba(50, 10, 8, 0.45), rgba(28, 5, 4, 0.55));
  user-select: none;
  -webkit-user-select: none;
}

.letters-game.won {
  cursor: default;
}

.letters-game.shake {
  animation: game-shake 0.5s ease-in-out;
}

@keyframes game-shake {
  0%,
  100% {
    transform: none;
  }
  20% {
    transform: translate(-6px, 3px) rotate(-0.3deg);
  }
  45% {
    transform: translate(6px, -3px) rotate(0.3deg);
  }
  70% {
    transform: translate(-3px, 2px);
  }
}

.bg-ornament {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: repeating-radial-gradient(
    circle at 50% 55%,
    transparent 0 120px,
    rgba(235, 203, 134, 0.045) 120px 122px
  );
}

/* ---------- 字母槽 ---------- */
.slots {
  position: absolute;
  left: 50%;
  top: 70px;
  transform: translateX(-50%);
  z-index: 6;
  display: flex;
  justify-content: center;
  gap: 12px;
  max-width: 94%;
}

.slots.many {
  gap: 8px;
}

/* ---------- 右侧字母篮：中奖字母 + 3 个干扰字母物理堆叠摆放 ---------- */
.basket {
  position: absolute;
  right: 24px;
  bottom: 30px;
  width: 290px;
  height: 240px;
  z-index: 6;
  pointer-events: none;
}

.basket-back {
  position: absolute;
  left: 8px;
  right: 8px;
  top: 10px;
  bottom: 10px;
  border-radius: 12px 12px 24px 24px;
  background: linear-gradient(180deg, rgba(74, 16, 12, 0.55), rgba(36, 8, 6, 0.86));
}

.basket-field {
  position: absolute;
  left: 16px;
  top: 18px;
  width: 258px;
  height: 188px;
  overflow: visible;
}

.basket-letter {
  position: absolute;
  left: 0;
  top: 0;
  width: 42px;
  height: 40px;
  display: grid;
  place-items: center;
  border: 2px solid #fff0c8;
  border-radius: 8px;
  background: linear-gradient(180deg, #ffe9b3, #d9a94e);
  font-family: var(--serif);
  font-size: 27px;
  font-weight: 900;
  line-height: 1;
  color: #5c120e;
  box-shadow:
    0 3px 8px rgba(0, 0, 0, 0.35),
    0 0 10px rgba(255, 214, 130, 0.35);
  will-change: transform;
}

.basket-front {
  position: absolute;
  inset: 0;
  z-index: 2;
  border: 8px solid #c9923a;
  border-top: 11px solid #f0cd86;
  border-bottom: 16px solid #b77f30;
  border-radius: 14px 14px 34px 34px;
  box-shadow:
    inset 0 0 0 2px rgba(255, 238, 190, 0.35),
    0 14px 24px rgba(0, 0, 0, 0.45);
  background: repeating-linear-gradient(
    90deg,
    rgba(150, 84, 26, 0) 0 14px,
    rgba(150, 84, 26, 0.35) 14px 28px
  );
}

.basket-label {
  position: absolute;
  left: 50%;
  top: -14px;
  z-index: 3;
  transform: translateX(-50%);
  padding: 2px 14px;
  border: 1px solid rgba(255, 226, 166, 0.55);
  border-radius: 999px;
  background: rgba(30, 6, 5, 0.86);
  font-family: var(--serif);
  font-size: 16.8px;
  font-weight: 700;
  letter-spacing: 0.18em;
  color: #ffe2a6;
  white-space: nowrap;
}

/* 排序小羊排好的字母行（只渲染已放好的，空槽位不显示） */
.placed-slots {
  z-index: 7;
}

/* 中奖字母逐个高亮：整块直接变成与「跃到中屏的金色字母块」完全相同的金色渐变底 + 深红字 + 金光晕
   用 .slot.on.lit 提高优先级，压过后面定义的 .slot.on 背景和 .slot.fresh 动画 */
.slot.on.lit {
  border-color: #fff0c8;
  background: linear-gradient(180deg, #fff3cf, #f0c877 55%, #d9a94e);
  box-shadow:
    0 14px 30px rgba(0, 0, 0, 0.45),
    0 0 40px rgba(255, 214, 130, 0.7);
  transform: scale(1.06);
  animation: slot-lit-pop 0.5s cubic-bezier(0.2, 1.5, 0.4, 1);
}

.slot.on.lit .slot-ch {
  color: #5c120e;
  text-shadow: none;
}

@keyframes slot-lit-pop {
  0% {
    transform: scale(1);
  }
  45% {
    transform: scale(1.22);
  }
  100% {
    transform: scale(1.06);
  }
}

.slot.on.decoyHidden {
  opacity: 0;
  transform: scale(0.75) translateY(10px);
  transition:
    opacity 0.7s ease,
    transform 0.7s ease;
}

.slot.on.taken {
  opacity: 0;
  transition: opacity 0.15s ease;
}

/* 中奖字母跃到屏幕正中 */
.leap-layer {
  position: absolute;
  inset: 0;
  z-index: 8;
  pointer-events: none;
}

.leap-letter {
  position: absolute;
  left: 0;
  top: 0;
  width: 112px;
  height: 124px;
  display: grid;
  place-items: center;
  border: 2px solid #fff0c8;
  border-radius: 16px;
  background: linear-gradient(180deg, #fff3cf, #f0c877 55%, #d9a94e);
  font-family: var(--serif);
  font-size: 86.4px;
  font-weight: 900;
  line-height: 1;
  color: #5c120e;
  box-shadow:
    0 14px 30px rgba(0, 0, 0, 0.45),
    0 0 40px rgba(255, 214, 130, 0.7);
  will-change: transform;
}

.slot {
  position: relative;
  width: 84px;
  height: 92px;
  display: grid;
  place-items: center;
  border: 2px dashed rgba(235, 203, 134, 0.32);
  background: rgba(255, 239, 213, 0.04);
  transition:
    border-color 0.25s ease,
    background 0.25s ease,
    transform 0.25s ease;
}

.slots.many .slot {
  width: 66px;
  height: 76px;
}

.slot.on {
  border-style: solid;
  border-color: #ffe2a6;
  background: linear-gradient(180deg, rgba(255, 226, 166, 0.26), rgba(255, 214, 130, 0.08));
  box-shadow:
    0 0 24px rgba(255, 214, 130, 0.45),
    inset 0 0 20px rgba(255, 228, 160, 0.24);
}

/* 第一个字母上方的小羊吐槽气泡 */
.tease-pop {
  position: absolute;
  left: 50%;
  bottom: calc(100% + 2px);
  transform: translateX(-50%);
  z-index: 10;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0;
  pointer-events: none;
  animation: tease-pop-in 0.42s cubic-bezier(0.22, 1.45, 0.36, 1);
}

@keyframes tease-pop-in {
  from {
    opacity: 0;
    transform: translateX(-50%) translateY(10px) scale(0.8);
  }
  to {
    opacity: 1;
    transform: translateX(-50%) translateY(0) scale(1);
  }
}

.tease-bubble {
  position: relative;
  padding: 2px 10px;
  border-radius: 12px;
  background: #fff6dc;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 15.6px;
  font-weight: 700;
  line-height: 22.8px;
  letter-spacing: 0.02em;
  white-space: nowrap;
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.35);
}

.tease-bubble::after {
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

.tease-sheep {
  display: block;
  margin-top: -2px;
  filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.38));
  animation: tease-sheep-bob 0.7s ease-in-out infinite alternate;
}

@keyframes tease-sheep-bob {
  from {
    transform: translateY(0) rotate(-4deg);
  }
  to {
    transform: translateY(-3px) rotate(5deg);
  }
}

.slot-ch {
  font-family: var(--serif);
  font-size: 67.2px;
  font-weight: 900;
  line-height: 1;
  color: #fff3d0;
  text-shadow: 0 0 22px rgba(255, 196, 96, 0.65);
}

.slots.many .slot-ch {
  font-size: 52.8px;
}

.slot.fresh {
  animation: slot-pop 0.55s cubic-bezier(0.2, 1.5, 0.4, 1);
}

/* 福气洞给第 3 个字母：很慢很柔的亮起，不弹跳不闪屏 */
.slot.fresh.soft {
  animation: slot-soft-in 1.15s cubic-bezier(0.25, 0.8, 0.3, 1);
}

@keyframes slot-soft-in {
  0% {
    opacity: 0.45;
    transform: scale(1.06);
    filter: brightness(1.18);
  }
  60% {
    opacity: 1;
    filter: brightness(1.08);
  }
  100% {
    opacity: 1;
    transform: none;
    filter: brightness(1);
  }
}

@keyframes slot-pop {
  0% {
    transform: scale(1.45);
    background: #fff3d0;
  }
  100% {
    transform: none;
  }
}

/* ---------- 主舞台 ---------- */
.stage-main {
  position: absolute;
  inset: 0;
  z-index: 3;
  display: flex;
  align-items: center;
  justify-content: center;
}

.eyebrow {
  margin: 0;
  font-family: var(--sans);
  font-size: 14.4px;
  letter-spacing: 0.32em;
  color: var(--gold);
}

/* ---------- 效果 1：蓄力 ---------- */
.charge-panel {
  position: relative;
  width: min(720px, 78%);
  margin-top: 80px;
  padding: 30px 36px 26px;
  border: 1px solid rgba(235, 203, 134, 0.45);
  background:
    radial-gradient(500px 220px at 50% 0%, rgba(255, 214, 130, 0.14), transparent 70%),
    linear-gradient(180deg, rgba(80, 18, 14, 0.72), rgba(36, 8, 6, 0.78));
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35);
  text-align: center;
}

.charge-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 12px;
}

.charge-label {
  font-family: var(--serif);
  font-size: 28.8px;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: #fbf1dc;
}

.charge-pct {
  font-family: var(--serif);
  font-size: 40.8px;
  font-weight: 900;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.charge-bar {
  position: relative;
  height: 26px;
  overflow: hidden;
  border: 1px solid rgba(235, 203, 134, 0.55);
  border-radius: 14px;
  background: rgba(255, 239, 213, 0.07);
}

.charge-bar i {
  display: block;
  height: 100%;
  border-radius: 14px;
  background: linear-gradient(90deg, #a9761f, #f3d79a 58%, #fff5cf);
  box-shadow: 0 0 26px rgba(243, 215, 154, 0.8);
}

.charge-shine {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.35), transparent 55%);
  pointer-events: none;
}

.charge-foot {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  margin-top: 12px;
  font-size: 15.6px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.charge-hint {
  color: rgba(235, 203, 134, 0.75);
}

.charge-orb {
  cursor: pointer;
}

.charge-orb:active {
  filter: brightness(1.2);
}

.prank-row {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-top: 26px;
  padding-bottom: 46px;
  cursor: pointer;
}

.prank-row:active :deep(.sheep-icon) {
  transform: scale(0.92);
}

.boost-fly {
  position: absolute;
  left: calc(50% + 62px);
  top: 2px;
  z-index: 4;
  font-family: var(--serif);
  font-size: 24px;
  font-weight: 900;
  color: #ffe8b0;
  text-shadow: 0 0 14px rgba(255, 200, 90, 0.9);
  pointer-events: none;
  animation: boost-fly 0.55s ease-out forwards;
}

@keyframes boost-fly {
  from {
    opacity: 1;
    transform: translateY(6px) scale(0.8);
  }
  to {
    opacity: 0;
    transform: translateY(-26px) scale(1.15);
  }
}

.prank-row :deep(.sheep-icon) {
  filter: drop-shadow(0 4px 8px rgba(0, 0, 0, 0.35));
  animation: prank-bob 1.2s ease-in-out infinite alternate;
}

@keyframes prank-bob {
  to {
    transform: translateY(-5px) rotate(-4deg);
  }
}

.prank-bubble,
.hole-bubble,
.box-bubble {
  position: relative;
  padding: 4px 14px;
  border-radius: 14px;
  background: #fff6dc;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 19.2px;
  font-weight: 700;
  letter-spacing: 0.03em;
  white-space: nowrap;
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.35);
}

.prank-bubble::after,
.hole-bubble::after,
.box-bubble::after {
  content: '';
  position: absolute;
  bottom: -5px;
  width: 9px;
  height: 9px;
  background: #fff6dc;
  transform: rotate(45deg);
}

.prank-bubble::after {
  left: -3px;
  bottom: 10px;
  transform: rotate(45deg);
}

.key-tease {
  margin: 6px 0 0;
  font-size: 18px;
  letter-spacing: 0.05em;
  color: rgba(255, 236, 190, 0.85);
}

.box-bubble {
  position: absolute;
  left: 50%;
  top: -18px;
  transform: translateX(-50%);
  z-index: 5;
  animation: bubble-pop 0.3s cubic-bezier(0.22, 1.5, 0.36, 1);
}

.box-bubble::after {
  left: 50%;
  margin-left: -4px;
}

@keyframes bubble-pop {
  from {
    opacity: 0;
    transform: translateX(-50%) scale(0.8) translateY(6px);
  }
  to {
    opacity: 1;
    transform: translateX(-50%) scale(1) translateY(0);
  }
}

.charge-orb {
  position: absolute;
  left: 50%;
  bottom: -140px;
  width: 104px;
  height: 104px;
  transform: translateX(-50%);
  display: grid;
  place-items: center;
  border-radius: 50%;
  border: 2px solid #fff0c8;
  background: radial-gradient(circle at 50% 35%, #b32720, #5c0f0c 76%);
  box-shadow:
    0 0 0 8px rgba(255, 214, 130, 0.12),
    0 0 calc(20px + var(--pct) * 0.7px) rgba(255, 214, 130, 0.75);
  animation: orb-pulse 1.3s ease-in-out infinite alternate;
}

.charge-orb span {
  font-family: var(--serif);
  font-size: 60px;
  font-weight: 900;
  color: #ffe8b0;
}

@keyframes orb-pulse {
  from {
    transform: translateX(-50%) scale(1);
  }
  to {
    transform: translateX(-50%) scale(1.07);
  }
}

/* ---------- 效果 2：钥匙宝箱 ---------- */
.key-stage {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.key-zone {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  margin-top: 90px;
}

/* 宝箱打开后，小羊要把字母补进槽位：让羊和衔着的字母盖在槽位上方 */
.letters-game.key-open .slots {
  z-index: 2;
}

.key-scatter {
  position: absolute;
  inset: 0;
  z-index: 1;
  pointer-events: none;
  overflow: hidden;
}

.key-name {
  position: absolute;
  left: 0;
  top: 0;
  padding: 5px 14px;
  border: 1px solid rgba(255, 240, 200, 0.7);
  border-radius: 999px;
  background: linear-gradient(180deg, #ffeab6, #d9a94e);
  color: #5c120e;
  font-family: var(--serif);
  font-size: 25.2px;
  font-weight: 800;
  letter-spacing: 0.03em;
  line-height: 1.2;
  white-space: nowrap;
  opacity: 0;
  box-shadow:
    0 5px 12px rgba(0, 0, 0, 0.35),
    0 0 14px rgba(255, 214, 130, 0.35);
}

.key-tile {
  position: absolute;
  left: 0;
  top: 0;
  display: grid;
  place-items: center;
  border-radius: 9px;
  font-family: var(--serif);
  font-weight: 900;
  line-height: 1;
  opacity: 0;
  box-shadow:
    0 4px 10px rgba(0, 0, 0, 0.35),
    inset 0 0 0 1.5px rgba(255, 246, 220, 0.65);
  transition:
    opacity 0.25s ease,
    filter 0.25s ease;
}

.key-tile.tone-0 {
  background: linear-gradient(180deg, #ffeab6, #d9a94e);
  color: #5c120e;
}

.key-tile.tone-1 {
  background: linear-gradient(180deg, #e84336, #8f1713);
  color: #fff0c8;
}

.key-tile.tone-2 {
  background: linear-gradient(180deg, #fff3d0, #e7c27a);
  color: #7a130f;
}

.key-tile.tone-3 {
  background: linear-gradient(180deg, #b3261d, #6f110e);
  color: #ffe2a6;
}

.key-tile.picked {
  opacity: 0;
  filter: brightness(1.5);
}

.key-sheep {
  position: absolute;
  left: 0;
  top: 0;
  width: 170px;
  height: 150px;
  z-index: 6;
  pointer-events: none;
}

.key-sheep-body {
  position: absolute;
  inset: 20px 0 0;
  display: grid;
  place-items: center;
  animation: key-sheep-hop 0.22s ease-in-out infinite alternate;
  filter: drop-shadow(0 10px 14px rgba(0, 0, 0, 0.45));
}

.key-sheep.carrying .key-sheep-body,
.key-sheep.placed .key-sheep-body {
  animation: none;
}

@keyframes key-sheep-hop {
  from {
    transform: translateY(0) rotate(-2deg);
  }
  to {
    transform: translateY(-6px) rotate(2deg);
  }
}

.key-sheep-letter {
  position: absolute;
  left: 50%;
  top: 0;
  transform: translateX(-50%);
  z-index: 3;
  width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  border: 2px solid #fff0c8;
  border-radius: 12px;
  background: linear-gradient(180deg, #ffeab6, #d9a94e);
  font-family: var(--serif);
  font-size: 45.6px;
  font-weight: 900;
  line-height: 1;
  color: #5c120e;
  box-shadow:
    0 6px 14px rgba(0, 0, 0, 0.4),
    0 0 18px rgba(255, 214, 130, 0.6);
}

.key-sheep-bubble {
  position: absolute;
  left: 50%;
  bottom: calc(100% - 2px);
  transform: translateX(-50%);
  z-index: 5;
  padding: 4px 12px;
  border-radius: 12px;
  background: #fff6dc;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 19.2px;
  font-weight: 700;
  letter-spacing: 0.04em;
  white-space: nowrap;
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.35);
  animation: bubble-pop 0.3s cubic-bezier(0.22, 1.5, 0.36, 1);
}

.key-sheep-bubble::after {
  content: '';
  position: absolute;
  left: 50%;
  top: 100%;
  width: 10px;
  height: 10px;
  background: #fff6dc;
  transform: translate(-50%, -5px) rotate(45deg);
}

/* 四个字母之后：小羊从四方向送剩余字母 */
.deliver-layer {
  position: absolute;
  inset: 0;
  z-index: 8;
  pointer-events: none;
}

.final-sheep {
  z-index: 2;
}

/* ---------- 排序小羊 ---------- */
.sort-layer {
  position: absolute;
  inset: 0;
  z-index: 9;
  pointer-events: none;
}

.sort-sheep {
  z-index: 3;
  pointer-events: auto;
  cursor: pointer;
}

.sort-sheep:not(.placed) .key-sheep-body {
  filter: drop-shadow(0 0 20px rgba(255, 214, 130, 0.85)) drop-shadow(0 10px 14px rgba(0, 0, 0, 0.45));
}

.sort-sheep.placed {
  pointer-events: none;
  cursor: default;
}

.sort-tip {
  position: absolute;
  left: 50%;
  bottom: 24px;
  transform: translateX(-50%);
  margin: 0;
  padding: 6px 22px;
  border: 1px solid rgba(255, 226, 166, 0.5);
  border-radius: 999px;
  background: rgba(30, 6, 5, 0.78);
  font-size: 19.2px;
  letter-spacing: 0.08em;
  color: #ffe2a6;
  white-space: nowrap;
}

.sort-danmaku {
  position: absolute;
  inset: 0;
  overflow: hidden;
}

.sort-danmaku-item {
  position: absolute;
  left: 100%;
  white-space: nowrap;
  padding: 8px 26px;
  border: 1px solid rgba(255, 226, 166, 0.65);
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(70, 12, 9, 0.9), rgba(130, 24, 18, 0.9));
  font-family: var(--serif);
  font-size: 27.6px;
  font-weight: 800;
  letter-spacing: 0.08em;
  color: #fff3d0;
  text-shadow: 0 2px 0 rgba(60, 8, 6, 0.5);
  box-shadow:
    0 8px 22px rgba(0, 0, 0, 0.4),
    0 0 22px rgba(255, 190, 90, 0.28);
  animation: sort-danmaku-move 8.5s linear infinite;
}

.sort-danmaku-item.d1 {
  top: 17%;
}

.sort-danmaku-item.d2 {
  top: 26%;
  font-size: 22.8px;
  animation-duration: 10.5s;
  animation-delay: -3.5s;
}

@keyframes sort-danmaku-move {
  from {
    transform: translateX(0);
  }
  to {
    transform: translateX(-2600px);
  }
}

.deliver-tip {
  position: absolute;
  left: 50%;
  bottom: 28px;
  transform: translateX(-50%);
  z-index: 1;
  margin: 0;
  padding: 6px 20px;
  border: 1px solid rgba(255, 226, 166, 0.5);
  border-radius: 999px;
  background: rgba(30, 6, 5, 0.75);
  font-size: 18px;
  letter-spacing: 0.1em;
  color: #ffe2a6;
  white-space: nowrap;
}

.key-copy {
  text-align: center;
}

.key-copy h3 {
  margin: 4px 0 0;
  font-family: var(--serif);
  font-size: 38.4px;
  letter-spacing: 0.12em;
  color: #fbf1dc;
}

.lucky-box {
  position: relative;
  width: 300px;
  height: 250px;
  perspective: 900px;
}

.box-halo {
  position: absolute;
  left: 50%;
  top: 52%;
  width: 380px;
  height: 300px;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 214, 130, 0.28), transparent 66%);
  animation: halo 2.2s ease-in-out infinite;
  pointer-events: none;
}

@keyframes halo {
  50% {
    transform: translate(-50%, -50%) scale(1.1);
    opacity: 0.75;
  }
}

.box-body {
  position: absolute;
  left: 25px;
  right: 25px;
  bottom: 6px;
  height: 132px;
  display: grid;
  place-items: center;
  border: 2px solid #ffe2a6;
  border-radius: 8px 8px 16px 16px;
  background:
    linear-gradient(90deg, transparent 46%, rgba(120, 20, 16, 0.55) 46% 54%, transparent 54%),
    linear-gradient(180deg, #d63028, #8f1713 72%);
  box-shadow:
    0 18px 36px rgba(0, 0, 0, 0.45),
    inset 0 0 26px rgba(255, 214, 130, 0.2);
}

.box-seal {
  width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  border: 2px solid #ffe8b8;
  border-radius: 8px;
  background: linear-gradient(160deg, #ffe8b0, #c8923a);
  font-family: var(--serif);
  font-size: 40.8px;
  font-weight: 900;
  color: #6f110e;
}

.box-lid {
  position: absolute;
  left: 15px;
  right: 15px;
  top: 84px;
  height: 48px;
  border: 2px solid #ffe2a6;
  border-radius: 10px;
  background: linear-gradient(180deg, #e84336, #a5231c);
  box-shadow: 0 8px 16px rgba(0, 0, 0, 0.35);
  transform-origin: 12% 100%;
  transition: transform 0.55s cubic-bezier(0.25, 1.25, 0.4, 1);
  z-index: 2;
}

.lucky-box.opening .box-lid {
  transform: translate(-16px, -96px) rotate(-26deg);
}

.lucky-box.opening .box-halo {
  opacity: 1;
  filter: brightness(1.35);
}

.box-lock {
  position: absolute;
  left: 50%;
  top: 92px;
  width: 50px;
  height: 58px;
  transform: translateX(-50%);
  color: #ffe8b0;
  filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.45));
  transition:
    transform 0.35s ease,
    opacity 0.35s ease;
  z-index: 3;
}

.box-lock svg {
  width: 100%;
  height: 100%;
}

.lucky-box.unlocked .box-lock {
  transform: translateX(-50%) translateY(-8px) rotate(18deg) scale(1.05);
  color: #fff6dc;
}

.lucky-box.done .box-lock {
  opacity: 0;
}

.key-btn {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  padding: 12px 28px 12px 20px;
  border: 1px solid #fff0c8;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffe9b3, #d9a94e);
  color: #5c120e;
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 700;
  letter-spacing: 0.1em;
  cursor: pointer;
  box-shadow:
    0 12px 26px rgba(0, 0, 0, 0.35),
    0 0 24px rgba(255, 214, 130, 0.35);
  transition: transform 0.12s ease;
}

.key-btn:active:not(:disabled) {
  transform: scale(0.97);
}

.key-btn:disabled {
  cursor: default;
  opacity: 0.85;
}

.key-btn svg {
  width: 64px;
  height: 36px;
  color: #6f110e;
}

.key-btn.turning svg {
  animation: key-turn 1.15s cubic-bezier(0.4, 0, 0.2, 1) forwards;
}

@keyframes key-turn {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

/* ---------- 效果 2 + 3：宝箱与福气洞合体 ---------- */
.hole-zone {
  position: absolute;
  inset: 0;
  overflow: hidden;
  z-index: 5;
}

.fall-items {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 2;
}

.fall-item {
  position: absolute;
  left: 0;
  top: 0;
  padding: 4px 14px;
  border: 1px solid rgba(255, 236, 190, 0.35);
  border-radius: 999px;
  background: rgba(74, 16, 12, 0.55);
  color: #fff1d2;
  font-family: var(--sans);
  font-size: 24px;
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
  opacity: 0;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.fall-item.kind-pinyin {
  background: rgba(64, 28, 8, 0.62);
  border-color: rgba(255, 214, 130, 0.55);
  color: #ffe8b0;
  font-style: italic;
  font-size: 22.8px;
}

.fall-item.kind-domain {
  background: linear-gradient(180deg, #ffeab6, #d9a94e);
  border-color: #fff6dc;
  color: #5c120e;
  font-family: var(--mono, monospace);
  font-size: 26.4px;
  font-weight: 800;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.38), 0 0 20px rgba(255, 214, 130, 0.55);
}

/* 羊羊福气洞：占满上半屏的国风金色漏斗，上宽口吸入素材，下方出字口掉出字母 */
.gold-hole {
  position: absolute;
  left: 0;
  right: 0;
  top: 37%;
  height: 44%;
  z-index: 1;
  display: grid;
  place-items: center;
}

.funnel-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}

.hole-copy {
  position: absolute;
  left: 50%;
  top: 56%;
  transform: translate(-50%, -50%);
  z-index: 4;
  font-family: var(--serif);
  font-size: clamp(36px, 2.6vw, 50.4px);
  font-weight: 900;
  letter-spacing: 0.22em;
  line-height: 1.1;
  white-space: nowrap;
  color: #ffeec9;
  -webkit-text-stroke: 0.5px rgba(92, 12, 8, 0.35);
  text-shadow:
    0 0 16px rgba(255, 190, 80, 0.5),
    0 3px 0 rgba(70, 10, 6, 0.5);
  pointer-events: none;
}

.hole-bubble {
  position: absolute;
  right: 2.5%;
  top: 16%;
  z-index: 5;
  font-size: 19.2px;
  padding: 5px 16px;
  white-space: nowrap;
  animation: bubble-pop-right 0.35s cubic-bezier(0.22, 1.5, 0.36, 1);
}

.hole-bubble::after {
  left: -3px;
  bottom: 9px;
  transform: rotate(45deg);
}

@keyframes bubble-pop-right {
  from {
    opacity: 0;
    transform: translateY(8px) scale(0.82);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.gold-hole.drawing::before {
  filter: brightness(1.28) saturate(1.3);
}

/* 福气洞「待开始」画面：漏斗已摆好但不落素材，等主持人按金色按钮开始 */
.fall-ready {
  position: absolute;
  left: 50%;
  top: 178px;
  transform: translateX(-50%);
  z-index: 4;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  width: max-content;
  text-align: center;
}

.fall-ready-eyebrow {
  margin: 0;
  padding: 5px 22px;
  border-radius: 999px;
  background: rgba(30, 6, 5, 0.72);
  border: 1px solid rgba(255, 226, 166, 0.35);
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: #ffe2a6;
  white-space: nowrap;
}

.fall-start-btn {
  padding: 14px 46px;
  border: 1px solid #fff0c8;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffe9b3, #d9a94e);
  color: #5c120e;
  font-family: var(--serif);
  font-size: 30px;
  font-weight: 900;
  letter-spacing: 0.12em;
  cursor: pointer;
  box-shadow:
    0 12px 26px rgba(0, 0, 0, 0.35),
    0 0 28px rgba(255, 214, 130, 0.42);
  animation: btn-pulse 1.1s ease-in-out infinite alternate;
  transition: transform 0.12s ease;
}

.fall-start-btn:active {
  transform: scale(0.97);
}

.fall-ready-hint {
  margin: 0;
  font-size: 16.8px;
  letter-spacing: 0.08em;
  color: var(--muted);
  white-space: nowrap;
}

.fall-tip {
  position: absolute;
  left: 50%;
  top: 22%;
  transform: translateX(-50%);
  z-index: 3;
  margin: 0;
  padding: 5px 20px;
  border-radius: 999px;
  background: rgba(30, 6, 5, 0.72);
  border: 1px solid rgba(255, 226, 166, 0.35);
  font-size: 18px;
  letter-spacing: 0.1em;
  color: var(--gold-2);
  white-space: nowrap;
}

/* 福气洞下方：素材汇集、出字口「要掉不掉」地探头，最后掉出字母 */
.fall-roll {
  position: absolute;
  left: 50%;
  bottom: 8px;
  transform: translateX(-50%);
  z-index: 4;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  text-align: center;
}

/* 第一阶段：藏在漏斗出字口后面，几秒里反复探头/差点掉出/又缩回去 */
.fall-roll.phase-tease {
  top: 77%;
  bottom: auto;
  z-index: 0;
  animation: spout-tease 4.3s cubic-bezier(0.4, 0, 0.2, 1) both;
}

.fall-roll.phase-tease .roll-letter {
  width: 120px;
  height: 120px;
  font-size: 79.2px;
  border-width: 2px;
}

.fall-roll.phase-tease p {
  display: none;
}

.fall-roll.phase-tease::before {
  display: none;
}

@keyframes spout-tease {
  0% {
    opacity: 0;
    transform: translate(-50%, -150px) scale(0.34) rotate(0deg);
  }
  7% {
    opacity: 1;
  }
  17% {
    opacity: 1;
    transform: translate(-50%, -8px) scale(0.78) rotate(-5deg);
  }
  24% {
    transform: translate(-50%, 24px) scale(0.94) rotate(-8deg);
  }
  33% {
    transform: translate(-50%, -40px) scale(0.62) rotate(5deg);
  }
  42% {
    opacity: 1;
    transform: translate(-50%, -4px) scale(0.8) rotate(-3deg);
  }
  52% {
    transform: translate(-50%, 30px) scale(0.98) rotate(-7deg);
  }
  61% {
    transform: translate(-50%, -34px) scale(0.68) rotate(4deg);
  }
  70% {
    opacity: 1;
    transform: translate(-50%, 2px) scale(0.86) rotate(-5deg);
  }
  80% {
    transform: translate(-50%, 26px) scale(0.96) rotate(-4deg);
  }
  88% {
    transform: translate(-50%, -16px) scale(0.8) rotate(3deg);
  }
  100% {
    opacity: 1;
    transform: translate(-50%, 18px) scale(0.9) rotate(0deg);
  }
}

/* 第二阶段：终于从出字口整颗掉下来，轻轻弹一下落稳 */
.fall-roll.phase-drop {
  z-index: 4;
  animation: letter-drop 1.05s cubic-bezier(0.25, 0.8, 0.35, 1) both;
}

.fall-roll.phase-settle {
  z-index: 4;
}

@keyframes letter-drop {
  0% {
    opacity: 0;
    transform: translate(-50%, -86px) scale(0.42);
  }
  26% {
    opacity: 1;
    transform: translate(-50%, -72px) scale(0.6);
  }
  68% {
    opacity: 1;
    transform: translate(-50%, 8px) scale(1.02);
  }
  84% {
    transform: translate(-50%, -6px) scale(0.98);
  }
  100% {
    opacity: 1;
    transform: translate(-50%, 0) scale(1);
  }
}

/* 出字口垂下的细金滴已移除：掉字母时不再出现点状虚线特效 */
.roll-letter {
  width: 154px;
  height: 154px;
  display: grid;
  place-items: center;
  border: 3px solid #fff0c8;
  border-radius: 50%;
  background: radial-gradient(circle at 50% 36%, #e84336, #7a130f 76%);
  font-family: var(--serif);
  font-size: 105.6px;
  font-weight: 900;
  line-height: 1;
  color: #fff3d0;
  text-shadow: 0 0 36px rgba(255, 200, 90, 0.8);
  box-shadow:
    0 0 0 10px rgba(255, 214, 130, 0.16),
    0 0 60px rgba(255, 214, 130, 0.6);
  transition:
    transform 0.9s cubic-bezier(0.25, 0.8, 0.3, 1),
    filter 0.9s ease,
    box-shadow 0.9s ease;
}

.roll-letter.settled {
  transform: scale(1.04);
  filter: brightness(1.06);
  box-shadow:
    0 0 0 12px rgba(255, 214, 130, 0.22),
    0 0 76px rgba(255, 214, 130, 0.72);
}

.fall-roll p {
  margin: 0;
  font-family: var(--serif);
  font-size: 24px;
  letter-spacing: 0.12em;
  color: var(--gold-2);
  white-space: nowrap;
}

/* ---------- 效果 4：小羊背字母 ---------- */
.sheep-zone {
  position: absolute;
  inset: 0;
  z-index: 5;
}

.sheep-hud {
  position: absolute;
  left: 50%;
  top: 150px;
  transform: translateX(-50%);
  z-index: 7;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 6px 18px;
  border: 1px solid rgba(255, 226, 166, 0.55);
  border-radius: 999px;
  background: rgba(30, 6, 5, 0.72);
  white-space: nowrap;
}

.sheep-timer {
  font-family: var(--serif);
  font-size: 28.8px;
  font-weight: 900;
  letter-spacing: 0.08em;
  color: #ffe2a6;
  font-variant-numeric: tabular-nums;
}

.sheep-timer.urgent {
  color: #ff9d86;
  animation: timer-blink 0.6s ease-in-out infinite alternate;
}

@keyframes timer-blink {
  from {
    opacity: 0.65;
  }
  to {
    opacity: 1;
  }
}

.sheep-hint {
  font-size: 16.8px;
  letter-spacing: 0.06em;
  color: #f6e9d2;
}

.sheep-caught {
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 900;
  letter-spacing: 0.06em;
  color: #ffe2a6;
  white-space: nowrap;
}

.sheep-ready-flock {
  position: absolute;
  left: 50%;
  top: 60%;
  z-index: 2;
  transform: translateX(-50%);
  display: flex;
  gap: 70px;
  pointer-events: none;
}

.flock-sheep {
  display: block;
  filter: drop-shadow(0 10px 12px rgba(0, 0, 0, 0.4));
  animation: flock-bob 1.4s ease-in-out infinite alternate;
}

.flock-sheep:nth-child(2) {
  animation-delay: 0.3s;
}

.flock-sheep:nth-child(3) {
  animation-delay: 0.6s;
}

@keyframes flock-bob {
  from {
    transform: translateY(0);
  }
  to {
    transform: translateY(-10px);
  }
}

/* 第 4 关「待开始」画面：朱红描金按钮，与第 3 关的金色按钮区分 */
.sheep-ready {
  position: absolute;
  left: 50%;
  top: 178px;
  transform: translateX(-50%);
  z-index: 9;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  width: max-content;
  text-align: center;
}

.sheep-ready-eyebrow {
  margin: 0;
  padding: 5px 22px;
  border-radius: 999px;
  background: rgba(70, 10, 8, 0.82);
  border: 1px solid rgba(255, 170, 120, 0.55);
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: #ffd9a8;
  white-space: nowrap;
}

.sheep-start-btn {
  padding: 14px 46px;
  border: 2px solid #ffe2a6;
  border-radius: 18px;
  background: linear-gradient(180deg, #e0483a, #8f1713);
  color: #fff3d0;
  font-family: var(--serif);
  font-size: 30px;
  font-weight: 900;
  letter-spacing: 0.12em;
  cursor: pointer;
  text-shadow: 0 2px 0 rgba(60, 8, 6, 0.55);
  box-shadow:
    0 12px 26px rgba(0, 0, 0, 0.38),
    0 0 28px rgba(255, 120, 90, 0.42);
  animation: btn-pulse 1.1s ease-in-out infinite alternate;
  transition: transform 0.12s ease;
}

.sheep-start-btn:active {
  transform: scale(0.97);
}

.sheep-ready-hint {
  margin: 0;
  font-size: 16.8px;
  letter-spacing: 0.08em;
  color: var(--muted);
  white-space: nowrap;
}

.trick-sheep-run {
  position: absolute;
  left: 0;
  top: 0;
  width: 190px;
  height: 150px;
  z-index: 6;
  cursor: pointer;
  will-change: transform;
  pointer-events: auto;
  filter: drop-shadow(0 12px 16px rgba(0, 0, 0, 0.45));
}

.trick-sheep-run.ready {
  cursor: default;
  pointer-events: none;
}

.trick-sheep-run.ready .sheep-body {
  animation: none;
}

.trick-sheep-run.waiting,
.trick-sheep-run.delivering {
  cursor: default;
  pointer-events: none;
  z-index: 8;
}

.trick-sheep-run.done {
  opacity: 0;
  pointer-events: none;
}

.trick-sheep-run.panicked {
  filter: drop-shadow(0 0 18px rgba(255, 196, 120, 0.85)) drop-shadow(0 12px 16px rgba(0, 0, 0, 0.45));
}

.trick-sheep-run.panicked .sheep-body {
  animation-duration: 0.075s;
}

.sheep-body {
  position: absolute;
  inset: 22px 0 0;
  display: grid;
  place-items: center;
  animation: sheep-run-bob 0.16s ease-in-out infinite alternate;
}

.trick-sheep-run.caught .sheep-body,
.trick-sheep-run.waiting .sheep-body,
.trick-sheep-run.delivering .sheep-body,
.trick-sheep-run.done .sheep-body {
  animation: none;
}

@keyframes sheep-run-bob {
  from {
    transform: translateY(0) rotate(-4deg) scaleY(1);
  }
  to {
    transform: translateY(-9px) rotate(4deg) scaleY(0.95);
  }
}

.carried-letter {
  position: absolute;
  left: 50%;
  top: 0;
  transform: translateX(-50%);
  z-index: 3;
  width: 66px;
  height: 66px;
  display: grid;
  place-items: center;
  border: 2px solid #fff0c8;
  border-radius: 14px;
  background: linear-gradient(180deg, #ffe9b3, #d9a94e);
  font-family: var(--serif);
  font-size: 52.8px;
  font-weight: 900;
  line-height: 1;
  color: #5c120e;
  box-shadow:
    0 6px 16px rgba(0, 0, 0, 0.4),
    0 0 24px rgba(255, 214, 130, 0.6);
}

.sheep-bubble {
  position: absolute;
  left: 50%;
  bottom: calc(100% - 8px);
  transform: translateX(-50%);
  z-index: 4;
  padding: 4px 12px;
  border-radius: 12px;
  background: #fff6dc;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 19.2px;
  font-weight: 700;
  letter-spacing: 0.04em;
  white-space: nowrap;
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.35);
}

.sheep-bubble.taunt {
  background: #ffe9b3;
  animation: taunt-bob 0.35s cubic-bezier(0.22, 1.5, 0.36, 1);
}

@keyframes taunt-bob {
  from {
    opacity: 0;
    transform: translateX(-50%) translateY(6px) scale(0.86);
  }
  to {
    opacity: 1;
    transform: translateX(-50%) translateY(0) scale(1);
  }
}

/* ---------- 等待点击 ---------- */
.await-click {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  margin-top: 110px;
  padding: 30px 50px;
  border: 1px dashed rgba(255, 226, 166, 0.6);
  background: radial-gradient(500px 220px at 50% 0%, rgba(255, 214, 130, 0.15), transparent 72%);
  text-align: center;
  animation: await-breathe 1.6s ease-in-out infinite alternate;
  cursor: pointer;
}

@keyframes await-breathe {
  from {
    box-shadow: 0 0 0 rgba(255, 214, 130, 0);
  }
  to {
    box-shadow: 0 0 40px rgba(255, 214, 130, 0.28);
  }
}

.await-eyebrow {
  margin: 0;
  font-size: 15.6px;
  letter-spacing: 0.24em;
  color: var(--gold);
}

.await-click h3 {
  margin: 0;
  font-family: var(--serif);
  font-size: 55.2px;
  font-weight: 900;
  letter-spacing: 0.16em;
  color: #fff3d0;
  text-shadow: 0 0 30px rgba(255, 196, 96, 0.6);
}

.await-sub {
  margin: 0;
  font-size: 20.4px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.await-tease {
  margin: 0;
  font-family: var(--serif);
  font-size: 18px;
  letter-spacing: 0.06em;
  color: rgba(255, 226, 166, 0.88);
}

.await-pulse {
  margin-top: 8px;
  padding: 8px 32px;
  border: 1px solid #fff0c8;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffe9b3, #d9a94e);
  color: #5c120e;
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 700;
  animation: btn-pulse 1.1s ease-in-out infinite alternate;
}

@keyframes btn-pulse {
  from {
    transform: scale(1);
  }
  to {
    transform: scale(1.05);
  }
}

/* ---------- 最终中奖名 ---------- */
.winner-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  margin-top: 70px;
  text-align: center;
  animation: winner-in 0.55s cubic-bezier(0.2, 1.35, 0.35, 1);
}

@keyframes winner-in {
  from {
    transform: translateY(20px) scale(0.92);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

.winner-row {
  display: flex;
  align-items: center;
  gap: 18px;
}

.winner-seal {
  width: 64px;
  height: 64px;
  display: grid;
  place-items: center;
  border-radius: 10px;
  background: linear-gradient(160deg, #b92d24, #7a130f);
  border: 1px solid #ffe2a6;
  font-family: var(--serif);
  font-size: 43.2px;
  font-weight: 900;
  color: #fff1d0;
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.45);
}

.winner-name {
  font-family: var(--serif);
  font-size: clamp(76.8px, 9.6vw, 132px);
  font-weight: 900;
  line-height: 1.05;
  letter-spacing: 0.06em;
  color: #fff3d0;
  text-shadow:
    0 0 46px rgba(255, 196, 96, 0.75),
    0 6px 0 rgba(92, 12, 8, 0.55);
  animation: name-reveal 0.6s cubic-bezier(0.15, 1.45, 0.4, 1);
}

.winner-name.long {
  font-size: clamp(52.8px, 6.7vw, 91.2px);
}

@keyframes name-reveal {
  from {
    transform: scale(1.5);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

.winner-sub {
  margin: 0;
  font-size: 21.6px;
  letter-spacing: 0.14em;
  color: var(--muted);
}

/* ---------- 砸字/闪光层 ---------- */
.big-letter {
  position: absolute;
  left: 50%;
  top: 48%;
  z-index: 9;
  transform: translate(-50%, -50%);
  font-family: var(--serif);
  font-size: 288px;
  font-weight: 900;
  line-height: 1;
  color: #fff3d0;
  text-shadow:
    0 0 60px rgba(255, 200, 90, 0.85),
    0 8px 0 rgba(92, 12, 8, 0.55);
  animation: big-letter-slam 0.72s cubic-bezier(0.15, 1.3, 0.35, 1) forwards;
  pointer-events: none;
}

@keyframes big-letter-slam {
  0% {
    transform: translate(-50%, -90%) scale(2.6);
    opacity: 0;
  }
  55% {
    transform: translate(-50%, -50%) scale(1);
    opacity: 1;
  }
  100% {
    transform: translate(-50%, -50%) scale(0.9);
    opacity: 0;
  }
}

.flash {
  position: absolute;
  inset: 0;
  z-index: 8;
  background: radial-gradient(ellipse at center, #fff6dc 0%, rgba(255, 214, 120, 0.5) 45%, transparent 75%);
  pointer-events: none;
  animation: flash-fade 0.5s ease-out forwards;
}

@keyframes flash-fade {
  from {
    opacity: 0.85;
  }
  to {
    opacity: 0;
  }
}

.shock {
  position: absolute;
  left: 50%;
  top: 48%;
  z-index: 8;
  width: 120px;
  height: 120px;
  margin: -60px 0 0 -60px;
  border: 3px solid rgba(255, 236, 190, 0.85);
  border-radius: 50%;
  pointer-events: none;
  animation: shock-ring 0.6s ease-out forwards;
}

@keyframes shock-ring {
  from {
    transform: scale(0.6);
    opacity: 0.9;
  }
  to {
    transform: scale(7);
    opacity: 0;
  }
}
</style>
