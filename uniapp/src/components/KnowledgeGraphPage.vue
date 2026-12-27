<!--
  知识点图谱页（H5 / 微信小程序 / App 通用）
  - 数据来自 GET /knowledge-points/graph?student_id=&subject=
  - 用 view 节点 + CSS 边绘制无向图，兼容不支持内联 SVG 的小程序
  - 节点颜色表示掌握程度；支持拖动节点、拖动空白处平移、缩放
  - 点击节点后通过 GET /conversations/?student_id=&knowledge_point= 查看相关对话
  - 同时通过 GET /mistakes/?student_id=&point_id= 展示这个知识点之前记录的错误
  - 登录后的首页；右上角「新对话」进入新的对话流程
-->

<script setup>
import { computed, getCurrentInstance, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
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
const instance = getCurrentInstance()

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

      const deltaX = target.x - source.x
      const deltaY = target.y - source.y
      const length = Math.hypot(deltaX, deltaY)
      const active = Boolean(
        selectedPointId.value
        && (edge.source === selectedPointId.value || edge.target === selectedPointId.value),
      )
      return {
        key: edge.key,
        active,
        style: {
          left: `${(source.x + target.x) / 2}px`,
          top: `${(source.y + target.y) / 2}px`,
          width: `${length}px`,
          transform: `translate(-50%, -50%) rotate(${Math.atan2(deltaY, deltaX) * (180 / Math.PI)}deg)`,
        },
      }
    })
    .filter(Boolean),
)

// 画布视图参数。绘制出来的图仍用 960×650 的世界坐标，viewBox 逻辑与 Web 端一致。
const stageWidth = ref(GRAPH_WIDTH)
const stageHeight = ref(GRAPH_HEIGHT)
const stageLeft = ref(0)
const stageTop = ref(0)
const viewWidth = ref(GRAPH_WIDTH)
const viewHeight = ref(GRAPH_HEIGHT)
const compactView = ref(false)
const panX = ref(0)
const panY = ref(0)
const zoom = ref(1)
let stageReady = false

const dataScale = computed(() => stageWidth.value / viewWidth.value)
const effectiveScale = computed(() => zoom.value * dataScale.value)
const viewportStyle = computed(() => ({
  transform:
    `translate(${panX.value * dataScale.value}px, ${panY.value * dataScale.value}px) `
    + `scale(${effectiveScale.value})`,
}))

let drag = null
let lastTouchAt = 0

function nodeLevel(point) {
  return masteryLevel(point.mastery)
}

function nodeBadge(point) {
  return point.mastery === null ? '?' : `${masteryPercent(point.mastery)}%`
}

function nodeDiameter(point) {
  return nodeRadius(point.degree) * 2
}

function nodeStyle(point) {
  const radius = nodeRadius(point.degree)
  return {
    left: `${point.x - radius}px`,
    top: `${point.y - radius}px`,
    width: `${radius * 2}px`,
  }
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
    const query = `student_id=${encodeURIComponent(String(props.studentId ?? ''))}`
      + `&subject=${encodeURIComponent(subject)}`
    const res = await fetchApi(`${baseUrl}/knowledge-points/graph?${query}`, {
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
  // 手机上取消选中后图谱区域会重新出现，重新测量一次尺寸（桌面端尺寸不变时不会触发重排）
  nextTick(() => {
    refreshStageSize()
  })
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
    const query = `student_id=${encodeURIComponent(String(props.studentId ?? ''))}`
      + `&knowledge_point=${encodeURIComponent(String(point.id))}`
    const res = await fetchApi(`${baseUrl}/conversations/?${query}`, {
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
    const query = `student_id=${encodeURIComponent(String(props.studentId ?? ''))}`
      + `&point_id=${encodeURIComponent(String(point.id))}`
    const res = await fetchApi(`${baseUrl}/mistakes/?${query}`, {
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

// ---------- 画布尺寸与视图 ----------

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

function refreshStageSize(forceFit = false) {
  if (!instance?.proxy) return
  uni.createSelectorQuery().in(instance.proxy).select('.graph-stage').boundingClientRect((rect) => {
    if (!rect || rect.width < 40 || rect.height < 40) return

    const aspect = rect.width / rect.height
    const baseAspect = GRAPH_WIDTH / GRAPH_HEIGHT
    const nextWidth = aspect >= baseAspect ? GRAPH_HEIGHT * aspect : GRAPH_WIDTH
    const nextHeight = aspect >= baseAspect ? GRAPH_HEIGHT : GRAPH_WIDTH / aspect
    const changed = !stageReady
      || Math.abs(rect.width - stageWidth.value) > 0.5
      || Math.abs(rect.height - stageHeight.value) > 0.5
      || Math.abs(nextWidth - viewWidth.value) > 0.5
      || Math.abs(nextHeight - viewHeight.value) > 0.5

    stageLeft.value = rect.left
    stageTop.value = rect.top
    stageWidth.value = rect.width
    stageHeight.value = rect.height
    viewWidth.value = nextWidth
    viewHeight.value = nextHeight
    compactView.value = rect.width < 620
    stageReady = true

    if (changed || forceFit) fitView({ ensureReadable: true })
  }).exec()
}

function zoomAround(factor, viewPoint) {
  const previous = zoom.value
  const next = clamp(previous * factor, MIN_ZOOM, MAX_ZOOM)
  if (next === previous || !viewPoint) return

  const worldX = (viewPoint.x - panX.value) / previous
  const worldY = (viewPoint.y - panY.value) / previous
  panX.value = viewPoint.x - worldX * next
  panY.value = viewPoint.y - worldY * next
  zoom.value = next
}

function zoomByStep(factor) {
  zoomAround(factor, { x: viewWidth.value / 2, y: viewHeight.value / 2 })
}

function toViewPoint(clientX, clientY) {
  const scale = dataScale.value || 1
  return {
    x: (clientX - stageLeft.value) / scale,
    y: (clientY - stageTop.value) / scale,
  }
}

// ---------- 拖动（触摸与鼠标） ----------

function touchInfo(event) {
  const touch = event.touches?.[0] || event.changedTouches?.[0]
  if (!touch) return null
  return { clientX: touch.clientX, clientY: touch.clientY }
}

function ignoreMouse() {
  return Date.now() - lastTouchAt < 600
}

function beginPan(info) {
  drag = {
    kind: 'pan',
    startClientX: info.clientX,
    startClientY: info.clientY,
    startPanX: panX.value,
    startPanY: panY.value,
    moved: false,
  }
}

function beginNodeDrag(point, info) {
  drag = {
    kind: 'node',
    point,
    startClientX: info.clientX,
    startClientY: info.clientY,
    startPointX: point.x,
    startPointY: point.y,
    moved: false,
  }
}

function onStageTouchStart(event) {
  if (event.touches?.length > 1) return
  const info = touchInfo(event)
  if (!info) return
  lastTouchAt = Date.now()
  beginPan(info)
}

function onNodeTouchStart(event, point) {
  if (event.touches?.length > 1) return
  const info = touchInfo(event)
  if (!info) return
  lastTouchAt = Date.now()
  beginNodeDrag(point, info)
}

function onStageMouseDown(event) {
  if (ignoreMouse() || (event.button ?? 0) !== 0) return
  beginPan(event)
}

function onNodeMouseDown(event, point) {
  if (ignoreMouse() || (event.button ?? 0) !== 0) return
  beginNodeDrag(point, event)
}

function moveDrag(info) {
  if (!drag || !info) return

  if (!drag.moved && Math.hypot(info.clientX - drag.startClientX, info.clientY - drag.startClientY) > 4) {
    drag.moved = true
  }

  if (drag.kind === 'pan') {
    panX.value = drag.startPanX + (info.clientX - drag.startClientX) / (dataScale.value || 1)
    panY.value = drag.startPanY + (info.clientY - drag.startClientY) / (dataScale.value || 1)
    return
  }

  if (!drag.moved) return
  const scale = effectiveScale.value || 1
  drag.point.x = clamp(
    drag.startPointX + (info.clientX - drag.startClientX) / scale,
    nodeRadius(drag.point.degree) + 10,
    GRAPH_WIDTH - nodeRadius(drag.point.degree) - 10,
  )
  drag.point.y = clamp(
    drag.startPointY + (info.clientY - drag.startClientY) / scale,
    nodeRadius(drag.point.degree) + 10,
    GRAPH_HEIGHT - nodeRadius(drag.point.degree) - 34,
  )
}

function onStageTouchMove(event) {
  moveDrag(touchInfo(event))
}

function onStageMouseMove(event) {
  if (ignoreMouse()) return
  moveDrag(event)
}

function finishDrag(selectOnTap = true) {
  if (!drag) return
  const finished = drag
  drag = null

  if (!selectOnTap) return
  if (finished.kind === 'node' && !finished.moved) {
    selectPoint(finished.point)
  } else if (finished.kind === 'pan' && !finished.moved && hasSelection.value) {
    clearSelection()
  }
}

function onStageTouchEnd() {
  finishDrag(true)
}

function onStageTouchCancel() {
  finishDrag(false)
}

function onStageMouseEnd() {
  if (ignoreMouse()) return
  finishDrag(true)
}

function onWheel(event) {
  if (typeof event.deltaY !== 'number') return
  const delta = event.deltaMode === 1 ? event.deltaY * 0.03 : event.deltaY * 0.0015
  zoomAround(Math.exp(-delta), toViewPoint(event.clientX, event.clientY))
}

function onToggleDrawer() {
  emit('toggleDrawer')
  // 桌面端抽屉开合会改变画布宽度，等过渡结束后重新测量
  setTimeout(() => {
    refreshStageSize()
  }, 320)
}

let resizeTimer = null
function onWindowResize() {
  clearTimeout(resizeTimer)
  resizeTimer = setTimeout(() => {
    refreshStageSize(true)
  }, 80)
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

onMounted(() => {
  loadAllSubjects()
  nextTick(() => {
    refreshStageSize()
  })
  setTimeout(() => {
    refreshStageSize()
  }, 100)
  if (typeof uni.onWindowResize === 'function') {
    uni.onWindowResize(onWindowResize)
  }
})

onBeforeUnmount(() => {
  conversationSeq += 1
  drag = null
  clearTimeout(resizeTimer)
  if (typeof uni.offWindowResize === 'function') {
    uni.offWindowResize(onWindowResize)
  }
})
</script>

<template>
  <div class="graph-page">
    <header class="graph-nav">
      <button class="graph-nav-icon" type="button" aria-label="切换对话列表" @click="onToggleDrawer">
        <AppIcon name="icon-546d8cde20" aria-hidden="true" />
      </button>

      <span class="graph-brand-mark" aria-hidden="true">
        <AppIcon name="icon-78b315311b" />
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
        <section class="graph-stage" :aria-label="`${activeSubject}知识点图谱`"
          :aria-busy="activeState.status === 'loading'" @touchstart="onStageTouchStart"
          @touchmove.stop.prevent="onStageTouchMove" @touchend="onStageTouchEnd"
          @touchcancel="onStageTouchCancel" @mousedown="onStageMouseDown" @mousemove="onStageMouseMove"
          @mouseup="onStageMouseEnd" @mouseleave="onStageMouseEnd" @wheel.prevent="onWheel">
          <div v-if="activeState.status === 'idle' || activeState.status === 'loading'" class="graph-state"
            role="status">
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
              <AppIcon name="icon-graph-network" />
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

            <div class="graph-controls" role="group" aria-label="画布缩放" @touchstart.stop @mousedown.stop>
              <button type="button" class="graph-control-btn" aria-label="放大" title="放大"
                @click="zoomByStep(1.18)">
                <AppIcon name="icon-zoom-in" aria-hidden="true" />
              </button>
              <button type="button" class="graph-control-btn" aria-label="缩小" title="缩小"
                @click="zoomByStep(1 / 1.18)">
                <AppIcon name="icon-zoom-out" aria-hidden="true" />
              </button>
              <span class="graph-control-divider" aria-hidden="true"></span>
              <button type="button" class="graph-control-btn" aria-label="适应画布" title="适应画布"
                @click="fitView()">
                <AppIcon name="icon-fit-view" aria-hidden="true" />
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

            <div class="graph-viewport" :style="viewportStyle">
              <div class="graph-edges" aria-hidden="true">
                <div v-for="edge in renderedEdges" :key="edge.key" class="graph-edge"
                  :class="{ active: edge.active, dimmed: hasSelection && !edge.active }" :style="edge.style"></div>
              </div>

              <div v-for="point in activePoints" :key="point.key" class="graph-node" :class="nodeClasses(point)"
                role="button" tabindex="0" :aria-label="`${point.name}，${nodeLevel(point).label}`"
                :aria-pressed="point.key === selectedPointId" :style="nodeStyle(point)"
                @touchstart.stop.prevent="onNodeTouchStart($event, point)"
                @mousedown.stop.prevent="onNodeMouseDown($event, point)">
                <div class="graph-node-dot" :style="{
                  width: `${nodeDiameter(point)}px`,
                  height: `${nodeDiameter(point)}px`,
                  background: nodeLevel(point).color,
                  color: nodeLevel(point).textColor,
                }">
                  <span class="graph-node-value">{{ nodeBadge(point) }}</span>
                </div>
                <span class="graph-node-label">{{ shortName(point.name) }}</span>
              </div>
            </div>
          </template>
        </section>

        <aside class="graph-detail" aria-label="知识点详情">
          <template v-if="selectedPoint">
            <header class="graph-detail-header">
              <button class="graph-detail-back" type="button" @click="clearSelection">
                <AppIcon name="icon-5ae68ab5eb" aria-hidden="true" />
                <span>返回图谱</span>
              </button>
              <div class="graph-detail-heading">
                <span class="graph-detail-eyebrow">知识点 · {{ activeSubject }}</span>
                <h2 class="graph-detail-name">{{ selectedPoint.name }}</h2>
              </div>
              <button class="graph-detail-close" type="button" aria-label="取消选中知识点" title="取消选中"
                @click="clearSelection">
                <AppIcon name="icon-7954ed40e8" aria-hidden="true" />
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
                  <span class="graph-mastery-fill"
                    :style="{ width: `${selectedPercent}%`, background: selectedLevel.color }"></span>
                </div>
                <p class="graph-mastery-desc">
                  <span class="graph-mastery-dot" aria-hidden="true"></span>
                  <span class="graph-mastery-desc-strong">{{ selectedLevel.label }}</span>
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
                    <AppIcon name="icon-efacabf094" />
                  </span>
                  <span class="graph-related-state-title">暂时没有出错记录</span>
                  <p>AI 导师发现你出错后，会把错误记录在这里。</p>
                </div>

                <div v-else class="graph-mistake-list">
                  <div v-for="(mistake, index) in mistakes" :key="mistake.id" class="graph-mistake">
                    <span class="graph-mistake-index" aria-hidden="true">{{ index + 1 }}</span>
                    <p class="graph-mistake-text">{{ mistake.description }}</p>
                  </div>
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
                    <AppIcon name="icon-178aa277c6" />
                  </span>
                  <span class="graph-related-state-title">还没有相关对话</span>
                  <p>和 AI 导师讨论这个知识点后，相关对话会出现在这里。</p>
                </div>

                <div v-else class="graph-conversation-list">
                  <button v-for="conversation in relatedConversations" :key="conversation.id" type="button"
                    class="graph-conversation" :title="`打开对话：${conversation.title}`"
                    @click="openConversation(conversation)">
                    <span class="graph-conversation-icon" aria-hidden="true">
                      <AppIcon name="icon-178aa277c6" />
                    </span>
                    <span class="graph-conversation-title">{{ conversation.title }}</span>
                    <AppIcon name="icon-4788aaeda0" class="graph-conversation-arrow" aria-hidden="true" />
                  </button>
                </div>
              </section>
            </div>
          </template>

          <div v-else class="graph-detail-empty">
            <span class="graph-detail-empty-icon" aria-hidden="true">
              <AppIcon name="icon-graph-network" />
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
        <AppIcon name="icon-ce90d1cafc" aria-hidden="true" />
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
}

.graph-nav-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: var(--graph-muted);
}

.graph-nav-icon .app-icon {
  width: 21px;
  height: 21px;
}

.graph-brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 30px;
  height: 30px;
  border: 1px solid #d3e4da;
  border-radius: 8px;
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-brand-mark .app-icon {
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
  margin: 12px 0 0;
  padding: 0 16px;
  border: 1px solid var(--graph-accent);
  border-radius: 12px;
  background: var(--graph-accent);
  color: #fff;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  line-height: 1;
  cursor: pointer;
}

.graph-new-chat-bottom .app-icon {
  width: 18px;
  height: 18px;
}

/* ---------- 页面主体 ---------- */

.graph-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  width: 100%;
  min-height: 0;
  padding: 14px clamp(12px, 2vw, 24px) 14px;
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
  font-size: 22px;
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
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--graph-line);
}

.graph-subject-btn {
  display: inline-flex;
  align-items: center;
  flex: none;
  gap: 5px;
  height: 30px;
  margin: 0;
  padding: 0 11px;
  border: 1px solid var(--graph-line);
  border-radius: 999px;
  background: #fff;
  color: var(--graph-ink-soft);
  font: inherit;
  font-size: 12px;
  font-weight: 500;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
}

.graph-subject-btn.active {
  border-color: var(--graph-accent);
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
  font-weight: 600;
}

.graph-subject-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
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
  color: #b4453b;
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
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  -webkit-tap-highlight-color: transparent;
  animation: graph-rise 0.35s ease-out both;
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
  background: rgba(255, 255, 255, 0.9);
  color: var(--graph-muted);
  font-size: 11.5px;
  font-weight: 500;
  pointer-events: none;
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
  background: rgba(255, 255, 255, 0.94);
  box-shadow: 0 6px 20px -16px rgba(35, 40, 36, 0.35);
}

.graph-control-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--graph-muted);
  line-height: 1;
}

.graph-control-btn .app-icon {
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
  background: rgba(255, 255, 255, 0.9);
  color: var(--graph-muted);
  font-size: 11px;
  line-height: 1.4;
  pointer-events: none;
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

.graph-viewport {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 1;
  width: 100%;
  height: 100%;
  transform-origin: 0 0;
  will-change: transform;
}

.graph-edges {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.graph-edge {
  position: absolute;
  height: 1.5px;
  border-radius: 999px;
  background: #c9d3cc;
  transform-origin: center center;
  transition: background 0.18s ease, opacity 0.18s ease;
}

.graph-edge.active {
  height: 2.1px;
  background: #7fa997;
}

.graph-edge.dimmed {
  opacity: 0.36;
}

.graph-node {
  position: absolute;
  display: flex;
  flex-direction: column;
  align-items: center;
  cursor: grab;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  -webkit-tap-highlight-color: transparent;
  transition: opacity 0.18s ease;
}

.graph-node.dimmed {
  opacity: 0.3;
}

.graph-node-dot {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  border: 2px solid #fff;
  border-radius: 50%;
  box-shadow: 0 2px 6px rgba(35, 40, 36, 0.12);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.graph-node.selected .graph-node-dot {
  border-color: var(--graph-ink);
  box-shadow: 0 0 0 6px rgba(47, 107, 87, 0.18);
}

.graph-node-value {
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.01em;
  pointer-events: none;
}

.graph-node-label {
  flex: none;
  margin-top: 7px;
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(248, 251, 249, 0.88);
  color: var(--graph-ink-soft);
  font-size: 14.5px;
  font-weight: 500;
  line-height: 1.35;
  text-align: center;
  white-space: nowrap;
}

.graph-node.selected .graph-node-label {
  color: var(--graph-ink);
  font-weight: 700;
}

.graph-node.neighbor .graph-node-label {
  font-weight: 600;
}

/* ---------- 加载 / 错误 / 空状态 ---------- */

.graph-state {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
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
  display: flex;
  align-items: center;
  justify-content: center;
  width: 82px;
  height: 66px;
  margin-bottom: 4px;
  border: 1px solid #dbe7df;
  border-radius: 20px;
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-empty-icon .app-icon {
  width: 38px;
  height: 38px;
}

.graph-retry {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 34px;
  margin: 0;
  padding: 0 16px;
  border: 1px solid #c6dbcf;
  border-radius: 9px;
  background: #fff;
  color: var(--graph-accent-strong);
  font: inherit;
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1;
  cursor: pointer;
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
  justify-content: center;
  gap: 2px;
  height: 30px;
  margin: 0;
  padding: 0 8px 0 5px;
  border: 1px solid var(--graph-line);
  border-radius: 8px;
  background: #fff;
  color: var(--graph-ink-soft);
  font: inherit;
  font-size: 12px;
  font-weight: 500;
  line-height: 1;
  cursor: pointer;
}

.graph-detail-back .app-icon {
  width: 15px;
  height: 15px;
}

.graph-detail-close {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 28px;
  height: 28px;
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--graph-muted);
  line-height: 1;
}

.graph-detail-close .app-icon {
  width: 16px;
  height: 16px;
}

.graph-detail-scroll {
  flex: 1;
  min-height: 0;
  padding: 14px 16px 18px;
  overflow-y: auto;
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

.graph-mastery-desc-strong {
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
  display: inline-flex;
  align-items: center;
  justify-content: center;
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
  margin: 0;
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
  display: flex;
  align-items: center;
  justify-content: center;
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
  margin: 0;
  padding: 9px 10px;
  border: 1px solid var(--graph-line);
  border-radius: 11px;
  background: #fff;
  color: var(--graph-ink-soft);
  font: inherit;
  text-align: left;
  line-height: 1.4;
  cursor: pointer;
}

.graph-conversation-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: #f0f5f2;
  color: var(--graph-accent);
}

.graph-conversation-icon .app-icon {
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
  width: 14px !important;
  height: 14px !important;
  color: #a1aaa4;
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

.graph-related-state-title {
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
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  margin-bottom: 2px;
  border-radius: 10px;
  background: #f2f6f3;
  color: #8ba095;
}

.graph-related-empty-icon .app-icon {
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
  display: flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 56px;
  margin-bottom: 15px;
  border: 1px solid #dbe7df;
  border-radius: 18px;
  background: var(--graph-accent-soft);
  color: var(--graph-accent-strong);
}

.graph-detail-empty-icon .app-icon {
  width: 32px;
  height: 32px;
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
  display: flex;
  align-items: center;
  justify-content: center;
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
    transform: translateY(8px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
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

  .graph-brand-mark .app-icon {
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
  .graph-node-dot {
    transition: none;
  }
}
</style>
