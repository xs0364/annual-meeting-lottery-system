<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import SheepIcon from '../components/SheepIcon.vue'
import { api } from '../lib/api'
import { signin, store } from '../lib/store'
import type { Employee } from '../lib/types'

const router = useRouter()

const employees = ref<Employee[]>([])
const loading = ref(true)
const loadError = ref('')
const query = ref('')
const selectedId = ref('')
const avatarKey = ref('fuxi')
const submitting = ref(false)
const error = ref('')

const avatars = computed(() => store.config?.avatars ?? [])
const selected = computed(() =>
  employees.value.find((e) => e.id === selectedId.value) ?? null,
)
const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  if (!q) return employees.value
  return employees.value.filter(
    (e) =>
      e.cn.includes(q) ||
      e.en.toLowerCase().includes(q) ||
      e.dept.includes(q) ||
      e.group.includes(q),
  )
})
const canSubmit = computed(() => !!selected.value && !submitting.value)

onMounted(async () => {
  if (avatars.value.length) {
    avatarKey.value = avatars.value[Math.floor(Math.random() * avatars.value.length)].key
  }
  await loadEmployees()
})

async function loadEmployees() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await api<{ employees: Employee[] }>('/api/employees')
    employees.value = res.employees
  } catch (e) {
    loadError.value = e instanceof Error ? e.message : '名单加载失败'
  } finally {
    loading.value = false
  }
}

function pick(employee: Employee) {
  selectedId.value = employee.id
  query.value = employee.en
  error.value = ''
}

function clearPick() {
  selectedId.value = ''
  query.value = ''
  error.value = ''
}

function onQuery() {
  selectedId.value = ''
  error.value = ''
}

function reload() {
  location.reload()
}

async function submit() {
  if (!selected.value) {
    error.value = '先在名单里找到你的名字'
    return
  }
  submitting.value = true
  error.value = ''
  try {
    await signin({ employeeId: selected.value.id, avatarKey: avatarKey.value })
    router.push('/welcome')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '签到失败，请重试'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="h5-page join">
    <div class="brand-line">
      <span class="seal">羊</span>
      <div>
        <b>{{ store.config?.event.companyName || '示例科技有限公司' }}</b>
        <span>2027 丁未羊年年会</span>
      </div>
    </div>

    <section class="hero">
      <p class="eyebrow">{{ store.config?.event.theme || '丁未羊年' }} · 2027</p>
      <h1>祥羊献瑞</h1>
      <p class="sub">找到你的名字，领走你的小羊</p>
    </section>

    <div v-if="!store.ready" class="card loading">正在连接年会现场…</div>

    <div v-else-if="!store.config" class="card loading">
      <p class="error-text">{{ store.error || '无法连接后台' }}</p>
      <button class="btn primary retry" type="button" @click="reload">
        重新连接
      </button>
    </div>

    <form v-else class="card form" @submit.prevent="submit">
      <div class="field">
        <label for="search">
          <span>找到你的名字</span>
          <span class="count">{{ loading ? '名单加载中' : employees.length + ' 人' }}</span>
        </label>
        <input
          id="search"
          v-model="query"
          type="search"
          placeholder="输入中文名或英文名"
          autocomplete="off"
          @input="onQuery"
        />

        <div v-if="selected" class="picked">
          <span class="picked-tag">已选</span>
          <div class="picked-main">
            <b>{{ selected.en }}</b>
          </div>
          <div class="picked-dept">
            {{ selected.dept
            }}<template v-if="selected.group && selected.group !== selected.dept">
              · {{ selected.group }}</template>
          </div>
          <button type="button" class="change" @click="clearPick">更换</button>
        </div>

        <div v-else class="people">
          <div v-if="loading" class="hint-line">正在加载在职名单…</div>
          <div v-else-if="loadError" class="hint-line">
            {{ loadError }}
            <button type="button" @click="loadEmployees">重试</button>
          </div>
          <div v-else-if="!filtered.length" class="hint-line">
            没找到？输入中文名或英文名再试，或联系现场工作人员。
          </div>
          <template v-else>
            <button
              v-for="e in filtered"
              :key="e.id"
              type="button"
              class="person"
              :class="{ on: selectedId === e.id }"
              @click="pick(e)"
            >
              <b>{{ e.en }}</b>
              <em>{{ e.dept }}</em>
            </button>
          </template>
        </div>
      </div>

      <div class="field">
        <label><span>选一只你的小羊</span><span class="count">12 选 1</span></label>
        <div class="avatars">
          <button
            v-for="a in avatars"
            :key="a.key"
            type="button"
            class="avatar"
            :class="{ on: avatarKey === a.key }"
            @click="avatarKey = a.key"
          >
            <SheepIcon :avatar="a" :size="52" />
            <span>{{ a.name }}</span>
          </button>
        </div>
      </div>

      <p v-if="error" class="error-text">{{ error }}</p>

      <button class="btn primary" type="submit" :disabled="!canSubmit">
        {{ submitting ? '正在签到…' : '签到入群' }}
      </button>
      <p class="note">签到后，你的英文名会进入抽奖字母池；昵称与头像会上大屏签到墙。</p>
    </form>

    <p class="foot">示例科技有限公司 · 2027</p>
  </div>
</template>

<style scoped>
.hero {
  padding: 26px 2px 20px;
}

.eyebrow {
  margin: 0 0 6px;
  font-size: 11px;
  letter-spacing: 0.3em;
  color: var(--gold);
}

.hero h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: 54px;
  font-weight: 900;
  line-height: 1.05;
  letter-spacing: 0.1em;
  color: #fbf1dc;
  text-shadow: 0 3px 0 rgba(0, 0, 0, 0.2);
}

.hero .sub {
  margin: 10px 0 0;
  font-family: var(--serif);
  font-size: 16px;
  letter-spacing: 0.1em;
  color: var(--gold-2);
}

.form {
  margin-top: 4px;
}

.count {
  font-variant-numeric: tabular-nums;
  color: var(--muted);
}

input[type='search'] {
  width: 100%;
  padding: 12px;
  border: 1px solid #d2bf9f;
  border-radius: 2px;
  background: var(--paper-2);
  color: var(--ink);
  font-size: 16px;
  outline: none;
}

input[type='search']:focus {
  border-color: var(--gold);
  box-shadow: 0 0 0 3px rgba(201, 150, 60, 0.16);
}

.people {
  max-height: 238px;
  margin-top: 8px;
  overflow-y: auto;
  border: 1px solid #e0d0b6;
  border-radius: 2px;
  background: var(--paper-2);
  -webkit-overflow-scrolling: touch;
}

.hint-line {
  padding: 22px 14px;
  text-align: center;
  font-size: 12px;
  line-height: 1.8;
  color: var(--muted);
}

.hint-line button {
  border: 0;
  background: transparent;
  color: var(--red);
  font-size: 12px;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.person {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 1px 8px;
  width: 100%;
  padding: 8px 11px;
  border: 0;
  border-bottom: 1px solid #eadcc4;
  background: transparent;
  text-align: left;
}

.person:last-child {
  border-bottom: 0;
}

.person b {
  grid-column: 1;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--ink);
}

.person span {
  grid-column: 1;
  font-size: 11px;
  color: var(--muted);
}

.person em {
  grid-column: 2;
  grid-row: 1 / 3;
  align-self: center;
  font-style: normal;
  font-size: 10px;
  color: #a9761f;
}

.person.on {
  background: #fdf1dc;
}

.person.on b {
  color: var(--red);
}

.picked {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr) auto;
  gap: 2px 10px;
  align-items: center;
  margin-top: 8px;
  padding: 11px 12px;
  border: 1px solid var(--red);
  border-radius: 2px;
  background: #fdf3e3;
}

.picked-tag {
  grid-row: 1 / 3;
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  background: var(--red);
  color: var(--paper);
  font-family: var(--serif);
  font-size: 12px;
  writing-mode: vertical-rl;
  letter-spacing: 0.1em;
}

.picked-main {
  min-width: 0;
}

.picked-main b {
  font-family: var(--serif);
  font-size: 20px;
  letter-spacing: 0.04em;
  color: var(--ink);
}

.picked-main span {
  margin-left: 8px;
  font-size: 13px;
  color: var(--muted);
}

.picked-dept {
  grid-column: 2;
  font-size: 11px;
  color: #a9761f;
}

.change {
  grid-column: 3;
  grid-row: 1 / 3;
  border: 0;
  background: transparent;
  color: var(--red);
  font-size: 11px;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.avatars {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}

.avatar {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 6px 2px 5px;
  border: 1px solid #e0d0b6;
  border-radius: 2px;
  background: var(--paper-2);
}

.avatar span {
  font-size: 10px;
  letter-spacing: 0.04em;
  color: var(--muted);
}

.avatar.on {
  border-color: var(--red);
  box-shadow: inset 0 0 0 1px var(--red);
  background: #fdf6e8;
}

.avatar.on span {
  color: var(--red);
}

.note {
  margin: 12px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--muted);
  letter-spacing: 0.03em;
}

.loading {
  margin-top: 4px;
  text-align: center;
  color: var(--ink-2);
}

.retry {
  margin-top: 12px;
}

.foot {
  margin: 26px 0 0;
  text-align: center;
  font-size: 10px;
  letter-spacing: 0.14em;
  color: rgba(196, 174, 145, 0.55);
}
</style>
