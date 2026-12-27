<!--
  知识点图谱页
  - 数据来自 GET /knowledge-points/graph?student_id=&subject=
  - 按学科展示无向图：节点颜色表示掌握程度，可拖动节点 / 平移缩放画布
  - 点击节点后通过 GET /conversations/?student_id=&knowledge_point= 查看相关对话
  - 同时通过 GET /mistakes/?student_id=&point_id= 展示这个知识点之前记录的错误
  - 登录后的首页；右上角「新对话」进入新的对话流程，历史对话从侧边栏打开
-->

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http.js'
import {
  SUBJECTS,
  MASTERY_LEVELS,
  UNKNOWN_MASTERY,
  GRAPH_WIDTH,
  GRAPH_HEIGHT,
  MIN_ZOOM,
  MAX_ZOOM,
  fitTransform,
  formatMastery,
  layoutGraph,
  masteryLevel,
  masteryPercent,
  nodeRadius,
  normalizeGraph,
} from '../utils/knowledgeGraph.js'

const props = defineProps({
  token: { type: String, default: '' },
  studentId: { type: [Number, String], default: null },
})

const emit = defineEmits(['newConversation', 'toggleDrawer', 'openConversation'])

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'
const LEGEND = [...MASTERY_LEVELS, UNKNOWN_MASTERY]

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}

function createSubjectState(subject) {
  return {
    subject,
    status: 'idle',
    points: [],
    edges: [],
    error: '',
    laidOut: false,
  }
}

// 每个学科单独保存，已经加载 / 拖动过的布局在切换学科后保留
const subjectStates = reactive(
  Object.fromEntries(SUBJECTS.map((subject) => [subject, createSubjectState(subject)])),
)
const activeSubject = ref('数学')
const activeState = computed(() => subjectStates[activeSubject.value])
const activePoints = computed(() => activeState.value.points)
const activePointMap = computed(
  () => new Map(activePoints.value.map((point) => [point.key, point])),
)
const activeCount = computed(() => activePoints.value.length)
const edgeCount = computed(() => activeState.value.edges.length)

// 选中知识点与它关联的对话
const selectedPointId = ref(null)
const selectedPoint = computed(
  () => activePoints.value.find((point) => point.key === selectedPointId.value) || null,
)
const hasSelection = computed(() => Boolean(selectedPoint.value))
const selectedLevel = computed(() => masteryLevel(selectedPoint.value?.mastery))
const selectedPercent = computed(() => masteryPercent(selectedPoint.value?.mastery))

const relatedConversations = ref([])
const relatedLoading = ref(false)
const relatedLoaded = ref(false)
const relatedError = ref('')
const conversationCache = new Map()
let conversationSeq = 0

// 选中知识点之前被 AI 导师记录下来的错误
const mistakes = ref([])
const mistakesLoading = ref(false)
const mistakesLoaded = ref(false)
const mistakesError = ref('')
const mistakeCache = new Map()
let mistakeSeq = 0

const neighborKeys = computed(() => {
  const keys = new Set()
  const current = selectedPointId.value
  if (!current) return keys

  activeState.value.edges.forEach((edge) => {
    if (edge.source === current) keys.add(edge.target)
    else if (edge.target === current) keys.add(edge.source)
  })
  return keys
})

const neighborPoints = computed(
  () => [...neighborKeys.value].map((key) => activePointMap.value.get(key)).filter(Boolean),
)

const renderedEdges = computed(() =>
  activeState.value.edges
    .map((edge) => {
      const source = activePointMap.value.get(edge.source)
      const target = activePointMap.value.get(edge.target)
      if (!source || !target) return null

      const active = Boolean(
        selectedPointId.value
        && (edge.source === selectedPointId.value || edge.target === selectedPointId.value),
      )
      return {
        key: edge.key,
        x1: source.x,
        y1: source.y,
        x2: target.x,
        y2: target.y,
        active,
      }
    })
    .filter(Boolean),
)

// 画布视图：pan 平移、zoom 缩放；坐标都基于 SVG 的 viewBox
const svgRef = ref(null)
const viewportRef = ref(null)
const stageRef = ref(null)
// viewBox 会按画布容器的比例扩展，避免固定比例在宽 / 高容器里留下大片空白
const viewWidth = ref(GRAPH_WIDTH)
const viewHeight = ref(GRAPH_HEIGHT)
const panX = ref(0)
const panY = ref(0)
const zoom = ref(1)
// 窄画布上按「能看清节点和标签」的缩放比例展示，允许拖动查看其余部分
const compactView = ref(false)
const viewportTransform = computed(
  () => `translate(${panX.value} ${panY.value}) scale(${zoom.value})`,
)
let drag = null

function nodeLevel(point) {
  return masteryLevel(point.mastery)
}

function nodeBadge(point) {
  return point.mastery === null ? '?' : `${masteryPercent(point.mastery)}%`
}

function nodeAriaLabel(point) {
  const level = nodeLevel(point)
  const masteryText = point.mastery === null ? '待评估' : `掌握程度 ${nodeBadge(point)}`
  return `${point.name}，${level.label}，${masteryText}`
}

function shortName(name) {
  const chars = Array.from(String(name || ''))
  return chars.length > 10 ? `${chars.slice(0, 9).join('')}…` : chars.join('')
}

function nodeClasses(point) {
  const selected = point.key === selectedPointId.value
  return {
    selected,
    neighbor: !selected && neighborKeys.value.has(point.key),
    dimmed: hasSelection.value && !selected && !neighborKeys.value.has(point.key),
  }
}

// ---------- 加载图谱与学科 ----------

let subjectChoiceMade = false

function ensureLayout(state) {
  if (!state || state.laidOut || !state.points.length) return
  layoutGraph(state.points, state.edges)
  state.laidOut = true
}

async function loadSubject(subject) {
  const state = subjectStates[subject]
  if (!state || state.status === 'loading') return

  state.status = 'loading'
  state.error = ''

  try {
    const params = new URLSearchParams({
      student_id: String(props.studentId ?? ''),
      subject,
    })
    const res = await fetchApi(`${baseUrl}/knowledge-points/graph?${params.toString()}`, {
      headers: {
        Accept: 'application/json',
        'Authorization': `Bearer ${props.token}`,
      },
    })
    if (!res.ok) {
      throw new Error(await readError(res, '加载知识点图谱失败'))
    }

    const normalized = normalizeGraph(await res.json())
    state.points = normalized.points
    state.edges = normalized.edges
    state.laidOut = false
    state.status = 'ready'
    if (activeSubject.value === subject) ensureLayout(state)
  } catch (error) {
    console.error(error)
    state.points = []
    state.edges = []
    state.laidOut = false
    state.status = 'error'
    state.error = toErrorMessage(error, '加载知识点图谱失败')
  }
}

function clearSelection() {
  selectedPointId.value = null
  relatedConversations.value = []
  relatedLoading.value = false
  relatedLoaded.value = false
  relatedError.value = ''
  conversationSeq += 1
  mistakes.value = []
  mistakesLoading.value = false
  mistakesLoaded.value = false
  mistakesError.value = ''
  mistakeSeq += 1
}

function setActiveSubject(subject, { userInitiated = false } = {}) {
  if (!SUBJECTS.includes(subject)) return
  if (userInitiated) subjectChoiceMade = true

  const state = subjectStates[subject]
  if (activeSubject.value === subject) {
    if (state.status === 'error') loadSubject(subject)
    return
  }

  activeSubject.value = subject
  clearSelection()
  if (state.status === 'idle' || state.status === 'error') {
    loadSubject(subject)
  } else if (state.status === 'ready') {
    ensureLayout(state)
  }
}

async function loadAllSubjects() {
  // 后端图谱接口必须指定学科：并行拉取所有学科，既方便展示数量，也能自动落到有数据的学科
  await Promise.all(SUBJECTS.map((subject) => loadSubject(subject)))
  if (subjectChoiceMade) return

  const current = subjectStates[activeSubject.value]
  if (current.status === 'ready' && current.points.length) return

  const best = SUBJECTS
    .map((subject) => subjectStates[subject])
    .filter((state) => state.status === 'ready' && state.points.length)
    .sort((a, b) => b.points.length - a.points.length)[0]
  if (best) setActiveSubject(best.subject)
}

function retryActiveSubject() {
  loadSubject(activeSubject.value)
}

// ---------- 选中知识点与相关对话 ----------

function normalizeConversations(payload) {
  const list = Array.isArray(payload?.conversations) ? payload.conversations : []
  const seen = new Set()
  const result = []

  list.forEach((item) => {
    if (!item || item.id === null || item.id === undefined) return
    const key = String(item.id)
    if (seen.has(key)) return
    seen.add(key)
    const title = typeof item.title === 'string' ? item.title.trim() : ''
    result.push({ id: item.id, title: title || '未命名对话' })
  })
  return result
}

async function loadRelatedConversations(point, { force = false } = {}) {
  if (!point) return
  const seq = ++conversationSeq
  const cached = conversationCache.get(point.key)

  if (cached && !force) {
    relatedConversations.value = cached
    relatedLoading.value = false
    relatedLoaded.value = true
    relatedError.value = ''
    return
  }

  relatedConversations.value = []
  relatedLoading.value = true
  relatedLoaded.value = false
  relatedError.value = ''

  try {
    const params = new URLSearchParams({
      student_id: String(props.studentId ?? ''),
      knowledge_point: String(point.id),
    })
    const res = await fetchApi(`${baseUrl}/conversations/?${params.toString()}`, {
      headers: {
        Accept: 'application/json',
        'Authorization': `Bearer ${props.token}`,
      },
    })
    if (!res.ok) {
      throw new Error(await readError(res, '加载相关对话失败'))
    }

    const list = normalizeConversations(await res.json())
    if (seq !== conversationSeq) return
    conversationCache.set(point.key, list)
    relatedConversations.value = list
    relatedLoaded.value = true
  } catch (error) {
    if (seq !== conversationSeq) return
    console.error(error)
    relatedConversations.value = []
    relatedError.value = toErrorMessage(error, '加载相关对话失败')
  } finally {
    if (seq === conversationSeq) relatedLoading.value = false
  }
}

function normalizeMistakes(payload) {
  const list = Array.isArray(payload) ? payload : []
  const seen = new Set()
  const result = []

  list.forEach((item) => {
    if (!item || item.id === null || item.id === undefined) return
    const key = String(item.id)
    if (seen.has(key)) return
    const description = typeof item.description === 'string' ? item.description.trim() : ''
    if (!description) return
    seen.add(key)
    result.push({ id: item.id, description })
  })
  return result
}

async function loadMistakes(point, { force = false } = {}) {
  if (!point) return
  const seq = ++mistakeSeq
  const cached = mistakeCache.get(point.key)

  if (cached && !force) {
    mistakes.value = cached
    mistakesLoading.value = false
    mistakesLoaded.value = true
    mistakesError.value = ''
    return
  }

  mistakes.value = []
  mistakesLoading.value = true
  mistakesLoaded.value = false
  mistakesError.value = ''

  try {
    const params = new URLSearchParams({
      student_id: String(props.studentId ?? ''),
      point_id: String(point.id),
    })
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
    if (seq !== mistakeSeq) return
    mistakeCache.set(point.key, list)
    mistakes.value = list
    mistakesLoaded.value = true
  } catch (error) {
    if (seq !== mistakeSeq) return
    console.error(error)
    mistakes.value = []
    mistakesError.value = toErrorMessage(error, '加载出错记录失败')
  } finally {
    if (seq === mistakeSeq) mistakesLoading.value = false
  }
}

function selectPoint(point) {
  if (!point || point.key === selectedPointId.value) return
  selectedPointId.value = point.key
  loadRelatedConversations(point)
  loadMistakes(point)
}

function retryRelatedConversations() {
  if (selectedPoint.value) loadRelatedConversations(selectedPoint.value, { force: true })
}

function retryMistakes() {
  if (selectedPoint.value) loadMistakes(selectedPoint.value, { force: true })
}

function openConversation(conversation) {
  if (!conversation?.id) return
  emit('openConversation', conversation)
}

// ---------- 画布拖动、缩放与节点拖动 ----------

function toRootPoint(clientX, clientY) {
  const svg = svgRef.value
  if (!svg) return null
  const matrix = svg.getScreenCTM()
  if (!matrix) return null
  const point = svg.createSVGPoint()
  point.x = clientX
  point.y = clientY
  return point.matrixTransform(matrix.inverse())
}

function capturePointer(event) {
  try {
    svgRef.value?.setPointerCapture(event.pointerId)
  } catch {
    // 某些浏览器 / 触屏环境不支持 pointer capture，事件仍会冒泡到 svg
  }
}

function releasePointer(event) {
  try {
    if (svgRef.value?.hasPointerCapture?.(event.pointerId)) {
      svgRef.value.releasePointerCapture(event.pointerId)
    }
  } catch {
    // 忽略已经释放的指针
  }
}

function onCanvasPointerDown(event) {
  if ((event.button ?? 0) !== 0) return
  const rootPoint = toRootPoint(event.clientX, event.clientY)
  if (!rootPoint) return

  capturePointer(event)
  drag = {
    kind: 'pan',
    pointerId: event.pointerId,
    startClientX: event.clientX,
    startClientY: event.clientY,
    startRoot: rootPoint,
    startPanX: panX.value,
    startPanY: panY.value,
    moved: false,
  }
}

function onNodePointerDown(event, point) {
  if ((event.button ?? 0) !== 0) return
  const rootPoint = toRootPoint(event.clientX, event.clientY)
  if (!rootPoint) return

  capturePointer(event)
  drag = {
    kind: 'node',
    pointerId: event.pointerId,
    point,
    startClientX: event.clientX,
    startClientY: event.clientY,
    startRoot: rootPoint,
    startPointX: point.x,
    startPointY: point.y,
    moved: false,
  }
}

function onCanvasPointerMove(event) {
  if (!drag || event.pointerId !== drag.pointerId) return
  const rootPoint = toRootPoint(event.clientX, event.clientY)
  if (!rootPoint) return

  if (drag.kind === 'pan') {
    if (!drag.moved && Math.hypot(event.clientX - drag.startClientX, event.clientY - drag.startClientY) > 4) {
      drag.moved = true
    }
    panX.value = drag.startPanX + (rootPoint.x - drag.startRoot.x)
    panY.value = drag.startPanY + (rootPoint.y - drag.startRoot.y)
    return
  }

  if (!drag.moved && Math.hypot(event.clientX - drag.startClientX, event.clientY - drag.startClientY) > 4) {
    drag.moved = true
  }
  if (!drag.moved) return

  drag.point.x = clamp(
    drag.startPointX + (rootPoint.x - drag.startRoot.x) / zoom.value,
    nodeRadius(drag.point.degree) + 10,
    GRAPH_WIDTH - nodeRadius(drag.point.degree) - 10,
  )
  drag.point.y = clamp(
    drag.startPointY + (rootPoint.y - drag.startRoot.y) / zoom.value,
    nodeRadius(drag.point.degree) + 10,
    GRAPH_HEIGHT - nodeRadius(drag.point.degree) - 34,
  )
}

function onCanvasPointerUp(event) {
  if (!drag || event.pointerId !== drag.pointerId) return
  const finished = drag
  drag = null
  releasePointer(event)

  if (finished.kind === 'node' && !finished.moved) {
    selectPoint(finished.point)
  } else if (finished.kind === 'pan' && !finished.moved && hasSelection.value) {
    clearSelection()
  }
}

function onCanvasPointerCancel(event) {
  if (!drag || event.pointerId !== drag.pointerId) return
  drag = null
  releasePointer(event)
}

function fitView({ ensureReadable = false } = {}) {
  if (!activeState.value.laidOut || !activePoints.value.length) return
  const transform = fitTransform(activePoints.value, {
    width: viewWidth.value,
    height: viewHeight.value,
  })
  panX.value = transform.x
  panY.value = transform.y
  zoom.value = transform.zoom

  if (ensureReadable && compactView.value && zoom.value < 1.85) {
    const nextZoom = Math.min(MAX_ZOOM, 1.85)
    const centerX = viewWidth.value / 2
    const centerY = viewHeight.value / 2
    panX.value = centerX - ((centerX - panX.value) / zoom.value) * nextZoom
    panY.value = centerY - ((centerY - panY.value) / zoom.value) * nextZoom
    zoom.value = nextZoom
  }
}

function zoomAround(factor, rootPoint) {
  const previous = zoom.value
  const next = clamp(previous * factor, MIN_ZOOM, MAX_ZOOM)
  if (next === previous || !rootPoint) return

  // 缩放时保持指针位置下方的图坐标不动
  const worldX = (rootPoint.x - panX.value) / previous
  const worldY = (rootPoint.y - panY.value) / previous
  panX.value = rootPoint.x - worldX * next
  panY.value = rootPoint.y - worldY * next
  zoom.value = next
}

function zoomByStep(factor) {
  zoomAround(factor, { x: viewWidth.value / 2, y: viewHeight.value / 2 })
}

function onWheel(event) {
  const rootPoint = toRootPoint(event.clientX, event.clientY)
  const delta = event.deltaMode === 1 ? event.deltaY * 0.03 : event.deltaY * 0.0015
  zoomAround(Math.exp(-delta), rootPoint)
}

// 切换学科 / 数据加载完成后，自动把整张图放到视野中间
watch(
  [activeSubject, () => activeState.value.status],
  async ([, status]) => {
    if (status !== 'ready') return
    ensureLayout(activeState.value)
    await nextTick()
    fitView({ ensureReadable: true })
  },
  { immediate: true },
)

let stageObserver = null

function syncViewportSize() {
  const element = stageRef.value
  if (!element) return
  const rect = element.getBoundingClientRect()
  if (rect.width < 40 || rect.height < 40) return

  const aspect = rect.width / rect.height
  const baseAspect = GRAPH_WIDTH / GRAPH_HEIGHT
  // 保持较短的一条边不变，只扩展另一条边，让 viewBox 与大屏 / 手机画布贴合
  const nextWidth = aspect >= baseAspect ? GRAPH_HEIGHT * aspect : GRAPH_WIDTH
  const nextHeight = aspect >= baseAspect ? GRAPH_HEIGHT : GRAPH_WIDTH / aspect

  if (Math.abs(nextWidth - viewWidth.value) < 0.5 && Math.abs(nextHeight - viewHeight.value) < 0.5) {
    return
  }

  viewWidth.value = nextWidth
  viewHeight.value = nextHeight
  compactView.value = rect.width < 620
  fitView({ ensureReadable: true })
}

onMounted(() => {
  loadAllSubjects()

  if (typeof ResizeObserver !== 'undefined') {
    stageObserver = new ResizeObserver(syncViewportSize)
    if (stageRef.value) stageObserver.observe(stageRef.value)
  }
})

onBeforeUnmount(() => {
  conversationSeq += 1
  drag = null
  stageObserver?.disconnect()
})
</script>

<template>
  <div class="graph-page">
    <header class="graph-nav">
      <button class="graph-nav-icon" type="button" aria-label="切换对话列表" @click="$emit('toggleDrawer')">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M4 7h16M4 12h16M4 17h10" />
        </svg>
      </button>

      <span class="graph-brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
          stroke-linejoin="round">
          <path
            d="M21 11.5a8.4 8.4 0 0 1-8.5 8.3 9.8 9.8 0 0 1-3.2-.6L4 21l1.7-4.5A8 8 0 0 1 4 11.5 8.4 8.4 0 0 1 12.5 3 8.4 8.4 0 0 1 21 11.5Z" />
          <path d="M9 10.5h6M9 13.5h3.5" />
        </svg>
      </span>
      <span class="graph-brand-copy">启问</span>

      <span class="graph-nav-divider" aria-hidden="true"></span>
      <span class="graph-nav-label">知识图谱</span>
    </header>

    <main class="graph-main">
      <section class="graph-toolbar" aria-labelledby="graph-title">
        <div class="graph-toolbar-copy">
          <h1 id="graph-title" class="graph-title">知识图谱</h1>
          <p class="graph-subtitle">
            每个节点是一个知识点，颜色代表你的掌握程度。拖动空白处移动整张图，点击节点查看相关对话。
          </p>
        </div>

        <div class="graph-legend" aria-label="掌握程度图例">
          <span v-for="level in LEGEND" :key="level.key" class="graph-legend-item"
            :title="`${level.label}：${level.description}`">
            <span class="graph-legend-dot" :style="{ background: level.color }" aria-hidden="true"></span>
            <span>{{ level.label }}</span>
          </span>
        </div>
      </section>

      <nav class="graph-subjects" aria-label="选择学科">
        <button v-for="subject in SUBJECTS" :key="subject" type="button" class="graph-subject-btn"
          :class="{ active: activeSubject === subject }" :aria-pressed="activeSubject === subject"
          @click="setActiveSubject(subject, { userInitiated: true })">
          <span>{{ subject }}</span>
          <span v-if="subjectStates[subject].status === 'ready'" class="graph-subject-count">
            {{ subjectStates[subject].points.length }}
          </span>
          <span v-else-if="subjectStates[subject].status === 'error'" class="graph-subject-count is-error"
            title="该学科加载失败">!</span>
        </button>
      </nav>

      <div class="graph-body" :class="{ 'has-selection': hasSelection }">
        <section ref="stageRef" class="graph-stage" :aria-label="`${activeSubject}知识点图谱`"
          :aria-busy="activeState.status === 'loading'">
          <div v-if="activeState.status === 'idle' || activeState.status === 'loading'" class="graph-state" role="status">
            <span class="graph-spinner" aria-hidden="true"></span>
            <p class="graph-state-title">正在展开知识图谱…</p>
            <p class="graph-state-text">正在整理{{ activeSubject }}的知识点与它们之间的联系</p>
          </div>

          <div v-else-if="activeState.status === 'error'" class="graph-state graph-state--error">
            <ErrorNotice title="没能加载知识图谱" :message="activeState.error" :dismissible="false" />
            <button class="graph-retry" type="button" @click="retryActiveSubject">再试一次</button>
          </div>

          <div v-else-if="!activeState.points.length" class="graph-state graph-state--empty">
            <span class="graph-empty-icon" aria-hidden="true">
              <svg viewBox="0 0 64 48" fill="none">
                <path d="M18 15 34 11M20 20l13 14M38 15l1 14" stroke="currentColor" stroke-width="1.5"
                  stroke-linecap="round" opacity="0.45" />
                <circle cx="15" cy="14" r="6" fill="currentColor" opacity="0.14" />
                <circle cx="15" cy="14" r="3.2" fill="currentColor" opacity="0.8" />
                <circle cx="38" cy="11" r="5" fill="currentColor" opacity="0.14" />
                <circle cx="38" cy="11" r="2.6" fill="currentColor" opacity="0.8" />
                <circle cx="34" cy="35" r="5" fill="currentColor" opacity="0.14" />
                <circle cx="34" cy="35" r="2.6" fill="currentColor" opacity="0.8" />
                <circle cx="50" cy="30" r="3.2" fill="currentColor" opacity="0.6" />
              </svg>
            </span>
            <h2 class="graph-state-title">这个学科还没有知识点</h2>
            <p class="graph-state-text">
              继续和 AI 导师讨论{{ activeSubject }}问题，知识点和它们之间的联系会自动出现在这里。
            </p>
          </div>

          <template v-else>
            <div class="graph-stats" aria-hidden="true">
              <span>{{ activeCount }} 个知识点</span>
              <span class="graph-stats-sep"></span>
              <span>{{ edgeCount }} 条关联</span>
            </div>

            <div class="graph-controls" role="group" aria-label="画布缩放">
              <button type="button" class="graph-control-btn" aria-label="放大" title="放大" @click="zoomByStep(1.18)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
                  aria-hidden="true">
                  <path d="M12 5v14M5 12h14" />
                </svg>
              </button>
              <button type="button" class="graph-control-btn" aria-label="缩小" title="缩小" @click="zoomByStep(1 / 1.18)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
                  aria-hidden="true">
                  <path d="M5 12h14" />
                </svg>
              </button>
              <span class="graph-control-divider" aria-hidden="true"></span>
              <button type="button" class="graph-control-btn" aria-label="适应画布" title="适应画布" @click="fitView">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
                  stroke-linejoin="round" aria-hidden="true">
                  <path d="M8 3H5a2 2 0 0 0-2 2v3M16 3h3a2 2 0 0 1 2 2v3M8 21H5a2 2 0 0 1-2-2v-3M16 21h3a2 2 0 0 0 2-2v-3" />
                </svg>
              </button>
            </div>

            <p class="graph-hint">
              <span>拖动空白处平移</span>
              <span class="graph-hint-sep" aria-hidden="true">·</span>
              <span>拖动节点调整位置</span>
              <span class="graph-hint-zoom">
                <span class="graph-hint-sep" aria-hidden="true">·</span>
                <span>滚轮缩放</span>
              </span>
            </p>

            <svg ref="svgRef" class="graph-canvas" :viewBox="`0 0 ${viewWidth} ${viewHeight}`"
              preserveAspectRatio="xMidYMid meet" role="group" :aria-label="`${activeSubject}知识点图谱，共 ${activeCount} 个知识点`"
              @pointerdown="onCanvasPointerDown" @pointermove="onCanvasPointerMove" @pointerup="onCanvasPointerUp"
              @pointercancel="onCanvasPointerCancel" @wheel.prevent="onWheel">
              <g ref="viewportRef" :transform="viewportTransform">
                <g class="graph-edges" aria-hidden="true">
                  <line v-for="edge in renderedEdges" :key="edge.key" class="graph-edge"
                    :class="{ active: edge.active, dimmed: hasSelection && !edge.active }" :x1="edge.x1" :y1="edge.y1"
                    :x2="edge.x2" :y2="edge.y2" vector-effect="non-scaling-stroke" />
                </g>

                <g v-for="point in activePoints" :key="point.key" class="graph-node" :class="nodeClasses(point)"
                  role="button" tabindex="0" :aria-label="nodeAriaLabel(point)" :aria-pressed="point.key === selectedPointId"
                  :transform="`translate(${point.x} ${point.y})`" @pointerdown.stop="onNodePointerDown($event, point)"
                  @keydown.enter.prevent="selectPoint(point)" @keydown.space.prevent="selectPoint(point)">
                  <title>{{ point.name }} · {{ nodeLevel(point).label }}</title>
                  <circle class="graph-node-halo" :r="nodeRadius(point.degree) + 8" :fill="nodeLevel(point).color" />
                  <circle class="graph-node-dot" :r="nodeRadius(point.degree)" :fill="nodeLevel(point).color"
                    :style="{ color: nodeLevel(point).textColor }" vector-effect="non-scaling-stroke" />
                  <text class="graph-node-value" x="0" y="0" text-anchor="middle" dominant-baseline="central"
                    :fill="nodeLevel(point).textColor" aria-hidden="true">{{ nodeBadge(point) }}</text>
                  <text class="graph-node-label" x="0" :y="nodeRadius(point.degree) + 22" text-anchor="middle"
                    aria-hidden="true">{{ shortName(point.name) }}</text>
                </g>
              </g>
            </svg>
          </template>
        </section>

        <aside class="graph-detail" aria-label="知识点详情">
          <template v-if="selectedPoint">
            <header class="graph-detail-header">
              <button class="graph-detail-back" type="button" @click="clearSelection">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
                  stroke-linejoin="round" aria-hidden="true">
                  <path d="m15 18-6-6 6-6" />
                </svg>
                <span>返回图谱</span>
              </button>
              <div class="graph-detail-heading">
                <span class="graph-detail-eyebrow">知识点 · {{ activeSubject }}</span>
                <h2 class="graph-detail-name">{{ selectedPoint.name }}</h2>
              </div>
              <button class="graph-detail-close" type="button" aria-label="取消选中知识点" title="取消选中"
                @click="clearSelection">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
                  aria-hidden="true">
                  <path d="M6 6l12 12M18 6 6 18" />
                </svg>
              </button>
            </header>

            <div class="graph-detail-scroll">
              <section class="graph-mastery" :style="{ '--level-color': selectedLevel.color }"
                aria-label="掌握程度">
                <div class="graph-mastery-head">
                  <span class="graph-mastery-label">掌握程度</span>
                  <strong class="graph-mastery-value">{{ formatMastery(selectedPoint.mastery) }}</strong>
                </div>
                <div class="graph-mastery-track" role="progressbar" aria-label="掌握度进度" aria-valuemin="0"
                  aria-valuemax="100" :aria-valuenow="selectedPercent"
                  :aria-valuetext="`${selectedLevel.label} ${formatMastery(selectedPoint.mastery)}`">
                  <span class="graph-mastery-fill" :style="{ width: `${selectedPercent}%`, background: selectedLevel.color }"></span>
                </div>
                <p class="graph-mastery-desc">
                  <span class="graph-mastery-dot" aria-hidden="true"></span>
                  <strong>{{ selectedLevel.label }}</strong>
                  <span>{{ selectedLevel.description }}</span>
                </p>
              </section>

              <section v-if="neighborPoints.length" class="graph-neighbors" aria-label="直接关联的知识点">
                <h3 class="graph-section-title">
                  直接关联
                  <span class="graph-section-count">{{ neighborPoints.length }}</span>
                </h3>
                <div class="graph-neighbor-list">
                  <button v-for="neighbor in neighborPoints" :key="neighbor.key" type="button"
                    class="graph-neighbor-chip" :title="`查看「${neighbor.name}」`" @click="selectPoint(neighbor)">
                    <span class="graph-neighbor-dot" :style="{ background: nodeLevel(neighbor).color }"
                      aria-hidden="true"></span>
                    <span>{{ neighbor.name }}</span>
                  </button>
                </div>
              </section>

              <section class="graph-mistakes" aria-label="出错记录" aria-live="polite">
                <h3 class="graph-section-title">
                  出错记录
                  <span v-if="mistakesLoaded" class="graph-section-count">{{ mistakes.length }}</span>
                </h3>
                <p class="graph-mistakes-sub">AI 导师在之前的对话里记录下你在这个知识点上的错误，复习时可以重点看看。</p>

                <div v-if="mistakesLoading" class="graph-conversation-list" aria-label="正在加载出错记录">
                  <div v-for="n in 2" :key="`mistake-skeleton-${n}`" class="graph-conversation-skeleton"
                    aria-hidden="true">
                    <span class="graph-conversation-skeleton-icon"></span>
                    <span class="graph-conversation-skeleton-line"></span>
                  </div>
                </div>

                <div v-else-if="mistakesError" class="graph-related-state">
                  <ErrorNotice title="没能加载出错记录" :message="mistakesError" :dismissible="false" />
                  <button class="graph-retry" type="button" @click="retryMistakes">再试一次</button>
                </div>

                <div v-else-if="mistakesLoaded && !mistakes.length" class="graph-related-state">
                  <span class="graph-related-empty-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                      stroke-linejoin="round">
                      <path d="M12 3 5 6v5c0 4.4 3 8.4 7 10 4-1.6 7-5.6 7-10V6l-7-3Z" />
                      <path d="m9.5 12 1.8 1.8 3.4-3.6" />
                    </svg>
                  </span>
                  <strong>暂时没有出错记录</strong>
                  <p>AI 导师发现你出错后，会把错误记录在这里。</p>
                </div>

                <div v-else class="graph-mistake-list">
                  <article v-for="(mistake, index) in mistakes" :key="mistake.id" class="graph-mistake">
                    <span class="graph-mistake-index" aria-hidden="true">{{ index + 1 }}</span>
                    <p class="graph-mistake-text">{{ mistake.description }}</p>
                  </article>
                </div>
              </section>

              <section class="graph-related" aria-label="相关对话" aria-live="polite">
                <h3 class="graph-section-title">
                  相关对话
                  <span v-if="relatedLoaded" class="graph-section-count">{{ relatedConversations.length }}</span>
                </h3>
                <p class="graph-related-sub">点击任意一段对话，回到你和 AI 导师讨论这个知识点的记录。</p>

                <div v-if="relatedLoading" class="graph-conversation-list" aria-label="正在加载相关对话">
                  <div v-for="n in 2" :key="`conversation-skeleton-${n}`" class="graph-conversation-skeleton"
                    aria-hidden="true">
                    <span class="graph-conversation-skeleton-icon"></span>
                    <span class="graph-conversation-skeleton-line"></span>
                  </div>
                </div>

                <div v-else-if="relatedError" class="graph-related-state">
                  <ErrorNotice title="没能加载相关对话" :message="relatedError" :dismissible="false" />
                  <button class="graph-retry" type="button" @click="retryRelatedConversations">再试一次</button>
                </div>

                <div v-else-if="relatedLoaded && !relatedConversations.length" class="graph-related-state">
                  <span class="graph-related-empty-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                      stroke-linejoin="round">
                      <path d="M21 15a2 2 0 0 1-2 2H8l-4 3V5a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2z" />
                      <path d="M8 9h8M8 12.5h5" />
                    </svg>
                  </span>
                  <strong>还没有相关对话</strong>
                  <p>和 AI 导师讨论这个知识点后，相关对话会出现在这里。</p>
                </div>

                <div v-else class="graph-conversation-list">
                  <button v-for="conversation in relatedConversations" :key="conversation.id" type="button"
                    class="graph-conversation" :title="`打开对话：${conversation.title}`"
                    @click="openConversation(conversation)">
                    <span class="graph-conversation-icon" aria-hidden="true">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                        stroke-linejoin="round">
                        <path d="M21 15a2 2 0 0 1-2 2H8l-4 3V5a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2z" />
                        <path d="M8 9h8M8 12.5h5" />
                      </svg>
                    </span>
                    <span class="graph-conversation-title">{{ conversation.title }}</span>
                    <svg class="graph-conversation-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                      stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                      <path d="M7 17 17 7M9 7h8v8" />
                    </svg>
                  </button>
                </div>
              </section>
            </div>
          </template>

          <div v-else class="graph-detail-empty">
            <span class="graph-detail-empty-icon" aria-hidden="true">
              <svg viewBox="0 0 48 48" fill="none">
                <path d="M15 18 30 14M17 22l11 13M33 18l1 10" stroke="currentColor" stroke-width="1.5"
                  stroke-linecap="round" opacity="0.4" />
                <circle cx="14" cy="17" r="5.5" fill="currentColor" opacity="0.12" />
                <circle cx="14" cy="17" r="2.8" fill="currentColor" opacity="0.8" />
                <circle cx="33" cy="14" r="4.5" fill="currentColor" opacity="0.12" />
                <circle cx="33" cy="14" r="2.4" fill="currentColor" opacity="0.8" />
                <circle cx="30" cy="36" r="4.5" fill="currentColor" opacity="0.12" />
                <circle cx="30" cy="36" r="2.4" fill="currentColor" opacity="0.8" />
              </svg>
            </span>
            <h2>点击一个知识点</h2>
            <p>查看它的掌握程度，以及和它相关的对话。</p>
            <ul class="graph-detail-tips">
              <li>
                <span class="graph-tip-index" aria-hidden="true">1</span>
                <span>拖动空白处，移动整张图谱</span>
              </li>
              <li>
                <span class="graph-tip-index" aria-hidden="true">2</span>
                <span>拖动节点，整理图的布局</span>
              </li>
              <li>
                <span class="graph-tip-index" aria-hidden="true">3</span>
                <span>点击节点，查看相关对话</span>
              </li>
            </ul>
          </div>
        </aside>
      </div>

      <button class="graph-new-chat-bottom" type="button" @click="$emit('newConversation')">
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
.graph-page {
  --graph-ink: #1f2421;
  --graph-ink-soft: #3a403c;
  --graph-muted: #6a706b;
  --graph-muted-soft: #8d938e;
  --graph-line: #e5e7e3;
  --graph-line-strong: #d4d7d1;
  --graph-accent: #2f6b57;
  --graph-accent-strong: #245444;
  --graph-accent-soft: #edf3f0;
  --graph-paper: #ffffff;

  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  width: 100%;
  overflow: hidden;
  color: var(--graph-ink);
  background:
    radial-gradient(920px 420px at 50% -180px, #e8f1eb 0%, rgba(232, 241, 235, 0) 72%),
    var(--graph-paper);
  animation: graph-page-fade 0.24s ease-out both;
}

.graph-page *,
.graph-page *::before,
.graph-page *::after {
  box-sizing: border-box;
}

/* ---------- 顶部导航 ---------- */

.graph-nav {
  position: relative;
  z-index: 20;
  display: flex;
  align-items: center;
  flex: none;
  gap: 10px;
  height: 56px;
  padding: 0 clamp(14px, 3.4vw, 32px);
  border-bottom: 1px solid rgba(229, 231, 227, 0.85);
  background: rgba(255, 255, 255, 0.84);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
}

.graph-nav-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: var(--graph-muted);
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.graph-nav-icon:hover {
  border-color: var(--graph-line);
  background: #fff;
  color: var(--graph-ink);
}

.graph-nav-icon svg {
  width: 21px;
  height: 21px;
}

.graph-brand-mark {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border: 1px solid #d3e4da;
  border-radius: 8px;
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-brand-mark svg {
  width: 18px;
  height: 18px;
}

.graph-brand-copy {
  color: var(--graph-ink);
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.graph-nav-divider {
  width: 1px;
  height: 16px;
  background: var(--graph-line-strong);
}

.graph-nav-label {
  margin-right: auto;
  color: var(--graph-muted);
  font-size: 12.5px;
  font-weight: 500;
  letter-spacing: 0.02em;
}

.graph-new-chat-bottom {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  gap: 7px;
  width: 100%;
  height: 46px;
  margin-top: 12px;
  padding: 0 16px;
  border: 1px solid var(--graph-accent);
  border-radius: 12px;
  background: var(--graph-accent);
  color: #fff;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.graph-new-chat-bottom svg {
  width: 18px;
  height: 18px;
}

.graph-new-chat-bottom:hover {
  border-color: var(--graph-accent-strong);
  background: var(--graph-accent-strong);
}

/* ---------- 页面主体 ---------- */

.graph-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  width: min(100%, 1500px);
  min-height: 0;
  margin: 0 auto;
  padding: clamp(12px, 1.8vw, 20px) clamp(14px, 2.4vw, 26px) clamp(12px, 1.8vw, 20px);
}

.graph-toolbar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex: none;
  gap: 18px;
  margin-bottom: 10px;
}

.graph-toolbar-copy {
  min-width: 0;
}

.graph-title {
  margin: 0 0 3px;
  color: var(--graph-ink);
  font-size: clamp(19px, 2vw, 23px);
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.25;
}

.graph-subtitle {
  max-width: 660px;
  margin: 0;
  color: var(--graph-muted);
  font-size: 12px;
  line-height: 1.55;
}

.graph-legend {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 5px 12px;
  flex: none;
  max-width: 500px;
  padding-bottom: 2px;
}

.graph-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--graph-muted);
  font-size: 11.5px;
  line-height: 1.4;
  white-space: nowrap;
}

.graph-legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex: none;
}

/* ---------- 学科切换 ---------- */

.graph-subjects {
  display: flex;
  flex: none;
  gap: 6px;
  margin-bottom: 10px;
  padding-bottom: 10px;
  overflow-x: auto;
  border-bottom: 1px solid var(--graph-line);
  scrollbar-width: none;
}

.graph-subjects::-webkit-scrollbar {
  display: none;
}

.graph-subject-btn {
  display: inline-flex;
  align-items: center;
  flex: none;
  gap: 5px;
  height: 30px;
  padding: 0 11px;
  border: 1px solid var(--graph-line);
  border-radius: 999px;
  background: #fff;
  color: var(--graph-ink-soft);
  font: inherit;
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}

.graph-subject-btn:hover {
  border-color: #bcd6c8;
  color: var(--graph-accent-strong);
}

.graph-subject-btn.active {
  border-color: var(--graph-accent);
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
  font-weight: 600;
}

.graph-subject-count {
  display: inline-grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #f1f3ef;
  color: var(--graph-muted);
  font-size: 10.5px;
  font-weight: 600;
}

.graph-subject-btn.active .graph-subject-count {
  background: #dcebe2;
  color: var(--graph-accent-strong);
}

.graph-subject-count.is-error {
  background: #f9e9e6;
  color: var(--graph-danger, #b4453b);
}

/* ---------- 图谱与详情布局 ---------- */

.graph-body {
  display: flex;
  flex: 1;
  gap: 12px;
  min-height: 0;
}

.graph-stage {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  border: 1px solid var(--graph-line);
  border-radius: 16px;
  background:
    radial-gradient(circle at 1px 1px, #dde5e0 1px, transparent 0) 0 0 / 22px 22px,
    linear-gradient(180deg, #fbfdfc 0%, #f6f9f7 100%);
  box-shadow: var(--shadow-sm);
  animation: graph-rise 0.35s ease-out both;
}

.graph-canvas {
  display: block;
  width: 100%;
  height: 100%;
  outline: none;
  cursor: grab;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  -webkit-tap-highlight-color: transparent;
}

.graph-canvas:active {
  cursor: grabbing;
}

/* ---------- 画布上的浮层 ---------- */

.graph-stats {
  position: absolute;
  top: 14px;
  left: 14px;
  z-index: 3;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 30px;
  padding: 0 11px;
  border: 1px solid rgba(229, 231, 227, 0.9);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.88);
  color: var(--graph-muted);
  font-size: 11.5px;
  font-weight: 500;
  pointer-events: none;
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.graph-stats-sep {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: #b9c1bb;
}

.graph-controls {
  position: absolute;
  top: 14px;
  right: 14px;
  z-index: 4;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 4px;
  border: 1px solid var(--graph-line);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 6px 20px -16px rgba(35, 40, 36, 0.35);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.graph-control-btn {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--graph-muted);
  transition: background 0.15s ease, color 0.15s ease;
}

.graph-control-btn:hover {
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-control-btn svg {
  width: 17px;
  height: 17px;
}

.graph-control-divider {
  width: 18px;
  height: 1px;
  margin: 1px 0;
  background: var(--graph-line);
}

.graph-hint {
  position: absolute;
  bottom: 14px;
  left: 14px;
  z-index: 3;
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  margin: 0;
  padding: 6px 10px;
  border: 1px solid rgba(229, 231, 227, 0.86);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.86);
  color: var(--graph-muted);
  font-size: 11px;
  line-height: 1.4;
  pointer-events: none;
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.graph-hint-zoom {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.graph-hint-sep {
  color: #b3bbb5;
}

/* ---------- 图谱节点与边 ---------- */

.graph-edge {
  stroke: #c9d3cc;
  stroke-width: 1.4;
  stroke-linecap: round;
  transition: stroke 0.18s ease, opacity 0.18s ease;
}

.graph-edge.active {
  stroke: #7fa997;
  stroke-width: 2.1;
}

.graph-edge.dimmed {
  opacity: 0.36;
}

.graph-node {
  cursor: grab;
  outline: none;
  transition: opacity 0.18s ease;
  -webkit-tap-highlight-color: transparent;
}

.graph-node:active {
  cursor: grabbing;
}

.graph-node.dimmed {
  opacity: 0.3;
}

.graph-node.dimmed:hover {
  opacity: 0.82;
}

.graph-node-halo {
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.18s ease;
}

.graph-node.selected .graph-node-halo {
  opacity: 0.2;
}

.graph-node-dot {
  stroke: #ffffff;
  stroke-width: 2;
  transition: stroke 0.15s ease, stroke-width 0.15s ease;
}

.graph-node:hover .graph-node-dot {
  stroke: var(--graph-accent);
  stroke-width: 2.6;
}

.graph-node.selected .graph-node-dot {
  stroke: var(--graph-ink);
  stroke-width: 2.8;
}

.graph-node:focus-visible .graph-node-dot {
  stroke: var(--graph-accent);
  stroke-width: 3.2;
}

.graph-node-value {
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: -0.01em;
  pointer-events: none;
  user-select: none;
  -webkit-user-select: none;
}

.graph-node-label {
  fill: var(--graph-ink-soft);
  stroke: rgba(248, 251, 249, 0.96);
  stroke-width: 4px;
  paint-order: stroke;
  stroke-linejoin: round;
  font-size: 14.5px;
  font-weight: 500;
  pointer-events: none;
  user-select: none;
  -webkit-user-select: none;
}

.graph-node.selected .graph-node-label {
  fill: var(--graph-ink);
  font-weight: 700;
}

.graph-node.neighbor .graph-node-label {
  font-weight: 600;
}

/* ---------- 加载 / 错误 / 空状态 ---------- */

.graph-state {
  position: absolute;
  inset: 0;
  z-index: 5;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 26px;
  text-align: center;
}

.graph-state--error {
  gap: 14px;
}

.graph-state--error > :first-child {
  width: min(100%, 380px);
}

.graph-spinner {
  width: 28px;
  height: 28px;
  margin-bottom: 4px;
  border: 2.5px solid #dbe6df;
  border-top-color: var(--graph-accent);
  border-radius: 50%;
  animation: graph-spin 0.8s linear infinite;
}

.graph-state-title {
  margin: 0;
  color: var(--graph-ink);
  font-size: 15px;
  font-weight: 600;
  line-height: 1.4;
}

.graph-state-text {
  max-width: 390px;
  margin: 0;
  color: var(--graph-muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.graph-empty-icon {
  display: grid;
  place-items: center;
  width: 86px;
  height: 72px;
  margin-bottom: 4px;
  border: 1px solid #dbe7df;
  border-radius: 20px;
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-empty-icon svg {
  width: 64px;
  height: 48px;
}

.graph-retry {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 34px;
  padding: 0 16px;
  border: 1px solid #c6dbcf;
  border-radius: 9px;
  background: #fff;
  color: var(--graph-accent-strong);
  font: inherit;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.graph-retry:hover {
  border-color: var(--graph-accent);
  background: var(--graph-accent-soft);
}

/* ---------- 右侧详情 ---------- */

.graph-detail {
  display: flex;
  flex: none;
  flex-direction: column;
  width: 336px;
  min-height: 0;
  overflow: hidden;
  border: 1px solid var(--graph-line);
  border-radius: 16px;
  background: #fff;
  box-shadow: var(--shadow-sm);
  animation: graph-rise 0.35s ease-out both;
}

.graph-detail-header {
  display: flex;
  align-items: flex-start;
  flex: none;
  gap: 8px;
  padding: 16px 14px 13px 16px;
  border-bottom: 1px solid var(--graph-line);
}

.graph-detail-heading {
  flex: 1;
  min-width: 0;
}

.graph-detail-eyebrow {
  display: block;
  margin-bottom: 4px;
  color: var(--graph-muted-soft);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
}

.graph-detail-name {
  margin: 0;
  color: var(--graph-ink);
  font-size: 18px;
  font-weight: 650;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.graph-detail-back {
  display: none;
  align-items: center;
  flex: none;
  gap: 2px;
  height: 30px;
  padding: 0 8px 0 5px;
  border: 1px solid var(--graph-line);
  border-radius: 8px;
  background: #fff;
  color: var(--graph-ink-soft);
  font: inherit;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.graph-detail-back svg {
  width: 15px;
  height: 15px;
}

.graph-detail-back:hover {
  border-color: var(--graph-accent);
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-detail-close {
  display: grid;
  place-items: center;
  flex: none;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--graph-muted);
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.graph-detail-close:hover {
  border-color: var(--graph-line);
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-detail-close svg {
  width: 16px;
  height: 16px;
}

.graph-detail-scroll {
  flex: 1;
  min-height: 0;
  padding: 14px 16px 18px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: #d8ddd8 transparent;
}

.graph-detail-scroll::-webkit-scrollbar {
  width: 7px;
}

.graph-detail-scroll::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background: #d8ddd8;
  background-clip: content-box;
}

.graph-mastery {
  padding: 13px 13px 12px;
  border: 1px solid var(--graph-line);
  border-radius: 12px;
  background: linear-gradient(180deg, #fcfdfc 0%, #f7faf8 100%);
}

.graph-mastery-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 9px;
}

.graph-mastery-label {
  color: var(--graph-muted);
  font-size: 11.5px;
  font-weight: 500;
}

.graph-mastery-value {
  color: var(--graph-ink);
  font-size: 17px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.02em;
}

.graph-mastery-track {
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: #e9eeea;
}

.graph-mastery-fill {
  display: block;
  height: 100%;
  min-width: 0;
  border-radius: inherit;
  transition: width 0.35s ease;
}

.graph-mastery-desc {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 3px 6px;
  margin: 10px 0 0;
  color: var(--graph-muted);
  font-size: 11.5px;
  line-height: 1.5;
}

.graph-mastery-desc strong {
  color: var(--graph-ink-soft);
  font-weight: 600;
}

.graph-mastery-dot {
  flex: none;
  width: 7px;
  height: 7px;
  margin-top: 5px;
  border-radius: 50%;
  background: var(--level-color);
}

.graph-neighbors {
  margin-top: 17px;
}

.graph-section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  color: var(--graph-ink);
  font-size: 12.5px;
  font-weight: 650;
  line-height: 1.4;
}

.graph-section-count {
  display: inline-grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #eff3f0;
  color: var(--graph-muted);
  font-size: 10.5px;
  font-weight: 600;
}

.graph-neighbor-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 9px;
}

.graph-neighbor-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  min-height: 28px;
  padding: 4px 9px;
  border: 1px solid var(--graph-line);
  border-radius: 8px;
  background: #fff;
  color: var(--graph-ink-soft);
  font: inherit;
  font-size: 11.5px;
  line-height: 1.35;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}

.graph-neighbor-chip:hover {
  border-color: #bcd6c8;
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-neighbor-dot {
  flex: none;
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.graph-mistakes {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--graph-line);
}

.graph-mistakes-sub {
  margin: 6px 0 11px;
  color: var(--graph-muted);
  font-size: 11.5px;
  line-height: 1.55;
}

.graph-mistake-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.graph-mistake {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 11px;
  border: 1px solid #f0dcd7;
  border-radius: 11px;
  background: #fdf7f5;
}

.graph-mistake-index {
  display: grid;
  place-items: center;
  flex: none;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #f7e3de;
  color: #a85545;
  font-size: 10.5px;
  font-weight: 650;
  line-height: 1;
}

.graph-mistake-text {
  min-width: 0;
  margin: 0;
  color: var(--graph-ink-soft);
  font-size: 12.5px;
  line-height: 1.55;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.graph-related {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--graph-line);
}

.graph-related-sub {
  margin: 6px 0 11px;
  color: var(--graph-muted);
  font-size: 11.5px;
  line-height: 1.55;
}

.graph-conversation-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.graph-conversation {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  min-height: 46px;
  padding: 9px 10px;
  border: 1px solid var(--graph-line);
  border-radius: 11px;
  background: #fff;
  color: var(--graph-ink-soft);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, transform 0.15s ease;
}

.graph-conversation:hover {
  border-color: #bcd6c8;
  background: var(--graph-accent-soft);
  transform: translateY(-1px);
}

.graph-conversation-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: #f0f5f2;
  color: var(--graph-accent);
}

.graph-conversation-icon svg {
  width: 15px;
  height: 15px;
}

.graph-conversation-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: var(--graph-ink-soft);
  font-size: 12.5px;
  font-weight: 500;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.graph-conversation-arrow {
  flex: none;
  width: 14px;
  height: 14px;
  color: #a1aaa4;
  transition: color 0.15s ease;
}

.graph-conversation:hover .graph-conversation-arrow {
  color: var(--graph-accent);
}

.graph-conversation-skeleton {
  display: flex;
  align-items: center;
  gap: 9px;
  height: 46px;
  padding: 9px 10px;
  border: 1px solid var(--graph-line);
  border-radius: 11px;
}

.graph-conversation-skeleton-icon,
.graph-conversation-skeleton-line {
  background: linear-gradient(90deg, #f1f4f1 25%, #f8faf8 37%, #f1f4f1 63%);
  background-size: 400% 100%;
  animation: graph-skeleton 1.2s ease infinite;
}

.graph-conversation-skeleton-icon {
  flex: none;
  width: 28px;
  height: 28px;
  border-radius: 8px;
}

.graph-conversation-skeleton-line {
  width: 68%;
  height: 10px;
  border-radius: 999px;
}

.graph-related-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 12px 8px 6px;
  color: var(--graph-muted);
  text-align: center;
}

.graph-related-state > :first-child {
  width: 100%;
}

.graph-related-state strong {
  color: var(--graph-ink-soft);
  font-size: 12px;
  font-weight: 600;
}

.graph-related-state p {
  max-width: 230px;
  margin: 0;
  font-size: 11.5px;
  line-height: 1.55;
}

.graph-related-empty-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  margin-bottom: 2px;
  border-radius: 10px;
  background: #f2f6f3;
  color: #8ba095;
}

.graph-related-empty-icon svg {
  width: 18px;
  height: 18px;
}

/* ---------- 未选中时的引导 ---------- */

.graph-detail-empty {
  display: flex;
  flex: 1;
  flex-direction: column;
  justify-content: center;
  padding: 28px 26px;
}

.graph-detail-empty-icon {
  display: grid;
  place-items: center;
  width: 68px;
  height: 60px;
  margin-bottom: 15px;
  border: 1px solid #dbe7df;
  border-radius: 18px;
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-detail-empty-icon svg {
  width: 50px;
  height: 40px;
}

.graph-detail-empty h2 {
  margin: 0 0 6px;
  color: var(--graph-ink);
  font-size: 17px;
  font-weight: 650;
  line-height: 1.4;
}

.graph-detail-empty p {
  margin: 0;
  color: var(--graph-muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.graph-detail-tips {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 22px 0 0;
  padding: 15px 0 0;
  border-top: 1px solid var(--graph-line);
  list-style: none;
}

.graph-detail-tips li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  color: var(--graph-muted);
  font-size: 12px;
  line-height: 1.5;
}

.graph-tip-index {
  display: inline-grid;
  place-items: center;
  flex: none;
  width: 19px;
  height: 19px;
  margin-top: -1px;
  border: 1px solid #d4e3da;
  border-radius: 50%;
  background: #f3f8f5;
  color: var(--graph-accent-strong);
  font-size: 10.5px;
  font-weight: 700;
}

/* ---------- 动画 ---------- */

@keyframes graph-page-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes graph-rise {
  from {
    opacity: 0;
    translate: 0 8px;
  }

  to {
    opacity: 1;
    translate: 0 0;
  }
}

@keyframes graph-spin {
  to {
    transform: rotate(360deg);
  }
}

@keyframes graph-skeleton {
  from {
    background-position: 100% 50%;
  }

  to {
    background-position: 0 50%;
  }
}

/* ---------- 响应式 ---------- */

@media (max-width: 1100px) {
  .graph-detail {
    width: 310px;
  }

  .graph-toolbar {
    align-items: flex-start;
    flex-direction: column;
    gap: 8px;
  }

  .graph-legend {
    justify-content: flex-start;
    max-width: none;
  }
}

@media (max-width: 900px) {
  .graph-nav {
    height: 52px;
  }

  .graph-main {
    padding-top: 12px;
    padding-bottom: 12px;
  }

  .graph-detail {
    display: none;
  }

  .graph-body.has-selection .graph-stage {
    display: none;
  }

  .graph-body.has-selection .graph-detail {
    display: flex;
    width: 100%;
  }

  .graph-detail-back {
    display: inline-flex;
  }

  .graph-hint-zoom {
    display: none;
  }

  .graph-node-label {
    font-size: 16px;
  }

  .graph-node-value {
    font-size: 13.5px;
  }

  .graph-detail-empty {
    display: none;
  }
}

@media (max-width: 520px) {
  .graph-nav {
    gap: 8px;
    padding: 0 12px;
  }

  .graph-brand-copy {
    font-size: 13.5px;
  }

  .graph-brand-mark {
    width: 28px;
    height: 28px;
  }

  .graph-brand-mark svg {
    width: 16px;
    height: 16px;
  }

  .graph-nav-divider,
  .graph-nav-label {
    display: none;
  }

  .graph-main {
    padding: 11px 10px;
  }

  .graph-title {
    margin-bottom: 2px;
    font-size: 19px;
  }

  .graph-subtitle {
    font-size: 11.5px;
    line-height: 1.5;
  }

  .graph-legend {
    gap: 4px 10px;
  }

  .graph-legend-item {
    font-size: 11px;
  }

  .graph-subjects {
    margin-bottom: 8px;
    padding-bottom: 8px;
  }

  .graph-subject-btn {
    height: 29px;
    padding: 0 10px;
    font-size: 11.5px;
  }

  .graph-stage,
  .graph-detail {
    border-radius: 14px;
  }

  .graph-stats {
    top: 10px;
    left: 10px;
    height: 28px;
    padding: 0 9px;
    font-size: 10.5px;
  }

  .graph-controls {
    top: 10px;
    right: 10px;
    padding: 3px;
  }

  .graph-control-btn {
    width: 28px;
    height: 28px;
  }

  .graph-hint {
    bottom: 10px;
    left: 10px;
    gap: 4px;
    max-width: calc(100% - 20px);
    padding: 5px 8px;
    font-size: 10px;
    border-radius: 10px;
  }

  .graph-detail-header {
    padding: 12px 10px 10px 12px;
  }

  .graph-detail-name {
    font-size: 16.5px;
  }

  .graph-detail-scroll {
    padding: 12px 12px 16px;
  }

  .graph-detail-empty {
    padding: 22px 16px;
  }

  .graph-empty-icon {
    width: 76px;
    height: 64px;
  }

  .graph-empty-icon svg {
    width: 56px;
    height: 42px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .graph-page,
  .graph-stage,
  .graph-detail,
  .graph-spinner,
  .graph-conversation-skeleton-icon,
  .graph-conversation-skeleton-line {
    animation: none;
  }

  .graph-conversation,
  .graph-mastery-fill,
  .graph-edge,
  .graph-node,
  .graph-node-dot,
  .graph-node-halo {
    transition: none;
  }

  .graph-conversation:hover {
    transform: none;
  }
}
</style>
