<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { sendDanmaku, store } from '../lib/store'

const router = useRouter()

const content = ref('')
const sending = ref(false)
const error = ref('')
const success = ref('')
const cooldownUntil = ref(0)
const now = ref(Date.now())
const mine = ref<{ id: number; content: string; time: string }[]>([])

let clockTimer = 0
let successTimer = 0

const quick = [
  '祥羊献瑞',
  '羊年大吉',
  '年会加油',
  '羊气冲天',
  '灵羊启运',
  '今晚开心',
  '扬帆起航，货通四海',
  '箱箱满载，船船准点',
  '订舱顺利，清关无忧',
  '提单一出，好运到港',
  '舱位满满，业绩长虹',
  '祥羊献瑞，箱量翻番',
  '灵羊启运，航程万里',
  '羊气冲天，订单冲天',
  '永不甩柜，回款神速',
  '使命必达，货通全球',
  '船期准点，客户满意',
  '三羊开泰，业绩腾飞',
  '锦鲤附体，抽中大奖',
  '今晚吃好喝好，明年箱量更高',
  '年会越来越好，大家奖金多多',
  '准点下班，天天爆单',
]

const left = computed(() => Math.max(0, Math.ceil((cooldownUntil.value - now.value) / 1000)))
const canSend = computed(
  () =>
    content.value.trim().length > 0 &&
    content.value.trim().length <= 30 &&
    !sending.value &&
    left.value === 0,
)

function useQuick(text: string) {
  if (left.value > 0 || sending.value) return
  content.value = text
  error.value = ''
}

async function send() {
  const text = content.value.trim()
  if (!text) {
    error.value = '先写一句祝福吧'
    return
  }
  if (text.length > 30) {
    error.value = '弹幕最多 30 个字'
    return
  }

  sending.value = true
  error.value = ''
  success.value = ''
  try {
    const d = await sendDanmaku(text)
    mine.value.unshift({
      id: d.id,
      content: text,
      time: new Date().toLocaleTimeString('zh-CN', { hour12: false }).slice(0, 5),
    })
    if (mine.value.length > 5) mine.value.pop()
    content.value = ''
    success.value = '已飞上大屏'
    cooldownUntil.value = Date.now() + 8000
    window.clearTimeout(successTimer)
    successTimer = window.setTimeout(() => {
      success.value = ''
    }, 2200)
  } catch (e) {
    const msg = e instanceof Error ? e.message : '发送失败，请重试'
    error.value = msg
    const wait = msg.match(/(\d+)\s*秒/)
    if (wait) cooldownUntil.value = Date.now() + Number(wait[1]) * 1000
  } finally {
    sending.value = false
  }
}

onMounted(() => {
  clockTimer = window.setInterval(() => {
    now.value = Date.now()
  }, 250)
})

onBeforeUnmount(() => {
  window.clearInterval(clockTimer)
  window.clearTimeout(successTimer)
})
</script>

<template>
  <div class="h5-page dm-page">
    <header class="dm-top">
      <button class="back" aria-label="返回" @click="router.push('/home')">‹</button>
      <div class="dm-title">弹幕上墙 <span>实时飞到大屏</span></div>
      <span class="conn">
        <i class="conn-dot" :class="{ on: store.connected }"></i>
        {{ store.connected ? '在线' : '连接中' }}
      </span>
    </header>

    <section class="dm-hero">
      <p class="eyebrow">DANMAKU</p>
      <h1>说句祝福，<br />飞上大屏</h1>
      <p class="sub">签到后即可发送，每 8 秒一条，最多 30 字。</p>
    </section>

    <section class="card dm-card">
      <label class="dm-label" for="dm-input">
        <span>我的弹幕</span>
        <span class="count">{{ content.length }}/30</span>
      </label>
      <textarea
        id="dm-input"
        v-model="content"
        maxlength="30"
        rows="3"
        placeholder="例如：祥羊献瑞，年会加油！"
      ></textarea>

      <div class="quick">
        <button
          v-for="q in quick"
          :key="q"
          type="button"
          class="chip"
          :class="{ disabled: left > 0 || sending }"
          @click="useQuick(q)"
        >
          {{ q }}
        </button>
      </div>

      <p v-if="error" class="error-text">{{ error }}</p>
      <p v-if="success" class="ok-text">{{ success }}</p>

      <button class="btn primary" type="button" :disabled="!canSend" @click="send">
        {{ sending ? '正在飞…' : left > 0 ? `${left} 秒后可再发` : '发送弹幕' }}
      </button>
      <p class="tip">弹幕会实时滚动到大屏，请文明发言。</p>
    </section>

    <section v-if="mine.length" class="mine">
      <h2>我发出的</h2>
      <div v-for="m in mine" :key="m.id" class="mine-row">
        <span class="mine-time">{{ m.time }}</span>
        <span class="mine-text">{{ m.content }}</span>
        <span class="mine-status">已上屏</span>
      </div>
    </section>

    <p class="foot">祥羊献瑞 · 灵羊启运 · 羊气冲天</p>
  </div>
</template>

<style scoped>
.dm-top {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 42px;
}

.back {
  width: 34px;
  height: 34px;
  border: 1px solid rgba(201, 150, 60, 0.35);
  border-radius: 50%;
  background: transparent;
  color: var(--gold-2);
  font-size: 24px;
  line-height: 1;
  padding: 0 0 3px;
}

.dm-title {
  font-family: var(--serif);
  font-size: 17px;
  letter-spacing: 0.1em;
  color: var(--paper);
}

.dm-title span {
  margin-left: 6px;
  font-family: var(--sans);
  font-size: 9px;
  letter-spacing: 0.1em;
  color: var(--gold);
  border: 1px solid rgba(201, 150, 60, 0.4);
  padding: 1px 5px;
}

.conn {
  margin-left: auto;
  font-size: 9px;
  letter-spacing: 0.06em;
  color: var(--muted);
  white-space: nowrap;
}

.dm-hero {
  padding: 26px 2px 18px;
}

.eyebrow {
  margin: 0 0 8px;
  font-size: 10px;
  letter-spacing: 0.34em;
  color: var(--gold);
}

.dm-hero h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: 40px;
  font-weight: 900;
  line-height: 1.3;
  letter-spacing: 0.08em;
  color: #fbf1dc;
}

.dm-hero .sub {
  margin: 10px 0 0;
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--muted);
}

.dm-card {
  margin-top: 2px;
}

.dm-label {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 12px;
  letter-spacing: 0.1em;
  color: var(--muted);
}

.count {
  font-variant-numeric: tabular-nums;
}

textarea {
  width: 100%;
  padding: 12px;
  border: 1px solid #d2bf9f;
  border-radius: 2px;
  background: var(--paper-2);
  color: var(--ink);
  font-size: 16px;
  line-height: 1.7;
  resize: none;
  outline: none;
}

textarea:focus {
  border-color: var(--gold);
  box-shadow: 0 0 0 3px rgba(201, 150, 60, 0.16);
}

.quick {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin: 12px 0 14px;
}

.chip {
  padding: 5px 10px;
  border: 1px solid #d8c19c;
  border-radius: 999px;
  background: #fdf6e8;
  color: #8a5a1e;
  font-size: 11px;
  letter-spacing: 0.04em;
}

.chip.disabled {
  opacity: 0.4;
}

.ok-text {
  margin: 0 0 10px;
  padding: 8px 11px;
  border: 1px solid #8fa877;
  background: #eef4e6;
  color: #3f5a2a;
  font-size: 12px;
}

.tip {
  margin: 10px 0 0;
  font-size: 10px;
  letter-spacing: 0.04em;
  color: var(--muted);
}

.mine {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid rgba(201, 150, 60, 0.22);
}

.mine h2 {
  margin: 0 0 8px;
  font-family: var(--serif);
  font-size: 14px;
  letter-spacing: 0.14em;
  color: var(--gold-2);
}

.mine-row {
  display: flex;
  align-items: baseline;
  gap: 9px;
  padding: 7px 0;
  border-bottom: 1px solid rgba(201, 150, 60, 0.14);
  font-size: 12px;
}

.mine-time {
  font-family: var(--mono, monospace);
  font-size: 9px;
  color: var(--muted);
}

.mine-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: rgba(247, 239, 223, 0.82);
}

.mine-status {
  font-size: 9px;
  color: var(--gold);
}

.foot {
  margin: 24px 0 0;
  text-align: center;
  font-size: 10px;
  letter-spacing: 0.18em;
  color: rgba(196, 174, 145, 0.5);
}
</style>
