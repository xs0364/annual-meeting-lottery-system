<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { gong, thud } from '../lib/sound'

const emit = defineEmits<{ (e: 'done'): void; (e: 'gone'): void }>()

const PROMO_VIDEO = '/media/pocket4_promo_last14s.mp4'
const KNOCKS_NEEDED = 3
const OPEN_MS = 1300 // 敲门 3 下后：羊门打开 + 白色光晕铺满的时长
const END_MS = 600 // 视频结束后白场过渡的时长
const LEAVE_MS = 850 // 白场淡出、露出特等奖界面的过渡时长
const VIDEO_SAFETY_MS = 16000 // 14 秒宣传片兜底：ended 没触发也能继续流程

const phase = ref<'closed' | 'opening' | 'playing' | 'ending' | 'leaving'>('closed')
const knocks = ref(0)
const knocking = ref(false)
const videoEl = ref<HTMLVideoElement | null>(null)
const mutedHint = ref(false)

let shakeTimer = 0
let openTimer = 0
let safetyTimer = 0
let endTimer = 0
let finished = false

function clearTimers() {
  window.clearTimeout(shakeTimer)
  window.clearTimeout(openTimer)
  window.clearTimeout(safetyTimer)
  window.clearTimeout(endTimer)
}

function onKey(e: KeyboardEvent) {
  if (e.repeat || phase.value !== 'closed') return
  if (e.key === ' ' || e.key === 'Enter' || e.key === 'PageDown') {
    e.preventDefault()
    knockDoor()
  }
}

function knockDoor() {
  if (phase.value !== 'closed' || finished) return
  knocks.value += 1
  thud()
  window.clearTimeout(shakeTimer)
  knocking.value = false
  nextTick(() => {
    if (phase.value !== 'closed') return
    knocking.value = true
    shakeTimer = window.setTimeout(() => {
      knocking.value = false
    }, 380)
  })
  if (knocks.value >= KNOCKS_NEEDED) openDoor()
}

function openDoor() {
  if (phase.value !== 'closed') return
  phase.value = 'opening'
  knocking.value = false
  gong()
  openTimer = window.setTimeout(() => playVideo(), OPEN_MS)
}

function playVideo() {
  if (finished) return
  phase.value = 'playing'
  const v = videoEl.value
  if (!v) {
    finish()
    return
  }
  try {
    v.currentTime = 0
  } catch {
    /* ignore */
  }
  v.volume = 1
  v.muted = false
  const p = v.play()
  if (p && typeof p.catch === 'function') {
    p.catch(() => {
      if (finished) return
      // 浏览器拦截了带声音播放：先静音播放，并提示主持人点一下开启声音
      v.muted = true
      mutedHint.value = true
      const p2 = v.play()
      if (p2 && typeof p2.catch === 'function') p2.catch(() => finish())
    })
  }
  safetyTimer = window.setTimeout(() => finish(), VIDEO_SAFETY_MS)
}

function unmute() {
  const v = videoEl.value
  if (!v) return
  v.muted = false
  v.volume = 1
  mutedHint.value = false
}

function onVideoEnded() {
  if (phase.value === 'playing') finish()
}

function onVideoError() {
  if (phase.value === 'playing' || phase.value === 'opening') finish()
}

function finish() {
  if (finished) return
  finished = true
  window.clearTimeout(safetyTimer)
  phase.value = 'ending'
  endTimer = window.setTimeout(() => {
    // 先通知下层特等奖界面把第 4 关待开始画面准备好，再让白场淡出露出界面，形成过渡回归
    emit('done')
    phase.value = 'leaving'
    endTimer = window.setTimeout(() => emit('gone'), LEAVE_MS)
  }, END_MS)
}

onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  clearTimers()
  videoEl.value?.pause()
})
</script>

<template>
  <div class="sheep-door" :class="phase" @click="knockDoor">
    <!-- 2027 羊门：紧闭待敲门 → 敲满三下缓缓打开、白色光晕铺满 -->
    <div
      v-if="phase === 'closed' || phase === 'opening'"
      class="door-scene"
      :class="{ open: phase === 'opening' }"
    >
      <div class="door-ambient" aria-hidden="true"></div>
      <div class="door-rays" aria-hidden="true"></div>

      <header class="door-head">
        <p class="door-eyebrow">特等奖 · 终极大奖即将现身</p>
        <h2 class="door-title"><span>2027</span> 羊 门</h2>
      </header>

      <div class="door-frame" :class="{ knocking }">
        <div class="door-light" aria-hidden="true"></div>
        <div class="door-leaf left">
          <span class="door-studs" aria-hidden="true"></span>
          <span class="door-word">祥</span>
          <span class="door-ring left" :class="{ swing: knocking }" aria-hidden="true"></span>
        </div>
        <div class="door-leaf right">
          <span class="door-studs" aria-hidden="true"></span>
          <span class="door-word">羊</span>
          <span class="door-ring right" :class="{ swing: knocking }" aria-hidden="true"></span>
        </div>
        <div class="door-plaque">
          <span class="plaque-seal">羊</span>
          <div class="plaque-text"><b>2027</b><i>羊 门</i></div>
        </div>
        <span v-if="knocks > 0 && phase === 'closed'" :key="knocks" class="knock-dong">咚！</span>
        <span
          v-if="knocks > 0 && phase === 'closed'"
          :key="'r' + knocks"
          class="knock-ripple"
          aria-hidden="true"
        ></span>
      </div>

      <footer v-if="phase === 'closed'" class="door-prompt">
        <div class="prompt-main">
          <b>{{ knocks === 0 ? '请主持人敲三下门' : knocks === 1 ? '再敲两下' : '再敲一下！' }}</b>
          <span class="knock-dots" aria-hidden="true">
            <i v-for="n in KNOCKS_NEEDED" :key="n" :class="{ on: knocks >= n }"></i>
          </span>
        </div>
        <p class="prompt-hint">点击羊门，或按 空格 / 回车 / 翻页笔下一页 敲门</p>
      </footer>
    </div>

    <!-- 大疆 Osmo Pocket 4 官方宣传片（最后 14 秒，带声音） -->
    <video
      ref="videoEl"
      class="promo-video"
      :src="PROMO_VIDEO"
      playsinline
      preload="auto"
      @ended="onVideoEnded"
      @error="onVideoError"
    ></video>

    <button v-if="mutedHint && phase !== 'leaving'" type="button" class="unmute-btn" @click.stop="unmute">
      点击开启声音
    </button>

    <!-- 白色光晕 / 白场过渡 -->
    <div class="door-flash" aria-hidden="true"></div>
  </div>
</template>

<style scoped>
.sheep-door {
  position: absolute;
  inset: 0;
  z-index: 24;
  overflow: hidden;
  background: #120302;
  cursor: pointer;
  user-select: none;
  -webkit-user-select: none;
}

.sheep-door.playing,
.sheep-door.ending {
  cursor: default;
  background: #000;
}

/* 过渡回归特等奖界面：白场淡出，下层界面显现 */
.sheep-door.leaving {
  cursor: default;
  background: transparent;
  pointer-events: none;
}

.sheep-door.leaving .promo-video {
  opacity: 0 !important;
  transition: none;
}

/* ---------- 宣传片 ---------- */
.promo-video {
  position: absolute;
  inset: 0;
  z-index: 4;
  width: 100%;
  height: 100%;
  object-fit: cover;
  background: #000;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.45s ease;
}

.sheep-door.playing .promo-video,
.sheep-door.ending .promo-video {
  opacity: 1;
}

.unmute-btn {
  position: absolute;
  right: 56px;
  bottom: 44px;
  z-index: 7;
  padding: 10px 26px;
  border: 1px solid #fff0c8;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffe9b3, #d9a94e);
  color: #5c120e;
  font-family: var(--serif);
  font-size: 21.6px;
  font-weight: 700;
  letter-spacing: 0.08em;
  cursor: pointer;
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.4);
}

/* ---------- 白色光晕 / 白场过渡 ---------- */
.door-flash {
  position: absolute;
  inset: 0;
  z-index: 8;
  pointer-events: none;
  background: radial-gradient(circle at 50% 54%, #ffffff 0%, #fffdf6 48%, #fff2dc 100%);
  opacity: 0;
}

.sheep-door.opening .door-flash {
  animation: door-white-in 1.3s ease-in forwards;
}

.sheep-door.playing .door-flash {
  animation: door-white-out 0.85s ease-out both;
}

.sheep-door.ending .door-flash {
  animation: door-white-in 0.55s ease-in forwards;
}

.sheep-door.leaving .door-flash {
  animation: door-white-out 0.85s ease-out both;
}

@keyframes door-white-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes door-white-out {
  from {
    opacity: 1;
  }
  to {
    opacity: 0;
  }
}

/* ---------- 羊门场景 ---------- */
.door-scene {
  position: absolute;
  inset: 0;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 18px;
  padding-top: 24px;
  background:
    radial-gradient(900px 600px at 50% 58%, rgba(255, 176, 84, 0.22), transparent 70%),
    radial-gradient(700px 460px at 50% 108%, rgba(190, 40, 24, 0.4), transparent 72%),
    linear-gradient(170deg, #2a0705 0%, #4a0d09 48%, #1a0403 100%);
}

.door-ambient {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: repeating-radial-gradient(
    circle at 50% 56%,
    transparent 0 150px,
    rgba(255, 214, 130, 0.04) 150px 152px
  );
}

.door-rays {
  position: absolute;
  left: 50%;
  top: 54%;
  width: 1700px;
  height: 1700px;
  border-radius: 50%;
  transform: translate(-50%, -50%);
  pointer-events: none;
  background: repeating-conic-gradient(
    from 0deg,
    rgba(255, 220, 150, 0.09) 0deg 5deg,
    transparent 5deg 18deg
  );
  opacity: 0.6;
  animation: door-rays-spin 46s linear infinite;
}

@keyframes door-rays-spin {
  to {
    transform: translate(-50%, -50%) rotate(360deg);
  }
}

.door-head {
  position: relative;
  z-index: 2;
  text-align: center;
}

.door-eyebrow {
  margin: 0 0 6px;
  font-size: 19.2px;
  letter-spacing: 0.34em;
  color: #e9c88c;
}

.door-title {
  margin: 0;
  font-family: var(--serif);
  font-size: 57.6px;
  font-weight: 900;
  letter-spacing: 0.16em;
  color: #fff3d0;
  text-shadow: 0 0 26px rgba(255, 190, 90, 0.5);
}

.door-title span {
  color: #ffd98a;
  font-size: 67.2px;
  letter-spacing: 0.1em;
}

.door-frame {
  position: relative;
  z-index: 2;
  width: 560px;
  height: 640px;
  margin-top: 30px;
  perspective: 1400px;
  filter: drop-shadow(0 26px 40px rgba(0, 0, 0, 0.55));
}

.door-frame.knocking {
  animation: door-knock-shake 0.36s ease;
}

@keyframes door-knock-shake {
  0%,
  100% {
    transform: translateX(0);
  }
  20% {
    transform: translateX(-7px) rotate(-0.3deg);
  }
  45% {
    transform: translateX(7px) rotate(0.3deg);
  }
  70% {
    transform: translateX(-4px);
  }
}

.door-light {
  position: absolute;
  inset: 12px;
  border-radius: 6px;
  background: radial-gradient(
    circle at 50% 56%,
    #ffffff 0%,
    #fffdf4 34%,
    rgba(255, 242, 210, 0.88) 58%,
    rgba(255, 226, 170, 0.6) 100%
  );
  opacity: 0;
  transition: opacity 0.55s ease 0.2s;
  box-shadow: 0 0 80px 20px rgba(255, 255, 255, 0.5);
}

.door-scene.open .door-light {
  opacity: 1;
}

.door-leaf {
  position: absolute;
  top: 0;
  width: 50%;
  height: 100%;
  overflow: hidden;
  border: 4px solid #e3bd76;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.08), transparent 30%),
    linear-gradient(160deg, #b5251c 0%, #8a1410 55%, #6a0d0a 100%);
  box-shadow:
    inset 0 0 0 6px rgba(255, 226, 166, 0.16),
    inset 0 0 46px rgba(0, 0, 0, 0.45);
  transform-style: preserve-3d;
  transition: transform 1.25s cubic-bezier(0.55, 0.06, 0.28, 1);
}

.door-leaf.left {
  left: 0;
  border-right-width: 2px;
  transform-origin: left center;
}

.door-leaf.right {
  right: 0;
  border-left-width: 2px;
  transform-origin: right center;
}

.door-scene.open .door-leaf.left {
  transform: translateX(-72%) rotateY(-62deg);
}

.door-scene.open .door-leaf.right {
  transform: translateX(72%) rotateY(62deg);
}

.door-studs {
  position: absolute;
  inset: 46px 36px;
  background-image: radial-gradient(
    circle at center,
    #ffe8b8 0 6px,
    #c8923a 6px 9px,
    transparent 10px
  );
  background-size: 54px 54px;
  opacity: 0.82;
}

.door-word {
  position: absolute;
  left: 50%;
  top: 44%;
  transform: translate(-50%, -50%);
  font-family: var(--serif);
  font-size: 150px;
  font-weight: 900;
  line-height: 1;
  color: rgba(255, 226, 166, 0.16);
}

.door-ring {
  position: absolute;
  top: 45%;
  width: 82px;
  height: 82px;
  border-radius: 50%;
  border: 9px solid #f0cd86;
  background: radial-gradient(
    circle at 50% 42%,
    #ffecb8 0 10px,
    #d9a94e 11px 18px,
    transparent 19px
  );
  box-shadow:
    0 0 0 4px rgba(110, 20, 12, 0.6),
    0 6px 14px rgba(0, 0, 0, 0.45),
    inset 0 0 10px rgba(120, 30, 10, 0.6);
  transform-origin: 50% 10px;
}

.door-ring.left {
  right: 22px;
}

.door-ring.right {
  left: 22px;
}

.door-ring.swing {
  animation: door-ring-swing 0.42s ease-in-out;
}

@keyframes door-ring-swing {
  0% {
    transform: rotate(0deg);
  }
  25% {
    transform: rotate(-16deg);
  }
  60% {
    transform: rotate(11deg);
  }
  100% {
    transform: rotate(0deg);
  }
}

.door-plaque {
  position: absolute;
  left: 50%;
  top: -40px;
  z-index: 5;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 8px 30px 8px 16px;
  border: 2px solid #ffe2a6;
  border-radius: 12px;
  background: linear-gradient(180deg, #c23026, #7c120e);
  box-shadow:
    0 12px 26px rgba(0, 0, 0, 0.45),
    0 0 24px rgba(255, 196, 96, 0.3);
  white-space: nowrap;
}

.plaque-seal {
  width: 46px;
  height: 46px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background: linear-gradient(160deg, #ffe8b0, #c8923a);
  font-family: var(--serif);
  font-size: 29px;
  font-weight: 900;
  color: #6f110e;
}

.plaque-text {
  display: flex;
  flex-direction: column;
  align-items: center;
  line-height: 1;
}

.plaque-text b {
  font-family: var(--serif);
  font-size: 24px;
  letter-spacing: 0.12em;
  color: #fff3d0;
}

.plaque-text i {
  margin-top: 4px;
  font-style: normal;
  font-family: var(--serif);
  font-size: 24px;
  font-weight: 900;
  letter-spacing: 0.3em;
  color: #ffe2a6;
}

.knock-dong {
  position: absolute;
  right: -86px;
  top: 36%;
  z-index: 6;
  font-family: var(--serif);
  font-size: 50px;
  font-weight: 900;
  color: #ffe9b3;
  text-shadow: 0 0 20px rgba(255, 196, 96, 0.7);
  pointer-events: none;
  animation: knock-dong-up 0.7s ease-out forwards;
}

@keyframes knock-dong-up {
  0% {
    opacity: 0;
    transform: translateY(12px) scale(0.6);
  }
  25% {
    opacity: 1;
    transform: translateY(0) scale(1.15);
  }
  100% {
    opacity: 0;
    transform: translateY(-40px) scale(1);
  }
}

.knock-ripple {
  position: absolute;
  left: 50%;
  top: 48%;
  width: 120px;
  height: 120px;
  margin: -60px 0 0 -60px;
  border-radius: 50%;
  border: 3px solid rgba(255, 230, 170, 0.8);
  pointer-events: none;
  animation: knock-ripple 0.65s ease-out forwards;
}

@keyframes knock-ripple {
  from {
    opacity: 0.9;
    transform: scale(0.4);
  }
  to {
    opacity: 0;
    transform: scale(2.6);
  }
}

.door-prompt {
  position: absolute;
  left: 50%;
  bottom: 44px;
  z-index: 5;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 14px 40px 12px;
  border: 1px solid rgba(255, 226, 166, 0.55);
  border-radius: 20px;
  background: rgba(24, 5, 4, 0.82);
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.4);
  text-align: center;
}

.prompt-main {
  display: flex;
  align-items: center;
  gap: 18px;
}

.prompt-main b {
  font-family: var(--serif);
  font-size: 28.8px;
  letter-spacing: 0.12em;
  color: #fff3d0;
}

.knock-dots {
  display: flex;
  gap: 8px;
}

.knock-dots i {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid #e9c88c;
  background: transparent;
  transition:
    background 0.2s ease,
    box-shadow 0.2s ease;
}

.knock-dots i.on {
  background: #ffd98a;
  box-shadow: 0 0 12px rgba(255, 214, 130, 0.8);
}

.prompt-hint {
  margin: 0;
  font-size: 17px;
  letter-spacing: 0.06em;
  color: #e8cfa0;
}
</style>
