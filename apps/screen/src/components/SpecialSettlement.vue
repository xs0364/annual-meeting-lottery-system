<script setup lang="ts">
import { computed } from 'vue'
import CrownSheep from './CrownSheep.vue'
import Fireworks from './Fireworks.vue'
import SheepIcon from './SheepIcon.vue'
import type { Avatar, LotteryParticipant } from '../lib/types'

const props = defineProps<{
  winner: LotteryParticipant
  prizeName: string
  avatars: Avatar[]
}>()

defineEmits<{ (e: 'close'): void }>()

const avatar = computed(
  () => props.avatars.find((a) => a.key === props.winner.avatarKey) || props.avatars[0],
)
// 特等奖 3 字母短名会补上姓氏（如 ALEX LI）：逐字弹出时保留姓名之间的小间隔，不把空格当成字母
const chars = computed(() => {
  const parts = (props.winner.lotteryName || '').trim().split(/\s+/).filter(Boolean)
  const out: { ch: string; gap: boolean }[] = []
  parts.forEach((part, pi) => {
    Array.from(part).forEach((ch) => out.push({ ch, gap: false }))
    if (pi < parts.length - 1) out.push({ ch: '', gap: true })
  })
  return out
})
const longName = computed(() => chars.value.filter((c) => !c.gap).length >= 9)
const PRODUCT_IMG = '/media/pocket4_product.png'

// 飘浮金屑（固定伪随机分布，避免每帧重排）
const sparks = Array.from({ length: 22 }, (_, i) => {
  const x = (i * 37 + 11) % 100
  const y = (i * 53 + 7) % 100
  const size = 3 + ((i * 7) % 5)
  const delay = (i * 0.47) % 6
  const dur = 5 + ((i * 3) % 5)
  return {
    left: `${x}%`,
    top: `${y}%`,
    width: `${size}px`,
    height: `${size}px`,
    animationDelay: `${delay}s`,
    animationDuration: `${dur}s`,
  }
})
</script>

<template>
  <div class="settlement" @click="$emit('close')">
    <Fireworks />
    <div class="rays" aria-hidden="true"></div>
    <div class="vignette" aria-hidden="true"></div>
    <div class="sparkles" aria-hidden="true">
      <i v-for="(s, i) in sparks" :key="i" :style="s"></i>
    </div>

    <header class="s-head">
      <span class="s-seal">羊</span>
      <p class="s-eyebrow">2027 企业年会 · 丁未羊年</p>
      <h1 class="s-title"><span>特</span><span>等</span><span>奖</span></h1>
      <p class="s-sub">压 轴 大 奖 · 年 度 锦 鲤</p>
    </header>

    <section class="s-winner">
      <div class="s-avatar-wrap">
        <span class="s-halo"></span>
        <CrownSheep class="s-crown" medal="gold" :size="74" />
        <SheepIcon :avatar="avatar" :size="168" />
      </div>
      <p class="s-congrats">恭 喜 荣 获 特 等 奖</p>
      <h2 class="s-name" :class="{ long: longName }">
        <span
          v-for="(c, i) in chars"
          :key="i"
          :class="{ gap: c.gap }"
          :style="{ animationDelay: `${0.38 + i * 0.06}s` }"
          >{{ c.ch }}</span
        >
      </h2>
      <p class="s-meta">
        {{ winner.englishName || winner.lotteryName }}
        <template v-if="winner.dept"> · {{ winner.dept }}</template>
      </p>
    </section>

    <section class="s-prize">
      <div class="s-prize-box">
        <svg class="gift-icon" viewBox="0 0 64 64" aria-hidden="true">
          <rect x="9" y="27" width="46" height="29" rx="4" fill="none" stroke="currentColor" stroke-width="3" />
          <rect x="5" y="19" width="54" height="11" rx="3" fill="currentColor" />
          <path d="M32 19 V56 M32 19 C25 8 13 9 15 16 C16 19 24 19 32 19 Z M32 19 C39 8 51 9 49 16 C48 19 40 19 32 19 Z" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round" />
        </svg>
        <div class="prize-copy">
          <span class="prize-label">获 奖 奖 品</span>
          <strong class="prize-name">{{ prizeName }}</strong>
          <span class="prize-note">全场唯一 · 羊年最高礼遇</span>
        </div>
        <img
          class="prize-product"
          :src="PRODUCT_IMG"
          alt="DJI Osmo Pocket 4"
          onerror="this.style.display='none'"
        />
      </div>
    </section>

    <footer class="s-foot">
      <span class="s-blessing">祥羊献瑞 · 灵羊启运 · 羊气冲天</span>
      <span class="s-hint">点击任意位置继续</span>
    </footer>
  </div>
</template>

<style scoped>
.settlement {
  position: absolute;
  inset: 0;
  z-index: 25;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 20px;
  overflow: hidden;
  cursor: pointer;
  background:
    radial-gradient(1100px 680px at 50% 38%, rgba(255, 198, 104, 0.24), transparent 66%),
    radial-gradient(900px 560px at 50% 112%, rgba(178, 28, 18, 0.55), transparent 72%),
    linear-gradient(165deg, rgba(92, 14, 11, 0.95), rgba(36, 5, 4, 0.98));
  animation: settle-in 0.35s ease-out;
}

@keyframes settle-in {
  from {
    opacity: 0;
  }
}

.settlement::before {
  content: '';
  position: absolute;
  inset: 26px;
  border: 1px solid rgba(235, 203, 134, 0.42);
  box-shadow:
    inset 0 0 0 5px rgba(92, 14, 11, 0.35),
    inset 0 0 60px rgba(255, 198, 104, 0.08);
  pointer-events: none;
  z-index: 3;
}

.rays {
  position: absolute;
  left: 50%;
  top: 40%;
  width: 1700px;
  height: 1700px;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  background: repeating-conic-gradient(
    from 0deg,
    rgba(255, 220, 150, 0.12) 0deg 5deg,
    transparent 5deg 16deg
  );
  -webkit-mask-image: radial-gradient(circle, #000 0%, rgba(0, 0, 0, 0.65) 34%, transparent 68%);
  mask-image: radial-gradient(circle, #000 0%, rgba(0, 0, 0, 0.65) 34%, transparent 68%);
  animation: rays-spin 42s linear infinite;
  pointer-events: none;
}

@keyframes rays-spin {
  to {
    transform: translate(-50%, -50%) rotate(360deg);
  }
}

.vignette {
  position: absolute;
  inset: 0;
  background: radial-gradient(closest-side, transparent 45%, rgba(20, 3, 2, 0.55) 100%);
  pointer-events: none;
}

.sparkles i {
  position: absolute;
  border-radius: 50%;
  background: #ffe7b0;
  box-shadow: 0 0 10px rgba(255, 214, 130, 0.9);
  opacity: 0.35;
  animation-name: spark-float;
  animation-timing-function: ease-in-out;
  animation-iteration-count: infinite;
  pointer-events: none;
}

@keyframes spark-float {
  0%,
  100% {
    transform: translateY(0) scale(0.8);
    opacity: 0.2;
  }
  50% {
    transform: translateY(-26px) scale(1.25);
    opacity: 0.85;
  }
}

/* 顶部标题 */
.s-head {
  position: relative;
  z-index: 2;
  text-align: center;
  animation: head-drop 0.65s cubic-bezier(0.22, 1.25, 0.36, 1) both;
}

@keyframes head-drop {
  from {
    opacity: 0;
    transform: translateY(-26px) scale(0.94);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.s-seal {
  position: absolute;
  left: -86px;
  top: 6px;
  width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background: linear-gradient(160deg, #e84336, #a5231c);
  border: 1px solid rgba(255, 226, 166, 0.7);
  color: #fff1d2;
  font-family: var(--serif);
  font-size: 40.8px;
  font-weight: 900;
  transform: rotate(-6deg);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.4);
}

.s-eyebrow {
  margin: 0;
  font-family: var(--serif);
  font-size: 21.6px;
  letter-spacing: 0.42em;
  color: #e9c88c;
}

.s-title {
  margin: 2px 0 0;
  display: flex;
  justify-content: center;
  gap: 0.18em;
  font-family: var(--serif);
  font-size: 110.4px;
  font-weight: 900;
  line-height: 1.05;
  letter-spacing: 0.12em;
}

.s-title span {
  background: linear-gradient(180deg, #fff9e6 0%, #ffe6ac 38%, #e8bf72 62%, #c18f36 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  filter: drop-shadow(0 4px 0 rgba(74, 10, 6, 0.6)) drop-shadow(0 0 22px rgba(255, 190, 80, 0.45));
}

.s-sub {
  margin: 2px 0 0;
  font-family: var(--serif);
  font-size: 21.6px;
  letter-spacing: 0.4em;
  color: #ffd994;
}

/* 中奖人 */
.s-winner {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  animation: winner-rise 0.6s cubic-bezier(0.2, 1.2, 0.35, 1) 0.12s both;
}

@keyframes winner-rise {
  from {
    opacity: 0;
    transform: translateY(18px) scale(0.95);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.s-avatar-wrap {
  position: relative;
  width: 190px;
  height: 170px;
  display: grid;
  place-items: center;
}

.s-halo {
  position: absolute;
  inset: -16px -8px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 214, 130, 0.4), transparent 68%);
  animation: halo-breathe 2.4s ease-in-out infinite;
}

@keyframes halo-breathe {
  50% {
    transform: scale(1.1);
    opacity: 0.72;
  }
}

.s-crown {
  position: absolute;
  top: -14px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 2;
  animation: crown-bob 2.2s ease-in-out infinite;
}

@keyframes crown-bob {
  50% {
    transform: translateX(-50%) translateY(-6px);
  }
}

.s-avatar-wrap :deep(.sheep-icon),
.s-avatar-wrap > svg {
  position: relative;
  z-index: 1;
  filter: drop-shadow(0 10px 16px rgba(0, 0, 0, 0.45));
}

.s-congrats {
  margin: 4px 0 0;
  font-family: var(--serif);
  font-size: 26.4px;
  letter-spacing: 0.34em;
  color: #f2d49a;
}

.s-name {
  margin: 2px 0 0;
  display: flex;
  justify-content: center;
  gap: 0.06em;
  font-family: var(--serif);
  font-size: 148.8px;
  font-weight: 900;
  line-height: 1.02;
  letter-spacing: 0.06em;
}

.s-name.long {
  font-size: 112.8px;
}

.s-name span {
  display: inline-block;
  background: linear-gradient(180deg, #fffdf2 0%, #ffedbf 34%, #f0c877 64%, #c9963c 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  filter: drop-shadow(0 5px 0 rgba(74, 10, 6, 0.72)) drop-shadow(0 0 26px rgba(255, 190, 80, 0.5));
  animation: char-pop 0.55s cubic-bezier(0.2, 1.45, 0.35, 1) both;
}

.s-name span.gap {
  width: 0.24em;
  visibility: hidden;
}

@keyframes char-pop {
  from {
    opacity: 0;
    transform: translateY(26px) scale(0.5) rotate(-6deg);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.s-meta {
  margin: 2px 0 0;
  font-family: var(--serif);
  font-size: 26.4px;
  letter-spacing: 0.22em;
  color: #f6e3c2;
}

/* 奖品牌匾 */
.s-prize {
  position: relative;
  z-index: 2;
  animation: prize-in 0.6s cubic-bezier(0.2, 1.25, 0.35, 1) 0.34s both;
}

@keyframes prize-in {
  from {
    opacity: 0;
    transform: translateY(20px) scale(0.9);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.s-prize-box {
  display: flex;
  align-items: center;
  gap: 22px;
  padding: 16px 46px 16px 34px;
  border: 1.5px solid rgba(255, 226, 166, 0.75);
  border-radius: 18px;
  background:
    linear-gradient(180deg, rgba(255, 214, 130, 0.16), rgba(120, 20, 16, 0.55)),
    linear-gradient(90deg, rgba(64, 9, 7, 0.7), rgba(102, 18, 14, 0.7));
  box-shadow:
    0 18px 44px rgba(0, 0, 0, 0.42),
    0 0 34px rgba(255, 196, 96, 0.28),
    inset 0 0 0 4px rgba(255, 226, 166, 0.08);
}

.gift-icon {
  width: 62px;
  height: 62px;
  flex: none;
  color: #ffdf9e;
  filter: drop-shadow(0 0 10px rgba(255, 196, 96, 0.55));
}

.prize-copy {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}

.prize-label {
  font-family: var(--serif);
  font-size: 19.2px;
  letter-spacing: 0.34em;
  color: #e9c88c;
}

.prize-name {
  font-family: var(--serif);
  font-size: 50.4px;
  font-weight: 900;
  letter-spacing: 0.08em;
  line-height: 1.15;
  background: linear-gradient(180deg, #fff8e2, #ffdc95 55%, #d8a44c);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  filter: drop-shadow(0 2px 0 rgba(74, 10, 6, 0.55));
}

.prize-note {
  font-size: 18px;
  letter-spacing: 0.18em;
  color: #f1d5aa;
}

/* 可选：大疆 Osmo Pocket 4 官方产品图（放入 apps/screen/public/media/pocket4_product.png 后显示，缺失自动隐藏） */
.prize-product {
  width: 176px;
  height: 176px;
  flex: none;
  margin: -18px -12px -18px 10px;
  object-fit: contain;
  filter:
    drop-shadow(0 14px 22px rgba(0, 0, 0, 0.55))
    drop-shadow(0 0 26px rgba(255, 214, 130, 0.4));
  animation: prize-product-float 2.8s ease-in-out infinite alternate;
}

@keyframes prize-product-float {
  from {
    transform: translateY(0) rotate(-2deg);
  }
  to {
    transform: translateY(-8px) rotate(2deg);
  }
}

.s-foot {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 46px;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  animation: foot-in 0.5s ease-out 0.6s both;
}

@keyframes foot-in {
  from {
    opacity: 0;
  }
}

.s-blessing {
  font-family: var(--serif);
  font-size: 22.8px;
  letter-spacing: 0.42em;
  color: #f4d9a6;
}

.s-hint {
  font-size: 14.4px;
  letter-spacing: 0.26em;
  color: rgba(235, 203, 134, 0.7);
}
</style>
