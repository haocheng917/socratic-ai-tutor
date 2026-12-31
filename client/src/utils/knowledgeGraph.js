// 知识点图谱的纯数据工具：接口数据归一化、掌握度分档、力导向布局。
// 不依赖 Vue / DOM，方便在 vue 组件和 uni-app 端复用、测试。

// 与后端 tutor 工具允许的学科保持一致
export const SUBJECTS = Object.freeze([
  '语文',
  '数学',
  '英语',
  '物理',
  '化学',
  '生物',
  '历史',
  '地理',
  '政治',
  '其他',
])

// 掌握度分档与后端 update_mastery 的评判标准一致；mastery 为空时单独归为「待评估」
export const MASTERY_LEVELS = Object.freeze([
  Object.freeze({
    key: 'unmastered',
    label: '未掌握',
    description: '尚未建立基本认识',
    color: '#b84a40',
    textColor: '#ffffff',
  }),
  Object.freeze({
    key: 'preliminary',
    label: '初步了解',
    description: '知道部分概念',
    color: '#d98a45',
    textColor: '#2c2117',
  }),
  Object.freeze({
    key: 'basic',
    label: '基本掌握',
    description: '能完成简单应用',
    color: '#c2a03d',
    textColor: '#2a2417',
  }),
  Object.freeze({
    key: 'proficient',
    label: '熟练掌握',
    description: '能解决常见问题',
    color: '#6b9e7f',
    textColor: '#16231c',
  }),
  Object.freeze({
    key: 'mastered',
    label: '深度掌握',
    description: '能灵活迁移应用',
    color: '#2f6b57',
    textColor: '#ffffff',
  }),
])

export const UNKNOWN_MASTERY = Object.freeze({
  key: 'unknown',
  label: '待评估',
  description: '继续和 AI 导师对话后会自动评估',
  color: '#aab2ac',
  textColor: '#1f2a24',
})

// 图谱在世界坐标系里的尺寸。布局和「适应画布」都以它为准。
export const GRAPH_WIDTH = 960
export const GRAPH_HEIGHT = 650
export const MIN_ZOOM = 0.45
export const MAX_ZOOM = 2.4
const FIT_PADDING = 42
const FIT_MAX_ZOOM = 1.12

const LEVEL_STEPS = [
  { max: 0.2, level: MASTERY_LEVELS[0] },
  { max: 0.4, level: MASTERY_LEVELS[1] },
  { max: 0.6, level: MASTERY_LEVELS[2] },
  { max: 0.8, level: MASTERY_LEVELS[3] },
  { max: Infinity, level: MASTERY_LEVELS[4] },
]

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}

function idKey(value) {
  if (value === null || value === undefined || value === '') return null
  return String(value)
}

// 百分数只用于展示，真正的分档仍使用原始 0~1 数值
export function normalizeMastery(value) {
  if (value === null || value === undefined || value === '') return null
  const numeric = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(numeric)) return null
  return clamp(numeric, 0, 1)
}

export function masteryLevel(value) {
  const mastery = normalizeMastery(value)
  if (mastery === null) return UNKNOWN_MASTERY
  return LEVEL_STEPS.find((step) => mastery < step.max).level
}

export function formatMastery(value) {
  const mastery = normalizeMastery(value)
  if (mastery === null) return '待评估'
  return `${Math.round(mastery * 100)}%`
}

export function masteryPercent(value) {
  const mastery = normalizeMastery(value)
  return mastery === null ? 0 : Math.round(mastery * 100)
}

// 节点大小随关联数量略微增大，但限制在一个不抢眼的范围里
export function nodeRadius(degree) {
  const count = Number.isFinite(Number(degree)) ? Math.max(0, Number(degree)) : 0
  return 25 + Math.min(8, count * 1.5)
}

// 图谱接口返回 { points: [{ id, name, mastery }], relations: [{ point_a_id, point_b_id }] }。
// 这里过滤无效数据，并把关系统一成 source/target 的无向边，避免脏数据打断渲染。
export function normalizeGraph(payload) {
  const rawPoints = Array.isArray(payload?.points) ? payload.points : []
  const points = []
  const pointKeys = new Set()
  const degree = new Map()

  rawPoints.forEach((raw) => {
    if (!raw || typeof raw !== 'object') return
    const key = idKey(raw.id)
    if (key === null || pointKeys.has(key)) return

    pointKeys.add(key)
    degree.set(key, 0)
    const name = typeof raw.name === 'string' ? raw.name.trim() : ''
    const masteryDescription = raw.mastery_description ?? raw.masteryDescription
    points.push({
      id: raw.id,
      key,
      name: name || '未命名知识点',
      mastery: normalizeMastery(raw.mastery),
      masteryDescription: typeof masteryDescription === 'string' ? masteryDescription.trim() : '',
      degree: 0,
      x: 0,
      y: 0,
    })
  })

  const rawRelations = Array.isArray(payload?.relations) ? payload.relations : []
  const edges = []
  const edgeKeys = new Set()

  rawRelations.forEach((raw) => {
    if (!raw || typeof raw !== 'object') return
    const a = idKey(raw.point_a_id)
    const b = idKey(raw.point_b_id)
    if (a === null || b === null || a === b) return
    if (!pointKeys.has(a) || !pointKeys.has(b)) return

    // 无向边：A-B 与 B-A 视为同一条
    const [source, target] = a < b ? [a, b] : [b, a]
    const key = `${source}|${target}`
    if (edgeKeys.has(key)) return

    edgeKeys.add(key)
    edges.push({ key, source, target })
    degree.set(source, degree.get(source) + 1)
    degree.set(target, degree.get(target) + 1)
  })

  points.forEach((point) => {
    point.degree = degree.get(point.key) || 0
  })

  return { points, edges }
}

function initialPlacement(points) {
  const count = points.length
  const centerX = GRAPH_WIDTH / 2
  const centerY = GRAPH_HEIGHT / 2
  const spread = Math.min(GRAPH_WIDTH, GRAPH_HEIGHT) * 0.37
  const goldenAngle = Math.PI * (3 - Math.sqrt(5))

  points.forEach((point, index) => {
    const radius = spread * Math.sqrt((index + 0.5) / count)
    const angle = index * goldenAngle
    point.x = centerX + Math.cos(angle) * radius * 1.2
    point.y = centerY + Math.sin(angle) * radius * 0.82
  })
}

// Fruchterman–Reingold 力导向布局的轻量实现。
// 固定初值、无随机数，所以同一份数据每次打开得到同一张图。
export function layoutGraph(points, edges, options = {}) {
  const count = points.length
  if (!count) return

  const centerX = GRAPH_WIDTH / 2
  const centerY = GRAPH_HEIGHT / 2
  // 节点较少时向画布中心收拢，避免稀疏图被撑得太开；节点很多时再逐步放开边界
  const marginScale = clamp(1 - (count - 12) / 48, 0, 1)
  const marginX = 86 + 58 * marginScale
  const marginY = 74 + 46 * marginScale

  if (count === 1) {
    points[0].x = centerX
    points[0].y = centerY
    return
  }

  initialPlacement(points)

  const pointIndex = new Map(points.map((point, index) => [point.key, index]))
  const validEdges = edges
    .map((edge) => ({ a: pointIndex.get(edge.source), b: pointIndex.get(edge.target) }))
    .filter((edge) => edge.a !== undefined && edge.b !== undefined)

  // 找出连通分量：没有边相连的小团块之间只保留很弱的斥力，
  // 让它们靠拢在一起，而不是被推到画布两端
  const parent = Array.from({ length: count }, (_, index) => index)
  const find = (x) => {
    while (parent[x] !== x) {
      parent[x] = parent[parent[x]]
      x = parent[x]
    }
    return x
  }
  validEdges.forEach(({ a, b }) => {
    const rootA = find(a)
    const rootB = find(b)
    if (rootA !== rootB) parent[rootB] = rootA
  })
  const componentOf = Array.from({ length: count }, (_, index) => find(index))
  const crossComponentRepulsion = 0.1

  const ideal = clamp(Math.sqrt((GRAPH_WIDTH * GRAPH_HEIGHT) / count) * 0.48, 48, 100)
  const minGap = 72
  const iterations = count > 90 ? 180 : 280
  let temperature = Math.min(GRAPH_WIDTH, GRAPH_HEIGHT) * 0.13

  const dx = new Float64Array(count)
  const dy = new Float64Array(count)

  for (let iteration = 0; iteration < iterations; iteration += 1) {
    dx.fill(0)
    dy.fill(0)

    // 所有节点互相排斥
    for (let i = 0; i < count; i += 1) {
      for (let j = i + 1; j < count; j += 1) {
        let deltaX = points[i].x - points[j].x
        let deltaY = points[i].y - points[j].y
        let distance = Math.hypot(deltaX, deltaY)

        if (distance < 0.01) {
          const angle = (i + 1) * 2.399963 + j
          deltaX = Math.cos(angle) * 0.01
          deltaY = Math.sin(angle) * 0.01
          distance = 0.01
        }

        let force = (ideal * ideal) / distance
        if (componentOf[i] !== componentOf[j]) force *= crossComponentRepulsion
        // 靠得过近时额外排斥，让节点圆和标签不至于叠在一起
        if (distance < minGap) force += (minGap - distance) * ideal * 0.08

        const forceX = (deltaX / distance) * force
        const forceY = (deltaY / distance) * force
        dx[i] += forceX
        dy[i] += forceY
        dx[j] -= forceX
        dy[j] -= forceY
      }
    }

    // 有联系的节点互相吸引
    validEdges.forEach(({ a, b }) => {
      let deltaX = points[a].x - points[b].x
      let deltaY = points[a].y - points[b].y
      let distance = Math.hypot(deltaX, deltaY)
      if (distance < 0.01) {
        deltaX = 0.01
        deltaY = 0
        distance = 0.01
      }

      const force = (distance * distance) / ideal
      const forceX = (deltaX / distance) * force
      const forceY = (deltaY / distance) * force
      dx[a] -= forceX
      dy[a] -= forceY
      dx[b] += forceX
      dy[b] += forceY
    })

    // 很弱的向心力，防止孤立节点和小连通分量漂到画布边缘
    for (let i = 0; i < count; i += 1) {
      dx[i] += (centerX - points[i].x) * 0.08
      dy[i] += (centerY - points[i].y) * 0.08
    }

    for (let i = 0; i < count; i += 1) {
      const length = Math.hypot(dx[i], dy[i])
      if (!length) continue
      const step = Math.min(length, temperature)
      points[i].x += (dx[i] / length) * step
      points[i].y += (dy[i] / length) * step
      points[i].x = clamp(points[i].x, marginX, GRAPH_WIDTH - marginX)
      points[i].y = clamp(points[i].y, marginY, GRAPH_HEIGHT - marginY)
    }

    temperature = Math.max(0.6, temperature * 0.955)
  }

  // 最后做几轮位置修正，保证节点之间留有最小间距（标签也能放下）
  for (let pass = 0; pass < 20; pass += 1) {
    let moved = false
    for (let i = 0; i < count; i += 1) {
      for (let j = i + 1; j < count; j += 1) {
        let deltaX = points[j].x - points[i].x
        let deltaY = points[j].y - points[i].y
        let distance = Math.hypot(deltaX, deltaY)
        if (distance >= minGap) continue

        if (distance < 0.01) {
          const angle = (i + 1) * 2.399963 + j
          deltaX = Math.cos(angle) * 0.01
          deltaY = Math.sin(angle) * 0.01
          distance = 0.01
        }

        const push = (minGap - distance) / 2
        const pushX = (deltaX / distance) * push
        const pushY = (deltaY / distance) * push
        points[i].x -= pushX
        points[i].y -= pushY
        points[j].x += pushX
        points[j].y += pushY
        moved = true
      }
    }

    points.forEach((point) => {
      point.x = clamp(point.x, marginX, GRAPH_WIDTH - marginX)
      point.y = clamp(point.y, marginY, GRAPH_HEIGHT - marginY)
    })

    if (!moved) break
  }
}

// 计算一组节点在画布中的最佳缩放与平移。labels 会渲染在节点下方，这里预留高度。
export function fitTransform(points, options = {}) {
  const width = options.width || GRAPH_WIDTH
  const height = options.height || GRAPH_HEIGHT
  const padding = options.padding ?? FIT_PADDING
  const empty = { x: 0, y: 0, zoom: 1 }
  if (!points.length) return empty

  let minX = Infinity
  let minY = Infinity
  let maxX = -Infinity
  let maxY = -Infinity

  points.forEach((point) => {
    const radius = nodeRadius(point.degree)
    minX = Math.min(minX, point.x - radius - 12)
    maxX = Math.max(maxX, point.x + radius + 12)
    minY = Math.min(minY, point.y - radius - 12)
    // 标签在节点正下方约一行
    maxY = Math.max(maxY, point.y + radius + 34)
  })

  const boundsWidth = Math.max(1, maxX - minX)
  const boundsHeight = Math.max(1, maxY - minY)
  const availableWidth = Math.max(1, width - padding * 2)
  const availableHeight = Math.max(1, height - padding * 2)
  const zoom = clamp(
    Math.min(availableWidth / boundsWidth, availableHeight / boundsHeight, FIT_MAX_ZOOM),
    MIN_ZOOM,
    FIT_MAX_ZOOM,
  )

  return {
    zoom,
    x: (width - boundsWidth * zoom) / 2 - minX * zoom,
    y: (height - boundsHeight * zoom) / 2 - minY * zoom,
  }
}
