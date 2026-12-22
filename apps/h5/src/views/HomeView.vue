<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import SheepIcon from '../components/SheepIcon.vue'
import { loadMyWinner, logout, sendCheer, showMyWinner, store } from '../lib/store'

const router = useRouter()

const myAvatar = computed(() =>
  store.config?.avatars.find((a) => a.key === store.participant?.avatarKey),
)
const raceState = computed(() => store.race?.state ?? 'idle')
const inRace = computed(() => !!store.me?.inRace)

const PRIZE_NAMES: Record<string, string> = {
  special: '特等奖',
  first: '一等奖',
  second: '二等奖',
  third: '三等奖',
  lucky: '幸运奖',
}
const inLottery = computed(() => store.stage === 'lottery')
const prizeName = computed(() => PRIZE_NAMES[store.lotteryPrizeKey || ''] || '年会抽奖')
const lotteryDesc = computed(() => {
  switch (store.lotteryPrizeKey) {
    case 'special':
      return '特等奖：全场手机一起蓄力，为大屏敲出第一个字；之后主持人开箱。'
    case 'first':
      return '一等奖：先连线后开盒——大屏上 4 件奖品和 4 位中奖者连线配对，连完再刮卡 / 翻牌。'
    case 'second':
      return '二等奖：看大屏刮开 8 张刮刮卡，每人对应一件奖品。'
    case 'third':
      return '三等奖 · 小羊赛跑：已签到且还没中奖的同事全员参赛！12 条跑道同时冲刺，最先冲过终点的前 22 只小羊获奖，全靠运气！'
    case 'lucky':
      return '幸运奖 · 阳光普照：没中奖的同事每人一份便携小风扇，人人有奖！'
    default:
      return '五档好礼：特等奖、一等奖、二等奖、三等奖、幸运奖，请看大屏。'
  }
})

const stageLabel = computed(() => {
  if (store.stage === 'lottery') return '抽奖'
  if (store.stage === 'warmup') return '暖场'
  if (raceState.value === 'result') return '已结束'
  if (raceState.value === 'running' || raceState.value === 'countdown' || raceState.value === 'ready') return '竞速'
  return '准备中'
})

const title = computed(() => {
  if (store.stage === 'lottery') {
    return store.lotteryStatus === 'active' ? `${prizeName.value}开奖中` : '年会抽奖'
  }
  if (store.stage === 'warmup') return '暖场签到中'
  if (raceState.value === 'ready') return '选手入场中'
  if (raceState.value === 'countdown') return '即将开跑'
  if (raceState.value === 'running') return '小羊竞速'
  if (raceState.value === 'settling') return '冲线中'
  if (raceState.value === 'result') return '本场已结束'
  return '小羊竞速'
})

const desc = computed(() => {
  if (store.stage === 'lottery') return lotteryDesc.value
  if (store.stage === 'warmup') {
    return '扫码上墙，等待主持人开场。今晚的每一只小羊，都会出现在大屏上。'
  }
  if (raceState.value === 'ready') return '已进入比赛页面，等主持人确认大家都进来后开始 5 秒倒计时。'
  if (raceState.value === 'countdown') return '各就各位，倒计时结束后开始点击。'
  if (raceState.value === 'running') {
    return inRace.value
      ? '比赛进行中，点击越快，小羊跑得越快。'
      : '本场已经开跑，你将在下一场参赛。'
  }
  if (raceState.value === 'result') {
    return inRace.value
      ? `你本场第 ${store.me?.rank ?? '—'} 名，去看看吧。`
      : '本场结束，等待下一场开始。'
  }
  return '等待主持人开始本场竞速。'
})

const buttonText = computed(() => {
  if (store.stage === 'warmup') return '查看我的小羊'
  if (raceState.value === 'ready') return '进入比赛页面'
  if (raceState.value === 'running' && !inRace.value) return '查看赛道'
  if (raceState.value === 'result') return '查看本场成绩'
  return '进入竞速'
})

const QUICK_CHEERS = ['加油！冲呀！', '小羊快跑！', '羊年大吉！', '冲向终点！', '咩咩咩冲鸭！', '你是最棒的！']
const cheerText = ref('')
const cheerSent = ref(false)
let cheerSentTimer = 0
const showCheer = computed(
  () => inLottery.value && store.lotteryPrizeKey === 'third' && store.lotteryStatus === 'active',
)
function sendCheerNow(text?: string) {
  const t = (text ?? cheerText.value).trim()
  if (!t) return
  sendCheer(t)
  cheerText.value = ''
  cheerSent.value = true
  window.clearTimeout(cheerSentTimer)
  cheerSentTimer = window.setTimeout(() => {
    cheerSent.value = false
  }, 1800)
}

function onLogout() {
  if (window.confirm('退出签到？本机将解除绑定。')) logout()
}

onMounted(() => {
  void loadMyWinner()
})
</script>

<template>
  <div class="h5-page home">
    <div class="brand-line">
      <span class="seal">羊</span>
      <div>
        <b>{{ store.config?.event.companyName || '示例科技有限公司' }}</b>
        <span>2027 丁未羊年年会</span>
      </div>
      <span v-if="store.config?.systemMode === 'test'" class="test-chip">测试彩排</span>
      <span class="count">签到 {{ store.signinCount }}</span>
    </div>

    <section class="me-card">
      <SheepIcon :avatar="myAvatar" :size="84" />
      <div class="me-text">
        <h1>{{ store.participant?.englishName || store.participant?.lotteryName || '同事' }}</h1>
        <p>
          {{ store.participant?.code }}
          <template v-if="store.participant?.dept"> · {{ store.participant.dept }}</template>
        </p>
        <p class="en">{{ store.participant?.lotteryName || store.participant?.englishName }}</p>
      </div>
      <span class="tag">丁未</span>
    </section>

    <section class="stage-card">
      <div class="stage-head">
        <span class="eyebrow">当前环节</span>
        <span class="pill">{{ stageLabel }}</span>
      </div>
      <h2>{{ title }}</h2>
      <p class="desc">{{ desc }}</p>

      <div v-if="inRace && store.me" class="me-stats">
        <div><span>名次</span><b>{{ store.me.rank }}</b></div>
        <div><span>进度</span><b>{{ Math.round((store.me.p ?? 0) / 10) }}%</b></div>
        <div><span>速度</span><b>{{ (store.me?.speed ?? 0).toFixed(1) }}</b></div>
      </div>

      <button v-if="!inLottery" class="btn primary" @click="router.push('/game')">{{ buttonText }}</button>
      <template v-else>
        <div v-if="showCheer" class="cheer-box">
          <p class="cheer-title">观赛区啦啦队 · 发助威气泡上大屏</p>
          <div class="cheer-quick">
            <button v-for="q in QUICK_CHEERS" :key="q" type="button" @click="sendCheerNow(q)">{{ q }}</button>
          </div>
          <div class="cheer-row">
            <input
              v-model="cheerText"
              type="text"
              maxlength="24"
              placeholder="给自己的小羊/同事加油…"
              @keyup.enter="sendCheerNow()"
            />
            <button type="button" @click="sendCheerNow()">发送</button>
          </div>
          <p class="cheer-note">
            {{ cheerSent ? '已发送到大屏观赛区！' : '未签到 / NPC / 一等奖 / 二等奖观赛区都有 NPC 啦啦队自动助威，已中奖的同事也可发气泡上大屏' }}
          </p>
        </div>
        <p class="lottery-tip">
          {{ store.lotteryStatus === 'active' ? '抽奖进行中 · 请看大屏' : '等待主持人开启下一轮抽奖' }}
        </p>
      </template>
    </section>

    <button class="quick-card" @click="router.push('/danmaku')">
      <span class="quick-seal">弹</span>
      <span class="quick-copy">
        <b>发弹幕上大屏</b>
        <i>说句祝福，实时飞到现场</i>
      </span>
      <span class="quick-arrow">›</span>
    </button>

    <!-- 仅中奖者可见：我的中奖记录（可再次打开全屏中奖页） -->
    <button v-if="store.myWinner" class="quick-card win-card" @click="showMyWinner()">
      <span class="quick-seal win">奖</span>
      <span class="quick-copy">
        <b>我的中奖记录 · {{ store.myWinner.prizeName }}</b>
        <i>恭喜！你获得了 {{ store.myWinner.item }} · 点此重看中奖全屏页</i>
      </span>
      <span class="quick-arrow">›</span>
    </button>

    <section class="flow">
      <h3>今晚流程</h3>
      <ol>
        <li class="done"><span>01</span>扫码签到 · 头像上墙</li>
        <li :class="{ active: store.stage === 'game' }"><span>02</span>小羊竞速 · 全员开跑</li>
        <li :class="{ active: inLottery }"><span>03</span>年会抽奖 · 五档好礼</li>
        <li><span>04</span>红包雨 · 答题 <em>即将上线</em></li>
      </ol>
    </section>

    <div class="foot">
      <span><i class="conn-dot" :class="{ on: store.connected }"></i>{{ store.connected ? '已连接现场' : '连接中…' }}</span>
      <button class="logout" @click="onLogout">退出签到</button>
    </div>
  </div>
</template>

<style scoped>
.test-chip {
  margin-left: auto;
  padding: 1px 7px;
  border: 1px solid #ffd27a;
  border-radius: 3px;
  background: rgba(70, 30, 4, 0.65);
  color: #ffe3a8;
  font-size: 9px;
  letter-spacing: 0.08em;
  white-space: nowrap;
}

.test-chip + .count {
  margin-left: 6px;
}

.count {
  margin-left: auto;
  font-size: 10px;
  letter-spacing: 0.08em;
  color: var(--muted);
  white-space: nowrap;
}

.me-card {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 18px;
  padding: 16px 16px 14px;
  background: var(--paper);
  border: 1px solid rgba(201, 150, 60, 0.85);
  border-radius: 3px;
  color: var(--ink);
}

.me-text {
  min-width: 0;
}

.me-text h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: 26px;
  line-height: 1.2;
  letter-spacing: 0.06em;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.me-text p {
  margin: 2px 0 0;
  font-size: 11px;
  letter-spacing: 0.1em;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.me-text .en {
  margin-top: 1px;
  font-family: var(--serif);
  font-size: 12px;
  letter-spacing: 0.08em;
  color: #a9761f;
}

.tag {
  margin-left: auto;
  align-self: flex-start;
  padding: 2px 8px;
  border: 1px solid var(--red);
  color: var(--red);
  font-family: var(--serif);
  font-size: 11px;
  letter-spacing: 0.12em;
}

.stage-card {
  margin-top: 14px;
  padding: 20px 18px 18px;
  border: 1px solid rgba(201, 150, 60, 0.42);
  background: linear-gradient(170deg, rgba(255, 239, 213, 0.1), rgba(255, 239, 213, 0.03));
  border-radius: 3px;
}

.stage-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.eyebrow {
  font-size: 10px;
  letter-spacing: 0.26em;
  color: var(--gold);
}

.pill {
  padding: 2px 9px;
  border: 1px solid rgba(235, 203, 134, 0.5);
  border-radius: 999px;
  font-size: 10px;
  letter-spacing: 0.1em;
  color: var(--gold-2);
}

.stage-card h2 {
  margin: 8px 0 6px;
  font-family: var(--serif);
  font-size: 32px;
  letter-spacing: 0.08em;
  color: #fbf1dc;
}

.desc {
  margin: 0 0 16px;
  font-size: 13px;
  line-height: 1.8;
  color: rgba(247, 239, 223, 0.72);
}

.cheer-box {
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid rgba(235, 203, 134, 0.55);
  border-radius: 4px;
  background: rgba(255, 239, 213, 0.08);
}

.cheer-title {
  margin: 0 0 8px;
  font-size: 12px;
  letter-spacing: 0.8px;
  color: var(--gold-2);
}

.cheer-quick {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.cheer-quick button {
  padding: 5px 10px;
  border: 1px solid rgba(235, 203, 134, 0.6);
  border-radius: 14px;
  background: rgba(255, 239, 213, 0.12);
  color: #fbf1dc;
  font-size: 12px;
}

.cheer-row {
  display: flex;
  gap: 8px;
}

.cheer-row input {
  flex: 1;
  min-width: 0;
  padding: 8px 10px;
  border: 1px solid rgba(235, 203, 134, 0.55);
  border-radius: 3px;
  background: rgba(30, 6, 5, 0.35);
  color: #fbf1dc;
  font-size: 13px;
  outline: none;
}

.cheer-row button {
  padding: 8px 16px;
  border: 1px solid #f3d79a;
  border-radius: 3px;
  background: linear-gradient(180deg, #c92a24, #8f1713);
  color: #fbf1dc;
  font-size: 13px;
  font-weight: 700;
}

.cheer-note {
  margin: 6px 0 0;
  font-size: 11px;
  color: var(--muted, #d8bfa0);
}

.lottery-tip {
  margin: 4px 0 0;
  padding: 10px 12px;
  border: 1px dashed rgba(235, 203, 134, 0.5);
  border-radius: 3px;
  text-align: center;
  font-size: 12px;
  letter-spacing: 0.08em;
  color: var(--gold-2);
}

.me-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1px;
  margin-bottom: 16px;
  background: rgba(201, 150, 60, 0.3);
  border: 1px solid rgba(201, 150, 60, 0.3);
}

.me-stats div {
  background: rgba(92, 16, 13, 0.6);
  padding: 8px 10px;
}

.me-stats span {
  display: block;
  font-size: 9px;
  letter-spacing: 0.12em;
  color: var(--muted);
}

.me-stats b {
  display: block;
  margin-top: 2px;
  font-family: var(--serif);
  font-size: 22px;
  color: var(--gold-2);
  font-variant-numeric: tabular-nums;
}

.quick-card {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  margin-top: 12px;
  padding: 13px 15px;
  border: 1px solid rgba(201, 150, 60, 0.4);
  border-radius: 3px;
  background: rgba(255, 239, 213, 0.06);
  color: var(--paper);
  text-align: left;
}

.quick-seal {
  width: 38px;
  height: 38px;
  flex: none;
  display: grid;
  place-items: center;
  background: var(--red);
  border: 1px solid rgba(235, 203, 134, 0.55);
  font-family: var(--serif);
  font-size: 20px;
  font-weight: 900;
  transform: rotate(-3deg);
}

.quick-copy {
  flex: 1;
  min-width: 0;
}

.quick-copy b {
  display: block;
  font-family: var(--serif);
  font-size: 17px;
  font-weight: 600;
  letter-spacing: 0.06em;
}

.quick-copy i {
  display: block;
  margin-top: 2px;
  font-style: normal;
  font-size: 10px;
  letter-spacing: 0.04em;
  color: var(--muted);
}

.quick-arrow {
  font-size: 22px;
  color: var(--gold);
}

.win-card {
  background: linear-gradient(135deg, rgba(255, 224, 150, 0.22), rgba(255, 239, 213, 0.07));
  border-color: rgba(255, 220, 150, 0.72);
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.22);
}

.win-card:active {
  transform: scale(0.99);
}

.quick-seal.win {
  background: linear-gradient(160deg, #f0c877, #b07a22);
  border-color: #fff0c8;
  color: #5c120e;
}

.win-card .quick-copy b {
  color: var(--gold-2);
}

.win-card .quick-copy i {
  color: rgba(255, 239, 213, 0.8);
}

.flow {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid rgba(201, 150, 60, 0.22);
}

.flow h3 {
  margin: 0 0 10px;
  font-family: var(--serif);
  font-size: 14px;
  letter-spacing: 0.16em;
  color: var(--gold-2);
}

.flow ol {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 7px;
}

.flow li {
  display: flex;
  align-items: baseline;
  gap: 10px;
  font-size: 12px;
  color: rgba(247, 239, 223, 0.5);
}

.flow li span {
  font-family: var(--mono, monospace);
  font-size: 9px;
  color: rgba(201, 150, 60, 0.55);
}

.flow li.done {
  color: rgba(247, 239, 223, 0.8);
}

.flow li.active {
  color: var(--gold-2);
}

.flow li em {
  margin-left: auto;
  font-style: normal;
  font-size: 9px;
  color: rgba(196, 174, 145, 0.55);
}

.foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 26px;
  font-size: 10px;
  color: var(--muted);
}

.logout {
  border: 0;
  background: transparent;
  color: rgba(196, 174, 145, 0.7);
  font-size: 10px;
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>
