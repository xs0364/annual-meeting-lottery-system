<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import SheepIcon from './SheepIcon.vue'
import type { Avatar, CheerMember, CheerMsg, LotteryParticipant, RaceRacer, ThirdRace } from '../lib/types'

const props = defineProps<{
  race: ThirdRace | null
  winners: LotteryParticipant[]
  done: boolean
  prizeCount: number
  avatars: Avatar[]
  cheer: CheerMsg | null
}>()

const emit = defineEmits<{
  (e: 'finished'): void
  (e: 'reveal', winner: LotteryParticipant): void
}>()

type Phase = 'intro' | 'countdown' | 'racing' | 'end' | 'announce' | 'finished'
type HostWho = 'host' | 'presenter'
type SpeechLine = { who: HostWho; text: string }

// ---------- 主持人台词（完整） ----------
const INTRO_LINES: SpeechLine[] = [
  { who: 'host', text: '各位同事，羊年大吉！我是今晚的主持人。' },
  { who: 'host', text: '今天和我一起主持的，是我们的赛事颁奖人——等下 22 位获奖名单就由颁奖嘉宾来为大家逐位揭晓！' },
  { who: 'presenter', text: '大家好，我是今晚的颁奖嘉宾！等会儿的获奖名单，由我来为大家揭晓，先祝各位小羊好运！' },
  { who: 'host', text: '接下来进行三等奖——小羊赛跑！所有已签到、还没中奖的同事，都会派上自己签到选的小羊，12 条跑道同时开跑！' },
  { who: 'host', text: '本场将决出 22 位三等奖得主：最先冲过终点的前 22 只小羊获奖！每只小羊的速度当场随机抽取，途中还会随机加速、减速波动，每场重新抽，谁也不占便宜——全靠运气！' },
  { who: 'host', text: '各就各位——预备——' },
]
const FAIR_LINE_TEXT = INTRO_LINES.find((l) => l.text.includes('谁也不占便宜'))?.text || ''
const COUNTDOWN = ['3', '2', '1', '跑！']
const HOST_CHEERS = [
  '小羊们，冲呀！',
  '加油加油，终点就在前面！',
  '看，有只小羊加速了！',
  '稳住节奏，别松劲！',
  '前 22 名就在眼前，冲！',
  '羊年行大运，咩咩咩冲鸭！',
]
const END_LINES: SpeechLine[] = [
  { who: 'host', text: '比赛结束！22 只小羊冲过终点，22 位三等奖得主全部产生！' },
  { who: 'host', text: '下面有请今晚的颁奖嘉宾，和我一起为大家公布获奖名单！' },
  { who: 'presenter', text: '大家好，我是今晚的颁奖嘉宾，由我逐位宣布三等奖获奖名单！' },
]
const HOST_INTERJECTS = ['恭喜！', '好运连连！', '继续继续！', '太棒了！']
const CLOSING_LINES: SpeechLine[] = [
  { who: 'presenter', text: '22 位三等奖得主已全部公布，恭喜各位！' },
  { who: 'host', text: '没中奖的同学也别灰心——公司还给大家准备了阳光普照的幸运奖，人人有份！我们下一个环节见！' },
]

const EAT_TALKS = ['这草真香！', '先吃两口再跑！', '比赛哪有草重要！', '哼哧哼哧…真好吃！', '别催，我在吃草！']
const GRASS_TALKS = ['这2027年的草好好吃呀！', '嗯～2027 年的草真香！', '这2027年的草好好吃呀！', '再吃一口，就一口！']
// 草坪：四条竖向滚动带（每条上面只有一个草丛上下滑动）+ 两丛固定草丛（小羊在这两处吃草）
const GRASS_BELTS = [
  { frac: 0.2, up: false, dur: 8.4, delay: 0 },
  { frac: 0.44, up: true, dur: 10.2, delay: -2.6 },
  { frac: 0.6, up: false, dur: 9.2, delay: -4.2 },
  { frac: 0.82, up: true, dur: 11, delay: -1.4 },
]
const FIXED_GRASS = [
  { frac: 0.34, lane: 2 },
  { frac: 0.68, lane: 8 },
]
// 四条竖向滚动草丛带也是吃草点（各安排 2~3 只小羊在带子旁吃草）
const ROLLING_GRASS_SPOTS = [
  { frac: GRASS_BELTS[0].frac, lane: 1, rolling: true },
  { frac: GRASS_BELTS[1].frac, lane: 4, rolling: true },
  { frac: GRASS_BELTS[2].frac, lane: 7, rolling: true },
  { frac: GRASS_BELTS[3].frac, lane: 10, rolling: true },
]
// 全部 6 个吃草点（2 处固定草丛 + 4 条滚动草丛带），按从左到右排列
const GRAZING_SPOTS = [
  ROLLING_GRASS_SPOTS[0],
  { ...FIXED_GRASS[0] },
  ROLLING_GRASS_SPOTS[1],
  ROLLING_GRASS_SPOTS[2],
  { ...FIXED_GRASS[1] },
  ROLLING_GRASS_SPOTS[3],
].sort((a, b) => a.frac - b.frac)
// 每场吃草小羊数量：12~15 只
const GRAZER_MIN = 12
const GRAZER_MAX = 15
const GRAZER_PER_SPOT_MAX = 4 // 与 EAT_SLOTS（草丛四个方向各 1 只）一致，保证每只羊都贴着草丛
// 第二条滚动草丛在 GRAZING_SPOTS（按 frac 从左到右排序）里的下标
const SECOND_BELT_SPOT = GRAZING_SPOTS.findIndex(
  (g) => (g as { rolling?: boolean }).rolling && Math.abs(g.frac - GRASS_BELTS[1].frac) < 1e-6,
)
// 吃草站位（羊脸中心相对草丛中心的偏移）：从草丛左 / 右 / 上 / 下四个方向贴上去，
// 羊和草坐标真实重合（不再离草很远“凭空吃草”），同一丛草最多 4 只，各占一个方向不重叠。
const EAT_SLOTS = [
  { ox: -34, oy: 0 }, // 左侧
  { ox: 34, oy: 0 }, // 右侧
  { ox: 0, oy: -28 }, // 上方
  { ox: 0, oy: 28 }, // 下方
]
// 滚动草丛滚到进度超过该值（快滑出赛道 / 淡出）就视为“草跑没了”，小羊停止吃草继续往前跑
const TUFT_GONE_PROGRESS = 0.96
// 第二条滚动草丛（GRASS_BELTS[1]，自下往上滚）至少安排 4 只小羊跟着吃
const SECOND_BELT_MIN_GRAZERS = 4
const ZONE_CHEERS = [
  '加油！冲呀！',
  '小羊快跑！',
  '冲向终点！',
  '羊年大吉！',
  '稳住，进前 22！',
  '咩咩咩加油！',
  '你是最棒的！',
  '别回头，往前冲！',
  '羊气冲天！',
  '快！快！快！',
  '祥羊献瑞！',
  '灵羊启运！',
  '羊年行大运！',
  '羊年快乐，咩咩咩！',
  '祝大家羊年事业有成！',
  '羊年步步高升！',
  '冲线啦，恭喜恭喜！',
  '小羊们太棒了！',
]
const RACER_TALKS = [
  '冲鸭！',
  '让一让！',
  '奖品我来啦！',
  '别挤别挤！',
  '稳住，我能进前 22！',
  '咩咩咩！',
  '超车咯！',
  '哎呀别撞我！',
  '我要进前 22！',
  '羊气冲天！',
  '看我的！',
  '腿都跑酸了！',
]
const LANES = 12

const phase = ref<Phase>('intro')
const speaker = ref<HostWho | null>(null)
const speechText = ref('')
const speechKey = ref(0)
const countdownText = ref('')
const announced = ref(0)
const announceToast = ref<{ name: string; item: string; avatarKey: string; key: number } | null>(null)
let announceToastSeq = 0
let announceToastTimer = 0
const crossed = ref(0) // 已冲过终点、进入 22 位榜单的人数（按冲线顺序动态填充）
const tripped = ref<Record<number, boolean>>({})
const racerBubbles = ref<Record<number, string>>({})
const memberBubbles = ref<Record<string, { id: number; text: string; self?: boolean }[]>>({})

const trackEl = ref<HTMLElement | null>(null)
const racerEls = new Map<number, HTMLElement>()
let bubbleSeq = 0
let speechTimer = 0
let rafId = 0
let disposed = false
let started = false
let emittedFinished = false
let raceOver = false // 比赛结束后 5 秒内结束啦啦队所有发言
const timers: number[] = []
const trackSize = { w: 1200, h: 460 }

type Grass = {
  id: number
  frac: number
  lane: number
  rolling?: boolean
  belt: number // 滚动草丛带下标；固定草丛为 -1
  x: number
  y: number
}
const grasses = ref<Grass[]>([])
// 固定草丛需要单独渲染（滚动草丛带自带滚动的草丛，只需把它当吃草点）
const fixedGrasses = computed(() => grasses.value.filter((g) => !g.rolling))
const belts = GRASS_BELTS
// 滚动草丛的 DOM 引用，用来读取它当前滚动到的真实 y 位置，让吃草小羊跟着动
const beltTuftEls = new Map<number, HTMLElement>()
let tuftAnimStart = 0
function setBeltTuftRef(beltIndex: number, el: unknown) {
  if (el instanceof HTMLElement) beltTuftEls.set(beltIndex, el)
  else beltTuftEls.delete(beltIndex)
}
/** 滚动草丛（.belt-tuft，高 27px）当前状态：顶部 y（相对赛道顶部）与沿滚动方向的进度 0→1 */
function rollingTuftState(beltIndex: number): { top: number; progress: number } | null {
  const b = belts[beltIndex]
  if (!b) return null
  const durMs = Math.max(100, b.dur * 1000)
  const el = beltTuftEls.get(beltIndex)
  let ct: number | null = null
  if (el && typeof el.getAnimations === 'function') {
    const anim = el.getAnimations()[0]
    if (anim && typeof anim.currentTime === 'number') ct = anim.currentTime
  }
  if (ct == null) ct = performance.now() - (tuftAnimStart || performance.now())
  // 负的 animation-delay 相当于动画已提前播放 |delay| 毫秒；up 的带子是 animation-direction: reverse
  let p = ((ct - b.delay * 1000) / durMs) % 1
  if (p < 0) p += 1
  if (b.up) p = 1 - p
  return { top: -32 + p * (trackSize.h + 32), progress: p }
}
/** 跟随滚动草丛的吃草目标 y：草丛中心与羊脸中心重合（按站位方向贴住草丛） */
function rollingGrazeY(g: Grass, v: Visual): number | null {
  if (!g.rolling || g.belt < 0) return null
  const st = rollingTuftState(g.belt)
  if (!st) return null
  const slot = EAT_SLOTS[v.eatSlot % EAT_SLOTS.length]
  // 草丛中心 = top + 13.5；羊脸中心 = dispY + 28.5；限制在赛道内不被裁切
  return Math.max(2, Math.min(trackSize.h - 48, st.top + 13.5 + slot.oy - 28.5 + v.eatJy))
}

type Visual = {
  progress: number
  dispX: number // 实际显示位置（px），所有位移都连续、限速
  dispY: number
  laneFrom: number
  laneTo: number
  laneStart: number
  laneDur: number
  nextLaneAt: number
  baseLane: number
  slotY: number
  bumpX: number
  bumpY: number
  bumpVX: number
  bumpVY: number
  bumpCooldown: number
  tripUntil: number
  nextTripAt: number
  nextTalkAt: number
  // 吃草节目效果
  eatGrass: number
  eatSlot: number
  eatJx: number
  eatJy: number
  lastTuftP: number
  eatLinger: boolean
  grazing: boolean
  hasEaten: boolean
  atGrass: boolean
  eatUntil: number
  nextGrassTalkAt: number
  catchingUp: boolean
  homing: boolean
}
const visuals = new Map<number, Visual>()

const racers = computed<RaceRacer[]>(() => props.race?.racers || [])
const zones = computed(() => props.race?.zones || [])
const hosts = computed(() => props.race?.hosts || {})
const total = computed(() => props.prizeCount)
const remaining = computed(() => Math.max(0, total.value - announced.value))
const announcedWinners = computed(() => props.winners.slice(0, announced.value))
// 冲线顺序即 props.winners 顺序（服务端按冲线时间排序）；已冲线的人进入榜单
const crossedWinners = computed(() => props.winners.slice(0, Math.min(crossed.value, props.winners.length)))

function avatarOf(key: string): Avatar | undefined {
  return props.avatars.find((a) => a.key === key)
}
function hostAvatar(who: HostWho): Avatar | undefined {
  return avatarOf(hosts.value[who]?.avatarKey || '')
}
function hostName(who: HostWho): string {
  return hosts.value[who]?.lotteryName || (who === 'host' ? 'HOST' : 'GUEST')
}

// ---------- 气泡 ----------
function showSpeech(who: HostWho, text: string, ms = 0) {
  window.clearTimeout(speechTimer)
  speaker.value = who
  speechText.value = text
  speechKey.value += 1
  const dur = ms || Math.min(7800, Math.max(3800, 3600 + text.length * 80))
  speechTimer = window.setTimeout(() => {
    if (speaker.value === who && speechText.value === text) {
      speaker.value = null
      speechText.value = ''
    }
  }, dur)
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

// 主持人气泡统一多停留 1.5 秒
function speechMs(text: string) {
  return Math.min(7800, Math.max(3800, 3600 + text.length * 80))
}

// ---------- 观赛区啦啦队气泡 ----------
function spawnMemberBubble(memberKey: string, text: string, self = false) {
  const id = ++bubbleSeq
  // 每只啦啦羊同一时间只冒一条气泡（新话直接顶替旧话，避免多条叠在一起看不清）
  memberBubbles.value = { ...memberBubbles.value, [memberKey]: [{ id, text, self }] }
  const t = window.setTimeout(() => {
    const cur = memberBubbles.value[memberKey]
    if (cur && cur[0] && cur[0].id === id) {
      const next = { ...memberBubbles.value }
      delete next[memberKey]
      memberBubbles.value = next
    }
  }, 2000)
  timers.push(t)
}

function autoCheerTick() {
  if (disposed || raceOver) return
  const zs = zones.value.filter((z) => z.members.length > 0)
  if (!zs.length) return
  const npc = zs.find((z) => z.key === 'npc')
  // NPC 区最活跃：约 40% 的气泡来自 NPC 区，其余真实名单观赛区（未签到 / 一等奖 / 二等奖）有成员时随机轮流
  const zone = npc && Math.random() < 0.4 ? npc : zs[Math.floor(Math.random() * zs.length)]
  const member = zone.members[Math.floor(Math.random() * zone.members.length)]
  const text = ZONE_CHEERS[Math.floor(Math.random() * ZONE_CHEERS.length)]
  spawnMemberBubble(member.memberKey, text)
}

// 每个观赛区最多展示 14 只（两排），超出部分不渲染，避免挤到赛道或屏幕外
function displayMembers(z: { members: CheerMember[] }) {
  const npc = z.members.filter((m) => m.npc)
  const real = z.members.filter((m) => !m.npc)
  if (npc.length) return [...real.slice(0, Math.max(0, 14 - npc.length)), ...npc].slice(0, 14)
  return real.slice(0, 14)
}

function findMemberByParticipant(pid: number | null | undefined): { zoneKey: string; member: CheerMember } | null {
  if (pid == null) return null
  for (const z of zones.value) {
    const member = z.members.find((m) => m.participantId === pid)
    if (member) return { zoneKey: z.key, member }
  }
  return null
}

watch(
  () => props.cheer,
  (c) => {
    if (!c || raceOver) return
    let found = findMemberByParticipant(c.participantId)
    if (!found && c.zone) {
      const z = zones.value.find((zz) => zz.key === c.zone)
      if (z && z.members.length) {
        const guess = z.members.find((m) => m.lotteryName === c.lotteryName) || z.members[0]
        found = { zoneKey: z.key, member: guess }
      }
    }
    if (found) spawnMemberBubble(found.member.memberKey, (c.text || '').slice(0, 24), true)
  },
)

// ---------- 参赛小羊：配速公式 + 乱窜 / 撞人 / 绊倒 ----------
function racePos(t: number, r: RaceRacer) {
  return (
    r.v *
    (t +
      (r.a / r.w1) * (Math.cos(r.p1) - Math.cos(r.w1 * t + r.p1)) +
      (r.b / r.w2) * (Math.cos(r.p2) - Math.cos(r.w2 * t + r.p2)))
  )
}

function setRacerRef(id: number, el: unknown) {
  if (el instanceof HTMLElement) racerEls.set(id, el)
  else racerEls.delete(id)
}

function measureTrack() {
  const el = trackEl.value
  if (!el) return
  trackSize.w = el.clientWidth || trackSize.w
  trackSize.h = el.clientHeight || trackSize.h
}

// 起跑线在赛道最左端（CSS .start-line left:96px，即 START_X + 羊身宽 84），小羊起跑前排在起跑线左侧
const START_X = 12
const END_PAD = 72

function spanX() {
  const endX = Math.max(START_X + 80, trackSize.w - END_PAD)
  return { startX: START_X, endX, span: endX - START_X }
}

function laneAt(v: Visual, t: number) {
  const p = Math.min(1, Math.max(0, (t - v.laneStart) / v.laneDur))
  const e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2
  return v.laneFrom + (v.laneTo - v.laneFrom) * e
}

function moveToward(cur: number, target: number, maxStep: number) {
  const d = target - cur
  if (Math.abs(d) <= maxStep) return target
  return cur + Math.sign(d) * maxStep
}

function startLaneHop(v: Visual, dir: number, t: number, dur: number) {
  const cur = laneAt(v, t)
  const to = Math.max(0, Math.min(LANES - 1, Math.round(cur) + dir))
  if (Math.abs(to - cur) < 0.05) return
  v.laneFrom = cur
  v.laneTo = to
  v.laneStart = t
  v.laneDur = dur
}

function placeRacer(r: RaceRacer) {
  const el = racerEls.get(r.id)
  const v = visuals.get(r.id)
  if (!el || !v) return
  el.style.transform = `translate3d(${(v.dispX + v.bumpX).toFixed(1)}px, ${(v.dispY + v.bumpY).toFixed(1)}px, 0)`
  el.classList.toggle('grazing', v.grazing && v.atGrass)
}

function grassPos(g: Grass) {
  const { startX, span } = spanX()
  const laneH = trackSize.h / LANES
  // 草丛中心对齐所在列的 x（与滚动带同一条竖线）
  return { x: startX + span * g.frac - 27, y: g.lane * laneH + (laneH - 46) / 2 - 6 }
}

function layoutAll() {
  measureTrack()
  for (const g of grasses.value) {
    const p = grassPos(g)
    g.x = p.x
    g.y = p.y
  }
  const laneH = trackSize.h / LANES
  if (phase.value === 'intro' && !started) {
    // 发令前全员站在同一条起跑线上
    for (const r of racers.value) {
      const v = visuals.get(r.id)
      if (!v) continue
      v.dispX = START_X
      v.dispY = v.baseLane * laneH + (laneH - 46) / 2 + v.slotY
    }
  }
  for (const r of racers.value) placeRacer(r)
}

function setRacerBubble(id: number, text: string, ms = 1300) {
  racerBubbles.value = { ...racerBubbles.value, [id]: text }
  const t = window.setTimeout(() => {
    if (racerBubbles.value[id] === text) {
      const n = { ...racerBubbles.value }
      delete n[id]
      racerBubbles.value = n
    }
  }, ms)
  timers.push(t)
}

function initVisuals() {
  visuals.clear()
  // 6 个吃草点：两丛固定草丛 + 四条滚动草丛带
  const gs: Grass[] = GRAZING_SPOTS.map((g, id) => ({
    id,
    frac: g.frac,
    lane: g.lane,
    rolling: !!(g as { rolling?: boolean }).rolling,
    belt: (g as { rolling?: boolean }).rolling
      ? GRASS_BELTS.findIndex((b) => Math.abs(b.frac - g.frac) < 1e-6)
      : -1,
    x: 0,
    y: 0,
  }))
  grasses.value = gs
  const list = racers.value
  const endT = props.race?.endTime ?? 20
  // 吃草演员只从无缘前 22 名的落后小羊里挑：不影响冲线/榜单，也不用超速追回
  const pool = list.filter((r) => r.finishTime > endT + 0.3).sort(() => Math.random() - 0.5)
  const grazers = new Map<number, { grass: number; slot: number; linger: boolean }>()
  // 每场随机 12~15 只吃草小羊（落后小羊不够时按实际数量），随机分配到 6 个吃草点（2 固定 + 4 滚动），
  // 其中第二条滚动草丛保底 4 只跟着草丛来回滚动吃草；全部一直吃到比赛结束。
  const spotUsed: number[] = gs.map(() => 0)
  // 每个吃草点的站位顺序随机打乱：同一丛草旁的几只羊随机占不同远/近、上/下位置
  const slotQueues: number[][] = gs.map(() => {
    const arr = EAT_SLOTS.map((_, i) => i)
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[arr[i], arr[j]] = [arr[j], arr[i]]
    }
    return arr
  })
  const takeSlot = (gi: number) => slotQueues[gi].pop() ?? 0
  const targetCount = Math.min(
    pool.length,
    GRAZER_MIN + Math.floor(Math.random() * (GRAZER_MAX - GRAZER_MIN + 1)),
  )
  // 1) 先把第二条滚动草丛的名额凑够（至少 4 只，能在这只羊冲线前赶到才安排）
  if (SECOND_BELT_SPOT >= 0) {
    const forced = Math.min(SECOND_BELT_MIN_GRAZERS, GRAZER_PER_SPOT_MAX)
    for (const r of pool) {
      if (spotUsed[SECOND_BELT_SPOT] >= forced || grazers.size >= targetCount) break
      if (gs[SECOND_BELT_SPOT].frac * r.finishTime + 5 < endT) {
        grazers.set(r.id, {
          grass: SECOND_BELT_SPOT,
          slot: takeSlot(SECOND_BELT_SPOT),
          linger: true,
        })
        spotUsed[SECOND_BELT_SPOT] += 1
      }
    }
  }
  // 2) 其余名额随机均衡分配到各个吃草点（优先选当前羊最少的草丛，再在并列里随机）
  for (const r of pool) {
    if (grazers.size >= targetCount) break
    if (grazers.has(r.id)) continue
    const cands = gs
      .map((g, gi) => ({ g, gi }))
      .filter(({ g, gi }) => spotUsed[gi] < GRAZER_PER_SPOT_MAX && g.frac * r.finishTime + 5 < endT)
    if (!cands.length) continue
    const minUsed = Math.min(...cands.map((c) => spotUsed[c.gi]))
    const best = cands.filter((c) => spotUsed[c.gi] === minUsed)
    const chosen = best[Math.floor(Math.random() * best.length)]
    grazers.set(r.id, { grass: chosen.gi, slot: takeSlot(chosen.gi), linger: true })
    spotUsed[chosen.gi] += 1
  }
  const laneTotals: number[] = Array(LANES).fill(0)
  racers.value.forEach((_, i) => {
    laneTotals[i % LANES] += 1
  })
  const laneCount: number[] = Array(LANES).fill(0)
  const laneH0 = trackSize.h / LANES
  racers.value.forEach((r, i) => {
    const base = i % LANES
    const ord = laneCount[base]++
    const g = grazers.get(r.id)
    visuals.set(r.id, {
      progress: 0,
      dispX: START_X,
      dispY: base * laneH0 + (laneH0 - 46) / 2,
      laneFrom: base,
      laneTo: base,
      laneStart: 0,
      laneDur: 1,
      nextLaneAt: 0.8 + Math.random() * 2.6,
      baseLane: base,
      // 同一跑道的羊在起跑线后紧贴排列：上下错位很小，保证整排都收在本条跑道内、不串到邻道
      slotY: (ord - (laneTotals[base] - 1) / 2) * 1.4,
      bumpX: 0,
      bumpY: 0,
      bumpVX: 0,
      bumpVY: 0,
      bumpCooldown: 0,
      tripUntil: 0,
      nextTripAt: 4 + Math.random() * 10,
      nextTalkAt: 3.0 + Math.random() * 4.0,
      eatGrass: g ? g.grass : -1,
      eatSlot: g ? g.slot : 0,
      // 每只吃草羊再带一点很小的随机偏移（保持羊脸仍压在草丛范围内）
      eatJx: g ? Math.random() * 8 - 4 : 0,
      eatJy: g ? Math.random() * 6 - 3 : 0,
      lastTuftP: -1,
      eatLinger: g ? g.linger : false,
      grazing: false,
      hasEaten: false,
      atGrass: false,
      eatUntil: 0,
      nextGrassTalkAt: 0,
      catchingUp: false,
      homing: false,
    })
  })
}

function setTripped(id: number, on: boolean) {
  const next = { ...tripped.value }
  if (on) next[id] = true
  else delete next[id]
  tripped.value = next
}

function updateRacers(t: number, dt: number) {
  const list = racers.value
  const racing = phase.value === 'racing'
  const { startX, span } = spanX()
  const laneH = trackSize.h / LANES
  for (const r of list) {
    const v = visuals.get(r.id)
    if (!v) continue
    const clampedT = Math.min(t, r.finishTime)
    v.progress = Math.min(1, Math.max(0, racePos(clampedT, r)))
    if (!racing) {
      v.bumpX = 0
      v.bumpY = 0
      v.bumpVX = 0
      v.bumpVY = 0
      continue
    }
    const baseX = startX + span * v.progress
    // 当前解析速度（px/s，差分估算），用于给所有位移限速
    const eps = 0.06
    const t2 = Math.min(r.finishTime, clampedT + eps)
    const baseSpeed =
      t2 > clampedT ? (span * Math.max(0, racePos(t2, r) - racePos(clampedT, r))) / (t2 - clampedT) : 0
    const g = v.eatGrass >= 0 ? grasses.value[v.eatGrass] : undefined

    // 1) 到达固定草丛旁 → 停下来吃草
    if (!v.hasEaten && g && v.dispX + 46 >= g.x - 8) {
      v.hasEaten = true
      v.grazing = true
      v.atGrass = false
      v.catchingUp = false
      v.homing = false
      v.laneFrom = g.lane
      v.laneTo = g.lane
      v.laneStart = t
      v.laneDur = 1
      v.eatUntil = v.eatLinger ? Number.POSITIVE_INFINITY : 0 // 走到草丛站定后才开始计时
      v.nextGrassTalkAt = t + 0.2
    }

    // 跟随滚动草丛的羊：草滚走（滑出赛道/换下一轮从起点出现）后就停止吃草、接着往前跑，
    // 不会追到草丛重新出现的位置继续吃
    if (v.grazing && g?.rolling && g.belt >= 0) {
      const st = rollingTuftState(g.belt)
      const wrapped = st != null && v.lastTuftP >= 0 && st.progress < v.lastTuftP - 0.5
      if (!st || st.progress >= TUFT_GONE_PROGRESS || wrapped) {
        v.grazing = false
        v.atGrass = false
        v.catchingUp = true
        v.nextLaneAt = t + 0.4 + Math.random() * 0.8
      } else {
        v.lastTuftP = st.progress
      }
    }

    if (v.grazing && g) {
      const slot = EAT_SLOTS[v.eatSlot % EAT_SLOTS.length]
      // 羊脸中心对准草丛中心：水平方向 g.x + 27（草丛中心）- 42（羊宽一半）+ 站位偏移
      const tx = g.x - 15 + slot.ox + v.eatJx
      // 滚动草丛上的羊：目标 y 跟着正在滚动的草丛实时移动；固定草丛用固定站位
      const ty = rollingGrazeY(g, v) ?? g.y + 18 + slot.oy - 28.5 + v.eatJy
      // 以常规奔跑速度走到草丛站位，不闪现、不超速
      const walk = Math.max(42, Math.min(96, baseSpeed || 46))
      v.dispX = moveToward(v.dispX, tx, walk * dt)
      // 跟随滚动草丛上下移动（220px/s 足以贴住草丛滚动速度，草丛回到起点时也能较快追上）
      v.dispY = moveToward(v.dispY, ty, (g.rolling ? 220 : 74) * dt)
      const near = Math.abs(v.dispX - tx) < 1.5 && Math.abs(v.dispY - ty) < 1.5
      if (near && !v.atGrass) {
        v.atGrass = true
        if (!v.eatLinger) v.eatUntil = t + 2.6 + Math.random() * 2.2
      }
      if (v.atGrass && t > v.nextGrassTalkAt) {
        // 吃草小羊变多（12~15 只）后适当拉长每只的说话间隔，避免气泡刷屏
        v.nextGrassTalkAt = t + 3.2 + Math.random() * 3.6
        setRacerBubble(r.id, EAT_TALKS[Math.floor(Math.random() * EAT_TALKS.length)], 1400)
      }
      if (v.atGrass && !v.eatLinger && t >= v.eatUntil) {
        v.grazing = false // 吃完赶紧追上去
        v.atGrass = false
        v.catchingUp = true
        v.nextLaneAt = t + 0.8 + Math.random() * 1.2
      }
    } else if (v.catchingUp) {
      // 吃完追赶：只比正常奔跑稍快一点，平滑跑回自己的位置
      const dx = baseX - v.dispX
      const cap = Math.max(54, baseSpeed * 1.42 + 8)
      const step = cap * dt
      if (Math.abs(dx) <= step + 0.4) {
        v.dispX = baseX
        v.catchingUp = false
      } else {
        v.dispX += Math.sign(dx) * step
      }
    } else {
      v.dispX = baseX
    }

    // 2) 变道：一次只挪相邻一条跑道，0.78~1.18 秒缓入缓出滑过去（速度正常、不闪现）
    if (!v.grazing) {
      const hopDone = t >= v.laneStart + v.laneDur
      // 指定了吃草目标的羊，提前逐道向草丛所在跑道靠拢
      if (g && !v.hasEaten) {
        const needLanes = Math.abs(v.laneTo - g.lane)
        const distLeft = Math.max(0, g.x - (v.dispX + 46))
        const eta = distLeft / Math.max(12, baseSpeed)
        if (!v.homing && needLanes > 0 && eta <= needLanes * 1.05 + 1.2) v.homing = true
      }
      if (hopDone && t >= v.nextLaneAt && v.progress < 0.96) {
        if (v.homing && g) {
          if (v.laneTo !== g.lane) {
            startLaneHop(v, Math.sign(g.lane - v.laneTo), t, 0.78 + Math.random() * 0.3)
            v.nextLaneAt = t + v.laneDur + 0.04
          } else {
            v.homing = false
            v.nextLaneAt = t + 0.8 + Math.random() * 1.8
          }
        } else {
          let dir = Math.random() < 0.5 ? -1 : 1
          if (v.laneTo + dir < 0 || v.laneTo + dir > LANES - 1) dir = -dir
          if (v.laneTo + dir >= 0 && v.laneTo + dir <= LANES - 1) {
            startLaneHop(v, dir, t, 0.78 + Math.random() * 0.4)
          }
          v.nextLaneAt = t + 1.0 + Math.random() * 2.4
        }
      }
      const laneY = laneAt(v, t) * laneH + (laneH - 46) / 2 + v.slotY
      if (v.catchingUp) {
        v.dispY = moveToward(v.dispY, laneY, 84 * dt)
      } else if (Math.abs(v.dispY - laneY) > 2) {
        v.dispY = moveToward(v.dispY, laneY, 96 * dt)
      } else {
        v.dispY = laneY
      }
    }

    // 3) 绊倒再爬起（吃草时不绊倒）
    if (!v.grazing && t > v.nextTripAt && t > v.tripUntil && v.progress > 0.03 && v.progress < 0.92) {
      v.tripUntil = t + 0.85
      v.nextTripAt = t + 6 + Math.random() * 10
      setTripped(r.id, true)
      setRacerBubble(r.id, '哎哟！', 800)
      const id = r.id
      const tt = window.setTimeout(() => setTripped(id, false), 850)
      timers.push(tt)
    }

    // 4) 撞人：弹簧冲量把位置连续弹开再归位（位置不跳变）
    v.bumpVX += (-64 * v.bumpX - 9 * v.bumpVX) * dt
    v.bumpVY += (-64 * v.bumpY - 9 * v.bumpVY) * dt
    v.bumpX += v.bumpVX * dt
    v.bumpY += v.bumpVY * dt

    // 5) 选手时不时冒气泡说话（吃草时由吃草台词接管）
    if (!v.grazing && t > v.nextTalkAt && !tripped.value[r.id] && v.progress < 0.96) {
      v.nextTalkAt = t + 2.4 + Math.random() * 4.0
      setRacerBubble(r.id, RACER_TALKS[Math.floor(Math.random() * RACER_TALKS.length)], 1400)
    }
  }
  if (racing) {
    for (let i = 0; i < list.length; i++) {
      const a = list[i]
      const va = visuals.get(a.id)!
      if (va.grazing || t < va.bumpCooldown || va.progress >= 0.97 || va.progress < 0.02) continue
      for (let j = i + 1; j < list.length; j++) {
        const b = list[j]
        const vb = visuals.get(b.id)!
        if (vb.grazing || t < vb.bumpCooldown || vb.progress >= 0.97 || vb.progress < 0.02) continue
        const la = laneAt(va, t)
        const lb = laneAt(vb, t)
        if (Math.abs(va.progress - vb.progress) < 0.011 && Math.abs(la - lb) < 0.3) {
          // 冲量弹开：先给速度，再由弹簧带回，位置连续不瞬移
          va.bumpVX -= 95 + Math.random() * 35
          vb.bumpVX += 75 + Math.random() * 35
          va.bumpVY += (Math.random() - 0.5) * 80
          vb.bumpVY += (Math.random() - 0.5) * 80
          va.bumpCooldown = t + 1.3
          vb.bumpCooldown = t + 1.3
          // 被撞后顺势往邻道让一让（同样是缓动变道）
          const dirA = lb >= la ? -1 : 1
          startLaneHop(va, dirA, t, 0.88 + Math.random() * 0.3)
          startLaneHop(vb, -dirA, t, 0.88 + Math.random() * 0.3)
          va.nextLaneAt = t + 1.4 + Math.random() * 0.6
          vb.nextLaneAt = t + 1.4 + Math.random() * 0.6
          setRacerBubble(a.id, '砰！', 600)
          setRacerBubble(b.id, '砰！', 600)
        }
      }
    }
  }
  for (const r of list) placeRacer(r)
}

// ---------- 自动流程 ----------
let raceT = 0
let lastTs = 0
let cheerStep = 0
let cheerAt: number[] = []

function startRace() {
  raceOver = false
  phase.value = 'racing'
  raceT = 0
  lastTs = performance.now()
  cheerStep = 0
  const endT = props.race?.endTime || 20
  cheerAt = [endT * 0.24, endT * 0.5, endT * 0.76]
  rafId = requestAnimationFrame(raceFrame)
}

function raceFrame(now: number) {
  if (disposed || phase.value !== 'racing') return
  const dt = Math.min(0.05, (now - lastTs) / 1000 || 0.016)
  lastTs = now
  raceT += dt
  updateRacers(raceT, dt)
  // 动态榜单：每有一只小羊冲过终点就按顺序填入 22 位榜单
  let c = 0
  for (const r of racers.value) {
    if (r.finishTime <= raceT) c++
    else break
  }
  crossed.value = Math.min(total.value, c)
  if (cheerStep < cheerAt.length && raceT >= cheerAt[cheerStep]) {
    showSpeech('host', HOST_CHEERS[cheerStep % HOST_CHEERS.length], 5600)
    cheerStep += 1
  }
  const endT = props.race?.endTime ?? 20
  if (raceT >= endT) {
    endRace()
    return
  }
  rafId = requestAnimationFrame(raceFrame)
}

async function playIntro() {
  phase.value = 'intro'
  for (const line of INTRO_LINES) {
    if (disposed) return
    const dur = speechMs(line.text)
    // 气泡显示时长比换句等待略长，下一句直接原地替换，避免中间消失导致闪屏
    showSpeech(line.who, line.text, dur + 700)
    await sleep(dur)
  }
  if (disposed) return
  clearSpeech()
  phase.value = 'countdown'
  for (const c of COUNTDOWN) {
    if (disposed) return
    countdownText.value = c
    await sleep(c === '跑！' ? 520 : 760)
  }
  if (disposed) return
  countdownText.value = ''
  startRace()
}

async function playEnd() {
  phase.value = 'end'
  for (const line of END_LINES) {
    if (disposed) return
    const dur = speechMs(line.text)
    showSpeech(line.who, line.text, dur + 700)
    await sleep(dur)
  }
  if (disposed) return
  clearSpeech()
  phase.value = 'announce'
  await playAnnounce()
}

/** 每公布一位三等奖得主：屏幕正中弹出「恭喜 XXX 中了 <奖品名>」，随后向正上方漂浮淡出（2.5 秒） */
function showAnnounceToast(w: LotteryParticipant) {
  if (disposed) return
  announceToastSeq += 1
  const key = announceToastSeq
  announceToast.value = {
    name: w.lotteryName,
    item: w.item || '',
    avatarKey: w.avatarKey,
    key,
  }
  window.clearTimeout(announceToastTimer)
  announceToastTimer = window.setTimeout(() => {
    if (announceToast.value?.key === key) announceToast.value = null
  }, 2500)
}

function clearAnnounceToast() {
  window.clearTimeout(announceToastTimer)
  announceToast.value = null
}

async function playAnnounce() {
  const ws = props.winners
  for (let i = 0; i < ws.length; i++) {
    if (disposed) return
    const w = ws[i]
    const text = `第 ${i + 1} 位——${w.lotteryName}！恭喜获得 ${w.item || ''}！`
    const dur = speechMs(text)
    showSpeech('presenter', text, dur + 700)
    await sleep(dur)
    announced.value = i + 1
    showAnnounceToast(w)
    // 颁奖嘉宾念到这位中奖人、大屏榜单点亮公布：通知后端只给本人手机推全屏中奖页
    emit('reveal', w)
    if ((i + 1) % 4 === 0 && i < ws.length - 1) {
      const cheer = HOST_INTERJECTS[(Math.floor((i + 1) / 4) - 1) % HOST_INTERJECTS.length]
      showSpeech('host', cheer, 4400)
      await sleep(3600)
    }
  }
  for (const line of CLOSING_LINES) {
    if (disposed) return
    const dur = speechMs(line.text)
    showSpeech(line.who, line.text, dur + 700)
    await sleep(dur)
  }
  if (disposed) return
  clearSpeech()
  phase.value = 'finished'
  if (!emittedFinished && !props.done) {
    emittedFinished = true
    emit('finished')
  }
}

function endRace() {
  cancelAnimationFrame(rafId)
  raceOver = true
  // 观赛区啦啦队立即停止生成新气泡（已冒出的气泡在 2 秒内自然消失，保证 5 秒内全部结束发言）
  window.clearInterval(cheerTimer)
  const endT = props.race?.endTime ?? raceT
  raceT = endT
  updateRacers(endT, 0.016)
  // 比赛结束后滚动草丛仍在滚动：让跟着滚动草丛吃草的小羊继续同步上下移动
  startPostRaceFollow()
  crossed.value = props.winners.length
  racerBubbles.value = {}
  tripped.value = {}
  // 比赛结束后，还在草丛里吃草的羊最多再说三句，说完就闭嘴
  grassTalkLeft.clear()
  for (const r of racers.value) {
    const v = visuals.get(r.id)
    if (v && v.grazing && v.atGrass) grassTalkLeft.set(r.id, 3)
  }
  window.clearInterval(grassTalkTimer)
  grassTalkTimer = window.setInterval(grassTalkTick, 1150)
  window.setTimeout(grassTalkTick, 300)
  clearSpeech()
  void playEnd()
}

let followRaf = 0
let followLast = 0
/** 赛后轻量循环：只更新“跟着滚动草丛”吃草的小羊，其它比赛逻辑照常停止 */
function startPostRaceFollow() {
  if (followRaf) return
  followLast = performance.now()
  const step = (now: number) => {
    followRaf = 0
    if (disposed) return
    const dt = Math.min(0.05, (now - followLast) / 1000 || 0.016)
    followLast = now
    let any = false
    for (const r of racers.value) {
      const v = visuals.get(r.id)
      if (!v || !v.grazing) continue
      const g = v.eatGrass >= 0 ? grasses.value[v.eatGrass] : undefined
      if (!g || !g.rolling || g.belt < 0) continue
      const st = rollingTuftState(g.belt)
      const wrapped = st != null && v.lastTuftP >= 0 && st.progress < v.lastTuftP - 0.5
      if (!st || st.progress >= TUFT_GONE_PROGRESS || wrapped) {
        // 草滚走了：停止吃草，留在原地不再追着新草丛跑
        v.grazing = false
        v.atGrass = false
        placeRacer(r)
        continue
      }
      v.lastTuftP = st.progress
      const ty = rollingGrazeY(g, v)
      if (ty == null) continue
      v.dispY = moveToward(v.dispY, ty, 220 * dt)
      placeRacer(r)
      any = true
    }
    if (any && !disposed) followRaf = requestAnimationFrame(step)
  }
  followRaf = requestAnimationFrame(step)
}

function startShow() {
  if (started || disposed || props.done) return
  if (!props.race) return
  started = true
  nextTick(() => {
    layoutAll()
    void playIntro()
  })
}

let cheerTimer = 0
let grassTalkTimer = 0
let grassTalkSeq = 0
let resizeObs: ResizeObserver | null = null
const grassTalkLeft = new Map<number, number>()

function grassTalkTick() {
  const eaters = racers.value.filter((r) => {
    const v = visuals.get(r.id)
    return v && v.grazing && v.atGrass
  })
  if (!eaters.length) return
  grassTalkSeq += 1
  // 赛后每只还在吃草的羊最多再冒三句「这2027年的草好好吃呀！」，三句之后闭嘴不再发言
  eaters.forEach((r, i) => {
    const left = grassTalkLeft.get(r.id) ?? 3
    if (left <= 0) return
    grassTalkLeft.set(r.id, left - 1)
    const text = GRASS_TALKS[(grassTalkSeq + i) % GRASS_TALKS.length]
    setRacerBubble(r.id, text, 2150)
  })
  if (eaters.every((r) => (grassTalkLeft.get(r.id) ?? 0) <= 0)) {
    window.clearInterval(grassTalkTimer)
    grassTalkTimer = 0
  }
}

onMounted(() => {
  nextTick(() => {
    tuftAnimStart = performance.now()
    initVisuals()
    layoutAll()
    startShow()
  })
  cheerTimer = window.setInterval(autoCheerTick, 280)
  const el = trackEl.value
  if (el && typeof ResizeObserver !== 'undefined') {
    resizeObs = new ResizeObserver(() => layoutAll())
    resizeObs.observe(el)
  }
})

watch(
  () => props.race,
  () => {
    nextTick(() => {
      if (!visuals.size) initVisuals()
      layoutAll()
      startShow()
    })
  },
)

watch(
  () => props.done,
  (d) => {
    if (!d) return
    disposed = true
    cancelAnimationFrame(rafId)
    cancelAnimationFrame(followRaf)
    followRaf = 0
    window.clearInterval(cheerTimer)
    for (const t of timers) window.clearTimeout(t)
    memberBubbles.value = {}
    clearSpeech()
    clearAnnounceToast()
    countdownText.value = ''
    announced.value = props.winners.length
    crossed.value = props.winners.length
    phase.value = 'finished'
  },
)

onBeforeUnmount(() => {
  disposed = true
  cancelAnimationFrame(rafId)
  cancelAnimationFrame(followRaf)
  followRaf = 0
  window.clearInterval(cheerTimer)
  window.clearInterval(grassTalkTimer)
  window.clearTimeout(speechTimer)
  window.clearTimeout(announceToastTimer)
  for (const t of timers) window.clearTimeout(t)
  resizeObs?.disconnect()
})
</script>

<template>
  <div class="race-game" :data-phase="phase">
    <!-- 主持人 + 小字声明 -->
    <div class="race-top">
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
          <p v-if="speechText === FAIR_LINE_TEXT && FAIR_LINE_TEXT" class="fair-line">
            每只小羊的<span class="fair-hl">速度当场随机抽取</span>，途中还会<span class="fair-hl">随机加速、减速波动</span>，每场重新抽，谁也不占便宜——<span class="fair-hl">全靠运气</span>！
          </p>
          <p v-else>{{ speechText }}</p>
        </div>
      </div>
      <p class="disclaimer">仅为特效展示，概率一样，全靠运气中奖</p>
    </div>

    <div class="race-main">
      <!-- 12 条跑道 -->
      <div class="track-wrap">
        <div ref="trackEl" class="track">
          <div class="lanes">
            <div v-for="n in 12" :key="n" class="lane">
              <span>{{ n }}</span>
            </div>
          </div>
          <!-- 统一起跑线：所有小羊都从这条线上出发 -->
          <div class="start-line" aria-hidden="true"></div>
          <!-- 草坪：四列竖向滚动带，每条带子上只有一个草丛上下滑动 -->
          <div class="grass-belts" aria-hidden="true">
            <div
              v-for="(b, i) in belts"
              :key="i"
              class="grass-belt"
              :class="{ up: b.up }"
              :style="{ left: b.frac * 100 + '%' }"
            >
              <div class="belt-track"></div>
              <div
                class="belt-tuft"
                :ref="(el) => setBeltTuftRef(i, el)"
                :style="{ animationDuration: b.dur + 's', animationDelay: b.delay + 's' }"
              >
                <svg viewBox="0 0 60 40">
                  <ellipse cx="30" cy="35" rx="22" ry="4" fill="rgba(20,40,10,.35)" />
                  <g fill="none" stroke-linecap="round">
                    <path d="M16 34 C14 24 10 18 6 14" stroke="#3f8f3a" stroke-width="4.4" />
                    <path d="M23 34 C23 22 21 14 19 8" stroke="#57a84b" stroke-width="4.4" />
                    <path d="M30 34 C30 20 31 12 33 4" stroke="#6cc35c" stroke-width="4.4" />
                    <path d="M37 34 C39 22 41 14 45 8" stroke="#57a84b" stroke-width="4.4" />
                    <path d="M44 34 C47 24 51 18 56 14" stroke="#3f8f3a" stroke-width="4.4" />
                  </g>
                  <circle cx="19" cy="11" r="3" fill="#ffd75e" />
                </svg>
              </div>
            </div>
          </div>
          <!-- 两丛固定草丛：小羊在这里停下吃草 -->
          <div class="grasses">
            <div
              v-for="g in fixedGrasses"
              :key="g.id"
              class="grass-patch"
              :style="{ transform: `translate3d(${g.x}px, ${g.y}px, 0)` }"
            >
              <svg viewBox="0 0 60 40" aria-hidden="true">
                <ellipse cx="30" cy="34" rx="24" ry="5" fill="rgba(20,40,10,.35)" />
                <g fill="none" stroke-linecap="round">
                  <path d="M14 34 C12 24 8 18 4 14" stroke="#3f8f3a" stroke-width="4" />
                  <path d="M20 34 C20 22 18 14 16 8" stroke="#57a84b" stroke-width="4" />
                  <path d="M27 34 C27 20 28 12 30 4" stroke="#6cc35c" stroke-width="4" />
                  <path d="M34 34 C36 22 38 14 42 8" stroke="#57a84b" stroke-width="4" />
                  <path d="M41 34 C44 24 48 18 54 14" stroke="#3f8f3a" stroke-width="4" />
                  <path d="M24 34 C20 26 14 24 10 24" stroke="#4fa043" stroke-width="3.4" />
                  <path d="M38 34 C42 26 48 26 52 26" stroke="#4fa043" stroke-width="3.4" />
                </g>
                <circle cx="16" cy="10" r="3" fill="#ffd75e" />
                <circle cx="46" cy="12" r="2.6" fill="#ffb3c1" />
              </svg>
            </div>
          </div>
          <div class="finish-line">
            <i v-for="k in 16" :key="k" :class="{ dark: k % 2 === 0 }"></i>
          </div>
          <div class="runners">
            <div
              v-for="r in racers"
              :key="r.id"
              :ref="(el) => setRacerRef(r.id, el)"
              class="racer"
              :class="{ tripped: tripped[r.id] }"
            >
              <Transition name="pop">
                <div v-if="racerBubbles[r.id]" :key="racerBubbles[r.id]" class="racer-bubble">
                  {{ racerBubbles[r.id] }}
                </div>
              </Transition>
              <span class="racer-name">{{ r.lotteryName }}</span>
              <div class="racer-face"><SheepIcon :avatar="avatarOf(r.avatarKey)" :size="46" /></div>
            </div>
          </div>
          <div v-if="countdownText" :key="countdownText" class="countdown">{{ countdownText }}</div>
          <div v-if="phase === 'end' || phase === 'announce' || phase === 'finished'" class="race-over-tag">比赛结束</div>
        </div>
      </div>

      <!-- 右侧 22 位榜单 -->
      <aside class="result-panel">
        <div class="rp-head">
          <div>
            <p class="eyebrow">三等奖</p>
            <h2>开奖结果</h2>
          </div>
          <div class="remain">
            <template v-if="phase === 'announce' || phase === 'finished'">
              已公布 <b>{{ announced }}</b> <small>/ {{ total }}</small>
            </template>
            <template v-else>
              已冲线 <b>{{ crossed }}</b> <small>/ {{ total }}</small>
            </template>
          </div>
        </div>
        <ol class="rp-list">
          <li
            v-for="i in prizeCount"
            :key="i"
            :class="{
              on: i <= crossed && props.winners[i - 1],
              revealed: i <= announced && props.winners[i - 1],
              latest: (i === crossed && i > announced) || i === announced,
            }"
          >
            <span class="rp-no">{{ String(i).padStart(2, '0') }}</span>
            <template v-if="i <= crossed && crossedWinners[i - 1]">
              <div class="rp-item" :class="{ dim: i > announced }">
                {{ i <= announced ? crossedWinners[i - 1].item : '待公布' }}
              </div>
              <div class="rp-who">
                <b>{{ crossedWinners[i - 1].lotteryName }}</b>
                <em>{{ crossedWinners[i - 1].nickname }}</em>
              </div>
            </template>
            <template v-else>
              <div class="rp-item dim">{{ phase === 'racing' || phase === 'countdown' ? '奔跑中…' : '待冲线' }}</div>
              <div class="rp-who"><em>· · ·</em></div>
            </template>
          </li>
        </ol>
      </aside>
    </div>

    <!-- 四个观赛区啦啦队 -->
    <div class="zones-row">
      <div v-for="z in zones" :key="z.key" class="zone" :class="'zone-' + z.key">
        <div class="zone-head">
          <b>{{ z.title }}</b>
          <span>观赛区 · 啦啦队</span>
        </div>
        <div class="zone-members">
          <div v-for="m in displayMembers(z)" :key="m.memberKey" class="zone-member" :class="{ npc: m.npc }">
            <TransitionGroup name="float">
              <span
                v-for="b in memberBubbles[m.memberKey] || []"
                :key="b.id"
                class="member-bubble"
                :class="{ self: b.self }"
              >
                {{ b.text }}
              </span>
            </TransitionGroup>
            <div class="member-face"><SheepIcon :avatar="avatarOf(m.avatarKey)" :size="30" /></div>
            <span class="member-name">{{ m.lotteryName }}</span>
          </div>
          <span v-if="!z.members.length" class="zone-empty">暂无成员</span>
        </div>
      </div>
    </div>

    <!-- 每公布一位三等奖得主：屏幕正中弹出喜报，随后向正上方漂浮淡出 -->
    <div
      v-if="announceToast"
      :key="announceToast.key"
      class="announce-toast"
      role="status"
      aria-live="polite"
      :aria-label="`恭喜 ${announceToast.name} 中了 ${announceToast.item}`"
    >
      <div class="at-halo" aria-hidden="true"></div>
      <div class="at-ring" aria-hidden="true"></div>
      <i v-for="n in 12" :key="'at-spark-' + n" class="at-spark" :style="{ '--a': n }" aria-hidden="true"></i>
      <div class="at-card">
        <span class="at-ribbon">三等奖 · 恭喜中奖</span>
        <span class="at-seal" aria-hidden="true">喜</span>
        <div class="at-avatar" aria-hidden="true">
          <SheepIcon :avatar="avatarOf(announceToast.avatarKey)" :size="84" />
        </div>
        <div class="at-copy">
          <p class="at-line"><span>恭喜</span><b class="at-name">{{ announceToast.name }}</b><span>中了</span></p>
          <p class="at-prize">{{ announceToast.item }}</p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.race-game {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 2px 6px 0;
  min-height: 0;
}

/* ---------- 主持人 + 声明 ---------- */
.race-top {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 0 8px;
  min-height: 56px;
}

.hosts {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
  flex: 1;
}

.host {
  position: relative;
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
  max-width: 1000px;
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

.host-bubble p.fair-line {
  font-weight: 800;
}

.host-bubble p.fair-line .fair-hl {
  color: #c81b17;
  font-weight: 900;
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

/* ---------- 主区：跑道 + 榜单 ---------- */
.race-main {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 16px;
}

.track-wrap {
  flex: 1;
  min-width: 0;
  position: relative;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background:
    radial-gradient(900px 300px at 50% 40%, rgba(255, 224, 150, 0.1), transparent 72%),
    linear-gradient(180deg, rgba(255, 239, 213, 0.06), rgba(255, 239, 213, 0.02));
  overflow: hidden;
}

.track {
  position: absolute;
  inset: 0;
  overflow: hidden;
}

.lanes {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
}

.lane {
  flex: 1;
  position: relative;
  border-bottom: 1px dashed rgba(255, 239, 213, 0.12);
  background: linear-gradient(90deg, rgba(255, 239, 213, 0.03), transparent 30%);
}

.lane:nth-child(odd) {
  background: linear-gradient(90deg, rgba(255, 239, 213, 0.06), rgba(255, 239, 213, 0.01) 60%);
}

.lane span {
  position: absolute;
  left: 6px;
  top: 50%;
  transform: translateY(-50%);
  font-family: var(--mono, monospace);
  font-size: 12px;
  color: rgba(255, 239, 213, 0.4);
}

.grass-belts {
  position: absolute;
  left: 12px;
  right: 72px;
  top: 0;
  bottom: 0;
  pointer-events: none;
  z-index: 1;
}

.grass-belt {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 46px;
  margin-left: -23px;
}

.belt-track {
  position: absolute;
  inset: 0;
  border-left: 1px dashed rgba(108, 195, 92, 0.34);
  border-right: 1px dashed rgba(108, 195, 92, 0.34);
  background-image: repeating-linear-gradient(
    180deg,
    rgba(87, 168, 75, 0.22) 0 8px,
    rgba(47, 110, 40, 0.08) 8px 20px,
    rgba(255, 226, 150, 0.18) 20px 22px,
    rgba(47, 110, 40, 0.08) 22px 34px
  );
  background-size: 100% 34px;
  animation: belt-scroll 1.15s linear infinite;
  box-shadow: inset 0 0 14px rgba(47, 110, 40, 0.25);
}

.grass-belt.up .belt-track {
  animation-direction: reverse;
}

@keyframes belt-scroll {
  from {
    background-position-y: 0;
  }
  to {
    background-position-y: 34px;
  }
}

.belt-tuft {
  position: absolute;
  left: 50%;
  top: -32px;
  width: 40px;
  height: 27px;
  margin-left: -20px;
  filter: drop-shadow(0 3px 3px rgba(0, 0, 0, 0.32));
  animation: tuft-ride linear infinite;
}

.grass-belt.up .belt-tuft {
  animation-direction: reverse;
}

@keyframes tuft-ride {
  0% {
    top: -32px;
    opacity: 0;
  }
  9% {
    opacity: 1;
  }
  91% {
    opacity: 1;
  }
  100% {
    top: 100%;
    opacity: 0;
  }
}

.belt-tuft svg {
  display: block;
  width: 100%;
  height: 100%;
}

.grasses {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 2;
}

.grass-patch {
  position: absolute;
  left: 0;
  top: 0;
  width: 54px;
  height: 36px;
  z-index: 2;
  filter: drop-shadow(0 3px 4px rgba(0, 0, 0, 0.35));
  animation: grass-sway 2.4s ease-in-out infinite alternate;
}

.grass-patch svg {
  display: block;
  width: 100%;
  height: 100%;
}

@keyframes grass-sway {
  from {
    rotate: -3deg;
  }
  to {
    rotate: 4deg;
  }
}

.finish-line {
  position: absolute;
  top: 0;
  bottom: 0;
  right: 34px;
  width: 16px;
  display: flex;
  flex-direction: column;
  border-left: 2px solid #fff0c8;
  box-shadow: 0 0 18px rgba(255, 214, 130, 0.6);
}

.finish-line i {
  flex: 1;
  background: #f7efdf;
}

.finish-line i.dark {
  background: #c92a24;
}

.runners {
  position: absolute;
  inset: 0;
}

.racer {
  position: absolute;
  left: 0;
  top: 0;
  width: 84px;
  height: 46px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  will-change: transform;
  pointer-events: none;
  z-index: 3;
}

.racer-face {
  height: 35px;
  display: grid;
  place-items: center;
  filter: drop-shadow(0 3px 4px rgba(0, 0, 0, 0.4));
  transition: transform 0.15s ease;
}

.start-line {
  position: absolute;
  left: 96px;
  top: 0;
  bottom: 0;
  width: 2px;
  background: repeating-linear-gradient(180deg, #ffe6a8 0 10px, rgba(255, 230, 168, 0.18) 10px 18px);
  box-shadow: 0 0 12px rgba(255, 214, 130, 0.55);
  z-index: 1;
  pointer-events: none;
}

.racer-name {
  position: absolute;
  bottom: 34px;
  left: 50%;
  transform: translateX(-50%);
  padding: 0 5px;
  border-radius: 4px;
  background: rgba(40, 8, 6, 0.62);
  font-family: var(--serif);
  font-size: 15.6px;
  font-weight: 700;
  line-height: 20.4px;
  letter-spacing: 0.02em;
  color: #fff4dc;
  white-space: nowrap;
  z-index: 2;
  /* 起跑前和发令瞬间不显示名字，避免同跑道叠在一起看不清；跑开一点后再淡入 */
  opacity: 0;
  transition: opacity 0.3s ease;
}

.race-game[data-phase='racing'] .racer-name,
.race-game[data-phase='end'] .racer-name,
.race-game[data-phase='announce'] .racer-name,
.race-game[data-phase='finished'] .racer-name {
  opacity: 1;
  transition-delay: 2.2s;
}

.racer.tripped .racer-face {
  animation: racer-trip 0.85s ease-in-out;
}

.racer.grazing .racer-face {
  animation: racer-chew 0.32s ease-in-out infinite alternate;
}

.racer.grazing .racer-name {
  background: rgba(47, 110, 40, 0.8);
  color: #f3ffd9;
}

@keyframes racer-chew {
  from {
    transform: scaleY(1) rotate(-5deg) translateY(0);
  }
  to {
    transform: scaleY(0.84) rotate(5deg) translateY(2px);
  }
}

@keyframes racer-trip {
  0% {
    transform: rotate(0) translateY(0);
  }
  25% {
    transform: rotate(-75deg) translateY(5px);
  }
  55% {
    transform: rotate(-105deg) translateY(7px);
  }
  80% {
    transform: rotate(-20deg) translateY(0);
  }
  100% {
    transform: rotate(0) translateY(0);
  }
}

.racer-bubble {
  position: absolute;
  bottom: 54px;
  left: 50%;
  transform: translateX(-50%);
  padding: 2px 8px;
  border-radius: 10px;
  background: #fff6dc;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 16.8px;
  line-height: 22.8px;
  white-space: nowrap;
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.35);
  z-index: 3;
}

.racer-bubble::after {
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

.pop-enter-active,
.pop-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}

.pop-enter-from,
.pop-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(6px) scale(0.8);
}

.countdown {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  z-index: 6;
  font-family: var(--serif);
  font-size: 228px;
  font-weight: 900;
  color: #fff0c8;
  text-shadow:
    0 0 40px rgba(255, 200, 90, 0.9),
    0 8px 0 rgba(120, 20, 16, 0.75);
  animation: count-pop 0.45s cubic-bezier(0.22, 1.4, 0.36, 1);
  pointer-events: none;
}

@keyframes count-pop {
  from {
    transform: scale(0.5);
    opacity: 0;
  }
  to {
    transform: scale(1);
    opacity: 1;
  }
}

.race-over-tag {
  position: absolute;
  left: 50%;
  top: 14px;
  transform: translateX(-50%);
  z-index: 6;
  padding: 6px 28px;
  font-family: var(--serif);
  font-size: 31.2px;
  font-weight: 700;
  letter-spacing: 0.24em;
  color: #6f110e;
  background: linear-gradient(180deg, #fff3d6, #f3d79a);
  border: 1px solid #fff0c8;
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.4);
}

/* ---------- 榜单 ---------- */
.result-panel {
  flex: none;
  width: 360px;
  display: flex;
  flex-direction: column;
  padding: 12px 14px 8px;
  border: 1px solid rgba(201, 150, 60, 0.45);
  background: linear-gradient(180deg, rgba(255, 239, 213, 0.07), rgba(255, 239, 213, 0.02));
  min-height: 0;
}

.rp-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  padding-bottom: 6px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.28);
}

.eyebrow {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.rp-head h2 {
  margin: 1px 0 0;
  font-family: var(--serif);
  font-size: 26.4px;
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
  font-size: 31.2px;
  color: var(--gold-2);
  margin: 0 3px;
}

.remain small {
  font-size: 13.2px;
  color: var(--muted);
}

.rp-list li.revealed .rp-item {
  animation: prize-reveal 0.6s ease-out;
}

@keyframes prize-reveal {
  0% {
    color: #fff6dc;
    text-shadow: 0 0 14px rgba(255, 214, 130, 0.95);
  }
  100% {
    color: #fbf1dc;
    text-shadow: none;
  }
}

.rp-list {
  list-style: none;
  margin: 6px 0 0;
  padding: 0 3px 0 0;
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
  grid-template-columns: 20px minmax(0, 1fr) 96px;
  align-items: center;
  gap: 6px;
  padding: 3px 4px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.1);
  opacity: 0.4;
}

.rp-list li.on {
  opacity: 1;
  background: rgba(255, 239, 213, 0.05);
}

.rp-list li.latest {
  animation: row-fresh 1.2s ease-out;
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

.rp-item {
  font-family: var(--serif);
  font-size: 18px;
  color: #fbf1dc;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rp-item.dim {
  color: var(--muted);
  font-size: 13.2px;
  letter-spacing: 0.1em;
}

.rp-who {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.12;
}

.rp-who b {
  font-family: var(--serif);
  font-size: 19.2px;
  letter-spacing: 0.04em;
  color: var(--gold-2);
}

.rp-who em {
  font-style: normal;
  font-size: 10.8px;
  color: var(--muted);
}

/* ---------- 观赛区 ---------- */
.zones-row {
  flex: none;
  height: 120px;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.zone {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 4px 10px;
  border: 1px solid rgba(201, 150, 60, 0.32);
  background: rgba(30, 6, 5, 0.25);
  /* 允许气泡从观赛区向上飘到赛道上方，不被裁掉 */
  overflow: visible;
}

.zone-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
}

.zone-head b {
  font-family: var(--serif);
  font-size: 18px;
  letter-spacing: 0.08em;
  color: var(--gold-2);
}

.zone-head span {
  font-size: 10.8px;
  letter-spacing: 0.14em;
  color: var(--muted);
}

.zone-members {
  flex: 1;
  display: flex;
  flex-wrap: wrap;
  align-content: flex-start;
  gap: 6px 8px;
  overflow: visible;
}

.zone-empty {
  font-size: 13.2px;
  color: var(--muted);
  letter-spacing: 0.1em;
}

.zone-member {
  position: relative;
  width: 42px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.member-face {
  filter: drop-shadow(0 3px 4px rgba(0, 0, 0, 0.35));
}

/* 四个观赛区的 NPC 啦啦羊一直在欢呼跳动 */
.zone-member.npc .member-face {
  animation: npc-cheer 0.55s ease-in-out infinite alternate;
}

.zone-member.npc:nth-child(2n) .member-face {
  animation-delay: 0.16s;
}

.zone-member.npc:nth-child(3n) .member-face {
  animation-delay: 0.3s;
}

.zone-member.npc .member-name {
  color: var(--gold);
}

@keyframes npc-cheer {
  from {
    transform: translateY(0) scale(1);
  }
  to {
    transform: translateY(-4px) scale(1.08);
  }
}

.member-name {
  font-size: 9.6px;
  line-height: 13.2px;
  color: var(--muted);
  max-width: 42px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.member-bubble {
  position: absolute;
  bottom: 100%;
  left: 50%;
  z-index: 4;
  padding: 2px 7px;
  border-radius: 9px;
  background: #fff6dc;
  color: #6f110e;
  font-family: var(--serif);
  font-size: 13.2px;
  line-height: 18px;
  white-space: nowrap;
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.35);
  pointer-events: none;
}

.member-bubble.self {
  background: linear-gradient(180deg, #ffe9e6, #f6c9c2);
  border: 1px solid #fff0c8;
  color: #7a1410;
}

.float-enter-active {
  animation: member-bubble-up 2s ease-out forwards;
}

@keyframes member-bubble-up {
  0% {
    opacity: 0;
    transform: translate(-50%, 6px) scale(0.7);
  }
  12% {
    opacity: 1;
    transform: translate(-50%, -6px) scale(1);
  }
  75% {
    opacity: 1;
    transform: translate(-50%, -26px) scale(1);
  }
  100% {
    opacity: 0;
    transform: translate(-50%, -36px) scale(0.92);
  }
}

.float-leave-active {
  display: none;
}

/* ---------- 三等奖逐位公布：屏幕正中弹出喜报 → 向正上方淡出（2.5s） ---------- */
.announce-toast {
  /* 大屏 .canvas 带 transform，fixed 相对 1920×1080 画布定位，正好是整屏正中 */
  position: fixed;
  left: 50%;
  top: 50%;
  z-index: 30;
  pointer-events: none;
  animation: announce-rise 2.5s cubic-bezier(0.22, 0.61, 0.36, 1) both;
}

/* 金色旋转光芒：衬在喜报后方 */
.at-halo {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 1120px;
  height: 1120px;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  background: repeating-conic-gradient(
    from 0deg,
    rgba(255, 221, 140, 0.55) 0deg 4deg,
    rgba(255, 221, 140, 0) 4deg 13deg
  );
  -webkit-mask-image: radial-gradient(circle, transparent 0 17%, #000 36%, transparent 63%);
  mask-image: radial-gradient(circle, transparent 0 17%, #000 36%, transparent 63%);
  animation: at-spin 9s linear infinite;
  opacity: 0.8;
}

/* 弹出瞬间向外扩散的金色光圈 */
.at-ring {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 320px;
  height: 320px;
  margin: -160px 0 0 -160px;
  border-radius: 50%;
  border: 3px solid rgba(255, 226, 156, 0.9);
  box-shadow: 0 0 26px rgba(255, 214, 130, 0.7);
  animation: at-ring 1s ease-out forwards;
}

.at-spark {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 7px;
  height: 7px;
  margin: -3.5px 0 0 -3.5px;
  border-radius: 50%;
  background: #ffe9a8;
  box-shadow: 0 0 10px 3px rgba(255, 214, 130, 0.85);
  transform: rotate(calc(var(--a) * 30deg)) translateY(-215px);
  animation: at-spark-pulse 0.7s ease-in-out calc(var(--a) * -0.1s) infinite alternate;
}

.at-spark:nth-child(odd) {
  transform: rotate(calc(var(--a) * 30deg)) translateY(-255px);
  width: 5px;
  height: 5px;
}

.at-card {
  position: relative;
  z-index: 2;
  min-width: 920px;
  max-width: 1580px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 36px;
  padding: 40px 78px 34px;
  border-radius: 14px;
  border: 2px solid #ffe6a4;
  background:
    radial-gradient(620px 190px at 50% 0%, rgba(255, 214, 130, 0.3), transparent 72%),
    linear-gradient(165deg, #aa2018 0%, #871610 48%, #5e0c09 100%);
  box-shadow:
    0 30px 84px rgba(0, 0, 0, 0.58),
    0 0 74px rgba(255, 196, 90, 0.5),
    inset 0 0 0 1px rgba(255, 244, 214, 0.28);
}

.at-card::before {
  content: '';
  position: absolute;
  inset: 9px;
  border: 1px solid rgba(255, 226, 160, 0.38);
  border-radius: 7px;
  pointer-events: none;
}

.at-card::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 12px;
  background: radial-gradient(420px 90px at 50% 100%, rgba(255, 190, 90, 0.16), transparent 75%);
  pointer-events: none;
}

.at-ribbon {
  position: absolute;
  top: -27px;
  left: 50%;
  transform: translateX(-50%);
  padding: 8px 48px;
  white-space: nowrap;
  font-family: var(--serif);
  font-size: 27px;
  font-weight: 900;
  letter-spacing: 0.22em;
  color: #6f110e;
  background: linear-gradient(180deg, #fff0c4, #e6b45c 55%, #c8903a);
  border: 1px solid #fff6dc;
  box-shadow:
    0 8px 20px rgba(0, 0, 0, 0.38),
    0 0 20px rgba(255, 214, 130, 0.45);
}

.at-seal {
  position: absolute;
  left: 28px;
  top: 26px;
  width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  background: linear-gradient(160deg, #c6281f, #8e1611);
  border: 1px solid rgba(255, 238, 200, 0.65);
  color: #fff0cf;
  font-family: var(--serif);
  font-size: 35px;
  font-weight: 900;
  transform: rotate(-6deg);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.38);
}

.at-avatar {
  flex: none;
  width: 116px;
  height: 116px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, #fff7e2, #f0d290 65%, #c8923a);
  border: 3px solid #ffe9b0;
  box-shadow:
    0 0 0 5px rgba(255, 214, 130, 0.22),
    0 10px 24px rgba(0, 0, 0, 0.38);
}

.at-copy {
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.at-line {
  margin: 0;
  display: flex;
  align-items: baseline;
  gap: 14px;
  white-space: nowrap;
  font-family: var(--serif);
  font-size: 44px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: #ffeccb;
  text-shadow: 0 2px 0 rgba(90, 10, 6, 0.8);
}

.at-name {
  font-size: 68px;
  font-weight: 900;
  letter-spacing: 0.05em;
  color: #ffd66e;
  text-shadow:
    0 3px 0 rgba(90, 10, 6, 0.85),
    0 0 26px rgba(255, 196, 90, 0.6);
}

.at-prize {
  margin: 10px 0 0;
  white-space: nowrap;
  font-family: var(--serif);
  font-size: 56px;
  font-weight: 900;
  letter-spacing: 0.06em;
  color: #fff8e6;
  text-shadow:
    0 3px 0 rgba(90, 10, 6, 0.85),
    0 0 28px rgba(255, 214, 130, 0.75);
}

@keyframes at-spin {
  to {
    transform: translate(-50%, -50%) rotate(360deg);
  }
}

@keyframes at-ring {
  0% {
    opacity: 0.95;
    transform: scale(0.45);
  }
  100% {
    opacity: 0;
    transform: scale(3.6);
  }
}

@keyframes at-spark-pulse {
  from {
    opacity: 0.25;
  }
  to {
    opacity: 1;
  }
}

@keyframes announce-rise {
  0% {
    opacity: 0;
    transform: translate(-50%, -50%) translateY(26px) scale(0.72);
  }
  12% {
    opacity: 1;
    transform: translate(-50%, -50%) translateY(0) scale(1.05);
  }
  18% {
    opacity: 1;
    transform: translate(-50%, -50%) translateY(0) scale(1);
  }
  44% {
    opacity: 1;
    transform: translate(-50%, -50%) translateY(0) scale(1);
  }
  100% {
    opacity: 0;
    transform: translate(-50%, -50%) translateY(-430px) scale(1.02);
  }
}
</style>
