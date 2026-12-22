<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import SheepIcon from './SheepIcon.vue'
import { ackWinner, dismissWinner, store } from '../lib/store'

const AUTO_CLOSE_MS = 10000

const w = computed(() => store.meWinner)
const avatar = computed(() => store.config?.avatars.find((a) => a.key === w.value?.avatarKey))
const itemLen = computed(() => (w.value?.item || '').length)

let acked = false
let autoTimer = 0

function vibrate(pattern: number | number[]) {
  try {
    ;(navigator as Navigator & { vibrate?: (p: number | number[]) => boolean }).vibrate?.(pattern)
  } catch {
    // ignore
  }
}

// 全屏页真正展示到用户眼前时确认一次：之后刷新/重开不再重复补弹
function markSeen() {
  if (!store.meWinner || acked) return
  acked = true
  void ackWinner()
  vibrate([40, 60, 40, 60, 140])
  window.clearTimeout(autoTimer)
  autoTimer = window.setTimeout(() => {
    dismissWinner()
  }, AUTO_CLOSE_MS)
}

function close() {
  window.clearTimeout(autoTimer)
  dismissWinner()
}

function onVisibility() {
  if (document.visibilityState === 'visible' && store.meWinner) markSeen()
}

watch(
  () => store.meWinner,
  (val) => {
    window.clearTimeout(autoTimer)
    acked = false
    if (!val) return
    if (document.visibilityState === 'visible') markSeen()
  },
  { immediate: true },
)

watch(
  () => !!store.meWinner,
  (on) => {
    document.body.style.overflow = on ? 'hidden' : ''
  },
)

onMounted(() => {
  document.addEventListener('visibilitychange', onVisibility)
})

onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', onVisibility)
  window.clearTimeout(autoTimer)
  document.body.style.overflow = ''
})
</script>

<template>
  <Transition name="winner-pop">
    <div v-if="w" class="winner-overlay" :class="'pk-' + w.prizeKey" role="dialog" aria-modal="true">
      <div class="w-rays"></div>
      <i v-for="n in 14" :key="n" class="w-dot" :style="{ '--i': n }"></i>

      <div class="w-inner">
        <p class="w-eyebrow">2027 · 丁未羊年 · 年会抽奖</p>
        <h1 class="w-badge">恭喜中奖</h1>

        <div class="w-sheep">
          <SheepIcon :avatar="avatar" :size="118" />
        </div>

        <p class="w-name">
          恭喜 <b>{{ w.lotteryName || w.englishName || w.nickname }}</b>
          <template v-if="w.nickname && w.nickname !== w.lotteryName">（{{ w.nickname }}）</template>
        </p>

        <div class="w-tier">{{ w.prizeName }}</div>
        <div class="w-item" :class="{ long: itemLen > 10, xlong: itemLen > 14 }">{{ w.item }}</div>
        <p v-if="w.sub" class="w-sub">{{ w.sub }}</p>

        <p class="w-bless">祥羊献瑞 · 羊年大吉 · 好运连连</p>

        <button class="w-btn" type="button" @click="close">收下好礼</button>
        <p class="w-tip">也可稍等片刻自动返回</p>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.winner-overlay {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: max(20px, env(safe-area-inset-top, 0px)) 20px max(20px, env(safe-area-inset-bottom, 0px));
  background:
    radial-gradient(120% 80% at 50% 18%, #d63c2c 0%, #ad2019 40%, #5e0c09 100%);
  overflow: hidden;
  color: #fbf1dc;
}

.w-rays {
  position: absolute;
  left: 50%;
  top: 44%;
  width: 190vmax;
  height: 190vmax;
  transform: translate(-50%, -50%);
  background: repeating-conic-gradient(
    from 0deg,
    rgba(255, 222, 146, 0.17) 0deg 7deg,
    transparent 7deg 18deg
  );
  -webkit-mask-image: radial-gradient(circle, transparent 6%, #000 24%, transparent 68%);
  mask-image: radial-gradient(circle, transparent 6%, #000 24%, transparent 68%);
  animation: w-spin 26s linear infinite;
  pointer-events: none;
}

@keyframes w-spin {
  to {
    transform: translate(-50%, -50%) rotate(360deg);
  }
}

.w-dot {
  position: absolute;
  top: -12px;
  left: calc(var(--i) * 7.1%);
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #ffe29a;
  opacity: 0;
  pointer-events: none;
  animation: w-fall calc(2.9s + var(--i) * 0.17s) linear infinite;
  animation-delay: calc(var(--i) * -0.37s);
}

.w-dot:nth-child(3n) {
  background: #ffb7c4;
}

.w-dot:nth-child(4n) {
  width: 6px;
  height: 11px;
  border-radius: 3px;
}

@keyframes w-fall {
  0% {
    transform: translateY(-10px) rotate(0deg);
    opacity: 0;
  }
  12% {
    opacity: 0.85;
  }
  100% {
    transform: translateY(112vh) rotate(560deg);
    opacity: 0;
  }
}

.w-inner {
  position: relative;
  width: 100%;
  max-width: 420px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 30px 22px 22px;
  border: 1px solid rgba(255, 225, 160, 0.65);
  border-radius: 24px;
  background:
    linear-gradient(180deg, rgba(255, 246, 222, 0.17), rgba(255, 246, 222, 0.04));
  box-shadow:
    0 24px 64px rgba(0, 0, 0, 0.48),
    inset 0 0 0 1px rgba(255, 214, 130, 0.12),
    inset 0 0 60px rgba(255, 190, 110, 0.08);
}

.w-eyebrow {
  margin: 0;
  font-size: 10px;
  letter-spacing: 0.28em;
  color: #ffe3ab;
}

.w-badge {
  margin: 8px 0 0;
  font-family: var(--serif);
  font-size: 46px;
  font-weight: 900;
  letter-spacing: 0.12em;
  line-height: 1.12;
  color: #fff4d2;
  text-shadow:
    0 0 32px rgba(255, 196, 96, 0.75),
    0 4px 0 rgba(96, 14, 9, 0.6);
}

.w-sheep {
  margin: 10px 0 2px;
  filter: drop-shadow(0 12px 18px rgba(0, 0, 0, 0.38));
  animation: w-sheep-bounce 1.5s ease-in-out infinite;
}

@keyframes w-sheep-bounce {
  50% {
    transform: translateY(-6px) scale(1.03);
  }
}

.w-name {
  margin: 6px 0 0;
  font-family: var(--serif);
  font-size: 20px;
  letter-spacing: 0.06em;
  color: #ffeccb;
}

.w-name b {
  color: #ffe08f;
  font-weight: 900;
}

.w-tier {
  margin-top: 12px;
  padding: 4px 20px;
  border: 1px solid rgba(255, 224, 150, 0.8);
  border-radius: 999px;
  background: rgba(255, 220, 140, 0.15);
  font-family: var(--serif);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.24em;
  color: #ffe6ad;
}

.w-item {
  margin-top: 12px;
  font-family: var(--serif);
  font-size: clamp(30px, 9.4vw, 44px);
  font-weight: 900;
  line-height: 1.24;
  letter-spacing: 0.03em;
  color: #fff7dc;
  text-shadow:
    0 0 30px rgba(255, 198, 92, 0.72),
    0 4px 0 rgba(92, 12, 8, 0.6);
  word-break: break-word;
}

.w-item.long {
  font-size: clamp(24px, 7.4vw, 34px);
}

.w-item.xlong {
  font-size: clamp(20px, 6.2vw, 28px);
}

.w-sub {
  margin: 6px 0 0;
  font-size: 13px;
  letter-spacing: 0.14em;
  color: #ffe0a0;
}

.w-bless {
  margin: 16px 0 0;
  font-size: 12px;
  letter-spacing: 0.24em;
  color: rgba(255, 239, 213, 0.76);
}

.w-btn {
  margin-top: 20px;
  padding: 12px 42px;
  border: 1px solid #fff0c8;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffeab6, #e6b558);
  color: #6f110e;
  font-family: var(--serif);
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 0.18em;
  box-shadow:
    0 10px 24px rgba(0, 0, 0, 0.35),
    0 0 22px rgba(255, 210, 120, 0.35);
  transition: transform 0.12s ease;
}

.w-btn:active {
  transform: scale(0.96);
}

.w-tip {
  margin: 10px 0 0;
  font-size: 10px;
  letter-spacing: 0.14em;
  color: rgba(255, 235, 200, 0.5);
}

.winner-pop-enter-active,
.winner-pop-leave-active {
  transition: opacity 0.28s ease;
}

.winner-pop-enter-from,
.winner-pop-leave-to {
  opacity: 0;
}

.winner-pop-enter-active .w-inner {
  animation: w-card-in 0.6s cubic-bezier(0.2, 1.35, 0.35, 1);
}

@keyframes w-card-in {
  from {
    transform: translateY(26px) scale(0.9);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}
</style>
