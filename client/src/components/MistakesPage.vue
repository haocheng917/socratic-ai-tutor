<!--
  出错记录页
  - 数据来自 GET /mistakes/?student_id=，列出当前学生记录下来的所有失误
  - 由侧边栏「出错记录」按钮打开，占据右侧主区域；「返回对话」切回 Chat
-->

<script setup>
import { computed, ref, watch } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http.js'

const props = defineProps({
  token: { type: String, default: '' },
  studentId: { type: [Number, String], default: null },
})

defineEmits(['close', 'toggleDrawer', 'newConversation'])

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

const mistakes = ref([])
const isLoading = ref(true)
const loadError = ref('')
let requestSeq = 0

// 接口按时间倒序返回当前学生的出错记录；这里过滤空内容并按 id 去重
function normalizeMistakes(payload) {
  const list = Array.isArray(payload) ? payload : []
  const seen = new Set()
  const result = []

  list.forEach((item, index) => {
    if (!item || typeof item !== 'object') return
    const description = String(item.description || '').trim()
    if (!description) return
    const key = item.id == null ? `index-${index}` : String(item.id)
    if (seen.has(key)) return
    seen.add(key)
    result.push({ id: item.id ?? key, description })
  })

  return result
}

const totalMistakes = computed(() => mistakes.value.length)

async function getMistakes() {
  const seq = ++requestSeq
  const studentId = props.studentId

  if (studentId == null || studentId === '') {
    mistakes.value = []
    isLoading.value = false
    loadError.value = ''
    return
  }

  isLoading.value = true
  loadError.value = ''

  try {
    const params = new URLSearchParams({ student_id: String(studentId) })
    const res = await fetchApi(`${baseUrl}/mistakes/?${params.toString()}`, {
      headers: {
        Accept: 'application/json',
        'Authorization': `Bearer ${props.token}`,
      },
    })
    if (!res.ok) {
      throw new Error(await readError(res, '加载出错记录失败'))
    }

    const list = normalizeMistakes(await res.json())
    if (seq !== requestSeq) return
    mistakes.value = list
  } catch (error) {
    if (seq !== requestSeq) return
    console.error(error)
    mistakes.value = []
    loadError.value = toErrorMessage(error, '加载出错记录失败')
  } finally {
    if (seq === requestSeq) isLoading.value = false
  }
}

// 切换当前学生时重新加载；页面每次打开都会重新挂载
watch(() => props.studentId, getMistakes, { immediate: true })
</script>

<template>
  <div class="mistakes-page">
    <header class="mistakes-nav">
      <button class="mistakes-nav-icon" type="button" aria-label="切换对话列表" @click="$emit('toggleDrawer')">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M4 7h16M4 12h16M4 17h10" />
        </svg>
      </button>

      <span class="mistakes-brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
          stroke-linejoin="round">
          <path
            d="M21 11.5a8.4 8.4 0 0 1-8.5 8.3 9.8 9.8 0 0 1-3.2-.6L4 21l1.7-4.5A8 8 0 0 1 4 11.5 8.4 8.4 0 0 1 12.5 3 8.4 8.4 0 0 1 21 11.5Z" />
          <path d="M9 10.5h6M9 13.5h3.5" />
        </svg>
      </span>
      <span class="mistakes-brand-copy">启问</span>

      <span class="mistakes-nav-divider" aria-hidden="true"></span>
      <span class="mistakes-nav-label">出错记录</span>

      <button class="mistakes-back" type="button" aria-label="返回对话" @click="$emit('close')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
          stroke-linejoin="round" aria-hidden="true">
          <path d="m15 18-6-6 6-6" />
        </svg>
        <span>返回对话</span>
      </button>
    </header>

    <main class="mistakes-main">
      <section class="mistakes-hero" aria-labelledby="mistakes-title">
        <h1 id="mistakes-title" class="mistakes-title">出错记录</h1>
        <p class="mistakes-subtitle">
          这些是 AI 导师在对话里记录下来的失误，复习时可以重点看看自己容易出错的地方。
        </p>
      </section>

      <section class="mistakes-content" aria-label="出错记录列表" :aria-busy="isLoading">
        <template v-if="isLoading">
          <div v-for="n in 3" :key="`skeleton-${n}`" class="mistakes-skeleton" aria-hidden="true">
            <span class="mistakes-skeleton-line"></span>
            <span class="mistakes-skeleton-line mistakes-skeleton-line--short"></span>
          </div>
        </template>

        <div v-else-if="loadError" class="mistakes-state">
          <ErrorNotice title="没能加载出错记录" :message="loadError" :dismissible="false" />
          <button class="mistakes-retry" type="button" @click="getMistakes">再试一次</button>
        </div>

        <div v-else-if="!totalMistakes" class="mistakes-empty">
          <span class="mistakes-empty-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"
              stroke-linejoin="round">
              <path d="M12 3a6 6 0 0 0-3.6 10.8c.6.4 1 1.1 1 1.9V17h5.2v-1.3c0-.8.4-1.5 1-1.9A6 6 0 0 0 12 3Z" />
              <path d="M9.5 20.5h5" />
            </svg>
          </span>
          <h2>暂时没有出错记录</h2>
          <p>继续和 AI 导师对话，系统会在发现失误时自动记录下来。</p>
          <button class="mistakes-back-chat" type="button" @click="$emit('close')">回到对话</button>
        </div>

        <template v-else>
          <ul class="mistakes-list">
            <li v-for="(item, index) in mistakes" :key="item.id" class="mistakes-card">
              <span class="mistakes-card-index" aria-hidden="true">{{ String(index + 1).padStart(2, '0') }}</span>
              <div class="mistakes-card-body">
                <p class="mistakes-desc">{{ item.description }}</p>
              </div>
            </li>
          </ul>
        </template>
      </section>

      <button class="mistakes-new-chat" type="button" @click="$emit('newConversation')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
          stroke-linejoin="round" aria-hidden="true">
          <path d="M12 5v14M5 12h14" />
        </svg>
        <span>新对话</span>
      </button>
    </main>
  </div>
</template>

<style scoped>
.mistakes-page {
  --mistakes-ink: #1f2421;
  --mistakes-ink-soft: #3a403c;
  --mistakes-muted: #6a706b;
  --mistakes-line: #e5e7e3;
  --mistakes-line-strong: #d4d7d1;
  --mistakes-accent: #2f6b57;
  --mistakes-accent-strong: #245444;
  --mistakes-accent-soft: #edf3f0;
  --mistakes-paper: #ffffff;

  flex: 1;
  min-height: 0;
  width: 100%;
  overflow-x: hidden;
  overflow-y: auto;
  color: var(--mistakes-ink);
  background:
    radial-gradient(920px 420px at 50% -180px, #e8f1eb 0%, rgba(232, 241, 235, 0) 72%),
    var(--mistakes-paper);
  scrollbar-width: thin;
  scrollbar-color: #d8d3c7 transparent;
  animation: mistakes-page-fade 0.24s ease-out both;
}

.mistakes-page::-webkit-scrollbar {
  width: 8px;
}

.mistakes-page::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background: #d8d3c7;
  background-clip: content-box;
}

.mistakes-page *,
.mistakes-page *::before,
.mistakes-page *::after {
  box-sizing: border-box;
}

/* ---------- 顶部导航 ---------- */

.mistakes-nav {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 10px;
  height: 56px;
  padding: 0 clamp(14px, 3.4vw, 32px);
  border-bottom: 1px solid rgba(229, 231, 227, 0.85);
  background: rgba(255, 255, 255, 0.84);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  animation: mistakes-nav-fade 0.3s ease-out both;
}

.mistakes-nav-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: var(--mistakes-muted);
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.mistakes-nav-icon:hover {
  border-color: var(--mistakes-line);
  background: #fff;
  color: var(--mistakes-ink);
}

.mistakes-nav-icon svg {
  width: 21px;
  height: 21px;
}

.mistakes-brand-mark {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border: 1px solid #d3e4da;
  border-radius: 8px;
  background: var(--mistakes-accent-soft);
  color: var(--mistakes-accent-strong);
}

.mistakes-brand-mark svg {
  width: 18px;
  height: 18px;
}

.mistakes-brand-copy {
  color: var(--mistakes-ink);
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.mistakes-nav-divider {
  width: 1px;
  height: 16px;
  background: var(--mistakes-line-strong);
}

.mistakes-nav-label {
  margin-right: auto;
  color: var(--mistakes-muted);
  font-size: 12.5px;
  font-weight: 500;
  letter-spacing: 0.02em;
}

.mistakes-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: none;
  height: 34px;
  padding: 0 12px 0 9px;
  border: 1px solid var(--mistakes-line);
  border-radius: 9px;
  background: #fff;
  color: var(--mistakes-ink-soft);
  font: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.mistakes-back svg {
  width: 16px;
  height: 16px;
}

.mistakes-back:hover {
  border-color: var(--mistakes-accent);
  background: var(--mistakes-accent-soft);
  color: var(--mistakes-accent-strong);
}

/* ---------- 页面主体 ---------- */

.mistakes-main {
  width: min(100%, 940px);
  margin: 0 auto;
  padding: clamp(16px, 2.4vw, 24px) clamp(18px, 4vw, 32px) 26px;
}

.mistakes-hero {
  max-width: 680px;
  margin: 0 auto clamp(14px, 2vw, 20px);
  text-align: center;
  animation: mistakes-rise 0.4s cubic-bezier(0.22, 0.8, 0.3, 1) both;
}

.mistakes-title {
  margin: 0 0 4px;
  color: var(--mistakes-ink);
  font-size: clamp(20px, 2.4vw, 26px);
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.25;
}

.mistakes-subtitle {
  max-width: 560px;
  margin: 0 auto;
  color: var(--mistakes-muted);
  font-size: clamp(11.5px, 1.15vw, 12.5px);
  line-height: 1.55;
  text-wrap: balance;
}

/* ---------- 记录列表 ---------- */

.mistakes-list {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.mistakes-card {
  display: flex;
  gap: 14px;
  padding: 16px 18px;
  border: 1px solid var(--mistakes-line);
  border-radius: 13px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(35, 40, 36, 0.04);
  transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
}

.mistakes-card:hover {
  transform: translateY(-1px);
  border-color: #cfe0d6;
  box-shadow: 0 18px 34px -30px rgba(31, 36, 33, 0.45);
}

.mistakes-card-index {
  flex: none;
  padding-top: 1px;
  color: #c3c9c2;
  font-size: 12px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.04em;
}

.mistakes-card-body {
  flex: 1;
  min-width: 0;
}

.mistakes-desc {
  margin: 0;
  color: var(--mistakes-ink-soft);
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}

/* ---------- 加载 / 错误 / 空状态 ---------- */

.mistakes-skeleton {
  display: grid;
  gap: 10px;
  margin-bottom: 12px;
  padding: 18px;
  border: 1px solid var(--mistakes-line);
  border-radius: 13px;
  background: #fff;
}

.mistakes-skeleton-line {
  display: block;
  width: 100%;
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(90deg, #f1f3ef 25%, #e7eae4 37%, #f1f3ef 63%);
  background-size: 400% 100%;
  animation: mistakes-skeleton 1.4s ease infinite;
}

.mistakes-skeleton-line--short {
  width: 58%;
}

.mistakes-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 24px;
  border: 1px solid var(--mistakes-line);
  border-radius: 16px;
  background: #fbfcfa;
}

.mistakes-state :deep(.error-notice) {
  width: min(100%, 520px);
}

.mistakes-retry,
.mistakes-back-chat {
  height: 38px;
  padding: 0 18px;
  border: 1px solid var(--mistakes-line-strong);
  border-radius: 9px;
  background: #fff;
  color: var(--mistakes-ink-soft);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.mistakes-retry:hover,
.mistakes-back-chat:hover {
  border-color: var(--mistakes-accent);
  background: var(--mistakes-accent-soft);
  color: var(--mistakes-accent-strong);
}

.mistakes-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: clamp(34px, 6vw, 56px) 24px;
  border: 1px dashed #dbe4de;
  border-radius: 18px;
  background: linear-gradient(180deg, #fbfdfc 0%, #fff 70%);
  text-align: center;
  animation: mistakes-rise 0.4s ease-out both;
}

.mistakes-empty-icon {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 16px;
  border: 1px solid #d9e5de;
  border-radius: 50%;
  background: var(--mistakes-accent-soft);
  color: var(--mistakes-accent);
}

.mistakes-empty-icon svg {
  width: 26px;
  height: 26px;
}

.mistakes-empty h2 {
  margin: 0 0 6px;
  color: var(--mistakes-ink);
  font-size: 18px;
  font-weight: 620;
  letter-spacing: -0.01em;
}

.mistakes-empty p {
  max-width: 380px;
  margin: 0 0 18px;
  color: var(--mistakes-muted);
  font-size: 13px;
  line-height: 1.7;
}

.mistakes-new-chat {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 100%;
  height: 46px;
  margin-top: 12px;
  padding: 0 16px;
  border: 1px solid var(--mistakes-accent);
  border-radius: 12px;
  background: var(--mistakes-accent);
  color: #fff;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.mistakes-new-chat svg {
  width: 18px;
  height: 18px;
}

.mistakes-new-chat:hover {
  border-color: var(--mistakes-accent-strong);
  background: var(--mistakes-accent-strong);
}

/* ---------- 动画 ---------- */

@keyframes mistakes-page-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes mistakes-nav-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes mistakes-rise {
  from {
    opacity: 0;
    translate: 0 10px;
  }

  to {
    opacity: 1;
    translate: 0 0;
  }
}

@keyframes mistakes-skeleton {
  from {
    background-position: 100% 50%;
  }

  to {
    background-position: 0 50%;
  }
}

/* ---------- 响应式 ---------- */

@media (max-width: 900px) {
  .mistakes-nav {
    height: 52px;
  }

  .mistakes-main {
    padding-top: 16px;
    padding-bottom: 22px;
  }

  .mistakes-hero {
    margin-bottom: 14px;
  }
}

@media (max-width: 520px) {
  .mistakes-nav {
    gap: 8px;
    padding: 0 12px;
  }

  .mistakes-brand-copy {
    font-size: 13.5px;
  }

  .mistakes-brand-mark {
    width: 28px;
    height: 28px;
  }

  .mistakes-brand-mark svg {
    width: 16px;
    height: 16px;
  }

  .mistakes-nav-divider,
  .mistakes-nav-label {
    display: none;
  }

  .mistakes-back {
    gap: 2px;
    padding: 0 9px 0 6px;
  }

  .mistakes-back span {
    display: none;
  }

  .mistakes-main {
    padding: 14px 12px 20px;
  }

  .mistakes-title {
    margin: 0 0 3px;
    font-size: 19px;
  }

  .mistakes-subtitle {
    font-size: 11.5px;
    line-height: 1.5;
  }

  .mistakes-card {
    gap: 10px;
    padding: 14px;
    border-radius: 12px;
  }

  .mistakes-desc {
    font-size: 13.5px;
    line-height: 1.65;
  }

}

@media (prefers-reduced-motion: reduce) {
  .mistakes-page,
  .mistakes-nav,
  .mistakes-hero,
  .mistakes-empty {
    animation: none;
  }

  .mistakes-card {
    transition: none;
  }

  .mistakes-card:hover {
    transform: none;
  }
}
</style>
