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
