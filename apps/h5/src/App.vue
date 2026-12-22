<script setup lang="ts">
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ChargeOverlay from './components/ChargeOverlay.vue'
import WinnerOverlay from './components/WinnerOverlay.vue'
import { store } from './lib/store'

const route = useRoute()
const router = useRouter()

// 选手入场 / 倒计时 / 比赛进行中：已签到手机无论在哪个页面（包括中途退出后重新打开），都自动回到竞速页
watch(
  () => [store.race?.state, route.path, store.participant?.id] as const,
  ([state, path, pid]) => {
    if (!pid) return
    if (state !== 'ready' && state !== 'countdown' && state !== 'running') return
    if (path === '/game' || path === '/') return
    void router.push('/game')
  },
  { immediate: true },
)
</script>

<template>
  <router-view />
  <ChargeOverlay />
  <WinnerOverlay />
</template>
