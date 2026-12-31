import test from 'node:test'
import assert from 'node:assert/strict'
import {
  GRAPH_HEIGHT,
  GRAPH_WIDTH,
  fitTransform,
  formatMastery,
  layoutGraph,
  masteryLevel,
  masteryPercent,
  normalizeGraph,
  normalizeMastery,
  nodeRadius,
} from '../src/utils/knowledgeGraph.js'

function graphFixture() {
  return normalizeGraph({
    points: [
      { id: 1, name: '有理数', mastery: 0.1 },
      { id: 2, name: '一元一次方程', mastery: 0.3 },
      { id: 3, name: '函数', mastery: 0.55 },
      { id: 4, name: '一次函数', mastery: 0.9 },
      { id: 5, name: '二次函数', mastery: null },
      { id: 6, name: '勾股定理', mastery: 0.05 },
      { id: 7, name: '全等三角形', mastery: 0.65 },
      { id: 8, name: '相似三角形', mastery: 0.85 },
    ],
    relations: [
      { point_a_id: 1, point_b_id: 2 },
      { point_a_id: 2, point_b_id: 1 }, // 反方向重复
      { point_a_id: 2, point_b_id: 3 },
      { point_a_id: 3, point_b_id: 4 },
      { point_a_id: 3, point_b_id: 5 },
      { point_a_id: 4, point_b_id: 5 },
      { point_a_id: 3, point_b_id: 3 }, // 自环
      { point_a_id: 6, point_b_id: 7 },
      { point_a_id: 7, point_b_id: 8 },
      { point_a_id: 99, point_b_id: 3 }, // 不存在的节点
    ],
  })
}

test('掌握度按后端的五个区间分档，空值单独归为待评估', () => {
  const cases = [
    [null, '待评估'],
    [undefined, '待评估'],
    ['', '待评估'],
    ['not-a-number', '待评估'],
    [0, '未掌握'],
    [0.199, '未掌握'],
    [0.2, '初步了解'],
    [0.399, '初步了解'],
    [0.4, '基本掌握'],
    [0.599, '基本掌握'],
    [0.6, '熟练掌握'],
    [0.799, '熟练掌握'],
    [0.8, '深度掌握'],
    [1, '深度掌握'],
    [1.2, '深度掌握'], // 超出范围时收敛到 1
  ]

  cases.forEach(([mastery, label]) => {
    assert.equal(masteryLevel(mastery).label, label, `mastery=${String(mastery)}`)
  })

  assert.equal(normalizeMastery(-0.5), 0)
  assert.equal(normalizeMastery(1.5), 1)
  assert.equal(formatMastery(0.587), '59%')
  assert.equal(masteryPercent(null), 0)
})

test('图谱数据归一化会过滤无效节点、合并无向重复边并计算关联数量', () => {
  const { points, edges } = graphFixture()

  assert.equal(points.length, 8)
  assert.deepEqual(points.map((point) => point.key), ['1', '2', '3', '4', '5', '6', '7', '8'])
  assert.equal(edges.length, 7)

  // 1-2 只保留一条，3-3 和 99-3 被丢弃
  const keySet = new Set(edges.map((edge) => edge.key))
  assert.equal(keySet.size, 7)
  assert.ok(keySet.has('1|2'))
  assert.ok(!keySet.has('3|3'))

  const degree = Object.fromEntries(points.map((point) => [point.key, point.degree]))
  assert.deepEqual(degree, { 1: 1, 2: 2, 3: 3, 4: 2, 5: 2, 6: 1, 7: 2, 8: 1 })
})

test('空数据、缺少名称和未知关系不会让归一化抛错', () => {
  assert.deepEqual(normalizeGraph(null), { points: [], edges: [] })
  assert.deepEqual(normalizeGraph({ points: 'oops', relations: {} }), { points: [], edges: [] })

  const { points, edges } = normalizeGraph({
    points: [{ id: 1, name: '  ', mastery: 0.5 }, { name: '没有 id' }, { id: 1, name: '重复 id' }],
    relations: [{ point_a_id: 1, point_b_id: 2 }],
  })
  assert.equal(points.length, 1)
  assert.equal(points[0].name, '未命名知识点')
  assert.equal(edges.length, 0)
})

test('图谱节点会保留掌握情况描述，空白描述归为空字符串', () => {
  const { points } = normalizeGraph({
    points: [
      { id: 1, name: '函数', mastery: 0.5, mastery_description: '  能完成简单应用  ' },
      { id: 2, name: '方程', mastery: 0.3, masteryDescription: '概念还不熟' },
      { id: 3, name: '几何', mastery: 0.8, mastery_description: '   ' },
    ],
    relations: [],
  })

  assert.equal(points[0].masteryDescription, '能完成简单应用')
  assert.equal(points[1].masteryDescription, '概念还不熟')
  assert.equal(points[2].masteryDescription, '')
})

test('力导向布局是确定性的，节点位于画布内且不会重叠', () => {
  const first = graphFixture()
  const second = graphFixture()

  layoutGraph(first.points, first.edges)
  layoutGraph(second.points, second.edges)

  assert.deepEqual(
    first.points.map((point) => [point.x, point.y]),
    second.points.map((point) => [point.x, point.y]),
  )

  for (const point of first.points) {
    assert.ok(Number.isFinite(point.x) && Number.isFinite(point.y))
    assert.ok(point.x >= 0 && point.x <= GRAPH_WIDTH)
    assert.ok(point.y >= 0 && point.y <= GRAPH_HEIGHT)
  }

  for (let i = 0; i < first.points.length; i += 1) {
    for (let j = i + 1; j < first.points.length; j += 1) {
      const distance = Math.hypot(
        first.points[i].x - first.points[j].x,
        first.points[i].y - first.points[j].y,
      )
      // 节点最大直径 66，这里保证圆之间至少留出一点空隙
      assert.ok(distance >= 70, `节点 ${first.points[i].name} 与 ${first.points[j].name} 距离过近：${distance}`)
    }
  }
})

test('单个节点和不带关系的节点也能得到稳定位置', () => {
  const single = normalizeGraph({ points: [{ id: 1, name: '函数', mastery: null }] })
  layoutGraph(single.points, single.edges)
  assert.equal(single.points[0].x, GRAPH_WIDTH / 2)
  assert.equal(single.points[0].y, GRAPH_HEIGHT / 2)

  const isolated = normalizeGraph({
    points: Array.from({ length: 6 }, (_, index) => ({ id: index + 1, name: `知识点${index + 1}`, mastery: 0.6 })),
  })
  layoutGraph(isolated.points, isolated.edges)
  isolated.points.forEach((point) => {
    assert.ok(Number.isFinite(point.x) && Number.isFinite(point.y))
  })
})

test('适应画布后所有节点的圆和标签都能看到', () => {
  const { points, edges } = graphFixture()
  layoutGraph(points, edges)
  const transform = fitTransform(points)

  assert.ok(transform.zoom > 0)
  points.forEach((point) => {
    const radius = nodeRadius(point.degree)
    const centerX = point.x * transform.zoom + transform.x
    const centerY = point.y * transform.zoom + transform.y

    assert.ok(centerX - radius * transform.zoom >= 0)
    assert.ok(centerX + radius * transform.zoom <= GRAPH_WIDTH)
    assert.ok(centerY - radius * transform.zoom >= 0)
    assert.ok(centerY + (radius + 30) * transform.zoom <= GRAPH_HEIGHT)
  })
})

test('节点半径随关联数量增加但不超过上限', () => {
  assert.equal(nodeRadius(0), 25)
  assert.ok(nodeRadius(3) > nodeRadius(1))
  assert.equal(nodeRadius(100), 33)
  assert.equal(nodeRadius('bad'), 25)
})

test('不连通的小团块会靠拢在一起，而不是被推到画布两端', () => {
  const { points, edges } = normalizeGraph({
    points: [
      { id: 1, name: '牛顿第一定律', mastery: 0.45 },
      { id: 2, name: '摩擦力', mastery: 0.25 },
      { id: 3, name: '压强', mastery: 0.6 },
      { id: 4, name: '浮力', mastery: 0.8 },
      { id: 5, name: '简单机械', mastery: null },
      { id: 6, name: '电路基础', mastery: 0.1 },
    ],
    relations: [
      { point_a_id: 1, point_b_id: 2 },
      { point_a_id: 2, point_b_id: 3 },
      { point_a_id: 3, point_b_id: 4 },
      { point_a_id: 5, point_b_id: 6 },
    ],
  })

  layoutGraph(points, edges)

  let maxDistance = 0
  for (let i = 0; i < points.length; i += 1) {
    for (let j = i + 1; j < points.length; j += 1) {
      maxDistance = Math.max(
        maxDistance,
        Math.hypot(points[i].x - points[j].x, points[i].y - points[j].y),
      )
    }
  }

  // 调整前两个团块会被推到画布对角（最远约 787），这里要求明显收拢
  assert.ok(maxDistance < 600, `不连通团块距离过远：${maxDistance}`)
})
