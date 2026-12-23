<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import SheepIcon from './SheepIcon.vue'
import { chime, scratch, thud, tick } from '../lib/sound'
import type { Avatar, LotteryParticipant } from '../lib/types'

const props = defineProps<{
  winners: LotteryParticipant[]
  items: string[]
  done: boolean
  avatars: Avatar[]
  prizeName: string
}>()

const emit = defineEmits<{
  (e: 'finished', pairs: { participantId: number; item: string }[]): void
  (e: 'celebrate', winner: LotteryParticipant): void
}>()

type TopCard = { id: number; slogan: string; item: string; revealed: boolean }
type BottomCard = { id: number; winner: LotteryParticipant; revealed: boolean }
type Link = { top: number; bottom: number; auto?: boolean }
type LineCoord = { x1: number; y1: number; x2: number; y2: number; auto?: boolean }

const topCards = ref<TopCard[]>([])
const bottomCards = ref<BottomCard[]>([])
const links = ref<Link[]>([])
const selection = ref<{ side: 'top' | 'bottom'; id: number } | null>(null)
const autoPending = ref<{ top: number; bottom: number } | null>(null)
const locked = ref(false)
const shuffled = ref(false)
const shuffling = ref(false)
const shuffleSpeedTop = ref(320)
const shuffleSpeedBottom = ref(320)
const lineCoords = ref<LineCoord[]>([])
const stageEl = ref<HTMLElement | null>(null)

// 一等奖奖品卡附属标题（按奖品名固定）
const PRIZE_SUBS: Record<string, { title: string; line: string }> = {
  '小米内衣洗衣机': { title: '永不甩柜', line: '只甩干 · 不甩柜' },
  '美的扫地机器人': { title: '永不查验', line: '扫得干净 · 查无可查' },
  '马歇尔 WILLEN II 蓝牙音箱': { title: '利润拉满', line: '音量拉满 · 利润拉满' },
  'Apple Watch SE 3': { title: '回款神速', line: '抬腕即付 · 回款神速' },
}
function subOf(item: string) {
  return PRIZE_SUBS[item] || null
}

// 小羊甩字：只在最后一个（第 4 次）刮开奖品卡时播放，约 5.8 秒，不可跳过
const SHEEP_REVEAL_ORDINAL = 4
type SheepStage = 'peekBottom' | 'peekRight' | 'peekTop' | 'fling' | 'done'
const sheepCardId = ref<number | null>(null)
const sheepStage = ref<SheepStage | null>(null)
const flingItem = ref('')
const flingEl = ref<HTMLElement | null>(null)
const flingStyle = ref({ x: 0, y: 0, font: 27, width: 200 })
let topRevealCount = 0
let flingTarget = { x: 0, y: 0 }
const sheepTimers: number[] = []

function clearSheepTimers() {
  while (sheepTimers.length) window.clearTimeout(sheepTimers.pop() as number)
}
function laterSheep(fn: () => void, ms: number) {
  const t = window.setTimeout(fn, ms)
  sheepTimers.push(t)
}
function resetSheepScene() {
  clearSheepTimers()
  sheepCardId.value = null
  sheepStage.value = null
  topRevealCount = 0
  flingItem.value = ''
  flingTarget = { x: 0, y: 0 }
}
/** 量出奖品名在屏幕上的最终位置、字号和宽度（大屏可能整体等比缩放，全部用视口像素） */
function measureFling(id: number) {
  const slot = stageEl.value?.querySelector(`.top-slot[data-id="${id}"]`) as HTMLElement | null
  const card = slot?.querySelector('.prize-card') as HTMLElement | null
  const itemEl = slot?.querySelector('.prize-item') as HTMLElement | null
  if (!card || !itemEl) return
  const cr = card.getBoundingClientRect()
  const scale = cr.width / (card.offsetWidth || cr.width) || 1
  const ir = itemEl.getBoundingClientRect()
  const fontPx = parseFloat(getComputedStyle(itemEl).fontSize || '32') * scale
  flingTarget = { x: ir.left + ir.width / 2, y: ir.top + ir.height / 2 }
  flingStyle.value = {
    x: flingTarget.x,
    y: flingTarget.y,
    font: fontPx,
    width: itemEl.offsetWidth * scale,
  }
}
/** 从屏幕左方把奖品名「甩着旋转」甩到奖品卡片上，落位时轻轻一弹 */
function runFlingAnim() {
  const el = flingEl.value
  if (!el) return
  const tx = flingStyle.value.x
  const ty = flingStyle.value.y
  const x0 = -260
  const y0 = Math.min(window.innerHeight - 80, ty + 180)
  el.animate(
    [
      { transform: `translate(${x0}px, ${y0}px) translate(-50%, -50%) rotate(-600deg) scale(0.5)`, opacity: 0, offset: 0 },
      { opacity: 1, offset: 0.08 },
      {
        transform: `translate(${tx * 0.3}px, ${ty - 130}px) translate(-50%, -50%) rotate(-430deg) scale(0.72)`,
        opacity: 1,
        offset: 0.36,
      },
      {
        transform: `translate(${tx * 0.66}px, ${ty - 70}px) translate(-50%, -50%) rotate(-220deg) scale(0.88)`,
        opacity: 1,
        offset: 0.64,
      },
      {
        transform: `translate(${tx * 0.94}px, ${ty - 8}px) translate(-50%, -50%) rotate(-40deg) scale(1.04)`,
        opacity: 1,
        offset: 0.84,
      },
      { transform: `translate(${tx}px, ${ty}px) translate(-50%, -50%) rotate(7deg) scale(1.12)`, opacity: 1, offset: 0.93 },
      { transform: `translate(${tx}px, ${ty}px) translate(-50%, -50%) rotate(0deg) scale(1)`, opacity: 1, offset: 1 },
    ],
    { duration: 1500, easing: 'cubic-bezier(0.25, 0.55, 0.3, 1)', fill: 'forwards' },
  )
}
function startSheepScene(id: number) {
  clearSheepTimers()
  const card = topById(id)
  flingItem.value = card?.item || ''
  sheepCardId.value = id
  sheepStage.value = 'peekBottom'
  flingTarget = { x: 0, y: 0 }
  nextTick(() => measureFling(id))
  // 时间轴（约 5.8 秒）：
  // ① 大屏最下方探头左右看再缩头 1.35s
  // ② 大屏最右方探头左右看再缩头 1.35s
  // ③ 大屏最上方探头左右看再缩头 1.35s
  // ④ 从左方把奖品名甩着旋转甩到奖品卡片上 1.5s → 奖品名才显示，随后宣布中奖
  const P = 1350
  laterSheep(() => {
    sheepStage.value = 'peekRight'
    thud()
  }, P)
  laterSheep(() => {
    sheepStage.value = 'peekTop'
    thud()
  }, P * 2)
  laterSheep(() => {
    sheepStage.value = 'fling'
    thud()
    nextTick(() => runFlingAnim())
  }, P * 3)
  laterSheep(() => {
    sheepStage.value = 'done'
    laterSheep(() => {
      const cid = sheepCardId.value
      sheepCardId.value = null
      sheepStage.value = null
      if (cid !== null) checkPair(cid)
    }, 280)
  }, P * 3 + 1500)
}

const announced = new Set<number>()
let finished = false
let finishTimer = 0
let autoTimer = 0

const FOIL_W = 560
const FOIL_H = 360
const foilCtxs: Record<number, CanvasRenderingContext2D | null> = {}
const topEls: Record<number, HTMLElement | null> = {}
const bottomEls: Record<number, HTMLElement | null> = {}

let drawing = -1
let lastPt: { x: number; y: number } | null = null
let lastSound = 0
let lastCheck = 0

function shuffle<T>(arr: T[]): T[] {
  const out = [...arr]
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[out[i], out[j]] = [out[j], out[i]]
  }
  return out
}

function swapCopy<T>(arr: T[], i: number, j: number): T[] {
  const out = [...arr]
  ;[out[i], out[j]] = [out[j], out[i]]
  return out
}

function sleep(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

const topById = (id: number) => topCards.value.find((c) => c.id === id)
const bottomById = (id: number) => bottomCards.value.find((c) => c.id === id)

const canOpen = computed(() => links.value.length >= 4)
const anyPeopleRevealed = computed(() => bottomCards.value.some((c) => c.revealed))
const isTopLinked = (id: number) => links.value.some((l) => l.top === id)
const isBottomLinked = (id: number) => links.value.some((l) => l.bottom === id)
const pendingPerson = computed(
  () => bottomCards.value.find((c) => c.revealed && !isBottomLinked(c.id)) ?? null,
)
const autoTopId = computed(() => links.value.find((l) => l.auto)?.top ?? null)
const manualTops = computed(() => links.value.filter((l) => !l.auto).map((l) => l.top))
const firstThreeOpened = computed(
  () =>
    manualTops.value.length >= 3 &&
    manualTops.value.every((id) => Boolean(topById(id)?.revealed)),
)
function topLocked(id: number) {
  return !canOpen.value || (id === autoTopId.value && !firstThreeOpened.value)
}
const canShuffle = computed(
  () =>
    !shuffling.value &&
    !locked.value &&
    !anyPeopleRevealed.value &&
    links.value.length === 0 &&
    topCards.value.length > 0,
)
const canUndo = computed(() => !locked.value && links.value.some((l) => !l.auto))

const hint = computed(() => {
  if (props.done) return '本轮揭晓完成'
  if (shuffling.value) return '洗牌中…'
  if (!shuffled.value) return '请主持人先点「洗牌」，把奖品卡和羊卡顺序打乱'
  if (autoPending.value) return '第 3 条已连好，稍等——第 4 位自动与剩余奖品连成（人和奖品先盖着）'
  if (canOpen.value) {
    if (!firstThreeOpened.value) {
      if (!locked.value) return '4 对已连线：请先逐个刮开前 3 张奖品卡；第 4 位中奖者和第 4 张奖品最后再开'
      return `前 3 张已开 ${manualTops.value.filter((id) => topById(id)?.revealed).length} / 3；第 4 位中奖者和第 4 张奖品最后开`
    }
    const autoTop = autoTopId.value != null ? topById(autoTopId.value) : null
    const autoLink = links.value.find((l) => l.auto)
    const fourthPerson = autoLink ? bottomById(autoLink.bottom) : null
    if (autoTop && fourthPerson) {
      if (!autoTop.revealed && !fourthPerson.revealed) {
        return '最后一张奖品卡和第 4 位中奖者已解锁：翻开羊卡、刮开奖品卡，两张都开即公布（顺序随意）'
      }
      if (!autoTop.revealed) return '请刮开最后一张奖品卡完成公布'
      if (!fourthPerson.revealed) return '请翻开第 4 位中奖者的羊卡完成公布'
    }
    return '开奖中：连线已锁定'
  }
  if (pendingPerson.value) {
    return `请为刚翻开的 ${pendingPerson.value.winner.lotteryName} 选一张口号封面奖品卡，点奖品卡完成连线`
  }
  const manual = links.value.filter((l) => !l.auto).length
  if (manual === 0) {
    return '请主持人翻开下排一位中奖者的羊卡，翻开一位就连线一位（前 3 位手动，第 4 位自动）'
  }
  return `已连好 ${manual} 位；请主持人翻开下一位中奖者的羊卡并连线（前 3 位手动，第 4 位自动）`
})

function avatarOf(winner: LotteryParticipant) {
  return props.avatars.find((a) => a.key === winner.avatarKey)
}

function lock() {
  if (locked.value) return
  locked.value = true
  selection.value = null
  drawing = -1
}

function connect(topId: number, bottomId: number) {
  if (locked.value || canOpen.value || autoPending.value) return
  if (isTopLinked(topId) || isBottomLinked(bottomId)) return
  const person = bottomById(bottomId)
  if (!person || !person.revealed) return
  const next = [...links.value, { top: topId, bottom: bottomId }]
  links.value = next
  selection.value = null
  tick()
  nextTick(measure)
  const manual = next.filter((l) => !l.auto).length
  if (manual >= 3) {
    const remTop = topCards.value.find((c) => !next.some((l) => l.top === c.id))
    const remBottom = bottomCards.value.find((c) => !next.some((l) => l.bottom === c.id))
    if (remTop && remBottom) {
      autoPending.value = { top: remTop.id, bottom: remBottom.id }
      window.clearTimeout(autoTimer)
      autoTimer = window.setTimeout(() => {
        const pending = autoPending.value
        autoPending.value = null
        if (!pending || locked.value) return
        // 第 4 位中奖者和第 4 张奖品先继续盖着，只把连线自动连好
        links.value = [...links.value, { top: pending.top, bottom: pending.bottom, auto: true }]
        tick()
        nextTick(measure)
      }, 1300)
    }
  }
}

function undo() {
  if (!canUndo.value) return
  window.clearTimeout(autoTimer)
  autoPending.value = null
  const next = [...links.value]
  if (next.length && next[next.length - 1].auto) {
    const autoLink = next.pop()!
    const p = bottomById(autoLink.bottom)
    if (p) p.revealed = false
  }
  next.pop()
  links.value = next
  selection.value = null
  const back = bottomCards.value.find(
    (c) => c.revealed && !next.some((l) => l.bottom === c.id),
  )
  if (back) selection.value = { side: 'bottom', id: back.id }
  tick()
  nextTick(measure)
}

function onTopClick(id: number) {
  if (shuffling.value || !shuffled.value || canOpen.value || locked.value || autoPending.value) return
  if (isTopLinked(id)) return
  const target = selection.value?.side === 'bottom' ? selection.value.id : pendingPerson.value?.id
  if (target == null) return
  connect(id, target)
}

function checkPair(topId: number) {
  const link = links.value.find((l) => l.top === topId)
  if (!link) return
  const top = topById(topId)
  const bottom = bottomById(link.bottom)
  if (top?.revealed && bottom?.revealed) announce(topId)
}

function clickBottom(id: number) {
  const card = bottomById(id)
  if (!card || shuffling.value || !shuffled.value || autoPending.value) return
  if (!card.revealed) {
    if (isBottomLinked(id)) {
      // 第 4 位：前 3 张奖品卡全部刮开后，由主持人手动点「翻」翻开
      if (!firstThreeOpened.value) return
      card.revealed = true
      thud()
      const link = links.value.find((l) => l.bottom === id)
      if (link) checkPair(link.top)
      return
    }
    if (locked.value || canOpen.value) return
    // 翻一个必须连一个：当前有已翻开未连线的人时，不能翻下一张
    if (pendingPerson.value) return
    if (links.value.filter((l) => !l.auto).length >= 3) return
    card.revealed = true
    selection.value = { side: 'bottom', id }
    thud()
    return
  }
  if (locked.value || canOpen.value) return
  if (isBottomLinked(id)) return
  if (selection.value?.side === 'bottom' && selection.value.id === id) {
    selection.value = null
  } else {
    selection.value = { side: 'bottom', id }
  }
}

function randomBetween(min: number, max: number) {
  return min + Math.random() * (max - min)
}

function applyShuffleOp<T>(row: T[]): T[] {
  const n = row.length
  if (n < 2) return row
  const out = [...row]
  const op = Math.floor(Math.random() * 6)
  if (op === 0) {
    // 任意两张互换
    const i = Math.floor(Math.random() * n)
    const j = (i + 1 + Math.floor(Math.random() * (n - 1))) % n
    ;[out[i], out[j]] = [out[j], out[i]]
    return out
  }
  if (op === 1) {
    // 相邻两张互换
    const i = Math.floor(Math.random() * (n - 1))
    ;[out[i], out[i + 1]] = [out[i + 1], out[i]]
    return out
  }
  if (op === 2) {
    // 整体轮转 1~3 位
    const k = 1 + Math.floor(Math.random() * (n - 1))
    return out.map((_, idx) => row[(idx + k) % n])
  }
  if (op === 3) {
    // 首尾颠倒
    return out.reverse()
  }
  if (op === 4) {
    // 三张轮换
    const idxs = [...Array(n).keys()].sort(() => Math.random() - 0.5).slice(0, 3)
    if (idxs.length === 3) {
      const [a, b, c] = idxs
      out[a] = row[b]
      out[b] = row[c]
      out[c] = row[a]
    }
    return out
  }
  // 整体随机重排
  return shuffle(out)
}

async function shuffleRow<T>(
  row: { value: T[] },
  setSpeed: (ms: number) => void,
  steps: number,
  startMs: number,
  endMs: number,
  fastMs: number,
) {
  for (let s = 0; s < steps; s++) {
    const t = steps > 1 ? s / (steps - 1) : 1
    // 起步和之前一样快：由慢到快，每一步带随机抖动
    const base = startMs * Math.pow(endMs / startMs, t)
    const ms = Math.round(base * randomBetween(0.8, 1.25))
    setSpeed(ms)
    row.value = applyShuffleOp(row.value)
    await sleep(ms + randomBetween(0, ms * 0.35))
  }
  // 快速洗牌阶段额外持续 fastMs（约 4 秒）
  const fastUntil = performance.now() + fastMs
  while (performance.now() < fastUntil) {
    const ms = Math.round(randomBetween(65, 135))
    setSpeed(ms)
    row.value = applyShuffleOp(row.value)
    await sleep(ms)
  }
  setSpeed(Math.round(randomBetween(180, 280)))
  row.value = shuffle(row.value)
  await sleep(280)
}

async function doShuffle() {
  if (!canShuffle.value) return
  shuffling.value = true
  selection.value = null
  // 每次洗牌随机：步数、起止速度、换位方式都不同；上下两排各洗各的
  // 起步速度沿用之前：约 0.5~0.9 秒/步加速到 0.07~0.14 秒/步；之后快速阶段再持续约 2 秒
  const topSteps = 5 + Math.floor(Math.random() * 4)
  const bottomSteps = 5 + Math.floor(Math.random() * 4)
  const topStart = randomBetween(460, 840)
  const bottomStart = randomBetween(460, 900)
  const topEnd = randomBetween(65, 135)
  const bottomEnd = randomBetween(65, 145)
  const topFast = 2000 + Math.random() * 250
  const bottomFast = 2000 + Math.random() * 250
  await Promise.all([
    shuffleRow(
      topCards,
      (ms) => {
        shuffleSpeedTop.value = ms
      },
      topSteps,
      topStart,
      topEnd,
      topFast,
    ),
    shuffleRow(
      bottomCards,
      (ms) => {
        shuffleSpeedBottom.value = ms
      },
      bottomSteps,
      bottomStart,
      bottomEnd,
      bottomFast,
    ),
  ])
  shuffled.value = true
  shuffling.value = false
  nextTick(measure)
}

function drawFoil(id: number) {
  const ctx = foilCtxs[id]
  const card = topById(id)
  if (!ctx || !card) return
  const W = FOIL_W
  const H = FOIL_H
  const g = ctx.createLinearGradient(0, 0, W, H)
  g.addColorStop(0, '#8a5a1e')
  g.addColorStop(0.18, '#e8c98e')
  g.addColorStop(0.42, '#b8862f')
  g.addColorStop(0.66, '#f2d9a4')
  g.addColorStop(0.86, '#a9761f')
  g.addColorStop(1, '#d9b46c')
  ctx.globalCompositeOperation = 'source-over'
  ctx.globalAlpha = 1
  ctx.fillStyle = g
  ctx.fillRect(0, 0, W, H)

  ctx.globalAlpha = 0.18
  for (let k = 0; k < 70; k++) {
    ctx.strokeStyle = k % 2 ? '#fff3d6' : '#6f4512'
    ctx.lineWidth = Math.random() * 2 + 0.5
    const y = Math.random() * H
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.lineTo(W, y + (Math.random() * 24 - 12))
    ctx.stroke()
  }
  for (let k = 0; k < 420; k++) {
    ctx.fillStyle = Math.random() > 0.5 ? 'rgba(255,246,220,.8)' : 'rgba(90,55,10,.55)'
    const r = Math.random() * 2 + 0.5
    ctx.beginPath()
    ctx.arc(Math.random() * W, Math.random() * H, r, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.globalAlpha = 1

  ctx.strokeStyle = 'rgba(120,20,16,.55)'
  ctx.lineWidth = 4
  ctx.strokeRect(26, 26, W - 52, H - 52)
  ctx.fillStyle = 'rgba(120,20,16,.86)'
  ctx.font = '700 72px "Noto Serif SC", "Songti SC", "SimSun", serif'
  ctx.textAlign = 'center'
  // 奖品卡封面主字：四字口号（永不甩柜 / 永不查验 / 利润拉满 / 回款神速），跟着本卡藏着的奖品走
  ctx.strokeStyle = 'rgba(120,20,16,.86)'
  ctx.lineWidth = 3
  ctx.lineJoin = 'round'
  ctx.fillText(card.slogan, W / 2, H / 2 + 8)
  ctx.strokeText(card.slogan, W / 2, H / 2 + 8)
  ctx.font = '20px "Noto Sans SC", sans-serif'
  ctx.fillStyle = 'rgba(70,40,8,.7)'
  ctx.fillText(`${props.prizeName} · 刮开奖品`, W / 2, H / 2 + 58)
  ctx.textAlign = 'left'
}

const topSetters = [0, 1, 2, 3].map((id) => (el: unknown) => {
  topEls[id] = el as HTMLElement | null
})
const bottomSetters = [0, 1, 2, 3].map((id) => (el: unknown) => {
  bottomEls[id] = el as HTMLElement | null
})

function pos(e: PointerEvent, el: HTMLCanvasElement) {
  const r = el.getBoundingClientRect()
  return {
    x: ((e.clientX - r.left) / r.width) * FOIL_W,
    y: ((e.clientY - r.top) / r.height) * FOIL_H,
  }
}

function erasePoint(ctx: CanvasRenderingContext2D, p: { x: number; y: number }) {
  ctx.globalCompositeOperation = 'destination-out'
  ctx.fillStyle = 'rgba(0, 0, 0, 1)'
  ctx.lineWidth = 80
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.beginPath()
  ctx.arc(p.x, p.y, 40, 0, Math.PI * 2)
  ctx.fill()
}

function eraseLine(
  ctx: CanvasRenderingContext2D,
  a: { x: number; y: number },
  b: { x: number; y: number },
) {
  ctx.globalCompositeOperation = 'destination-out'
  ctx.strokeStyle = 'rgba(0, 0, 0, 1)'
  ctx.lineWidth = 80
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(a.x, a.y)
  ctx.lineTo(b.x, b.y)
  ctx.stroke()
}

function downFoil(e: PointerEvent, id: number) {
  const card = topById(id)
  if (!shuffled.value || shuffling.value || topLocked(id) || !card || card.revealed) return
  const el = e.currentTarget as HTMLCanvasElement
  const ctx = foilCtxs[id]
  if (!ctx) return
  drawing = id
  lastPt = pos(e, el)
  erasePoint(ctx, lastPt)
  try {
    el.setPointerCapture(e.pointerId)
  } catch {
    // synthetic pointer events
  }
}

function moveFoil(e: PointerEvent, id: number) {
  if (drawing !== id) return
  const card = topById(id)
  if (!card || card.revealed) return
  const el = e.currentTarget as HTMLCanvasElement
  const ctx = foilCtxs[id]
  if (!ctx) return
  const p = pos(e, el)
  if (lastPt) eraseLine(ctx, lastPt, p)
  lastPt = p
  const now = performance.now()
  if (now - lastSound > 80) {
    lastSound = now
    scratch()
  }
  if (now - lastCheck > 120) {
    lastCheck = now
    checkCoverage(id)
  }
}

function upFoil(_e: PointerEvent, id: number) {
  if (drawing !== id) return
  drawing = -1
  lastPt = null
  checkCoverage(id)
}

function checkCoverage(id: number) {
  const ctx = foilCtxs[id]
  const card = topById(id)
  if (!ctx || !card || card.revealed) return
  const data = ctx.getImageData(0, 0, FOIL_W, FOIL_H).data
  let total = 0
  let clear = 0
  for (let y = 0; y < FOIL_H; y += 24) {
    for (let x = 0; x < FOIL_W; x += 24) {
      total++
      if (data[(y * FOIL_W + x) * 4 + 3] < 40) clear++
    }
  }
  if (clear / total > 0.55) revealTop(id)
}

function revealTop(id: number) {
  const card = topById(id)
  if (!card || card.revealed || !canOpen.value) return
  // 小羊搬字播放期间不接受其他刮开
  if (sheepCardId.value !== null && sheepStage.value !== 'done') return
  card.revealed = true
  lock()
  chime()
  topRevealCount += 1
  if (topRevealCount === SHEEP_REVEAL_ORDINAL) {
    // 最后一个开奖（第 4 次）：先空着奖品名，小羊在大屏三边探头后从左边把奖品名甩到卡片上，再公布中奖
    startSheepScene(id)
  } else {
    // 两张都翻开才公布；第 4 张先刮开时不会自动翻出第 4 位中奖者
    checkPair(id)
  }
}

function announce(topId: number) {
  if (announced.has(topId)) return
  const link = links.value.find((l) => l.top === topId)
  const top = topById(topId)
  if (!link || !top) return
  const bottom = bottomById(link.bottom)
  if (!bottom || !bottom.revealed) return
  announced.add(topId)
  emit('celebrate', { ...bottom.winner, item: top.item })
  maybeFinish()
}

function maybeFinish() {
  if (finished || props.done) return
  if (links.value.length < 4) return
  const all = topCards.value.every((c) => c.revealed && announced.has(c.id))
  if (!all) return
  finished = true
  const pairs = links.value.map((l) => ({
    participantId: bottomById(l.bottom)!.winner.id,
    item: topById(l.top)!.item,
  }))
  window.clearTimeout(finishTimer)
  finishTimer = window.setTimeout(() => emit('finished', pairs), 500)
}

function curve(l: LineCoord) {
  const dy = l.y2 - l.y1
  return `M ${l.x1} ${l.y1} C ${l.x1} ${l.y1 + dy * 0.42}, ${l.x2} ${l.y2 - dy * 0.42}, ${l.x2} ${l.y2}`
}

function measure() {
  const stage = stageEl.value
  if (!stage) return
  const sr = stage.getBoundingClientRect()
  if (!sr.width || !sr.height) return
  const sx = stage.offsetWidth ? sr.width / stage.offsetWidth : 1
  const sy = stage.offsetHeight ? sr.height / stage.offsetHeight : 1
  const coords: LineCoord[] = []
  for (const l of links.value) {
    const te = topEls[l.top]
    const be = bottomEls[l.bottom]
    if (!te || !be) continue
    const tr = te.getBoundingClientRect()
    const br = be.getBoundingClientRect()
    coords.push({
      x1: (tr.left + tr.width / 2 - sr.left) / sx,
      y1: (tr.bottom - sr.top) / sy,
      x2: (br.left + br.width / 2 - sr.left) / sx,
      y2: (br.top - sr.top) / sy,
      auto: l.auto,
    })
  }
  lineCoords.value = coords
}

function drawAllFoils() {
  const slots = stageEl.value?.querySelectorAll<HTMLElement>('.top-slot')
  if (!slots) return
  slots.forEach((slot) => {
    const id = Number(slot.dataset.id)
    const c = slot.querySelector('canvas')
    if (!c || Number.isNaN(id)) return
    c.width = FOIL_W
    c.height = FOIL_H
    foilCtxs[id] = c.getContext('2d')
    const card = topById(id)
    if (foilCtxs[id] && card && !card.revealed) drawFoil(id)
  })
}

function applyDone() {
  resetSheepScene()
  const ws = props.winners
  topCards.value = props.items.map((item, i) => ({
    id: i,
    slogan: subOf(item)?.title || '',
    item,
    revealed: true,
  }))
  bottomCards.value = ws.map((winner, i) => ({ id: i, winner, revealed: true }))
  const used = new Set<number>()
  const out: Link[] = []
  ws.forEach((w, bi) => {
    const ti = props.items.findIndex((it, idx) => !used.has(idx) && it === (w.item || ''))
    if (ti >= 0) {
      used.add(ti)
      out.push({ top: ti, bottom: bi })
    }
  })
  window.clearTimeout(autoTimer)
  autoPending.value = null
  links.value = out
  shuffled.value = true
  locked.value = true
  finished = true
  nextTick(measure)
}

onMounted(() => {
  if (props.done) {
    applyDone()
  } else {
    resetSheepScene()
    const items = shuffle(props.items)
    topCards.value = items.map((item, i) => ({
      id: i,
      slogan: subOf(item)?.title || '',
      item,
      revealed: false,
    }))
    bottomCards.value = shuffle(props.winners).map((winner, i) => ({
      id: i,
      winner,
      revealed: false,
    }))
    nextTick(() => {
      drawAllFoils()
      measure()
    })
  }
  window.addEventListener('resize', measure)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', measure)
  window.clearTimeout(finishTimer)
  window.clearTimeout(autoTimer)
  clearSheepTimers()
})

watch(
  () => links.value.length,
  () => nextTick(measure),
)

watch(
  () => props.done,
  (d) => {
    if (!d || finished) return
    applyDone()
  },
)
</script>

<template>
  <div class="connect-game">
    <!-- 一等奖背景板：回纹边饰 + 如意纹装饰（低透明度，不挡内容） -->
    <div class="connect-bg" aria-hidden="true">
      <svg class="huiwen-frame" viewBox="0 0 1808 918" preserveAspectRatio="none">
        <defs>
          <pattern id="connect-huiwen-pat" width="40" height="40" patternUnits="userSpaceOnUse">
            <path
              d="M3 3 H37 V37 H3 V11 H29 V29 H11 V19 H21"
              fill="none"
              stroke="currentColor"
              stroke-width="1.5"
              stroke-linecap="square"
            />
          </pattern>
        </defs>
        <rect
          x="12"
          y="12"
          width="1784"
          height="894"
          fill="none"
          stroke="url(#connect-huiwen-pat)"
          stroke-width="16"
          opacity="0.62"
        />
        <rect
          x="25"
          y="25"
          width="1758"
          height="868"
          fill="none"
          stroke="rgba(235,203,134,0.3)"
          stroke-width="1"
        />
      </svg>
      <svg width="0" height="0" style="position: absolute">
        <defs>
          <symbol id="connect-ruyi-head" viewBox="0 0 120 60">
            <g fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">
              <path d="M60 54 C50 42 30 40 22 28 C12 14 28 2 44 10 C50 0 70 0 76 10 C92 2 108 14 98 28 C90 40 70 42 60 54 Z" />
              <path d="M44 10 C33 12 29 24 40 30 C48 34 56 28 52 21 C50 17 44 18 44 22" />
              <path d="M76 10 C87 12 91 24 80 30 C72 34 64 28 68 21 C70 17 76 18 76 22" />
              <path d="M60 54 C60 42 60 34 60 27" stroke-width="2" />
              <path d="M42 47 C30 49 20 45 14 38" opacity="0.72" />
              <path d="M78 47 C90 49 100 45 106 38" opacity="0.72" />
            </g>
          </symbol>
        </defs>
      </svg>
      <div class="ruyi-band top">
        <svg v-for="n in 7" :key="'crt' + n"><use href="#connect-ruyi-head" /></svg>
      </div>
      <div class="ruyi-band bottom">
        <svg v-for="n in 7" :key="'crb' + n"><use href="#connect-ruyi-head" /></svg>
      </div>
      <div class="ruyi-watermark center"><svg><use href="#connect-ruyi-head" /></svg></div>
      <div class="ruyi-watermark left"><svg><use href="#connect-ruyi-head" /></svg></div>
      <div class="ruyi-watermark right"><svg><use href="#connect-ruyi-head" /></svg></div>
    </div>
    <div class="connect-bar">
      <span class="step" :class="{ on: !shuffled }">① 洗牌</span>
      <span class="step" :class="{ on: shuffled && !canOpen && !autoPending }">② 翻一人 · 连一人（前 3 位）</span>
      <span class="step" :class="{ on: autoPending !== null }">③ 第 4 位自动连成</span>
      <span class="step" :class="{ on: canOpen }">④ 刮奖开奖</span>
      <button
        class="undo-btn shuffle-btn"
        type="button"
        :disabled="!canShuffle"
        @click="doShuffle"
      >
        {{ shuffling ? '洗牌中…' : shuffled ? '重新洗牌' : '洗 牌' }}
      </button>
      <button class="undo-btn" type="button" :disabled="!canUndo" @click="undo">撤销连线</button>
    </div>

    <div ref="stageEl" class="connect-stage" :class="{ shuffling }">
      <TransitionGroup
        tag="div"
        name="shuffle"
        class="row top-row"
        :style="{ '--sp': shuffleSpeedTop + 'ms' }"
      >
        <div
          v-for="c in topCards"
          :key="c.id"
          :ref="topSetters[c.id]"
          :data-id="c.id"
          class="top-slot"
          :class="{
            selected: selection?.side === 'top' && selection.id === c.id,
            linked: isTopLinked(c.id),
            'auto-pending': autoPending?.top === c.id,
          }"
          @click="onTopClick(c.id)"
        >
          <div
            class="prize-card"
            :class="{
              'sheep-card': c.id === sheepCardId,
              'sheep-blank': c.id === sheepCardId && sheepStage !== null && sheepStage !== 'done',
              'sheep-landed': c.id === sheepCardId && sheepStage === 'done',
            }"
          >
            <template v-if="c.revealed || c.id !== autoTopId">
              <span class="card-tag">{{ prizeName }} · 奖品</span>
              <b class="prize-item">{{ c.item }}</b>
              <span v-if="subOf(c.item)" class="prize-sub">
                <b>{{ subOf(c.item)!.title }}</b>
                <em>{{ subOf(c.item)!.line }}</em>
              </span>
            </template>
            <div v-else class="prize-placeholder">刮开揭晓</div>
          </div>
          <canvas
            v-show="!c.revealed"
            class="foil"
            :class="{ locked: topLocked(c.id) }"
            @pointerdown.prevent="downFoil($event, c.id)"
            @pointermove.prevent="moveFoil($event, c.id)"
            @pointerup.prevent="upFoil($event, c.id)"
            @pointerleave="upFoil($event, c.id)"
          ></canvas>
          <span v-if="c.id === autoTopId && !firstThreeOpened && !c.revealed" class="final-tag">最后开</span>
          <span v-if="c.revealed" class="stamp">已刮开</span>
        </div>
      </TransitionGroup>

      <TransitionGroup
        tag="div"
        name="shuffle"
        class="row bottom-row"
        :style="{ '--sp': shuffleSpeedBottom + 'ms' }"
      >
        <div
          v-for="b in bottomCards"
          :key="b.id"
          :ref="bottomSetters[b.id]"
          :data-id="b.id"
          class="bottom-slot"
        >
          <div
            class="flip-card"
            :class="{
              flipped: b.revealed,
              selected: selection?.side === 'bottom' && selection.id === b.id,
              linked: isBottomLinked(b.id),
              'auto-pending': autoPending?.bottom === b.id,
            }"
            @click="clickBottom(b.id)"
          >
            <div class="flip-inner">
              <div class="flip-face flip-front">
                <svg class="flip-sheep" viewBox="0 0 100 100" aria-hidden="true">
                  <path d="M30 52C20 46 14 54 21 59" fill="none" stroke="#f3d79a" stroke-width="4" stroke-linecap="round" />
                  <path d="M70 52C80 46 86 54 79 59" fill="none" stroke="#f3d79a" stroke-width="4" stroke-linecap="round" />
                  <ellipse cx="21" cy="62" rx="9" ry="5" fill="#f3e2c4" stroke="#c9963c" stroke-width="2" transform="rotate(-28 21 62)" />
                  <ellipse cx="79" cy="62" rx="9" ry="5" fill="#f3e2c4" stroke="#c9963c" stroke-width="2" transform="rotate(28 79 62)" />
                  <circle cx="34" cy="52" r="12" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />
                  <circle cx="66" cy="52" r="12" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />
                  <circle cx="50" cy="45" r="14" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />
                  <ellipse cx="50" cy="64" rx="21" ry="18" fill="#fff6e6" stroke="#c9963c" stroke-width="2" />
                  <circle cx="41" cy="62" r="2.6" fill="#3a2412" />
                  <circle cx="59" cy="62" r="2.6" fill="#3a2412" />
                  <path d="M43 71q7 6 14 0" fill="none" stroke="#3a2412" stroke-width="2.2" stroke-linecap="round" />
                </svg>
                <span class="flip-word">翻</span>
                <small>{{ !shuffled ? '先洗牌' : '点击翻开' }}</small>
              </div>
              <div class="flip-face flip-back">
                <SheepIcon :avatar="avatarOf(b.winner)" :size="74" />
                <b>{{ b.winner.lotteryName }}</b>
                <span>{{ b.winner.nickname }}</span>
              </div>
            </div>
          </div>
        </div>
      </TransitionGroup>

      <svg class="lines" aria-hidden="true">
        <template v-for="(l, idx) in lineCoords" :key="idx">
          <path :d="curve(l)" class="line" :class="{ 'auto-line': l.auto }" pathLength="1" />
          <circle :cx="l.x1" :cy="l.y1" r="6" class="line-dot" />
          <circle :cx="l.x2" :cy="l.y2" r="6" class="line-dot" />
        </template>
      </svg>
    </div>

    <p class="connect-hint">{{ hint }}</p>
  
    <Teleport to="body">
      <div
        v-if="sheepCardId !== null"
        class="screen-sheep"
        :class="'stage-' + sheepStage"
        aria-hidden="true"
      >
        <div
          v-for="edge in (['bottom', 'right', 'top'] as const)"
          :key="edge"
          class="peeker"
          :class="'peeker-' + edge"
        >
          <svg class="peeker-svg" viewBox="0 0 140 120">
            <g class="peeker-head">
              <path d="M46 38 C32 18 14 25 22 40" fill="none" stroke="#e8c98e" stroke-width="8" stroke-linecap="round" />
              <path d="M94 38 C108 18 126 25 118 40" fill="none" stroke="#e8c98e" stroke-width="8" stroke-linecap="round" />
              <ellipse cx="34" cy="56" rx="12" ry="6.5" fill="#f6d7c2" stroke="#c9963c" stroke-width="2" transform="rotate(-24 34 56)" />
              <ellipse cx="106" cy="56" rx="12" ry="6.5" fill="#f6d7c2" stroke="#c9963c" stroke-width="2" transform="rotate(24 106 56)" />
              <ellipse cx="70" cy="62" rx="28" ry="26" fill="#fff8ec" stroke="#c9963c" stroke-width="2.4" />
              <g fill="#fbf1dc" stroke="#c9963c" stroke-width="2">
                <circle cx="52" cy="44" r="10" />
                <circle cx="70" cy="36" r="12" />
                <circle cx="88" cy="44" r="10" />
              </g>
              <circle cx="59" cy="62" r="5.4" fill="#3a2412" />
              <circle class="pupil" cx="59" cy="62" r="2.3" fill="#fff" />
              <circle cx="81" cy="62" r="5.4" fill="#3a2412" />
              <circle class="pupil" cx="81" cy="62" r="2.3" fill="#fff" />
              <path d="M52 53 q6 -4 12 0 M76 53 q6 -4 12 0" fill="none" stroke="#3a2412" stroke-width="1.8" stroke-linecap="round" />
              <ellipse cx="48" cy="72" rx="5" ry="2.8" fill="#f2a99a" opacity=".75" />
              <ellipse cx="92" cy="72" rx="5" ry="2.8" fill="#f2a99a" opacity=".75" />
              <path d="M64 75 q6 5 12 0" fill="none" stroke="#3a2412" stroke-width="2.2" stroke-linecap="round" />
            </g>
            <circle cx="38" cy="110" r="12" fill="#3a2412" />
            <circle cx="102" cy="110" r="12" fill="#3a2412" />
            <path d="M30 104 q8 -8 16 0 M94 104 q8 -8 16 0" fill="none" stroke="#6b4a30" stroke-width="2.2" stroke-linecap="round" />
          </svg>
        </div>

        <span
          v-if="sheepStage === 'fling'"
          ref="flingEl"
          class="fling-text"
          :style="{ fontSize: flingStyle.font + 'px', width: flingStyle.width + 'px' }"
        >
          {{ flingItem }}
        </span>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.connect-game {
  position: relative;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
}

.connect-bg {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
  color: #ffe2a6;
}

.connect-bg .huiwen-frame {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  color: rgba(255, 222, 156, 0.55);
  display: block;
}

.connect-bg .ruyi-band {
  position: absolute;
  left: 86px;
  right: 86px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  opacity: 0.5;
  color: #ffdf9e;
}

.connect-bg .ruyi-band.top {
  top: 18px;
}

.connect-bg .ruyi-band.bottom {
  bottom: 18px;
}

.connect-bg .ruyi-band svg {
  width: 78px;
  height: 39px;
  flex: none;
}

.connect-bg .ruyi-band svg:nth-child(2n) {
  width: 54px;
  height: 27px;
  opacity: 0.72;
}

.connect-bg .ruyi-watermark {
  position: absolute;
  color: #ffdca0;
  opacity: 0.075;
}

.connect-bg .ruyi-watermark svg {
  width: 100%;
  height: 100%;
  display: block;
}

.connect-bg .ruyi-watermark.center {
  left: 50%;
  top: 50%;
  width: 920px;
  height: 460px;
  transform: translate(-50%, -50%);
  opacity: 0.055;
}

.connect-bg .ruyi-watermark.left {
  left: -78px;
  top: 138px;
  width: 380px;
  height: 190px;
}

.connect-bg .ruyi-watermark.right {
  right: -78px;
  top: 138px;
  width: 380px;
  height: 190px;
}

.connect-bar,
.connect-stage,
.connect-hint {
  position: relative;
  z-index: 1;
}

.connect-bar {
  display: flex;
  align-items: center;
  gap: 18px;
  font-size: 15.6px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.step {
  opacity: 0.55;
}

.step.on {
  opacity: 1;
  color: var(--gold-2);
}

.undo-btn {
  padding: 6px 14px;
  border: 1px solid rgba(235, 203, 134, 0.6);
  background: rgba(66, 12, 10, 0.7);
  color: var(--gold-2);
  font-family: var(--serif);
  font-size: 16.8px;
  letter-spacing: 0.08em;
  cursor: pointer;
}

.undo-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.shuffle-btn:not(:disabled) {
  border-color: rgba(243, 215, 154, 0.95);
  background: rgba(120, 20, 16, 0.85);
  color: #fbf1dc;
}

.connect-stage {
  position: relative;
  width: 1228px;
  display: flex;
  flex-direction: column;
  gap: 60px;
}

.row {
  display: grid;
  grid-template-columns: repeat(4, 280px);
  gap: 36px;
  justify-content: center;
}

.shuffle-move {
  transition: transform var(--sp, 300ms) cubic-bezier(0.25, 0.8, 0.35, 1.1);
  z-index: 3;
}

.connect-stage.shuffling .prize-card,
.connect-stage.shuffling .top-slot .foil,
.connect-stage.shuffling .flip-card {
  animation: shuffle-wobble 0.52s ease-in-out infinite alternate;
}

@keyframes shuffle-wobble {
  from {
    transform: rotate(-2.4deg) translateY(0);
  }
  to {
    transform: rotate(2.4deg) translateY(-5px);
  }
}

.top-slot {
  position: relative;
  width: 280px;
  height: 180px;
  border-radius: 3px;
  cursor: pointer;
}

.top-slot.selected,
.top-slot.auto-pending {
  outline: 3px solid #f3d79a;
  outline-offset: 5px;
}

.top-slot.auto-pending {
  animation: auto-pulse 0.9s ease-in-out infinite;
}

@keyframes auto-pulse {
  50% {
    outline-color: rgba(243, 215, 154, 0.25);
  }
}

.top-slot.linked .prize-card {
  border-color: rgba(243, 215, 154, 0.95);
}

.prize-card {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 14px 16px;
  background: linear-gradient(170deg, #fbf3e2, #f1e3c8);
  border: 1px solid rgba(201, 150, 60, 0.85);
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.35);
  text-align: center;
}

.card-tag {
  font-size: 13.2px;
  letter-spacing: 0.22em;
  color: #8a5a1e;
}

.prize-item {
  font-family: var(--serif);
  font-size: 32.4px;
  line-height: 1.35;
  letter-spacing: 0.02em;
  color: var(--red);
}

.prize-sub {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  margin-top: -2px;
}

.prize-sub b {
  padding: 1px 12px;
  border: 1px solid rgba(201, 150, 60, 0.75);
  background: rgba(169, 118, 31, 0.12);
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: #8a2519;
  line-height: 1.5;
}

.prize-sub em {
  font-style: normal;
  font-size: 13.2px;
  letter-spacing: 0.08em;
  color: #8a5a1e;
}

.prize-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  box-sizing: border-box;
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.28em;
  color: rgba(138, 90, 30, 0.42);
}

/* ---------- 小羊甩字（最后一个开奖） ---------- */
.prize-card.sheep-card {
  overflow: hidden;
}

.prize-card.sheep-card.sheep-blank .prize-item {
  visibility: hidden;
}

.prize-card.sheep-card.sheep-landed .prize-item {
  animation: flung-land 0.42s cubic-bezier(0.22, 1.5, 0.36, 1);
}

@keyframes flung-land {
  0% {
    transform: scale(1.16) rotate(4deg);
  }
  55% {
    transform: scale(0.97) rotate(-1deg);
  }
  100% {
    transform: scale(1) rotate(0);
  }
}

/* 全屏叠加层：大屏三边探头 + 左方甩字 */
.screen-sheep {
  position: fixed;
  inset: 0;
  z-index: 17;
  overflow: hidden;
  pointer-events: none;
}

.peeker {
  display: none;
  position: absolute;
  width: 180px;
  height: 154px;
  filter: drop-shadow(0 10px 18px rgba(0, 0, 0, 0.45));
  will-change: transform;
}

.peeker-svg {
  display: block;
  width: 100%;
  height: 100%;
}

.peeker-head {
  transform-box: view-box;
  transform-origin: 70px 92px;
}

.peeker .pupil {
  transform-box: fill-box;
  transform-origin: center;
}

/* 大屏最下方探头 */
.peeker-bottom {
  left: 56%;
  bottom: 0;
  transform: translate(-50%, 100%);
}

/* 大屏最右方探头（头朝左探入画面） */
.peeker-right {
  right: 0;
  top: 44%;
  transform: translate(100%, -50%) rotate(-90deg);
}

/* 大屏最上方探头（头朝下探入画面） */
.peeker-top {
  left: 38%;
  top: 0;
  transform: translate(-50%, -100%) rotate(180deg);
}

.stage-peekBottom .peeker-bottom,
.stage-peekRight .peeker-right,
.stage-peekTop .peeker-top {
  display: block;
}

.stage-peekBottom .peeker-bottom {
  animation: peek-bottom 1.35s ease-in-out both;
}

.stage-peekRight .peeker-right {
  animation: peek-right 1.35s ease-in-out both;
}

.stage-peekTop .peeker-top {
  animation: peek-top 1.35s ease-in-out both;
}

.stage-peekBottom .peeker-head,
.stage-peekRight .peeker-head,
.stage-peekTop .peeker-head {
  animation: peeker-head-look 1.35s ease-in-out both;
}

.stage-peekBottom .pupil,
.stage-peekRight .pupil,
.stage-peekTop .pupil {
  animation: peeker-pupil-look 1.35s ease-in-out both;
}

@keyframes peek-bottom {
  0% {
    transform: translate(-50%, 100%);
  }
  16% {
    transform: translate(-50%, 46%);
  }
  28% {
    transform: translate(-50%, 50%);
  }
  40% {
    transform: translate(-50%, 43%);
  }
  54% {
    transform: translate(-50%, 50%);
  }
  68% {
    transform: translate(-50%, 43%);
  }
  80% {
    transform: translate(-50%, 47%);
  }
  100% {
    transform: translate(-50%, 100%);
  }
}

@keyframes peek-right {
  0% {
    transform: translate(100%, -50%) rotate(-90deg);
  }
  16% {
    transform: translate(52%, -50%) rotate(-90deg);
  }
  28% {
    transform: translate(56%, -50%) rotate(-90deg);
  }
  40% {
    transform: translate(49%, -50%) rotate(-90deg);
  }
  54% {
    transform: translate(56%, -50%) rotate(-90deg);
  }
  68% {
    transform: translate(49%, -50%) rotate(-90deg);
  }
  80% {
    transform: translate(53%, -50%) rotate(-90deg);
  }
  100% {
    transform: translate(100%, -50%) rotate(-90deg);
  }
}

@keyframes peek-top {
  0% {
    transform: translate(-50%, -100%) rotate(180deg);
  }
  16% {
    transform: translate(-50%, -46%) rotate(180deg);
  }
  28% {
    transform: translate(-50%, -50%) rotate(180deg);
  }
  40% {
    transform: translate(-50%, -43%) rotate(180deg);
  }
  54% {
    transform: translate(-50%, -50%) rotate(180deg);
  }
  68% {
    transform: translate(-50%, -43%) rotate(180deg);
  }
  80% {
    transform: translate(-50%, -47%) rotate(180deg);
  }
  100% {
    transform: translate(-50%, -100%) rotate(180deg);
  }
}

@keyframes peeker-head-look {
  0%,
  14% {
    transform: rotate(0deg);
  }
  28%,
  40% {
    transform: rotate(-6deg);
  }
  54%,
  68% {
    transform: rotate(6deg);
  }
  80% {
    transform: rotate(-3deg);
  }
  100% {
    transform: rotate(0deg);
  }
}

@keyframes peeker-pupil-look {
  0%,
  14% {
    transform: translate(0, 0);
  }
  28%,
  40% {
    transform: translate(-1.4px, 0.3px);
  }
  54%,
  68% {
    transform: translate(1.4px, 0.3px);
  }
  80% {
    transform: translate(-0.8px, 0.2px);
  }
  100% {
    transform: translate(0, 0);
  }
}

/* 从屏幕左方甩着旋转飞来的奖品名 */
.fling-text {
  position: absolute;
  left: 0;
  top: 0;
  font-family: var(--serif);
  font-size: 32.4px;
  font-weight: 700;
  line-height: 1.35;
  letter-spacing: 0.02em;
  color: var(--red);
  text-align: center;
  transform: translate(-999px, -999px);
  opacity: 0;
  will-change: transform, opacity;
  text-shadow: 0 2px 0 rgba(255, 244, 214, 0.95), 0 0 18px rgba(255, 214, 130, 0.7);
}

.foil {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
  cursor: crosshair;
  touch-action: none;
}

.foil.locked {
  pointer-events: none;
  cursor: not-allowed;
}

.final-tag {
  position: absolute;
  left: 50%;
  top: -14px;
  z-index: 4;
  padding: 2px 12px;
  transform: translateX(-50%);
  border: 1px solid rgba(235, 203, 134, 0.9);
  background: var(--red);
  color: var(--paper);
  font-family: var(--serif);
  font-size: 14.4px;
  letter-spacing: 0.14em;
  white-space: nowrap;
}

.stamp {
  position: absolute;
  right: 10px;
  top: 10px;
  padding: 3px 8px;
  background: var(--red);
  color: var(--paper);
  font-family: var(--serif);
  font-size: 13.2px;
  letter-spacing: 0.12em;
  transform: rotate(4deg);
}

.bottom-slot {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 210px;
}

.flip-card {
  width: 200px;
  height: 210px;
  perspective: 1000px;
  cursor: pointer;
  user-select: none;
}

.flip-card.selected .flip-front,
.flip-card.selected .flip-back,
.flip-card.auto-pending .flip-front {
  outline: 3px solid #f3d79a;
  outline-offset: 5px;
}

.flip-card.auto-pending .flip-front {
  animation: auto-pulse 0.9s ease-in-out infinite;
}

.flip-inner {
  position: relative;
  width: 100%;
  height: 100%;
  transform-style: preserve-3d;
  transition: transform 0.55s cubic-bezier(0.2, 0.9, 0.3, 1.1);
}

.flip-card.flipped .flip-inner {
  transform: rotateY(180deg);
}

.flip-face {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 1px solid rgba(201, 150, 60, 0.85);
  box-shadow: 0 16px 36px rgba(0, 0, 0, 0.35);
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
}

.flip-front {
  background:
    radial-gradient(circle at 50% 30%, rgba(243, 215, 154, 0.28), transparent 62%),
    linear-gradient(168deg, #b5241e, #6e110e 78%);
  color: var(--gold-2);
}

.flip-card.linked .flip-front {
  border-color: rgba(243, 215, 154, 0.95);
}

.flip-sheep {
  width: 62px;
  height: 62px;
}

.flip-word {
  font-family: var(--serif);
  font-size: 45.6px;
  font-weight: 900;
  line-height: 1;
  letter-spacing: 0.1em;
}

.flip-front small {
  font-size: 12px;
  letter-spacing: 0.14em;
  color: rgba(251, 241, 220, 0.75);
}

.flip-back {
  transform: rotateY(180deg);
  gap: 4px;
  padding: 10px;
  background: linear-gradient(170deg, #fbf3e2, #f1e3c8);
  color: var(--red);
  text-align: center;
}

.flip-back b {
  font-family: var(--serif);
  font-size: 38.4px;
  line-height: 1.1;
  letter-spacing: 0.06em;
}

.flip-back span {
  max-width: 170px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  letter-spacing: 0.06em;
  color: #8a5a1e;
}

.lines {
  position: absolute;
  inset: 0;
  z-index: 5;
  width: 100%;
  height: 100%;
  overflow: visible;
  pointer-events: none;
}

.line {
  fill: none;
  stroke: #f3d79a;
  stroke-width: 4;
  stroke-linecap: round;
  filter: drop-shadow(0 0 8px rgba(243, 215, 154, 0.85));
}

.line.auto-line {
  stroke-dasharray: 1;
  stroke-dashoffset: 0;
  animation: draw-line 0.95s cubic-bezier(0.2, 0.7, 0.3, 1) both;
}

@keyframes draw-line {
  from {
    stroke-dashoffset: 1;
  }
  to {
    stroke-dashoffset: 0;
  }
}

.line-dot {
  fill: #f3d79a;
}

.connect-hint {
  margin: 0;
  font-size: 15.6px;
  letter-spacing: 0.12em;
  color: var(--muted);
}
</style>
