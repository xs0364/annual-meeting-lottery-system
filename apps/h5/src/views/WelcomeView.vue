<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import SheepIcon from '../components/SheepIcon.vue'
import { store } from '../lib/store'

const router = useRouter()

const myAvatar = computed(() =>
  store.config?.avatars.find((a) => a.key === store.participant?.avatarKey),
)
</script>

<template>
  <div class="h5-page welcome">
    <div class="brand-line">
      <span class="seal">羊</span>
      <div>
        <b>{{ store.config?.event.companyName || '示例科技有限公司' }}</b>
        <span>2027 丁未羊年年会</span>
      </div>
    </div>

    <main v-if="store.participant" class="main">
      <p class="eyebrow">签到成功</p>

      <div class="halo">
        <i class="ring r1"></i>
        <i class="ring r2"></i>
        <SheepIcon :avatar="myAvatar" :size="176" />
      </div>

      <h1>{{ store.participant.englishName || store.participant.lotteryName }}</h1>
      <p class="en">{{ store.participant.lotteryName || store.participant.englishName }}</p>
      <p class="code">{{ store.participant.code }}<template v-if="store.participant.dept"> · {{ store.participant.dept }}</template></p>

      <p class="line">
        你是第 <b>{{ store.signinCount }}</b> 位加入羊群的同事
      </p>

      <button class="btn primary" @click="router.push('/home')">进入会场</button>
      <button class="ghost-link" @click="router.push('/danmaku')">先发一条弹幕 ›</button>
      <p class="hint">你的小羊已经出现在大屏签到墙</p>
    </main>

    <main v-else class="main">
      <p class="error-text">签到信息丢失，请重新扫码签到。</p>
      <button class="btn primary" @click="router.push('/')">返回签到</button>
    </main>

    <p class="foot">祥羊献瑞 · 灵羊启运 · 羊气冲天</p>
  </div>
</template>

<style scoped>
.main {
  min-height: calc(100dvh - 150px);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 20px 0;
}

.eyebrow {
  margin: 0 0 6px;
  font-size: 11px;
  letter-spacing: 0.36em;
  color: var(--gold);
}

.halo {
  position: relative;
  width: 230px;
  height: 200px;
  display: grid;
  place-items: center;
  margin: 8px 0 4px;
}

.halo .sheep-icon {
  position: relative;
  z-index: 1;
}

.ring {
  position: absolute;
  border: 1px solid rgba(201, 150, 60, 0.4);
  border-radius: 50%;
}

.r1 {
  inset: 10px 20px;
  animation: breathe 4s ease-in-out infinite;
}

.r2 {
  inset: 0 6px;
  border-color: rgba(201, 150, 60, 0.18);
  animation: breathe 4s ease-in-out infinite 0.8s;
}

@keyframes breathe {
  0%,
  100% {
    transform: scale(1);
    opacity: 0.7;
  }
  50% {
    transform: scale(1.05);
    opacity: 1;
  }
}

h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: 40px;
  letter-spacing: 0.08em;
  color: #fbf1dc;
}

.en {
  margin: 2px 0 0;
  font-family: var(--serif);
  font-size: 16px;
  letter-spacing: 0.12em;
  color: var(--gold-2);
}

.code {
  margin: 4px 0 0;
  font-size: 13px;
  letter-spacing: 0.16em;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.line {
  margin: 22px 0 26px;
  font-size: 14px;
  color: rgba(247, 239, 223, 0.72);
}

.line b {
  color: var(--gold-2);
  font-family: var(--serif);
  font-size: 20px;
  font-variant-numeric: tabular-nums;
}

.btn {
  max-width: 300px;
}

.ghost-link {
  margin-top: 10px;
  border: 0;
  background: transparent;
  color: var(--gold-2);
  font-size: 12px;
  letter-spacing: 0.08em;
  text-decoration: underline;
  text-underline-offset: 4px;
}

.hint {
  margin: 12px 0 0;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.foot {
  margin: 0;
  text-align: center;
  font-size: 10px;
  letter-spacing: 0.18em;
  color: rgba(196, 174, 145, 0.5);
}
</style>
