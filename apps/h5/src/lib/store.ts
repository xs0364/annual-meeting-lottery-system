import { reactive } from 'vue'
import { api } from './api'
import { Realtime } from './realtime'
import {
  emptyRace,
  type ChargeDone,
  type ChargeState,
  type Danmaku,
  type EventConfig,
  type LotteryLetter,
  type MeState,
  type MeWinner,
  type Participant,
  type Race,
} from './types'

export const store = reactive({
  config: null as EventConfig | null,
  participant: null as Participant | null,
  token: '',
  race: null as Race | null,
  stage: 'warmup',
  signinCount: 0,
  connected: false,
  me: null as MeState | null,
  ready: false,
  error: '',
  lotteryStatus: '' as string,
  lotteryPrizeKey: null as string | null,
  charge: null as ChargeState | null,
  chargeDone: null as ChargeDone | null,
  letter: null as LotteryLetter | null,
  meWinner: null as MeWinner | null,
  myWinner: null as MeWinner | null,
})

let rt: Realtime | null = null
let initPromise: Promise<void> | null = null

export function initStore(): Promise<void> {
  if (!initPromise) initPromise = doInit()
  return initPromise
}

async function doInit() {
  try {
    const cfg = await api<EventConfig>('/api/config')
    store.config = cfg
    store.stage = cfg.stage
    store.race = cfg.race
    store.signinCount = cfg.counts.signin
    store.error = ''
  } catch (error) {
    store.error = error instanceof Error ? error.message : '无法连接后台'
  }

  const token = localStorage.getItem('nh_token')
  const raw = localStorage.getItem('nh_participant')
  if (token && raw) {
    try {
      store.token = token
      store.participant = JSON.parse(raw) as Participant
      connect()
    } catch {
      clearSession()
    }
  }

  store.ready = true
}

function connect() {
  if (!store.token) return
  rt?.close()
  const socket = new Realtime(`/ws?role=h5&token=${encodeURIComponent(store.token)}`)
  rt = socket

  socket.onClose = (ev) => {
    store.connected = false
    if (ev.code === 4401) {
      clearSession()
      if (location.pathname !== '/') location.href = '/'
    }
  }

  socket.on('hello', (data) => {
    const d = data as {
      config?: EventConfig
      participant?: Participant
      lottery?: { status: string; prizeKey: string | null; charge: ChargeState | null }
    }
    if (d.config) {
      store.config = d.config
      store.stage = d.config.stage
      store.race = d.config.race
      store.signinCount = d.config.counts.signin
    }
    if (d.participant) {
      store.participant = d.participant
      localStorage.setItem('nh_participant', JSON.stringify(d.participant))
    }
    if (d.lottery) {
      store.lotteryStatus = d.lottery.status
      store.lotteryPrizeKey = d.lottery.prizeKey
      store.charge = d.lottery.charge?.open ? d.lottery.charge : null
    }
    store.connected = true
    void loadMyWinner()
  })

  socket.on('lottery.round', (data) => {
    const d = data as {
      status: string
      prizeKey: string | null
      charge: ChargeState | null
    }
    store.lotteryStatus = d.status
    store.lotteryPrizeKey = d.prizeKey
    if (d.charge?.open) {
      store.charge = d.charge
    } else {
      store.charge = null
      store.chargeDone = null
      store.letter = null
    }
  })

  socket.on('lottery.charge', (data) => {
    const c = data as ChargeState
    if (c.open) {
      if (!store.charge?.open) {
        store.chargeDone = null
        store.letter = null
      }
      store.charge = c
    } else {
      store.charge = null
    }
  })

  socket.on('lottery.chargeDone', (data) => {
    const d = data as ChargeDone
    store.chargeDone = d
    store.charge = { ...d, open: false }
  })

  socket.on('lottery.letter', (data) => {
    store.letter = data as LotteryLetter
  })

  // 本人中奖且大屏已正式揭晓：手机端全屏显示中奖页（包括幸运奖）
  socket.on('lottery.meWinner', (data) => {
    if (data && typeof data === 'object') {
      const w = data as MeWinner
      store.meWinner = w
      store.myWinner = w
    }
  })

  socket.on('race.me', (data) => {
    store.me = data as MeState
  })

  socket.on('race.state', (data) => {
    const d = data as Partial<Race>
    store.race = store.race ? { ...store.race, ...d } : { ...emptyRace(), ...d }
    if (d.state === 'idle' || d.state === 'countdown') store.me = null
  })

  socket.on('race.finish', () => {
    if (store.race) store.race = { ...store.race, state: 'result' }
  })

  socket.on('stage.changed', (data) => {
    store.stage = (data as { stage: string }).stage
  })

  socket.on('signin.count', (data) => {
    store.signinCount = (data as { count: number }).count
  })

  socket.connect()
}

export async function signin(input: { employeeId: string; avatarKey: string }) {
  const res = await api<{
    participant: Participant
    token: string
    existing: boolean
  }>('/api/signin', {
    method: 'POST',
    body: JSON.stringify({
      eventCode: store.config?.event.code ?? 'NH2027',
      deviceId: getDeviceId(),
      ...input,
    }),
  })

  store.participant = res.participant
  store.token = res.token
  store.error = ''
  localStorage.setItem('nh_token', res.token)
  localStorage.setItem('nh_participant', JSON.stringify(res.participant))
  if (!res.existing) store.signinCount += 1
  connect()
  return res
}

export function sendTap(seq: number, n: number) {
  rt?.send({ type: 'tap', data: { seq, n } })
}

export function sendCharge(n: number) {
  rt?.send({ type: 'charge', data: { n } })
}

export function sendCheer(text: string) {
  const clean = text.trim().slice(0, 24)
  if (!clean) return
  rt?.send({ type: 'lottery.cheer', data: { text: clean } })
}

export async function ackWinner() {
  if (!store.token) return
  try {
    await api('/api/lottery/winner_ack', {
      method: 'POST',
      body: JSON.stringify({ token: store.token }),
    })
  } catch {
    // 忽略网络错误：下次打开若仍未确认会再补弹一次
  }
}

export function dismissWinner() {
  store.meWinner = null
}

// 拉取本人已揭晓的中奖记录（用于首页「我的中奖记录」入口；未中奖则为 null）
export async function loadMyWinner() {
  if (!store.token) {
    store.myWinner = null
    return
  }
  try {
    const res = await api<{ winner: MeWinner | null }>(
      `/api/lottery/me?token=${encodeURIComponent(store.token)}`,
    )
    store.myWinner = res?.winner ?? null
  } catch {
    // 忽略网络错误，保留现有状态
  }
}

// 从「我的中奖记录」再次打开自己的全屏中奖页
export function showMyWinner() {
  if (!store.myWinner) return
  store.meWinner = { ...store.myWinner }
}

export async function sendDanmaku(content: string): Promise<Danmaku> {
  const res = await api<{ danmaku: Danmaku }>('/api/danmaku', {
    method: 'POST',
    body: JSON.stringify({ token: store.token, content }),
  })
  return res.danmaku
}

export function logout() {
  clearSession()
  if (location.pathname !== '/') location.href = '/'
}

function clearSession() {
  rt?.close()
  rt = null
  store.token = ''
  store.participant = null
  store.me = null
  store.connected = false
  store.charge = null
  store.chargeDone = null
  store.letter = null
  store.meWinner = null
  store.myWinner = null
  store.lotteryStatus = ''
  store.lotteryPrizeKey = null
  localStorage.removeItem('nh_token')
  localStorage.removeItem('nh_participant')
}

function getDeviceId(): string {
  let id = localStorage.getItem('nh_device')
  if (!id) {
    const cryptoObj = window.crypto as Crypto & { randomUUID?: () => string }
    id =
      cryptoObj.randomUUID?.() ||
      `dev-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`
    localStorage.setItem('nh_device', id)
  }
  return id
}
