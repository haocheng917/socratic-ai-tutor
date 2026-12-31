import test from 'node:test'
import assert from 'node:assert/strict'
import { buildQuizAnswerMessage, normalizeEventMessage } from '../src/utils/chatEvents.js'

test('添加知识点事件显示为“涉及到xx”', () => {
  const message = normalizeEventMessage({
    type: 'add_knowledge_point',
    data: { point_name: '勾股定理' },
  })

  assert.deepEqual(message, { role: 'event', content: '涉及到勾股定理' })
})

test('旧的字符串事件也能转换成知识点提示', () => {
  assert.deepEqual(
    normalizeEventMessage('添加知识点一次函数'),
    { role: 'event', content: '涉及到一次函数' },
  )
})

test('历史里的 JSON 字符串事件也会被解析', () => {
  assert.deepEqual(
    normalizeEventMessage(JSON.stringify({
      type: 'add_knowledge_point',
      data: { point_name: '物质的分类' },
    })),
    { role: 'event', content: '涉及到物质的分类' },
  )

  const quizMessage = normalizeEventMessage(JSON.stringify({
    type: 'propose_quiz',
    data: {
      id: 1,
      type: 'single_choice',
      question: '下列属于纯净物的是？',
      options: [{ key: 'A', content: '纯碱' }],
    },
  }))
  assert.equal(quizMessage.role, 'quiz')
  assert.equal(quizMessage.quiz.id, 1)
})

test('空事件和字符串 null 不展示', () => {
  assert.equal(normalizeEventMessage(null), null)
  assert.equal(normalizeEventMessage(undefined), null)
  assert.equal(normalizeEventMessage('null'), null)
})

test('选择题事件会转换成题目卡片数据', () => {
  const message = normalizeEventMessage({
    type: 'propose_quiz',
    data: {
      id: 12,
      type: 'multiple_choice',
      question: '下列哪些是质数？',
      options: [
        { key: 'A', content: '2' },
        { key: 'B', content: '3' },
        { key: 'C', content: '4' },
      ],
    },
  })

  assert.deepEqual(message, {
    role: 'quiz',
    quiz: {
      id: 12,
      type: 'multiple_choice',
      question: '下列哪些是质数？',
      options: [
        { key: 'A', content: '2' },
        { key: 'B', content: '3' },
        { key: 'C', content: '4' },
      ],
    },
  })
})

test('提交答案的消息格式符合约定', () => {
  assert.equal(buildQuizAnswerMessage(12, 'A,B'), '测试题12学生给出答案：A,B')
})

test('掌握度更新事件显示分档、百分比和描述', () => {
  const message = normalizeEventMessage({
    type: 'update_mastery',
    data: {
      point_id: 3,
      mastery: 0.35,
      mastery_description: '知道概念但应用还不熟练',
    },
  })

  assert.deepEqual(message, {
    role: 'event',
    content: '掌握度更新：初步了解（35%），知道概念但应用还不熟练',
  })
})

test('掌握度更新事件缺少描述时仍显示分档', () => {
  assert.deepEqual(
    normalizeEventMessage({
      type: 'update_mastery',
      data: { point_id: 3, mastery: 0.9 },
    }),
    { role: 'event', content: '掌握度更新：深度掌握（90%）' },
  )
})

test('掌握度更新事件支持知识点名称，空数据不展示', () => {
  assert.deepEqual(
    normalizeEventMessage(JSON.stringify({
      type: 'update_mastery',
      data: { point_name: '勾股定理', mastery: 0.5 },
    })),
    { role: 'event', content: '勾股定理掌握度更新：基本掌握（50%）' },
  )
  assert.equal(
    normalizeEventMessage({ type: 'update_mastery', data: { point_id: 3 } }),
    null,
  )
})
