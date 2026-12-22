<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from '../lib/api'
import type { LotteryState, Participant, RacePlayer, RaceState } from '../lib/types'

type RosterEmployee = {
  id: string
  cn: string
  en: string
  dept: string
  group: string
  office: string
  title: string
  lotteryName: string
  signedIn: boolean
  participant: Participant | null
  excluded: boolean
  inPool: boolean
}

type ControlData = {
  stage: string
  mode: 'click'
  systemMode: 'live' | 'test'
  eventCode?: string
  h5Url: string
  race: {
    state: RaceState
    mode: 'click'
    elapsedMs: number
    total: number
    players: RacePlayer[]
  }
  counts: { signin: number; online: number; screen: number }
  participants: Participant[]
  roster: RosterEmployee[]
  poolMembers: RosterEmployee[]
  notSigned: RosterEmployee[]
  excludedMembers: RosterEmployee[]
  lottery: LotteryState
}

const data = ref<ControlData | null>(null)
const busy = ref(false)
const message = ref('')
const error = ref('')
const rosterQuery = ref('')
const rosterFilter = ref<'pool' | 'out' | 'excluded' | 'all'>('pool')
const designatedQuery = ref('')
const designatedOpen = ref(false)
let designatedBlurTimer = 0
const exportBusy = ref('')
const recordKey = ref<string | null>(null)
const recordPrize = computed(
  () => (lottery.value?.prizes ?? []).find((p) => p.key === recordKey.value) ?? null,
)
const recordRows = computed(() => {
  const p = recordPrize.value
  if (!p) return []
  return [...p.winners].sort((a, b) => (a.orderNo || 0) - (b.orderNo || 0))
})

function openRecord(key: string) {
  recordKey.value = key
}
function closeRecord() {
  recordKey.value = null
}
function fmtTime(iso?: string) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}
function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && recordKey.value) closeRecord()
}

async function exportWinners(prizeKey: string) {
  if (exportBusy.value) return
  exportBusy.value = prizeKey
  error.value = ''
  try {
    const res = await fetch(`/api/control/export/winners?prizeKey=${encodeURIComponent(prizeKey)}`)
    if (!res.ok) {
      let msg = '导出失败'
      try {
        const j = await res.json()
        if (j?.detail) msg = typeof j.detail === 'string' ? j.detail : msg
      } catch {
        /* ignore */
      }
      throw new Error(msg)
    }
    const blob = await res.blob()
    let name = prizeKey === 'all' ? '中奖名单_全部奖项.csv' : `中奖名单_${prizeKey}.csv`
    const cd = res.headers.get('Content-Disposition') || ''
    const m = cd.match(/filename\*=UTF-8''([^;]+)/i)
    if (m) {
      try {
        name = decodeURIComponent(m[1])
      } catch {
        /* ignore */
      }
    }
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = name
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1500)
    flash(`已导出 ${name}`)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '导出失败'
  } finally {
    exportBusy.value = ''
  }
}

let timer = 0

const lottery = computed(() => data.value?.lottery ?? null)
const screenConnected = computed(() => (data.value?.counts.screen ?? 0) > 0)
const isTest = computed(() => data.value?.systemMode === 'test')

async function switchMode(mode: 'live' | 'test') {
  if (!data.value || data.value.systemMode === mode || busy.value) return
  const ok = window.confirm(
    mode === 'test'
      ? '切换到测试模式？\n将进入完全独立的测试沙盒（测试签到、测试竞速、测试抽奖），不影响现场正式签到、正式中奖记录和正式手机推送。'
      : '切换到现场模式？\n现场模式即正式抽奖：所有操作会写入正式签到/中奖记录，并真实推送中奖者手机全屏页。',
  )
  if (!ok) return
  await post('/api/control/mode', { mode })
  if (!error.value) flash(mode === 'test' ? '已切到测试模式（独立测试沙盒）' : '已切到现场模式（正式抽奖）')
}

async function bulkSigninTest() {
  if (busy.value) return
  const label = isTest.value ? '测试沙盒' : '现场'
  if (!window.confirm(`把员工名单里还没签到的同事全部补签进${label}？`)) return
  busy.value = true
  error.value = ''
  try {
    const res = await fetch('/api/control/signin_all', { method: 'POST' })
    const body = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(body?.detail || '批量补签失败')
    const added = body?.data?.added ?? 0
    await refresh()
    flash(`已补签 ${added} 人，当前共 ${body?.data?.total ?? '—'} 人`)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '批量补签失败'
  } finally {
    busy.value = false
  }
}

const stageText = computed(() => {
  return (
    { warmup: '暖场', game: '游戏', lottery: '抽奖' } as Record<string, string>
  )[data.value?.stage ?? ''] || data.value?.stage || '—'
})

const rosterTotal = computed(() => data.value?.roster.length ?? 0)
const signedRosterCount = computed(
  () => (data.value?.roster ?? []).filter((e) => e.signedIn).length,
)
// 已签到即进入奖池（主持人 / 颁奖嘉宾除外）
const poolMembers = computed(() => data.value?.poolMembers ?? [])
const notSignedMembers = computed(() => data.value?.notSigned ?? [])
const excludedMembers = computed(() => data.value?.excludedMembers ?? [])
// 主持人 / 颁奖嘉宾可由总控台后台代为签到
const hostMembers = computed(() =>
  (data.value?.roster ?? []).filter((e) =>
    ['host', 'presenter'].includes(String(e.id || '').toLowerCase()),
  ),
)
const unsignedHosts = computed(() => hostMembers.value.filter((e) => !e.signedIn))
const hostsAllSigned = computed(
  () => hostMembers.value.length > 0 && unsignedHosts.value.length === 0,
)
const filteredRoster = computed(() => {
  const q = rosterQuery.value.trim().toLowerCase()
  const source =
    rosterFilter.value === 'pool'
      ? poolMembers.value
      : rosterFilter.value === 'excluded'
        ? excludedMembers.value
        : rosterFilter.value === 'all'
          ? (data.value?.roster ?? [])
          : notSignedMembers.value
  return source.filter((e) => {
    if (!q) return true
    return (
      e.cn.includes(q) ||
      e.en.toLowerCase().includes(q) ||
      (e.lotteryName || '').toLowerCase().includes(q) ||
      (e.participant?.lotteryName || '').toLowerCase().includes(q) ||
      e.dept.includes(q)
    )
  })
})

const normQuery = (s: string) => s.replace(/[\s（）()·\-_]/g, '').toLowerCase()
const designatedMatches = computed(() => {
  const q = normQuery(designatedQuery.value)
  if (!q) return []
  return (data.value?.roster ?? []).filter((e) => {
    const fields = [
      e.id,
      e.en,
      e.cn,
      e.dept,
      e.lotteryName,
      e.participant?.lotteryName,
      e.participant?.code,
      `${e.en}${e.cn}`,
    ]
    return fields.some((v) => normQuery(String(v || '')).includes(q))
  })
})
// 自定义下拉候选：只列尚未签到的同事；没输入时展示全部未签到名单，输入后按英文名/中文名/编号/部门过滤
const designatedOptions = computed(() => {
  const base = normQuery(designatedQuery.value)
    ? designatedMatches.value
    : (data.value?.roster ?? [])
  return base.filter((e) => !e.signedIn)
})
function onDesignatedInput() {
  designatedOpen.value = true
}
function onDesignatedBlur() {
  window.clearTimeout(designatedBlurTimer)
  designatedBlurTimer = window.setTimeout(() => {
    designatedOpen.value = false
  }, 180)
}
function pickDesignated(e: RosterEmployee) {
  window.clearTimeout(designatedBlurTimer)
  designatedQuery.value = `${e.en}（${e.cn}）`
  designatedOpen.value = false
  error.value = ''
}

function methodLabel(method: string) {
  return (
    {
      letters: '字母逐个亮',
      connect: '先连线后开盒',
      scratch: '仿真刮刮卡',
      reels: '双列滚动',
      eggs: '敲羊蛋',
      sheep: '小羊送礼',
      race: '小羊赛跑',
      sunshine: '阳光普照',
      claw: '祥羊跃羊门',
    } as Record<string, string>
  )[method] || method
}

async function refresh() {
  try {
    data.value = await api<ControlData>('/api/control/state')
    error.value = ''
  } catch (e) {
    error.value = e instanceof Error ? e.message : '无法连接后端'
  }
}

async function post(path: string, body?: unknown) {
  busy.value = true
  error.value = ''
  try {
    await api(path, {
      method: 'POST',
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    await refresh()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '操作失败'
  } finally {
    busy.value = false
  }
}

function flash(text: string) {
  message.value = text
  window.setTimeout(() => {
    if (message.value === text) message.value = ''
  }, 2400)
}

async function manualSignin(employeeId: string) {
  const employee = data.value?.roster.find((e) => e.id === employeeId)
  if (!employee || employee.signedIn) return
  if (!window.confirm(`帮 ${employee.en}（${employee.cn}）补签？`)) return
  await post('/api/control/signin', { employeeId })
  flash(`${employee.en} 已补签`)
}

/** 指定某个人签到：输入/选择英文名、中文名或编号，后台直接帮这位同事签到 */
async function designatedSignin() {
  if (busy.value) return
  designatedOpen.value = false
  const q = normQuery(designatedQuery.value)
  if (!q) return
  const matches = designatedMatches.value
  if (!matches.length) {
    error.value = '员工名单里没有匹配的人，请检查姓名 / 英文名'
    return
  }
  const exact = matches.find((e) => normQuery(`${e.en}${e.cn}`) === q)
  const target = exact || matches[0]
  if (!exact && matches.length > 1) {
    error.value = `匹配到 ${matches.length} 位同事，请从下拉列表选择完整姓名`
    designatedOpen.value = true
    return
  }
  if (target.signedIn) {
    flash(`${target.en}（${target.cn}）已经签到，无需重复签到`)
    designatedQuery.value = ''
    return
  }
  if (!window.confirm(`指定后台帮 ${target.en}（${target.cn} · ${target.dept}）签到？`)) return
  const empId = target.id
  const label = `${target.en}（${target.cn}）`
  await post('/api/control/signin', { employeeId: empId })
  if (!error.value) {
    designatedQuery.value = ''
    flash(`${label} 已签到`)
  }
}

/** 主持人后台帮忙签到：把还没签到的主持人 / 颁奖嘉宾一键补签进当前模式（现场/测试） */
async function signinHosts() {
  if (busy.value || hostsAllSigned.value) return
  const names = unsignedHosts.value.map((h) => `${h.en}（${h.cn}）`).join('、')
  if (!window.confirm(`后台帮主持人 ${names} 补签到${isTest.value ? '测试沙盒' : '现场'}？`)) return
  busy.value = true
  error.value = ''
  try {
    let added = 0
    for (const h of unsignedHosts.value) {
      const res = await fetch('/api/control/signin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ employeeId: h.id }),
      })
      const body = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(body?.detail || `${h.en} 补签失败`)
      added += 1
    }
    await refresh()
    flash(`主持人后台已补签 ${added} 位${isTest.value ? '（测试沙盒）' : ''}`)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '主持人补签失败'
  } finally {
    busy.value = false
  }
}

async function resetLottery() {
  if (!window.confirm('重置抽奖？全部中奖记录会清空。')) return
  if (!window.confirm('再次确认：清空特等奖到幸运奖的全部记录。')) return
  await post('/api/control/lottery/reset')
  flash('抽奖已重置')
}

async function clearSignins() {
  if (!window.confirm('清空所有签到数据？')) return
  if (!window.confirm('再次确认：签到名单、头像墙和抽奖记录都会清空。')) return
  await post('/api/control/clear')
  flash('签到数据已清空')
}

onMounted(() => {
  refresh()
  timer = window.setInterval(refresh, 2000)
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.clearInterval(timer)
  window.clearTimeout(designatedBlurTimer)
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div class="control-page" :class="{ 'is-test': isTest }">
    <header class="bar">
      <div class="bar-brand">
        <span class="seal">羊</span>
        <div>
          <b>年会总控台</b>
          <span>{{ isTest ? '测试模式 · 独立测试沙盒（仅供彩排）' : '现场模式 · 正式抽奖' }} · 正式后台将替换为登录与权限</span>
        </div>
      </div>
      <div class="bar-actions">
        <div class="mode-switch" role="group" aria-label="总控模式切换">
          <button
            type="button"
            :class="{ on: data && !isTest }"
            :disabled="busy || !data"
            @click="switchMode('live')"
          >
            现场模式
          </button>
          <button
            type="button"
            :class="{ on: isTest }"
            :disabled="busy || !data"
            @click="switchMode('test')"
          >
            测试模式
          </button>
        </div>
        <a href="/" target="_blank">打开大屏 ↗</a>
        <span class="conn" :class="{ live: data }">{{ data ? '后端已连接' : '连接中' }}</span>
      </div>
    </header>

    <div v-if="isTest" class="test-banner">
      <b>测试模式</b>
      <span>当前处于独立的测试沙盒：测试名单、测试竞速、测试抽奖与正式数据完全隔离；现场正式签到、正式中奖记录、导出和手机中奖推送都不受影响。</span>
    </div>

    <main class="wrap">
      <div v-if="error" class="alert error">{{ error }}</div>
      <div v-if="message" class="alert ok">{{ message }}</div>

      <section class="stats">
        <div class="stat">
          <span>已签到</span>
          <b>{{ data?.counts.signin ?? '—' }}<small> / {{ rosterTotal }}</small></b>
        </div>
        <div class="stat">
          <span>奖池人数</span>
          <b>{{ data ? poolMembers.length : '—' }}<small> 人</small></b>
        </div>
        <div class="stat">
          <span>手机在线</span>
          <b>{{ data?.counts.online ?? '—' }}</b>
        </div>
        <div class="stat">
          <span>大屏</span>
          <b class="small" :class="{ live: screenConnected }">{{ screenConnected ? '已连接' : '未连接' }}</b>
        </div>
        <div class="stat">
          <span>当前环节</span>
          <b class="small">{{ stageText }}</b>
        </div>
      </section>

      <p class="h5-line">
        手机端 <code>{{ data?.h5Url || '—' }}</code>
        <span>手机与电脑同一网络</span>
      </p>

      <div class="board-grid">
        <section class="panel roster-panel">
          <div class="panel-head">
            <h2>奖池名单</h2>
            <span>{{ poolMembers.length }} 人已进奖池 · {{ notSignedMembers.length }} 人未签到 · 已签到 {{ signedRosterCount }} / {{ rosterTotal }}</span>
          </div>

          <div class="roster-tools">
            <input v-model="rosterQuery" type="search" placeholder="搜索姓名 / 英文名 / 部门" />
            <div class="roster-tabs">
              <button :class="{ on: rosterFilter === 'pool' }" @click="rosterFilter = 'pool'">
                奖池名单 {{ poolMembers.length }}
              </button>
              <button :class="{ on: rosterFilter === 'out' }" @click="rosterFilter = 'out'">
                未签到 · 未进奖池 {{ notSignedMembers.length }}
              </button>
              <button :class="{ on: rosterFilter === 'all' }" @click="rosterFilter = 'all'">
                全部名单 {{ rosterTotal }}
              </button>
              <button
                v-if="excludedMembers.length"
                :class="{ on: rosterFilter === 'excluded' }"
                @click="rosterFilter = 'excluded'"
              >
                不参与抽奖 {{ excludedMembers.length }}
              </button>
            </div>
            <button
              v-if="hostMembers.length"
              class="mini host-signin"
              type="button"
              :disabled="busy || !unsignedHosts.length"
              :title="hostsAllSigned ? '主持人已全部签到' : '由总控台后台帮主持人代签到'"
              @click="signinHosts"
            >
              {{
                hostsAllSigned
                  ? '主持人已签到 ✓'
                  : `主持人后台补签（${unsignedHosts.map((h) => h.en).join('、')}）`
              }}
            </button>
            <button
              v-if="isTest"
              class="mini bulk-test"
              type="button"
              :disabled="busy || !notSignedMembers.length"
              @click="bulkSigninTest"
            >
              测试全员签到{{ notSignedMembers.length ? `（${notSignedMembers.length}）` : '' }}
            </button>
          </div>
          <div class="designated-signin">
            <div class="designated-field">
              <input
                v-model="designatedQuery"
                type="search"
                autocomplete="off"
                placeholder="指定某人签到：输入或选择英文名 / 中文名 / 编号"
                @focus="designatedOpen = true"
                @input="onDesignatedInput"
                @blur="onDesignatedBlur"
                @keydown.esc="designatedOpen = false"
                @keyup.enter="designatedSignin"
              />
              <div v-if="designatedOpen" class="designated-dropdown">
                <button
                  v-for="e in designatedOptions"
                  :key="e.id"
                  type="button"
                  class="designated-option"
                  @mousedown.prevent="pickDesignated(e)"
                >
                  <b>{{ e.en }}</b>
                  <span>{{ e.cn }} · {{ e.dept }} · {{ e.id }}</span>
                  <em :class="{ ok: e.signedIn }">{{ e.signedIn ? '已签到' : '未签到' }}</em>
                </button>
                <p v-if="!designatedOptions.length" class="designated-empty">
                  {{ designatedQuery.trim() ? '没有匹配的未签到同事' : '所有同事都已签到' }}
                </p>
              </div>
            </div>
            <button
              class="mini designated-btn"
              type="button"
              :disabled="busy || !designatedQuery.trim()"
              @click="designatedSignin"
            >
              指定签到
            </button>
            <span class="designated-hint">从名单里指定任意一位同事，后台直接代签到</span>
          </div>
          <p class="roster-note">
            已签到即进入奖池；主持人、颁奖嘉宾可签到、可参赛，但不参与任何奖品抽奖。主持人可由「主持人后台补签」代为签到，指定某位同事用上方「指定签到」，其他同事也可在「未签到 · 未进奖池 / 全部名单」里点「补签」。
          </p>

          <div class="roster">
            <div
              v-for="e in filteredRoster"
              :key="e.id"
              class="roster-row"
              :class="{
                on: rosterFilter === 'excluded' ? false : rosterFilter === 'all' ? e.signedIn : true,
                muted: rosterFilter === 'excluded',
              }"
            >
              <i class="dot"></i>
              <b>{{ e.participant?.lotteryName || e.en }}</b>
              <span class="en">{{ e.cn }}</span>
              <em>{{ e.dept }}</em>
              <button
                v-if="(rosterFilter === 'out' || rosterFilter === 'all') && !e.signedIn"
                class="mini"
                :disabled="busy"
                @click="manualSignin(e.id)"
              >
                补签
              </button>
              <span v-else-if="rosterFilter === 'excluded'" class="tag">不参与抽奖</span>
              <span v-else-if="rosterFilter === 'all'" class="tag signed">已签到</span>
              <span v-else class="code">{{ e.participant?.code }}</span>
            </div>
            <p v-if="!filteredRoster.length" class="empty">没有匹配的人</p>
          </div>
        </section>

        <section class="panel results-panel">
          <div class="panel-head">
            <h2>抽奖结果</h2>
            <div class="results-head-actions">
              <span>只显示已揭晓</span>
              <button
                class="mini export-all"
                :disabled="!!exportBusy || !(lottery?.prizes || []).some((p) => p.winners.length && !p.active)"
                @click="exportWinners('all')"
              >
                {{ exportBusy === 'all' ? '导出中…' : '导出全部中奖名单' }}
              </button>
            </div>
          </div>
          <p class="hint">开奖前不显示名单；大屏揭晓完成后自动记录，可按奖项导出中奖名单（CSV，Excel 可直接打开）。</p>

          <div class="result-list">
            <div
              v-for="p in lottery?.prizes || []"
              :key="p.key"
              class="result-card"
              :class="{ active: p.active, done: p.done }"
            >
              <div class="result-top">
                <div class="result-title">
                  <b>{{ p.name }}</b>
                  <span>{{ p.count }} 位 · {{ methodLabel(p.method) }}<template v-if="p.items?.length === 1"> · {{ p.items[0].name }}</template></span>
                </div>
                <div class="result-actions">
                  <button class="mini record-btn" type="button" @click="openRecord(p.key)">查看记录</button>
                  <button
                    v-if="p.winners.length && !p.active"
                    class="mini export-btn"
                    :disabled="!!exportBusy"
                    @click="exportWinners(p.key)"
                  >
                    {{ exportBusy === p.key ? '导出中…' : '导出名单' }}
                  </button>
                </div>
              </div>

              <div v-if="p.active" class="prize-live">
                开奖中 · 等待大屏揭晓
                <template v-if="p.key === 'lucky'">
                  · 已抓 {{ lottery?.luckyTaken ?? 0 }}/{{ p.count }}
                </template>
              </div>
              <div v-else-if="p.winners.length" class="result-winners">
                <span v-for="w in p.winners" :key="w.participantId">
                  <b>{{ w.lotteryName }}</b>
                  <i v-if="w.item && (p.items?.length || 0) > 1">{{ w.item }}</i>
                  <em>{{ w.englishName || w.nickname }}</em>
                </span>
              </div>
              <p v-else class="prize-empty">未开奖</p>
            </div>
          </div>

          <p class="results-note">
            开始抽奖、开始竞速等现场操作，都在大屏右下角“主持”控制条；揭晓完成后自动记录。
          </p>
        </section>
      </div>

      <details class="panel emergency">
        <summary>应急操作</summary>
        <div class="emergency-body">
          <p>
            仅在异常时使用，均会二次确认。重置抽奖会清空全部中奖记录；清空签到还会清空头像墙与奖池。
          </p>
          <button class="btn danger" :disabled="busy" @click="resetLottery">重置抽奖</button>
          <button class="btn danger" :disabled="busy" @click="clearSignins">清空签到</button>
        </div>
      </details>
    </main>

    <!-- 按奖项查看中奖记录明细 -->
    <div v-if="recordKey" class="record-mask" @click.self="closeRecord">
      <div class="record-dialog" role="dialog" aria-modal="true" :aria-label="(recordPrize?.name || '') + '中奖记录'">
        <header class="record-head">
          <div class="record-title">
            <p class="record-eyebrow">中奖记录</p>
            <h3>
              {{ recordPrize?.name || '奖项' }}
              <span>· {{ recordRows.length }} 位</span>
            </h3>
            <p class="record-sub">
              <template v-if="recordPrize">{{ methodLabel(recordPrize.method) }}</template>
              <template v-if="recordPrize?.items?.length === 1"> · {{ recordPrize.items[0].name }}</template>
            </p>
          </div>
          <div class="record-head-actions">
            <button
              v-if="recordRows.length && !recordPrize?.active"
              class="mini export-btn"
              :disabled="!!exportBusy"
              @click="recordPrize && exportWinners(recordPrize.key)"
            >
              {{ exportBusy === recordPrize?.key ? '导出中…' : '导出名单' }}
            </button>
            <button class="record-close" type="button" aria-label="关闭" @click="closeRecord">×</button>
          </div>
        </header>

        <div v-if="recordPrize?.active && !recordRows.length" class="record-empty">
          该奖项正在开奖中，大屏揭晓完成后自动记录。
        </div>
        <div v-else-if="!recordRows.length" class="record-empty">该奖项暂无已揭晓的中奖记录。</div>
        <div v-else class="record-table-wrap">
          <table class="record-table">
            <thead>
              <tr>
                <th>序号</th>
                <th>抽奖短名</th>
                <th>英文名</th>
                <th>中文名</th>
                <th>部门</th>
                <th>奖品</th>
                <th>中奖时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(w, i) in recordRows" :key="w.participantId">
                <td class="num">{{ w.orderNo || i + 1 }}</td>
                <td><b>{{ w.lotteryName }}</b></td>
                <td>{{ w.englishName || '—' }}</td>
                <td>{{ w.nickname || '—' }}</td>
                <td>{{ w.dept || '—' }}</td>
                <td class="item">{{ w.item || '—' }}</td>
                <td class="num">{{ fmtTime(w.createdAt) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <footer class="record-foot">
          <span>共 {{ recordRows.length }} 位中奖者 · 开奖中尚未揭晓的名单不会显示</span>
          <button class="record-btn-close" type="button" @click="closeRecord">关闭</button>
        </footer>
      </div>
    </div>
  </div>
</template>

<style scoped>
.control-page {
  position: fixed;
  inset: 0;
  overflow: auto;
  background: #f3ead8;
  color: #2b1d15;
  font-family: var(--sans);
}

.bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 14px 32px;
  background: #8f1713;
  color: #f7efdf;
  border-bottom: 2px solid #c9963c;
}

.bar-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.seal {
  width: 40px;
  height: 40px;
  display: grid;
  place-items: center;
  background: #a3231f;
  border: 1px solid rgba(235, 203, 134, 0.6);
  font-family: var(--serif);
  font-size: 24px;
  font-weight: 900;
  transform: rotate(-3deg);
}

.bar-brand b {
  display: block;
  font-family: var(--serif);
  font-size: 20px;
  letter-spacing: 0.08em;
}

.bar-brand span {
  display: block;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: rgba(247, 239, 223, 0.6);
}

.bar-actions {
  display: flex;
  align-items: center;
  gap: 18px;
  font-size: 12px;
}

.bar-actions a {
  color: #ebcb86;
  text-decoration: none;
  border-bottom: 1px solid rgba(235, 203, 134, 0.4);
  padding-bottom: 2px;
}

.conn {
  padding: 3px 9px;
  border: 1px solid rgba(247, 239, 223, 0.25);
  color: rgba(247, 239, 223, 0.6);
}

.conn.live {
  border-color: #7fa66b;
  color: #b9d6a6;
}

.mode-switch {
  display: inline-flex;
  border: 1px solid rgba(235, 203, 134, 0.55);
  border-radius: 4px;
  overflow: hidden;
  background: rgba(0, 0, 0, 0.18);
}

.mode-switch button {
  padding: 5px 14px;
  border: 0;
  background: transparent;
  color: rgba(247, 239, 223, 0.72);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  cursor: pointer;
  white-space: nowrap;
}

.mode-switch button + button {
  border-left: 1px solid rgba(235, 203, 134, 0.45);
}

.mode-switch button.on {
  background: #f2d79c;
  color: #6f110e;
}

.mode-switch button.on + button.on {
  background: #ffd980;
}

.mode-switch button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.control-page.is-test .bar {
  background: #7a3c08;
  border-bottom-color: #ffd27a;
}

.control-page.is-test .mode-switch button.on + button.on,
.control-page.is-test .mode-switch button.on {
  background: #ffe3a3;
  color: #6f3a08;
}

.test-banner {
  display: flex;
  align-items: center;
  gap: 12px;
  max-width: 1320px;
  margin: 18px auto 0;
  padding: 10px 16px;
  border: 1px solid #d79a3a;
  border-radius: 4px;
  background: #fff1d2;
  color: #7a3c08;
  font-size: 12.5px;
  line-height: 1.6;
}

.test-banner b {
  flex: none;
  padding: 2px 10px;
  border-radius: 3px;
  background: #b96a12;
  color: #fff6dc;
  font-size: 12px;
  letter-spacing: 0.08em;
}

.roster-tools .bulk-test {
  flex: none;
  padding: 5px 10px;
  border: 1px solid #d79a3a;
  background: #fff1d2;
  color: #8a4a08;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}

.roster-tools .bulk-test:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.roster-tools .host-signin {
  flex: none;
  padding: 5px 10px;
  border: 1px solid #b03a2a;
  background: #fff4e6;
  color: #8a1f14;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}

.roster-tools .host-signin:disabled {
  border-color: #c9b9a2;
  background: #f4efe6;
  color: #9a8b76;
  cursor: default;
}

.designated-signin {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  padding: 8px 10px;
  border: 1px dashed #c9a15a;
  border-radius: 4px;
  background: #fff9ec;
}

.designated-field {
  position: relative;
  flex: 1;
  min-width: 240px;
  display: flex;
}

.designated-signin input {
  flex: 1;
  min-width: 0;
  width: 100%;
  padding: 7px 10px;
  border: 1px solid #c9b593;
  background: #fffdf7;
  color: #2b1d15;
  font-size: 12px;
  outline: none;
}

.designated-signin input:focus {
  border-color: #a9761f;
}

.designated-dropdown {
  position: absolute;
  left: 0;
  right: 0;
  top: calc(100% + 4px);
  z-index: 50;
  max-height: 300px;
  overflow: auto;
  border: 1px solid #b89a63;
  background: #fffdf7;
  box-shadow: 0 10px 26px rgba(60, 30, 10, 0.22);
}

.designated-option {
  width: 100%;
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border: 0;
  border-bottom: 1px solid #efe3cc;
  background: transparent;
  color: #2b1d15;
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.designated-option:hover {
  background: #f8ecd6;
}

.designated-option b {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #8a1f14;
  font-size: 12.5px;
}

.designated-option span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #6f5c47;
  font-size: 11.5px;
}

.designated-option em {
  font-style: normal;
  padding: 1px 6px;
  border: 1px solid #d9a37d;
  color: #9a4a1a;
  font-size: 10.5px;
  white-space: nowrap;
}

.designated-option em.ok {
  border-color: #9bbd8a;
  color: #44702f;
  background: #f1f8ec;
}

.designated-empty {
  margin: 0;
  padding: 12px;
  text-align: center;
  color: #9c8a74;
  font-size: 12px;
}

.designated-signin .designated-btn {
  flex: none;
  padding: 6px 14px;
  border: 1px solid #a9761f;
  background: #f6e4bf;
  color: #7a1d14;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}

.designated-signin .designated-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.designated-hint {
  flex: none;
  font-size: 11px;
  color: #9c8a74;
}

.roster-row .tag.signed {
  border-color: #9bbd8a;
  color: #44702f;
  background: #f1f8ec;
}

.wrap {
  max-width: 1320px;
  margin: 0 auto;
  padding: 24px 24px 60px;
}

.alert {
  margin-bottom: 14px;
  padding: 10px 14px;
  font-size: 13px;
  border: 1px solid;
}

.alert.error {
  background: #fbe9e6;
  border-color: #c46a5a;
  color: #8a2519;
}

.alert.ok {
  background: #eef4e6;
  border-color: #8fa877;
  color: #3f5a2a;
}

.stats {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 1px;
  background: #d9c9ae;
  border: 1px solid #d9c9ae;
}

.stat {
  background: #faf4e7;
  padding: 16px 18px;
}

.stat span {
  display: block;
  font-size: 11px;
  letter-spacing: 0.14em;
  color: #7c6a59;
}

.stat b {
  display: block;
  margin-top: 4px;
  font-family: var(--serif);
  font-size: 34px;
  color: #9d211c;
  font-variant-numeric: tabular-nums;
}

.stat b small {
  font-family: var(--sans);
  font-size: 12px;
  color: #9c8a74;
}

.stat b.small {
  font-size: 24px;
}

.stat b.live {
  color: #4e7a63;
}

.h5-line {
  margin: 12px 0 0;
  font-size: 11px;
  color: #7c6a59;
}

.h5-line code {
  padding: 2px 6px;
  background: #efe2c9;
  color: #6f1210;
  font-size: 11px;
}

.h5-line span {
  margin-left: 8px;
  color: #9c8a74;
}

.board-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(360px, 0.75fr);
  gap: 20px;
  margin-top: 18px;
}

.panel {
  background: #faf4e7;
  border: 1px solid #d9c9ae;
  padding: 20px;
}

.panel-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid #d9c9ae;
}

.panel-head h2 {
  margin: 0;
  font-family: var(--serif);
  font-size: 22px;
  letter-spacing: 0.06em;
}

.panel-head span {
  font-size: 11px;
  letter-spacing: 0.1em;
  color: #7c6a59;
}

.hint {
  margin: 10px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: #9c8a74;
}

.roster-tools {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.roster-tools input {
  flex: 1;
  min-width: 160px;
  padding: 8px 10px;
  border: 1px solid #c9b593;
  background: #fffaf0;
  color: #2b1d15;
  font-size: 12px;
  outline: none;
}

.roster-tools input:focus {
  border-color: #a9761f;
}

.roster-note {
  margin: 8px 0 0;
  font-size: 11px;
  color: #9c8a74;
}

.roster-row .tag {
  padding: 2px 6px;
  border: 1px solid #d9c9ae;
  font-size: 10px;
  color: #7c6a59;
  white-space: nowrap;
}

.roster-row.muted .dot {
  background: #a9761f;
  box-shadow: none;
}

.roster-tabs {
  display: flex;
  gap: 4px;
}

.roster-tabs button {
  padding: 7px 10px;
  border: 1px solid #d9c9ae;
  background: #fffaf0;
  color: #7c6a59;
  font-size: 11px;
  cursor: pointer;
}

.roster-tabs button.on {
  border-color: #a9761f;
  background: #f8ecd6;
  color: #9d211c;
}

.roster {
  margin-top: 10px;
  max-height: 560px;
  overflow: auto;
  border-top: 1px solid #d9c9ae;
}

.roster-row {
  display: grid;
  grid-template-columns: 10px minmax(0, 1.1fr) minmax(0, 1.1fr) auto auto;
  align-items: center;
  gap: 8px;
  padding: 8px 2px;
  border-bottom: 1px solid #e4d6bd;
  font-size: 12px;
  color: #9c8a74;
  opacity: 0.55;
}

.roster-row.on {
  opacity: 1;
  color: #2b1d15;
  background: #fffaf0;
}

.roster-row .dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #c9b593;
}

.roster-row.on .dot {
  background: #9d211c;
  box-shadow: 0 0 0 3px rgba(157, 33, 28, 0.12);
}

.roster-row b {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.roster-row .en {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11px;
  color: #7c6a59;
}

.roster-row em {
  font-style: normal;
  font-size: 10px;
  color: #9c8a74;
  white-space: nowrap;
}

.roster-row .code {
  font-family: var(--mono, monospace);
  font-size: 9px;
  color: #a9761f;
}

.roster-row .mini {
  padding: 3px 8px;
  border: 1px solid #c9b593;
  background: #fffaf0;
  color: #8a2519;
  font-size: 10px;
  cursor: pointer;
}

.roster-row .mini:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.result-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}

.result-card {
  border: 1px solid #d9c9ae;
  background: #fffaf0;
  padding: 12px 14px;
}

.result-card.active {
  border-color: #a9761f;
  box-shadow: inset 0 0 0 1px rgba(169, 118, 31, 0.3);
}

.result-card.done {
  background: #faf4e7;
}

.results-head-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.results-head-actions .mini,
.result-top .mini {
  padding: 4px 10px;
  border: 1px solid #c9a66a;
  background: #fffaf0;
  color: #8a2519;
  font-size: 11px;
  cursor: pointer;
  white-space: nowrap;
}

.results-head-actions .mini:hover:not(:disabled),
.result-top .mini:hover:not(:disabled) {
  background: #f6e7c8;
  border-color: #a9761f;
}

.results-head-actions .mini:disabled,
.result-top .mini:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.result-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.result-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.result-top b {
  font-family: var(--serif);
  font-size: 18px;
  letter-spacing: 0.04em;
}

.result-top span {
  font-size: 10px;
  color: #7c6a59;
}

.result-winners {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 8px;
}

.result-winners span {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  padding: 2px 6px;
  border: 1px solid #e0d0b6;
  background: #f1e5cd;
}

.result-winners b {
  font-family: var(--serif);
  font-size: 12px;
  color: #9d211c;
}

.result-winners i {
  font-style: normal;
  font-size: 9px;
  padding-left: 4px;
  border-left: 1px solid #d9c9ae;
  color: #a9761f;
}

.result-winners em {
  font-style: normal;
  font-size: 9px;
  color: #7c6a59;
}

.prize-live {
  margin-top: 8px;
  padding: 8px 10px;
  border: 1px dashed #c9a66a;
  background: #f8ecd6;
  font-size: 11px;
  line-height: 1.6;
  color: #8a2519;
  letter-spacing: 0.04em;
}

.prize-empty {
  margin: 8px 0 0;
  font-size: 11px;
  color: #9c8a74;
}

.results-note {
  margin: 12px 0 0;
  font-size: 10px;
  line-height: 1.7;
  color: #9c8a74;
}

.emergency {
  margin-top: 20px;
}

.emergency summary {
  cursor: pointer;
  font-family: var(--serif);
  font-size: 16px;
  letter-spacing: 0.06em;
  color: #7c6a59;
}

.emergency-body {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding-top: 12px;
}

.emergency-body p {
  flex-basis: 100%;
  margin: 0;
  font-size: 11px;
  line-height: 1.7;
  color: #9c8a74;
}

.btn {
  padding: 9px 14px;
  border: 1px solid #b9a382;
  background: #fffaf0;
  color: #4a382c;
  cursor: pointer;
}

.btn:hover:not(:disabled) {
  border-color: #a9761f;
  color: #9d211c;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn.danger {
  border-color: #c46a5a;
  color: #8a2519;
}

.empty {
  padding: 20px 0;
  font-size: 13px;
  color: #9c8a74;
  text-align: center;
}

@media (max-width: 1100px) {
  .board-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .stats {
    grid-template-columns: 1fr 1fr;
  }

  .roster {
    max-height: 420px;
  }
}
.result-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: none;
}

.record-btn {
  padding: 4px 10px;
  border: 1px solid #c9a66a;
  background: #fffaf0;
  color: #8a2519;
  font-size: 11px;
  cursor: pointer;
  white-space: nowrap;
}

.record-btn:hover {
  background: #f6e7c8;
  border-color: #a9761f;
}

/* ---------- 中奖记录弹窗 ---------- */
.record-mask {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  place-items: center;
  padding: 24px;
  background: rgba(34, 12, 8, 0.62);
}

.record-dialog {
  width: min(900px, 100%);
  max-height: min(84vh, 780px);
  display: flex;
  flex-direction: column;
  background: #fffaf0;
  border: 1px solid #c9a66a;
  box-shadow: 0 28px 74px rgba(0, 0, 0, 0.42);
  color: #2b1d15;
}

.record-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 18px 22px 14px;
  background: linear-gradient(180deg, #fbf1df, #f5e8d0);
  border-bottom: 1px solid #e2d3b8;
}

.record-eyebrow {
  margin: 0;
  font-size: 10px;
  letter-spacing: 0.28em;
  color: #a9761f;
}

.record-title h3 {
  margin: 2px 0 0;
  font-family: var(--serif);
  font-size: 25px;
  letter-spacing: 0.08em;
  color: #8a2519;
}

.record-title h3 span {
  font-size: 14px;
  font-weight: 400;
  letter-spacing: 0.04em;
  color: #7c6a59;
}

.record-sub {
  margin: 3px 0 0;
  font-size: 11px;
  letter-spacing: 0.06em;
  color: #7c6a59;
}

.record-head-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: none;
}

.record-head-actions .mini {
  padding: 6px 12px;
  border: 1px solid #c9a66a;
  background: #fffaf0;
  color: #8a2519;
  font-size: 12px;
  cursor: pointer;
  white-space: nowrap;
}

.record-head-actions .mini:hover:not(:disabled) {
  background: #f6e7c8;
}

.record-head-actions .mini:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.record-close {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border: 1px solid #d9c9ae;
  background: #fffaf0;
  color: #7c6a59;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
}

.record-close:hover {
  color: #8a2519;
  border-color: #a9761f;
}

.record-empty {
  padding: 56px 24px;
  text-align: center;
  font-size: 13px;
  color: #9c8a74;
  letter-spacing: 0.04em;
}

.record-table-wrap {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.record-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.record-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: 9px 10px;
  background: #f1e5cd;
  border-bottom: 1px solid #d9c9ae;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: #7c4a12;
  text-align: left;
  white-space: nowrap;
}

.record-table td {
  padding: 8px 10px;
  border-bottom: 1px solid #efe3ce;
  vertical-align: middle;
}

.record-table tr:nth-child(even) td {
  background: #fdf8ee;
}

.record-table td b {
  font-family: var(--serif);
  font-size: 13.5px;
  color: #9d211c;
  letter-spacing: 0.03em;
}

.record-table td.item {
  color: #8a2519;
  font-weight: 600;
}

.record-table td.num {
  color: #7c6a59;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.record-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 22px;
  border-top: 1px solid #e2d3b8;
  background: #faf2e2;
  font-size: 11px;
  color: #7c6a59;
}

.record-btn-close {
  padding: 7px 22px;
  border: 1px solid #8f1713;
  background: #8f1713;
  color: #f7efdf;
  font-size: 12px;
  letter-spacing: 0.08em;
  cursor: pointer;
}

.record-btn-close:hover {
  background: #a5241c;
}

@media (max-width: 640px) {
  .record-mask {
    padding: 12px;
  }

  .record-head,
  .record-foot {
    padding-left: 14px;
    padding-right: 14px;
  }
}
</style>
