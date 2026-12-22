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

export type Employee = {
  id: string
  cn: string
  en: string
  dept: string
  group: string
  office: string
  title: string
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

export type LotteryLetter = {
  letter: string
  no: number
  total: number
}

export type MeWinner = {
  prizeKey: string
  prizeName: string
  item: string
  sub?: string
  participantId: number
  lotteryName: string
  englishName: string
  nickname: string
  dept: string
  avatarKey: string
  revealedAt?: string
}

export type Danmaku = {
  id: number
  participantId: number
  nickname: string
  avatarKey: string
  content: string
  createdAt: string
}

export type MeState = {
  inRace: boolean
  state: RaceState
  mode: 'click'
  rank?: number
  total?: number
  p?: number
  speed?: number
  fin?: boolean
  ms?: number | null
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
