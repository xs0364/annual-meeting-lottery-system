<script setup lang="ts">
import { computed, ref } from 'vue'
import CrownSheep from './CrownSheep.vue'
import type { Avatar, Race } from '../lib/types'

const props = defineProps<{
  race: Race
  avatars: Avatar[]
  h5Url: string
  eventCode: string
}>()

const qrFailed = ref(false)
const qrTarget = computed(() => `${props.h5Url}/?e=${encodeURIComponent(props.eventCode)}`)
const qrSrc = computed(() => `/api/qr?url=${encodeURIComponent(qrTarget.value)}`)

const top = computed(() => [...props.race.players].sort((a, b) => a.rank - b.rank).slice(0, 10))
const map = computed(() => Object.fromEntries(props.avatars.map((a) => [a.key, a])))

function medalOf(rank: number): 'gold' | 'silver' | 'bronze' {
  return rank === 1 ? 'gold' : rank === 2 ? 'silver' : 'bronze'
}
</script>

<template>
  <aside class="rank-panel">
    <div class="rank-head">
      <div>
        <span class="eyebrow">LIVE</span>
        <h2>实时排名</h2>
      </div>
      <span class="total">{{ race.total }} 只</span>
    </div>

    <div v-if="h5Url" class="rank-qr">
      <img v-if="!qrFailed" :src="qrSrc" alt="扫码进入赛道" @error="qrFailed = true" />
      <div v-else class="rank-qr-fallback">{{ qrTarget }}</div>
      <div class="rank-qr-copy">
        <b>扫码进入赛道</b>
        <span>掉线了？新来的同事？<br>扫一扫随时进入</span>
      </div>
    </div>

    <ol v-if="top.length" class="rank-list">
      <li v-for="p in top" :key="p.pid" :class="`top-${p.rank}`">
        <CrownSheep v-if="p.rank >= 1 && p.rank <= 3" class="no-crown" :medal="medalOf(p.rank)" :size="30" />
        <b v-else class="no">{{ p.rank }}</b>
        <i class="mini" :style="{ background: map[p.avatar]?.c1 || '#a3231f' }">
          {{ map[p.avatar]?.char || '羊' }}
        </i>
        <span class="name">{{ p.name }}<em v-if="p.bot">演示</em></span>
        <span class="pct">{{ Math.round(p.p / 10) }}%</span>
      </li>
    </ol>

    <div v-else class="rank-empty">
      <span>尚未开赛</span>
      <small>签到后自动加入下一场</small>
    </div>

    <div class="rank-foot">
      <span>前 10 名</span>
      <span>点击模式</span>
    </div>

  </aside>
</template>

<style scoped>
.rank-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  padding: 22px 22px 16px;
  background: linear-gradient(180deg, rgba(255, 239, 213, 0.07), rgba(255, 239, 213, 0.02));
  border: 1px solid rgba(201, 150, 60, 0.3);
  border-radius: 3px;
}

.rank-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  padding-bottom: 14px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.28);
}

.eyebrow {
  display: block;
  font-family: var(--sans);
  font-size: 10.8px;
  letter-spacing: 0.28em;
  color: var(--gold);
}

.rank-head h2 {
  margin: 2px 0 0;
  font-family: var(--serif);
  font-size: 31.2px;
  letter-spacing: 0.1em;
  color: var(--paper);
}

.total {
  padding-bottom: 4px;
  font-size: 14.4px;
  color: var(--muted);
  letter-spacing: 0.06em;
}

.rank-list {
  list-style: none;
  margin: 10px 0 0;
  padding: 0;
  flex: 1;
  overflow: hidden;
}

.rank-list li {
  display: grid;
  grid-template-columns: 30px 32px minmax(0, 1fr) 44px;
  align-items: center;
  gap: 8px;
  height: 52px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.12);
}

.no-crown {
  justify-self: center;
}

.no {
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 600;
  color: var(--muted);
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.top-1 .no {
  color: #f2cf7e;
  font-size: 26.4px;
}

.top-2 .no {
  color: #d8d2c4;
}

.top-3 .no {
  color: #d9a06a;
}

.mini {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  border: 1px solid rgba(235, 203, 134, 0.55);
  color: #fdf3e2;
  font-family: var(--serif);
  font-size: 15.6px;
  font-weight: 700;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 18px;
  color: var(--paper);
}

.name em {
  font-style: normal;
  margin-left: 4px;
  font-size: 10.8px;
  color: var(--muted);
}

.pct {
  text-align: right;
  font-size: 14.4px;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.rank-empty {
  flex: 1;
  display: grid;
  place-content: center;
  gap: 8px;
  text-align: center;
}

.rank-empty span {
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.1em;
  color: var(--gold-2);
}

.rank-empty small {
  font-size: 14.4px;
  color: var(--muted);
}

.rank-foot {
  display: flex;
  justify-content: space-between;
  padding-top: 12px;
  border-top: 1px solid rgba(201, 150, 60, 0.24);
  font-size: 12px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.rank-qr {
  flex: none;
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 10px 0 4px;
  padding: 9px;
  background: linear-gradient(170deg, #fbf3e2, #f1e3c8);
  border: 1px solid rgba(201, 150, 60, 0.9);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.25);
}

.rank-qr img {
  width: 132px;
  height: 132px;
  flex: none;
  padding: 3px;
  background: #fff;
  border: 1px solid rgba(90, 26, 18, 0.2);
}

.rank-qr-copy b {
  display: block;
  font-family: var(--serif);
  font-size: 24px;
  letter-spacing: 0.08em;
  color: var(--red);
}

.rank-qr-copy span {
  display: block;
  margin-top: 6px;
  font-size: 13.2px;
  line-height: 1.7;
  letter-spacing: 0.05em;
  color: #8a5a1e;
}

.rank-qr-fallback {
  width: 132px;
  flex: none;
  font-size: 9.6px;
  word-break: break-all;
  color: #8a5a1e;
}
</style>
