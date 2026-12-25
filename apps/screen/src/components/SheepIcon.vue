<script setup lang="ts">
import { computed } from 'vue'
import type { Avatar } from '../lib/types'

const props = withDefaults(
  defineProps<{
    avatar?: Avatar
    size?: number
    muted?: boolean
  }>(),
  { size: 48, muted: false },
)

const fallback: Avatar = {
  key: 'fuxi',
  char: '福',
  name: '福羊',
  c1: '#a3231f',
  c2: '#e8b45a',
}

const a = computed(() => props.avatar ?? fallback)
const width = computed(() => props.size)
const height = computed(() => Math.round(props.size * 0.77))
</script>

<template>
  <svg
    class="sheep-icon"
    :class="{ muted }"
    :width="width"
    :height="height"
    viewBox="0 0 104 80"
    role="img"
    :aria-label="a.name"
  >
    <path
      d="M34 58 L33 70 M46 60 L46 71 M64 60 L64 71 M76 58 L78 69"
      stroke="#3a2418"
      stroke-width="3"
      stroke-linecap="round"
    />
    <circle cx="22" cy="40" r="6" fill="#f7efdf" stroke="#c9963c" stroke-width="1.4" />
    <g fill="#f7efdf" stroke="#c9963c" stroke-width="1.6">
      <circle cx="35" cy="41" r="14" />
      <circle cx="50" cy="33" r="16" />
      <circle cx="65" cy="41" r="14" />
      <rect x="30" y="38" width="40" height="19" rx="9.5" />
    </g>
    <ellipse cx="82" cy="38" rx="13" ry="12" fill="#f7efdf" stroke="#c9963c" stroke-width="1.6" />
    <ellipse
      cx="72"
      cy="27"
      rx="8"
      ry="4.5"
      :fill="a.c2"
      stroke="#3a2418"
      stroke-width="1.2"
      transform="rotate(-24 72 27)"
    />
    <ellipse
      cx="92"
      cy="27"
      rx="8"
      ry="4.5"
      :fill="a.c2"
      stroke="#3a2418"
      stroke-width="1.2"
      transform="rotate(24 92 27)"
    />
    <path
      d="M77 27 C70 18 72 12 79 12"
      fill="none"
      stroke="#c9963c"
      stroke-width="3"
      stroke-linecap="round"
    />
    <path
      d="M87 27 C94 18 92 12 85 12"
      fill="none"
      stroke="#c9963c"
      stroke-width="3"
      stroke-linecap="round"
    />
    <circle cx="78" cy="38" r="1.9" fill="#241a14" />
    <circle cx="87" cy="38" r="1.9" fill="#241a14" />
    <path d="M82 45 q2 2 4 0" fill="none" stroke="#241a14" stroke-width="1.2" stroke-linecap="round" />
    <rect x="40" y="35" width="22" height="16" rx="4" :fill="a.c1" stroke="#c9963c" stroke-width="1.4" />
    <text
      x="51"
      y="46.5"
      text-anchor="middle"
      font-size="12"
      font-family="'Noto Serif SC', serif"
      font-weight="700"
      fill="#fdf3e2"
    >
      {{ a.char }}
    </text>
    <circle cx="75" cy="50" r="3" fill="#c9963c" />
  </svg>
</template>

<style scoped>
.sheep-icon {
  display: block;
  overflow: visible;
  filter: drop-shadow(0 3px 4px rgba(0, 0, 0, 0.22));
}

.sheep-icon.muted {
  opacity: 0.45;
  filter: grayscale(0.4);
}
</style>
