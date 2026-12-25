<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  h5Url: string
  eventCode: string
  count: number
}>()

const failed = ref(false)
const target = computed(() => `${props.h5Url}/?e=${encodeURIComponent(props.eventCode)}`)
const src = computed(() => `/api/qr?url=${encodeURIComponent(target.value)}`)
</script>

<template>
  <aside class="qr-panel">
    <div class="qr-head">
      <span class="seal">羊</span>
      <div>
        <b>微信扫码签到</b>
        <span>30 秒领走你的小羊</span>
      </div>
    </div>

    <div class="qr-box">
      <img v-if="!failed" :src="src" alt="签到二维码" @error="failed = true" />
      <div v-else class="qr-fallback">
        <p>二维码加载失败</p>
        <code>{{ target }}</code>
      </div>
      <i class="corner tl"></i>
      <i class="corner tr"></i>
      <i class="corner bl"></i>
      <i class="corner br"></i>
    </div>

    <div class="qr-foot">
      <strong>{{ count }}</strong>
      <span>位同事已签到</span>
    </div>
  </aside>
</template>

<style scoped>
.qr-panel {
  position: relative;
  width: 420px;
  flex: none;
  padding: 24px 24px 20px;
  border-radius: 20px;
  background:
    linear-gradient(155deg, rgba(255, 246, 228, 0.02) 0%, rgba(255, 239, 213, 0.004) 48%, rgba(255, 226, 180, 0.012) 100%);
  border: 1px solid rgba(255, 238, 204, 0.22);
  box-shadow:
    0 14px 32px rgba(34, 5, 4, 0.14),
    inset 0 1px 0 rgba(255, 255, 255, 0.20),
    inset 0 -1px 0 rgba(255, 220, 164, 0.08);
  -webkit-backdrop-filter: none;
  backdrop-filter: none;
  text-align: center;
}

.qr-panel::before {
  content: '';
  position: absolute;
  inset: 1px 1px auto 1px;
  height: 42%;
  border-radius: 19px 19px 50% 50% / 19px 19px 22px 22px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.04), rgba(255, 255, 255, 0));
  pointer-events: none;
}

.qr-head {
  display: flex;
  align-items: center;
  gap: 12px;
  text-align: left;
  padding-bottom: 18px;
  border-bottom: 1px solid rgba(201, 150, 60, 0.28);
}

.seal {
  width: 46px;
  height: 46px;
  display: grid;
  place-items: center;
  background: var(--red);
  color: var(--paper);
  font-family: var(--serif);
  font-size: 32.4px;
  font-weight: 900;
  transform: rotate(-3deg);
  box-shadow: inset 0 0 0 1px rgba(255, 239, 213, 0.25);
}

.qr-head b {
  display: block;
  font-family: var(--serif);
  font-size: 30px;
  font-weight: 900;
  letter-spacing: 0.06em;
  color: #ffe8ae;
  text-shadow:
    0 1px 2px rgba(48, 6, 4, 0.9),
    0 2px 12px rgba(36, 4, 3, 0.8),
    0 0 18px rgba(255, 198, 90, 0.25);
}

.qr-head span {
  display: block;
  margin-top: 2px;
  font-size: 15.6px;
  font-weight: 500;
  letter-spacing: 0.1em;
  color: #ffe1b4;
  text-shadow:
    0 1px 2px rgba(48, 6, 4, 0.9),
    0 1px 8px rgba(36, 4, 3, 0.8);
}

.qr-box {
  position: relative;
  margin: 22px auto 18px;
  width: 336px;
  height: 336px;
  padding: 17px;
  background: #fffaf0;
  border-radius: 2px;
}

.qr-box img {
  width: 100%;
  height: 100%;
  display: block;
}

.qr-fallback {
  height: 100%;
  display: grid;
  place-content: center;
  gap: 8px;
  color: var(--red-deep);
  font-size: 14.4px;
  word-break: break-all;
}

.qr-fallback code {
  font-size: 12px;
}

.corner {
  position: absolute;
  width: 18px;
  height: 18px;
  border-color: var(--gold);
  border-style: solid;
  border-width: 0;
}

.corner.tl {
  left: -5px;
  top: -5px;
  border-left-width: 2px;
  border-top-width: 2px;
}

.corner.tr {
  right: -5px;
  top: -5px;
  border-right-width: 2px;
  border-top-width: 2px;
}

.corner.bl {
  left: -5px;
  bottom: -5px;
  border-left-width: 2px;
  border-bottom-width: 2px;
}

.corner.br {
  right: -5px;
  bottom: -5px;
  border-right-width: 2px;
  border-bottom-width: 2px;
}

.qr-foot {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px solid rgba(201, 150, 60, 0.28);
}

.qr-foot strong {
  font-family: var(--serif);
  font-size: 43.2px;
  font-weight: 900;
  line-height: 1;
  color: #ffdc86;
  font-variant-numeric: tabular-nums;
  text-shadow:
    0 1px 2px rgba(48, 6, 4, 0.9),
    0 2px 12px rgba(36, 4, 3, 0.82),
    0 0 18px rgba(255, 198, 90, 0.28);
}

.qr-foot span {
  font-size: 16.8px;
  font-weight: 500;
  letter-spacing: 0.08em;
  color: #fff0d4;
  text-shadow:
    0 1px 2px rgba(48, 6, 4, 0.9),
    0 1px 8px rgba(36, 4, 3, 0.8);
}
</style>
