<script setup lang="ts">
import { computed } from 'vue'
import SheepIcon from './SheepIcon.vue'
import type { Avatar, Participant } from '../lib/types'

const props = defineProps<{
  participants: Participant[]
  avatars: Avatar[]
}>()

const shown = computed(() => [...props.participants].reverse().slice(0, 76))
const map = computed(() => Object.fromEntries(props.avatars.map((a) => [a.key, a])))
</script>

<template>
  <div class="wall" :class="{ empty: participants.length === 0 }">
    <div v-if="!participants.length" class="empty-state">
      <div class="empty-seal">羊</div>
      <p>扫码签到，让你的小羊上墙</p>
      <span>英文名 + 一只小羊，30 秒加入今晚的羊群</span>
    </div>

    <TransitionGroup v-else name="pop" tag="div" class="wall-grid">
      <div v-for="p in shown" :key="p.id" class="chip">
        <SheepIcon :avatar="map[p.avatarKey]" :size="32" />
        <b>{{ p.lotteryName || p.englishName || 'WEST' }}</b>
        <span>{{ p.nickname || p.englishName }}<template v-if="p.dept"> · {{ p.dept }}</template></span>
      </div>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.wall {
  height: 100%;
  overflow: hidden;
}

.wall.empty {
  display: grid;
  place-items: center;
}

.empty-state {
  text-align: center;
  color: var(--muted);
}

.empty-seal {
  width: 78px;
  height: 78px;
  margin: 0 auto 16px;
  display: grid;
  place-items: center;
  border: 1px solid rgba(201, 150, 60, 0.55);
  color: var(--gold-2);
  font-family: var(--serif);
  font-size: 52.8px;
  font-weight: 900;
  transform: rotate(-3deg);
  opacity: 0.85;
}

.empty-state p {
  margin: 0;
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.08em;
  color: var(--paper);
}

.empty-state span {
  display: block;
  margin-top: 8px;
  font-size: 18px;
  letter-spacing: 0.06em;
  color: var(--muted);
}

.wall-grid {
  display: grid;
  /* 19 列 × 4 行（最多 76 人），保持原签到墙高度不挡背景视频；压缩头像与间距换取更宽的文字区 */
  grid-template-columns: repeat(19, minmax(0, 1fr));
  gap: 4px 6px;
  align-content: start;
  height: 100%;
  overflow: hidden;
}

.chip {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  padding: 2px 1px 1px;
  border-radius: 4px;
  background: linear-gradient(180deg, rgba(255, 226, 178, 0.08), rgba(255, 226, 178, 0.02));
  border: 1px solid rgba(201, 150, 60, 0.16);
}

.chip b {
  max-width: 84px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13.5px;
  font-weight: 500;
  line-height: 1.2;
  color: var(--paper);
}

.chip span {
  max-width: 84px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 10.5px;
  line-height: 1.2;
  letter-spacing: 0.01em;
  color: var(--muted);
}

.pop-enter-active {
  transition: opacity 0.5s ease, transform 0.5s cubic-bezier(0.22, 1.4, 0.36, 1);
}

.pop-enter-from {
  opacity: 0;
  transform: translateY(18px) scale(0.7);
}

.pop-move {
  transition: transform 0.45s ease;
}
</style>
