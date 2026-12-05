<!--
  知识薄弱点页
  - 数据来自 GET /knowledge-gaps/，按学科分组展示
  - 由侧边栏「知识薄弱点」按钮打开，占据右侧主区域；「返回对话」切回 Chat
-->

<script setup>
import { computed, onMounted, ref } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http.js'

const props = defineProps({
  token: { type: String, default: '' },
  conversations: { type: Array, default: () => [] },
})

defineEmits(['close', 'toggleDrawer', 'openConversation'])

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

// 后端约定的学科顺序；未知学科统一排在最后
const SUBJECT_ORDER = ['语文', '数学', '英语', '物理', '化学', '生物', '历史', '地理', '政治', '其他']
const UNKNOWN_SUBJECT = '其他'

const groups = ref([])
const isLoading = ref(true)
const loadError = ref('')
const activeSubject = ref('all')

function subjectRank(subject) {
  const index = SUBJECT_ORDER.indexOf(subject)
  return index === -1 ? SUBJECT_ORDER.length : index
}

// occurrences 是出错记录列表，每条记录关联一段对话
function normalizeOccurrence(record, index) {
  if (!record || typeof record !== 'object') return null

  return {
    id: record.id ?? `${index}`,
    conversationId: record.conversation_id ?? record.conversationId ?? null,
  }
}

function normalizeGap(item, index) {
  return {
    id: item?.id ?? `${index}`,
    description: String(item?.description || '').trim(),
    occurrences: (Array.isArray(item?.occurrences) ? item.occurrences : [])
      .map(normalizeOccurrence)
      .filter(Boolean),
    subject: String(item?.subject || '').trim() || UNKNOWN_SUBJECT,
  }
}

// 后端返回 { knowledge_gaps: { 学科: [ ... ] } }，转换为有序的学科分组
function normalizeGaps(payload) {
  const grouped = payload?.knowledge_gaps
  if (!grouped || typeof grouped !== 'object' || Array.isArray(grouped)) return []

  return Object.entries(grouped)
    .map(([subject, items]) => ({
      subject: subject || UNKNOWN_SUBJECT,
      items: (Array.isArray(items) ? items : [])
        .map(normalizeGap)
        .filter((item) => item.description)
        .sort((a, b) => b.occurrences.length - a.occurrences.length || a.id - b.id),
    }))
    .filter((group) => group.items.length)
    .sort((a, b) => subjectRank(a.subject) - subjectRank(b.subject))
}

const totalGaps = computed(
  () => groups.value.reduce((sum, group) => sum + group.items.length, 0),
)

// 出错记录里只保存了 conversation_id，标题从侧栏加载的对话列表里映射
const conversationTitles = computed(() => {
  const map = new Map()
  for (const conversation of props.conversations || []) {
    if (conversation?.id == null) continue
    map.set(String(conversation.id), conversation.title || '未命名对话')
  }
  return map
})

// 同一段对话可能记录多次，按 conversation_id 去重
function gapConversations(item) {
  const seen = new Set()
  const result = []

  for (const occurrence of item.occurrences) {
    if (occurrence.conversationId == null) continue
    const key = String(occurrence.conversationId)
    if (seen.has(key)) continue
    seen.add(key)
    result.push({
      id: occurrence.conversationId,
      title: conversationTitles.value.get(key) || `对话 #${key}`,
    })
  }

  return result
}

const visibleGroups = computed(() => (
  activeSubject.value === 'all'
    ? groups.value
    : groups.value.filter((group) => group.subject === activeSubject.value)
))

async function getKnowledgeGaps() {
  isLoading.value = true
  loadError.value = ''

  try {
    const res = await fetchApi(`${baseUrl}/knowledge-gaps/`, {
      headers: {
        Accept: 'application/json',
        'Authorization': `Bearer ${props.token}`,
      },
    })
    if (!res.ok) {
      throw new Error(await readError(res, '加载知识薄弱点失败'))
    }

    groups.value = normalizeGaps(await res.json())
    activeSubject.value = 'all'
  } catch (error) {
    console.error(error)
    groups.value = []
    loadError.value = toErrorMessage(error, '加载知识薄弱点失败')
  } finally {
    isLoading.value = false
  }
}

onMounted(getKnowledgeGaps)
</script>

<template>
  <div class="gaps-page">
    <header class="gaps-nav">
      <button class="gaps-nav-icon" type="button" aria-label="切换对话列表" @click="$emit('toggleDrawer')">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M4 7h16M4 12h16M4 17h10" />
        </svg>
      </button>

      <span class="gaps-brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
          stroke-linejoin="round">
          <path
            d="M21 11.5a8.4 8.4 0 0 1-8.5 8.3 9.8 9.8 0 0 1-3.2-.6L4 21l1.7-4.5A8 8 0 0 1 4 11.5 8.4 8.4 0 0 1 12.5 3 8.4 8.4 0 0 1 21 11.5Z" />
          <path d="M9 10.5h6M9 13.5h3.5" />
        </svg>
      </span>
      <span class="gaps-brand-copy">启问</span>

      <span class="gaps-nav-divider" aria-hidden="true"></span>
      <span class="gaps-nav-label">知识薄弱点</span>

      <button class="gaps-back" type="button" aria-label="返回对话" @click="$emit('close')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
          stroke-linejoin="round" aria-hidden="true">
          <path d="m15 18-6-6 6-6" />
        </svg>
        <span>返回对话</span>
      </button>
    </header>

    <main class="gaps-main">
      <section class="gaps-hero" aria-labelledby="gaps-title">
        <h1 id="gaps-title" class="gaps-title">知识薄弱点</h1>
        <p class="gaps-subtitle">
          这些是 AI 导师从每次对话中记录下来的知识漏洞和易错点，用来帮你找到下一步该补的地方。
        </p>
      </section>

      <section class="gaps-content" aria-label="知识薄弱点列表" :aria-busy="isLoading">
        <template v-if="isLoading">
          <div v-for="n in 3" :key="`skeleton-${n}`" class="gaps-skeleton" aria-hidden="true">
            <span class="gaps-skeleton-line gaps-skeleton-line--subject"></span>
            <span class="gaps-skeleton-line"></span>
            <span class="gaps-skeleton-line gaps-skeleton-line--short"></span>
          </div>
        </template>

        <div v-else-if="loadError" class="gaps-state">
          <ErrorNotice title="没能加载知识薄弱点" :message="loadError" :dismissible="false" />
          <button class="gaps-retry" type="button" @click="getKnowledgeGaps">再试一次</button>
        </div>

        <div v-else-if="!totalGaps" class="gaps-empty">
          <span class="gaps-empty-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"
              stroke-linejoin="round">
              <path d="M12 3a6 6 0 0 0-3.6 10.8c.6.4 1 1.1 1 1.9V17h5.2v-1.3c0-.8.4-1.5 1-1.9A6 6 0 0 0 12 3Z" />
              <path d="M9.5 20.5h5" />
            </svg>
          </span>
          <h2>暂时没有记录到薄弱点</h2>
          <p>继续和 AI 导师对话，系统会在发现知识漏洞时自动记录下来。</p>
          <button class="gaps-back-chat" type="button" @click="$emit('close')">回到对话</button>
        </div>

        <template v-else>
          <nav v-if="groups.length > 1" class="gaps-filters" aria-label="按学科筛选">
            <button type="button" class="gaps-filter" :class="{ active: activeSubject === 'all' }"
              @click="activeSubject = 'all'">
              全部
              <span>{{ totalGaps }}</span>
            </button>
            <button v-for="group in groups" :key="group.subject" type="button" class="gaps-filter"
              :class="{ active: activeSubject === group.subject }" @click="activeSubject = group.subject">
              {{ group.subject }}
              <span>{{ group.items.length }}</span>
            </button>
          </nav>

          <section v-for="group in visibleGroups" :key="group.subject" class="gaps-group"
            :aria-label="`${group.subject}的薄弱点`">
            <header class="gaps-group-head">
              <h2 class="gaps-subject">{{ group.subject }}</h2>
              <span class="gaps-group-count">{{ group.items.length }} 条</span>
            </header>

            <ul class="gaps-list">
              <li v-for="(item, index) in group.items" :key="item.id" class="gaps-card">
                <span class="gaps-card-index" aria-hidden="true">{{ String(index + 1).padStart(2, '0') }}</span>
                <div class="gaps-card-body">
                  <p class="gaps-desc">{{ item.description }}</p>
                  <div v-if="gapConversations(item).length" class="gaps-meta">
                    <button v-for="conversation in gapConversations(item)" :key="conversation.id" type="button"
                      class="gaps-occurrence" :title="`打开对话：${conversation.title}`"
                      @click="$emit('openConversation', conversation)">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"
                        stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M21 15a2 2 0 0 1-2 2H8l-4 3V5a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2z" />
                        <path d="M8 9h8M8 12.5h5" />
                      </svg>
                      <span class="gaps-occurrence-title">{{ conversation.title }}</span>
                      <svg class="gaps-occurrence-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                        stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M7 17 17 7M9 7h8v8" />
                      </svg>
                    </button>
                  </div>
                </div>
              </li>
            </ul>
          </section>
        </template>
      </section>
    </main>
  </div>
</template>

<style scoped>
.gaps-page {
  --gaps-ink: #1f2421;
  --gaps-ink-soft: #3a403c;
  --gaps-muted: #6a706b;
  --gaps-muted-soft: #8d938e;
  --gaps-line: #e5e7e3;
  --gaps-line-strong: #d4d7d1;
  --gaps-accent: #2f6b57;
  --gaps-accent-strong: #245444;
  --gaps-accent-soft: #edf3f0;
  --gaps-paper: #ffffff;

  flex: 1;
  min-height: 0;
  width: 100%;
  overflow-x: hidden;
  overflow-y: auto;
  color: var(--gaps-ink);
  background:
    radial-gradient(920px 420px at 50% -180px, #e8f1eb 0%, rgba(232, 241, 235, 0) 72%),
    var(--gaps-paper);
  scrollbar-width: thin;
  scrollbar-color: #d8d3c7 transparent;
  animation: gaps-page-fade 0.24s ease-out both;
}

.gaps-page::-webkit-scrollbar {
  width: 8px;
}

.gaps-page::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background: #d8d3c7;
  background-clip: content-box;
}

.gaps-page *,
.gaps-page *::before,
.gaps-page *::after {
  box-sizing: border-box;
}

/* ---------- 顶部导航 ---------- */

.gaps-nav {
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
  animation: gaps-nav-fade 0.3s ease-out both;
}

.gaps-nav-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: var(--gaps-muted);
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.gaps-nav-icon:hover {
  border-color: var(--gaps-line);
  background: #fff;
  color: var(--gaps-ink);
}

.gaps-nav-icon svg {
  width: 21px;
  height: 21px;
}

.gaps-brand-mark {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border: 1px solid #d3e4da;
  border-radius: 8px;
  background: var(--gaps-accent-soft);
  color: var(--gaps-accent-strong);
}

.gaps-brand-mark svg {
  width: 18px;
  height: 18px;
}

.gaps-brand-copy {
  color: var(--gaps-ink);
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.gaps-nav-divider {
  width: 1px;
  height: 16px;
  background: var(--gaps-line-strong);
}

.gaps-nav-label {
  margin-right: auto;
  color: var(--gaps-muted);
  font-size: 12.5px;
  font-weight: 500;
  letter-spacing: 0.02em;
}

.gaps-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: none;
  height: 34px;
  padding: 0 12px 0 9px;
  border: 1px solid var(--gaps-line);
  border-radius: 9px;
  background: #fff;
  color: var(--gaps-ink-soft);
  font: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.gaps-back svg {
  width: 16px;
  height: 16px;
}

.gaps-back:hover {
  border-color: var(--gaps-accent);
  background: var(--gaps-accent-soft);
  color: var(--gaps-accent-strong);
}

/* ---------- 页面主体 ---------- */

.gaps-main {
  width: min(100%, 940px);
  margin: 0 auto;
  padding: clamp(16px, 2.4vw, 24px) clamp(18px, 4vw, 32px) 26px;
}

.gaps-hero {
  max-width: 680px;
  margin: 0 auto clamp(14px, 2vw, 20px);
  text-align: center;
  animation: gaps-rise 0.4s cubic-bezier(0.22, 0.8, 0.3, 1) both;
}

.gaps-title {
  margin: 0 0 4px;
  color: var(--gaps-ink);
  font-size: clamp(20px, 2.4vw, 26px);
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.25;
}

.gaps-subtitle {
  max-width: 560px;
  margin: 0 auto;
  color: var(--gaps-muted);
  font-size: clamp(11.5px, 1.15vw, 12.5px);
  line-height: 1.55;
  text-wrap: balance;
}

/* ---------- 学科筛选 ---------- */

.gaps-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--gaps-line);
}

.gaps-filter {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border: 1px solid var(--gaps-line);
  border-radius: 999px;
  background: #fff;
  color: var(--gaps-ink-soft);
  font: inherit;
  font-size: 12.5px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}

.gaps-filter span {
  display: inline-grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #f1f3ef;
  color: var(--gaps-muted);
  font-size: 10.5px;
  font-weight: 600;
}

.gaps-filter:hover {
  border-color: #bcd6c8;
  color: var(--gaps-accent-strong);
}

.gaps-filter.active {
  border-color: var(--gaps-accent);
  background: var(--gaps-accent-soft);
  color: var(--gaps-accent-strong);
  font-weight: 600;
}

.gaps-filter.active span {
  background: #dcebe2;
  color: var(--gaps-accent-strong);
}

/* ---------- 分组列表 ---------- */

.gaps-group {
  margin-bottom: 24px;
  animation: gaps-rise 0.4s ease-out both;
}

.gaps-group-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.gaps-subject {
  margin: 0;
  padding: 3px 10px;
  border: 1px solid #dbe8e1;
  border-radius: 7px;
  background: var(--gaps-accent-soft);
  color: var(--gaps-accent-strong);
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.03em;
}

.gaps-group-count {
  color: var(--gaps-muted-soft);
  font-size: 12px;
}

.gaps-list {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.gaps-card {
  display: flex;
  gap: 14px;
  padding: 16px 18px;
  border: 1px solid var(--gaps-line);
  border-radius: 13px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(35, 40, 36, 0.04);
  transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
}

.gaps-card:hover {
  transform: translateY(-1px);
  border-color: #cfe0d6;
  box-shadow: 0 18px 34px -30px rgba(31, 36, 33, 0.45);
}

.gaps-card-index {
  flex: none;
  padding-top: 1px;
  color: #c3c9c2;
  font-size: 12px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.04em;
}

.gaps-card-body {
  flex: 1;
  min-width: 0;
}

.gaps-desc {
  margin: 0;
  color: var(--gaps-ink-soft);
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}

.gaps-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
}

.gaps-occurrence {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: min(100%, 320px);
  height: 23px;
  padding: 0 8px;
  border: 1px solid #e3ebe6;
  border-radius: 999px;
  background: #f7faf8;
  color: var(--gaps-accent-strong);
  font-family: inherit;
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.gaps-occurrence:hover {
  border-color: #bcd6c8;
  background: var(--gaps-accent-soft);
}

.gaps-occurrence:active {
  transform: translateY(1px);
}

.gaps-occurrence:focus-visible {
  outline: 2px solid rgba(47, 107, 87, 0.4);
  outline-offset: 1px;
}

.gaps-occurrence svg {
  flex: none;
  width: 12px;
  height: 12px;
}

.gaps-occurrence-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.gaps-occurrence-arrow {
  width: 11px;
  height: 11px;
  opacity: 0.55;
}

.gaps-occurrence:hover .gaps-occurrence-arrow {
  opacity: 0.9;
}

/* ---------- 加载 / 错误 / 空状态 ---------- */

.gaps-skeleton {
  display: grid;
  gap: 10px;
  margin-bottom: 12px;
  padding: 18px;
  border: 1px solid var(--gaps-line);
  border-radius: 13px;
  background: #fff;
}

.gaps-skeleton-line {
  display: block;
  width: 100%;
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(90deg, #f1f3ef 25%, #e7eae4 37%, #f1f3ef 63%);
  background-size: 400% 100%;
  animation: gaps-skeleton 1.4s ease infinite;
}

.gaps-skeleton-line--subject {
  width: 72px;
  height: 16px;
}

.gaps-skeleton-line--short {
  width: 58%;
}

.gaps-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 24px;
  border: 1px solid var(--gaps-line);
  border-radius: 16px;
  background: #fbfcfa;
}

.gaps-state :deep(.error-notice) {
  width: min(100%, 520px);
}

.gaps-retry,
.gaps-back-chat {
  height: 38px;
  padding: 0 18px;
  border: 1px solid var(--gaps-line-strong);
  border-radius: 9px;
  background: #fff;
  color: var(--gaps-ink-soft);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.gaps-retry:hover,
.gaps-back-chat:hover {
  border-color: var(--gaps-accent);
  background: var(--gaps-accent-soft);
  color: var(--gaps-accent-strong);
}

.gaps-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: clamp(34px, 6vw, 56px) 24px;
  border: 1px dashed #dbe4de;
  border-radius: 18px;
  background: linear-gradient(180deg, #fbfdfc 0%, #fff 70%);
  text-align: center;
  animation: gaps-rise 0.4s ease-out both;
}

.gaps-empty-icon {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 16px;
  border: 1px solid #d9e5de;
  border-radius: 50%;
  background: var(--gaps-accent-soft);
  color: var(--gaps-accent);
}

.gaps-empty-icon svg {
  width: 26px;
  height: 26px;
}

.gaps-empty h2 {
  margin: 0 0 6px;
  color: var(--gaps-ink);
  font-size: 18px;
  font-weight: 620;
  letter-spacing: -0.01em;
}

.gaps-empty p {
  max-width: 380px;
  margin: 0 0 18px;
  color: var(--gaps-muted);
  font-size: 13px;
  line-height: 1.7;
}

/* ---------- 动画 ---------- */

@keyframes gaps-page-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes gaps-nav-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes gaps-rise {
  from {
    opacity: 0;
    translate: 0 10px;
  }

  to {
    opacity: 1;
    translate: 0 0;
  }
}

@keyframes gaps-skeleton {
  from {
    background-position: 100% 50%;
  }

  to {
    background-position: 0 50%;
  }
}

/* ---------- 响应式 ---------- */

@media (max-width: 900px) {
  .gaps-nav {
    height: 52px;
  }

  .gaps-main {
    padding-top: 16px;
    padding-bottom: 22px;
  }

  .gaps-hero {
    margin-bottom: 14px;
  }
}

@media (max-width: 520px) {
  .gaps-nav {
    gap: 8px;
    padding: 0 12px;
  }

  .gaps-brand-copy {
    font-size: 13.5px;
  }

  .gaps-brand-mark {
    width: 28px;
    height: 28px;
  }

  .gaps-brand-mark svg {
    width: 16px;
    height: 16px;
  }

  .gaps-nav-divider,
  .gaps-nav-label {
    display: none;
  }

  .gaps-back {
    gap: 2px;
    padding: 0 9px 0 6px;
  }

  .gaps-back span {
    display: none;
  }

  .gaps-main {
    padding: 14px 12px 20px;
  }

  .gaps-title {
    margin: 0 0 3px;
    font-size: 19px;
  }

  .gaps-subtitle {
    font-size: 11.5px;
    line-height: 1.5;
  }

  .gaps-filters {
    flex-wrap: nowrap;
    margin-bottom: 16px;
    padding-bottom: 12px;
    overflow-x: auto;
    scrollbar-width: none;
  }

  .gaps-filters::-webkit-scrollbar {
    display: none;
  }

  .gaps-card {
    gap: 10px;
    padding: 14px;
    border-radius: 12px;
  }

  .gaps-desc {
    font-size: 13.5px;
    line-height: 1.65;
  }

  .gaps-subject {
    font-size: 12px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .gaps-page,
  .gaps-nav,
  .gaps-hero,
  .gaps-group,
  .gaps-empty {
    animation: none;
  }

  .gaps-card {
    transition: none;
  }

  .gaps-card:hover {
    transform: none;
  }
}
</style>
