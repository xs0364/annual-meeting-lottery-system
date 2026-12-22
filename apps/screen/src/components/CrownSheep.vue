<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  medal: 'gold' | 'silver' | 'bronze'
  size?: number
}>()

const uid = Math.random().toString(36).slice(2, 8)
const px = computed(() => props.size ?? 64)

const palette = computed(() => {
  if (props.medal === 'gold') {
    return { light: '#ffe9a6', metal: '#f3d170', dark: '#9a6a1c', gem: '#c92a24' }
  }
  if (props.medal === 'silver') {
    return { light: '#ffffff', metal: '#dfe4ea', dark: '#8a929c', gem: '#c92a24' }
  }
  return { light: '#f3bd90', metal: '#d79058', dark: '#8a4f26', gem: '#c92a24' }
})
</script>

<template>
  <svg
    :width="px"
    :height="px"
    viewBox="0 0 100 100"
    class="crown-sheep"
    aria-hidden="true"
  >
    <defs>
      <linearGradient :id="`crown-${uid}`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" :stop-color="palette.light" />
        <stop offset="0.55" :stop-color="palette.metal" />
        <stop offset="1" :stop-color="palette.dark" />
      </linearGradient>
    </defs>

    <!-- 羊角 -->
    <path
      d="M30 52C20 46 14 54 21 59"
      fill="none"
      stroke="#c9963c"
      stroke-width="4.2"
      stroke-linecap="round"
    />
    <path
      d="M70 52C80 46 86 54 79 59"
      fill="none"
      stroke="#c9963c"
      stroke-width="4.2"
      stroke-linecap="round"
    />

    <!-- 耳朵 -->
    <ellipse cx="21" cy="62" rx="9" ry="5" fill="#f3e2c4" stroke="#c9963c" stroke-width="2" transform="rotate(-28 21 62)" />
    <ellipse cx="79" cy="62" rx="9" ry="5" fill="#f3e2c4" stroke="#c9963c" stroke-width="2" transform="rotate(28 79 62)" />

    <!-- 羊毛 -->
    <circle cx="34" cy="52" r="12" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />
    <circle cx="66" cy="52" r="12" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />
    <circle cx="42" cy="42" r="11" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />
    <circle cx="58" cy="42" r="11" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />
    <circle cx="50" cy="45" r="14" fill="#fbf1dc" stroke="#c9963c" stroke-width="2" />

    <!-- 脸 -->
    <ellipse cx="50" cy="64" rx="21" ry="18" fill="#fff6e6" stroke="#c9963c" stroke-width="2.2" />

    <!-- 眼睛与笑 -->
    <circle cx="41" cy="62" r="2.7" fill="#3a2412" />
    <circle cx="59" cy="62" r="2.7" fill="#3a2412" />
    <path
      d="M43 71q7 6 14 0"
      fill="none"
      stroke="#3a2412"
      stroke-width="2.2"
      stroke-linecap="round"
    />
    <ellipse cx="33" cy="69" rx="3.4" ry="2" fill="#e7a08e" opacity="0.55" />
    <ellipse cx="67" cy="69" rx="3.4" ry="2" fill="#e7a08e" opacity="0.55" />

    <!-- 皇冠 -->
    <path
      d="M27 41L21 19L35 28L50 11L65 28L79 19L73 41Z"
      :fill="`url(#crown-${uid})`"
      :stroke="palette.dark"
      stroke-width="2.4"
      stroke-linejoin="round"
    />
    <rect
      x="25"
      y="39"
      width="50"
      height="10"
      rx="4"
      :fill="`url(#crown-${uid})`"
      :stroke="palette.dark"
      stroke-width="2.2"
    />
    <circle cx="21" cy="19" r="3.4" :fill="palette.light" :stroke="palette.dark" stroke-width="1.6" />
    <circle cx="50" cy="11" r="3.8" :fill="palette.light" :stroke="palette.dark" stroke-width="1.6" />
    <circle cx="79" cy="19" r="3.4" :fill="palette.light" :stroke="palette.dark" stroke-width="1.6" />
    <circle cx="50" cy="44" r="3.4" fill="#c92a24" :stroke="palette.dark" stroke-width="1.6" />
  </svg>
</template>

<style scoped>
.crown-sheep {
  display: block;
  flex: none;
  filter: drop-shadow(0 5px 10px rgba(0, 0, 0, 0.35));
}
</style>
