<script setup lang="ts">
import { computed } from 'vue'
import type { Avatar, LiveDanmaku } from '../lib/types'

const props = defineProps<{
  messages: LiveDanmaku[]
  avatars: Avatar[]
  stage: string
}>()

defineEmits<{
  (e: 'done', key: string): void
}>()

const map = computed(() => Object.fromEntries(props.avatars.map((a) => [a.key, a])))
</script>

<template>
  <div class="danmaku-layer" :class="{ warm: stage === 'warmup' }" aria-hidden="true">
    <div
      v-for="m in messages"
      :key="m.key"
      class="dm"
      :style="{ top: m.top + 'px', animationDuration: m.duration + 's' }"
      @animationend="$emit('done', m.key)"
    >
      <span class="dm-avatar" :style="{ background: map[m.avatarKey]?.c1 || '#a3231f' }">
        {{ map[m.avatarKey]?.char || '羊' }}
      </span>
      <b>{{ m.nickname }}</b>
      <span class="dm-text">{{ m.content }}</span>
    </div>
  </div>
</template>

<style scoped>
.danmaku-layer {
  position: absolute;
  left: 0;
  right: 0;
  top: 110px;
  bottom: 42px;
  z-index: 4;
  overflow: hidden;
  pointer-events: none;
}

.danmaku-layer.warm {
  top: 650px;
}

.dm {
  position: absolute;
  left: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 18px 7px 8px;
  border: 1px solid rgba(201, 150, 60, 0.38);
  border-radius: 999px;
  background: rgba(72, 13, 11, 0.62);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
  white-space: nowrap;
  animation-name: dm-fly;
  animation-timing-function: linear;
  animation-fill-mode: forwards;
  will-change: transform;
}

.dm-avatar {
  width: 30px;
  height: 30px;
  flex: none;
  display: grid;
  place-items: center;
  border-radius: 50%;
  border: 1px solid rgba(235, 203, 134, 0.55);
  color: #fdf3e2;
  font-family: var(--serif);
  font-size: 15.6px;
  font-weight: 700;
}

.dm b {
  font-family: var(--serif);
  font-size: 24px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--gold-2);
}

.dm-text {
  font-size: 26.4px;
  letter-spacing: 0.03em;
  color: #f7efdf;
}

@keyframes dm-fly {
  from {
    transform: translateX(0);
  }
  to {
    transform: translateX(calc(-100% - 1920px));
  }
}
</style>
