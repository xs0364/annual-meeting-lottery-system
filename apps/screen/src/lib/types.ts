export type Avatar = {
  key: string
  char: string
  name: string
  c1: string
  c2: string
}

export type Participant = {
  id: number
  code: string
  nickname: string
  dept: string
  avatarKey: string
  employeeId: string
  englishName: string
  groupName: string
  lotteryName: string
  createdAt: string
}

export type RaceState = 'idle' | 'ready' | 'countdown' | 'running' | 'settling' | 'result'

export type RacePlayer = {
  pid: string
  name: string
  avatar: string
  lane: number
  bot: boolean
  rank: number
  p: number
  speed: number
  fin: boolean
  ms: number | null
}

export type Race = {
  state: RaceState
  mode: 'click'
  sessionId: number
  elapsedMs: number
  distance: number
  total: number
  players: RacePlayer[]
  countdownMs?: number
}

export type EventConfig = {
  event: {
    code: string
    name: string
    companyName: string
    slogans: string[]
    theme: string
    date: string
  }
  h5Url: string
  avatars: Avatar[]
  depts: string[]
  stage: string
  mode: string
  systemMode?: 'live' | 'test'
  counts: { signin: number; online: number }
  race: Race
}

export type ScreenState = {
  config: EventConfig
  participants: Participant[]
  lottery: LotteryState
}

export type Danmaku = {
  id: number
  participantId: number
  nickname: string
  avatarKey: string
  content: string
  createdAt: string
}

export type LiveDanmaku = Danmaku & {
  key: string
  top: number
  duration: number
}

export type LotteryItem = {
  name: string
  qty: number
  price?: number
  sponsored?: boolean
}

export type SheepLine = {
  who: 'sheep' | 'winner' | 'all'
  text: string
  sheep?: number
  slot?: number
  gift?: string
  decoy?: boolean
  accept?: boolean
}

export type SheepScript = {
  id: string
  persona: string
  kind: 'refuse' | 'direct' | 'other' | 'trio'
  prize: string
  count: number
  refuse?: number
  decoys: string[]
  lines: SheepLine[]
}

export type RaceRacer = {
  id: number
  lotteryName: string
  nickname: string
  englishName: string
  dept: string
  avatarKey: string
  finishTime: number
  v: number
  a: number
  b: number
  w1: number
  w2: number
  p1: number
  p2: number
}

export type CheerMember = {
  memberKey: string
  participantId: number | null
  lotteryName: string
  nickname: string
  dept: string
  avatarKey: string
  npc?: boolean
}

export type CheerZone = {
  key: string
  title: string
  members: CheerMember[]
}

export type ThirdHost = {
  employeeId: string
  lotteryName: string
  nickname: string
  avatarKey: string
}

export type ThirdRace = {
  endTime: number
  winners: number
  racerCount: number
  racers: RaceRacer[]
  hosts: Record<string, ThirdHost>
  zones: CheerZone[]
}

export type CheerMsg = {
  key?: number
  participantId: number | null
  zone?: string
  lotteryName?: string
  nickname?: string
  avatarKey?: string
  text: string
  ts?: number
}

export type LotteryParticipant = {
  id: number
  nickname: string
  englishName: string
  lotteryName: string
  dept: string
  avatarKey: string
  groupName: string
  item?: string
  persona?: string
  scriptId?: string
  script?: SheepScript
}

export type LotteryWinner = {
  participantId: number
  prizeKey: string
  nickname: string
  englishName: string
  lotteryName: string
  dept: string
  employeeId?: string
  avatarKey: string
  orderNo: number
  item: string
  createdAt?: string
}

export type LotteryPrize = {
  key: string
  name: string
  count: number
  method: 'letters' | 'connect' | 'scratch' | 'reels' | 'eggs' | 'sheep' | 'race' | 'sunshine' | 'claw'
  items?: LotteryItem[]
  winners: LotteryWinner[]
  done: boolean
  active: boolean
}

export type ChargeState = {
  open: boolean
  no: number
  total: number
  final: boolean
  taps: number
  target: number
  people: number
}

export type ChargeDone = ChargeState & {
  auto?: boolean
  skipped?: boolean
}

export type LotteryState = {
  status: 'idle' | 'active' | 'done'
  prizeKey: string | null
  prize: { key: string; name: string; count: number; method: string; items?: LotteryItem[] } | null
  currentWinners: LotteryParticipant[]
  winners: LotteryWinner[]
  prizes: LotteryPrize[]
  signedIn: number
  poolCount: number
  luckyTaken: number
  poolNames?: string[]
  remainingItems?: string[]
  thirdRevealed?: number
  thirdRace?: ThirdRace | null
  hosts?: Record<string, ThirdHost>
  pool?: LotteryParticipant[]
  charge?: ChargeState
}

export const emptyRace = (): Race => ({
  state: 'idle',
  mode: 'click',
  sessionId: 0,
  elapsedMs: 0,
  distance: 125,
  total: 0,
  players: [],
})
