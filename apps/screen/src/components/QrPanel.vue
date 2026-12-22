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
  width: 390px;
  flex: none;
  padding: 24px 24px 20px;
  background: linear-gradient(165deg, rgba(255, 239, 213, 0.1), rgba(255, 239, 213, 0.03));
  border: 1px solid rgba(201, 150, 60, 0.42);
  border-radius: 3px;
  box-shadow: 0 26px 70px rgba(0, 0, 0, 0.35);
  backdrop-filter: blur(2px);
  text-align: center;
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
  font-size: 27px;
  font-weight: 900;
  transform: rotate(-3deg);
  box-shadow: inset 0 0 0 1px rgba(255, 239, 213, 0.25);
}

.qr-head b {
  display: block;
  font-family: var(--serif);
  font-size: 24px;
  letter-spacing: 0.06em;
  color: var(--gold-2);
}

.qr-head span {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.qr-box {
  position: relative;
  margin: 22px auto 18px;
  width: 280px;
  height: 280px;
  padding: 14px;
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
  font-size: 12px;
  word-break: break-all;
}

.qr-fallback code {
  font-size: 10px;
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
  font-size: 34px;
  line-height: 1;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.qr-foot span {
  font-size: 13px;
  letter-spacing: 0.08em;
  color: var(--muted);
}
</style>
