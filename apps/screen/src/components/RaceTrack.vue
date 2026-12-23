<script setup lang="ts">
import { computed } from 'vue'
import SheepIcon from './SheepIcon.vue'
import type { Avatar, Race, RacePlayer } from '../lib/types'

const props = defineProps<{
  race: Race
  avatars: Avatar[]
}>()

const map = computed(() => Object.fromEntries(props.avatars.map((a) => [a.key, a])))

// 实时动态排名：已冲线的按冲线用时在前，其余按当前进度从高到低
const rankedPlayers = computed(() => {
  const arr = [...props.race.players]
  arr.sort((a, b) => {
    if (a.fin && b.fin) return (a.ms ?? 1e9) - (b.ms ?? 1e9)
    if (a.fin !== b.fin) return a.fin ? -1 : 1
    return b.p - a.p || a.rank - b.rank || a.lane - b.lane
  })
  return arr
})

// 赛道只展示前十名（动态换位）
const topPlayers = computed(() => rankedPlayers.value.slice(0, 10))
const TOP_N = 10

const totalCount = computed(() => props.race.total || props.race.players.length)
const modeLabel = computed(() => '点击竞速')

const elapsedText = computed(() => {
  const total = Math.floor((props.race.elapsedMs || 0) / 1000)
  const m = String(Math.floor(total / 60)).padStart(2, '0')
  const s = String(total % 60).padStart(2, '0')
  return `${m}:${s}`
})

const runnerLeft = (p: RacePlayer) => 4 + (Math.max(0, Math.min(1000, p.p)) / 1000) * 90
const pct = (p: RacePlayer) => Math.round(p.p / 10)

// 10 条大跑道，单列展示，略拉高铺满赛道区，下方留实时赛况条
const laneHeight = computed(() => {
  const n = Math.max(1, topPlayers.value.length)
  return Math.max(46, Math.min(74, Math.floor(740 / n)))
})

// 实时赛况：已冲线人数、第 10 名守门员与第 11 名追赶差距
const finishedCount = computed(() => props.race.players.filter((p) => p.fin).length)
const tenth = computed(() => topPlayers.value[9] || null)
const eleventh = computed(() => rankedPlayers.value[10] || null)
const gapPct = computed(() => {
  const a = tenth.value
  const b = eleventh.value
  if (!a || !b) return 0
  return Math.max(0, Math.round((a.p - b.p) / 10))
})
const liveHint = computed(() => {
  if (props.race.state === 'ready') return '等待主持人发令'
  if (props.race.state === 'countdown') return '准备起跑'
  if (props.race.state === 'running') return '点击手机为小羊加速'
  return '实时动态更新'
})
const roadHeight = computed(() => Math.max(30, Math.min(48, Math.round(laneHeight.value * 0.66))))
const sheepSize = computed(() => Math.max(36, Math.min(58, Math.round(laneHeight.value * 0.78))))
const whoIconSize = computed(() => Math.max(28, Math.min(38, Math.round(laneHeight.value * 0.5))))
</script>

<template>
  <section class="track-panel">
    <div class="track-head">
      <div class="mode"><i></i>{{ modeLabel }}</div>
      <div class="track-title">灵羊启运 · 赛道</div>
      <div class="timer">{{ elapsedText }}</div>
      <div class="total">
        {{ totalCount }} 只小羊
        <em>· 动态展示前 {{ Math.min(TOP_N, totalCount || TOP_N) }} 名</em>
      </div>
    </div>

    <div class="track-body">
      <div v-if="!topPlayers.length" class="waiting-box">
        <span>等待主持人开赛</span>
        <small>开赛后实时展示领先的前十名小羊</small>
      </div>

      <template v-else>
        <TransitionGroup
          name="lane-move"
          tag="div"
          class="lanes"
          :style="{ '--lane-h': laneHeight + 'px', '--road-h': roadHeight + 'px' }"
        >
          <div
            v-for="(p, idx) in topPlayers"
            :key="p.pid"
            class="lane"
            :class="{
              finished: p.fin,
              podium: idx < 3,
              'top-1': idx === 0,
              'top-2': idx === 1,
              'top-3': idx === 2,
            }"
          >
            <div class="rank">{{ idx + 1 }}</div>
            <div class="who">
              <SheepIcon :avatar="map[p.avatar]" :size="whoIconSize" />
              <span>{{ p.name }}</span>
              <em v-if="p.bot">演示</em>
            </div>
            <div class="road">
              <i class="runner" :style="{ left: runnerLeft(p) + '%' }">
                <SheepIcon :avatar="map[p.avatar]" :size="sheepSize" />
              </i>
            </div>
            <div class="pct">{{ pct(p) }}%</div>
          </div>
        </TransitionGroup>

        <div class="scale">
          <span></span>
          <span></span>
          <div class="scale-bar"><i>25%</i><i>50%</i><i>75%</i><i>终点</i></div>
          <span></span>
        </div>

        <div class="track-livebar">
          <span class="lb-item">
            已冲线 <b>{{ finishedCount }}</b> / {{ totalCount }}
          </span>
          <span class="lb-item lb-mid">
            <template v-if="tenth">
              前十守门员 <b>{{ tenth.name }}</b>
              <template v-if="eleventh">
                · 第 11 名 {{ eleventh.name }}
                <template v-if="gapPct > 0">距前十 {{ gapPct }}%</template>
                <template v-else>紧咬前十</template>
              </template>
              <template v-else> · 已锁定前十</template>
            </template>
            <template v-else>前十名实时动态展示</template>
          </span>
          <span class="lb-item lb-right">{{ liveHint }} · 用时 {{ elapsedText }}</span>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.track-panel {
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  padding: 20px 26px 14px;
  background:
    radial-gradient(900px 360px at 12% -20%, rgba(226, 174, 96, 0.16), transparent 60%),
    linear-gradient(160deg, rgba(255, 235, 200, 0.075), rgba(255, 235, 200, 0.02));
  border: 1px solid rgba(201, 150, 60, 0.32);
  border-radius: 3px;
}

.track-head {
  display: flex;
  align-items: center;
  gap: 22px;
  padding-bottom: 14px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.26);
}

.mode {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px;
  border: 1px solid rgba(201, 150, 60, 0.5);
  color: var(--gold-2);
  font-size: 14.4px;
  letter-spacing: 0.12em;
}

.mode i {
  width: 6px;
  height: 6px;
  background: var(--gold);
  transform: rotate(45deg);
}

.track-title {
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.12em;
  color: var(--paper);
}

.timer {
  margin-left: auto;
  font-family: var(--serif);
  font-size: 31.2px;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.total {
  font-size: 15.6px;
  letter-spacing: 0.08em;
  color: var(--muted);
  white-space: nowrap;
}

.total em {
  font-style: normal;
  font-size: 13.2px;
  color: rgba(235, 203, 134, 0.78);
}

.track-body {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

/* ---------- 前十名动态跑道（单列大字版） ---------- */
.lanes {
  --rank-w: 64px;
  --who-w: 236px;
  --pct-w: 78px;
  --lane-gap: 16px;
  --name-fs: 25.2px;
  --rank-fs: 36px;
  --pct-fs: 19.2px;
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 6px 0 2px;
  overflow: hidden;
}

.lane {
  display: grid;
  grid-template-columns: var(--rank-w) var(--who-w) minmax(0, 1fr) var(--pct-w);
  align-items: center;
  gap: var(--lane-gap);
  height: var(--lane-h, 68px);
  flex: none;
  border-bottom: 1px solid rgba(201, 150, 60, 0.12);
}

/* 名次动态换位动画 */
.lane-move-move {
  transition: transform 0.5s cubic-bezier(0.22, 0.8, 0.3, 1);
}

.lane-move-enter-active,
.lane-move-leave-active {
  transition:
    opacity 0.28s ease,
    transform 0.28s ease;
}

.lane-move-enter-from {
  opacity: 0;
  transform: translateX(18px);
}

.lane-move-leave-to {
  opacity: 0;
}

.lane-move-leave-active {
  position: absolute;
  left: 0;
  right: 0;
  width: 100%;
}

.waiting-box {
  position: absolute;
  inset: 0;
  display: grid;
  place-content: center;
  gap: 8px;
  text-align: center;
}

.waiting-box span {
  font-family: var(--serif);
  font-size: 40.8px;
  letter-spacing: 0.12em;
  color: var(--gold-2);
}

.waiting-box small {
  font-size: 16.8px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.rank {
  font-family: var(--serif);
  font-size: var(--rank-fs);
  font-weight: 800;
  text-align: center;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.lane.top-1 .rank {
  color: #ffdf9a;
  text-shadow: 0 0 14px rgba(255, 214, 130, 0.7);
}

.lane.top-2 .rank {
  color: #e8e2d4;
}

.lane.top-3 .rank {
  color: #e0a574;
}

.lane.podium .runner {
  filter: drop-shadow(0 0 9px rgba(235, 203, 134, 0.62));
}

.lane.finished .rank {
  color: #fdf3e2;
}

.who {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.who :deep(svg) {
  flex: none;
}

.who span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--name-fs);
  font-weight: 600;
  letter-spacing: 0.03em;
  color: var(--paper);
  line-height: 1.2;
}

.who em {
  flex: none;
  font-style: normal;
  font-size: 12px;
  letter-spacing: 0.08em;
  color: var(--muted);
  border: 1px solid rgba(196, 174, 145, 0.35);
  padding: 0 4px;
  border-radius: 2px;
}

.road {
  position: relative;
  height: var(--road-h);
  border-right: 2px solid rgba(201, 150, 60, 0.65);
  background:
    repeating-linear-gradient(90deg, rgba(235, 203, 134, 0.13) 0 1px, transparent 1px 25%),
    linear-gradient(180deg, rgba(255, 239, 213, 0.04), rgba(255, 239, 213, 0.015));
  border-radius: 2px 0 0 2px;
}

.road::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -3px;
  border-bottom: 1px dashed rgba(201, 150, 60, 0.18);
}

.runner {
  position: absolute;
  top: 50%;
  transform: translate(-50%, -50%);
  transition: left 0.24s linear;
  will-change: left;
}

.lane.finished .runner {
  filter: drop-shadow(0 0 10px rgba(235, 203, 134, 0.65));
}

.pct {
  text-align: right;
  font-size: var(--pct-fs);
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.scale {
  display: grid;
  grid-template-columns: 64px 236px minmax(0, 1fr) 78px;
  gap: 16px;
  align-items: center;
  padding-top: 4px;
  margin-top: auto;
}

.scale-bar {
  display: flex;
  justify-content: space-between;
  padding-right: 2px;
  font-size: 13.2px;
  letter-spacing: 0.05em;
  color: rgba(196, 174, 145, 0.72);
  font-variant-numeric: tabular-nums;
}

.scale-bar i {
  font-style: normal;
}

/* 底部实时赛况条 */
.track-livebar {
  flex: none;
  margin-top: 10px;
  height: 52px;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 18px;
  padding: 0 18px;
  border: 1px solid rgba(235, 203, 134, 0.38);
  border-radius: 3px;
  background: linear-gradient(90deg, rgba(255, 226, 178, 0.1), rgba(255, 226, 178, 0.035));
  box-shadow: inset 0 0 18px rgba(255, 214, 130, 0.05);
  white-space: nowrap;
  overflow: hidden;
}

.lb-item {
  font-size: 15px;
  letter-spacing: 0.06em;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
}

.lb-item b {
  color: var(--gold-2);
  font-family: var(--serif);
  font-size: 20.4px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.lb-mid {
  text-align: center;
}

.lb-right {
  text-align: right;
  color: rgba(235, 203, 134, 0.82);
}
</style>
