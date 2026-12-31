// 把后端 SSE / 历史消息里的结构化事件转换成聊天界面消息。
// 返回 { role: 'event', content } 或 { role: 'quiz', quiz }，无法识别时返回 null。
import {
  formatMastery,
  masteryLevel,
  normalizeMastery,
} from './knowledgeGraph.js'

export function normalizeEventMessage(event) {
  // 数据库或历史接口可能把结构化事件序列化成 JSON 字符串，
  // 这里先反复解析，直到拿到真正的对象或普通旧版文本。
  for (let depth = 0; depth < 3 && typeof event === 'string'; depth += 1) {
    const text = event.trim()
    if (!text) return null
    if (text === 'null' || text === 'undefined') return null

    if (text.startsWith('{') || text.startsWith('[') || text.startsWith('"')) {
      try {
        event = JSON.parse(text)
        continue
      } catch {
        // 不是合法 JSON，继续按旧版文本处理
      }
    }

    // 兼容旧版字符串事件
    if (text.startsWith('添加知识点')) {
      return { role: 'event', content: `涉及到${text.slice('添加知识点'.length)}` }
    }
    return { role: 'event', content: text }
  }

  if (!event || typeof event !== 'object') return null
  let data = event.data
  if (typeof data === 'string') {
    try {
      data = JSON.parse(data)
    } catch {
      data = null
    }
  }
  data = data && typeof data === 'object' ? data : {}

  if (event.type === 'add_knowledge_point') {
    const pointName = typeof data.point_name === 'string' ? data.point_name.trim() : ''
    return pointName
      ? { role: 'event', content: `涉及到${pointName}` }
      : null
  }

  if (event.type === 'add_mistake') {
    const mistake = typeof data.mistake === 'string' ? data.mistake.trim() : ''
    return mistake
      ? { role: 'event', content: `出现失误：${mistake}` }
      : null
  }

  if (event.type === 'update_mastery') {
    const mastery = normalizeMastery(data.mastery)
    const description = typeof data.mastery_description === 'string'
      ? data.mastery_description.trim()
      : ''
    if (mastery === null && !description) return null

    const pointName = [data.point_name, data.name].find(
      (value) => typeof value === 'string' && value.trim(),
    )
    const prefix = pointName ? `${pointName.trim()}掌握度更新` : '掌握度更新'
    const summary = mastery === null
      ? prefix
      : `${prefix}：${masteryLevel(mastery).label}（${formatMastery(mastery)}）`
    return {
      role: 'event',
      content: description ? `${summary}，${description}` : summary,
    }
  }

  if (event.type === 'propose_quiz') {
    const quiz = normalizeQuiz(data)
    return quiz ? { role: 'quiz', quiz } : null
  }

  return null
}

function normalizeQuiz(data) {
  if (!data || typeof data !== 'object') return null

  const question = typeof data.question === 'string' ? data.question.trim() : ''
  if (!question) return null

  const options = (Array.isArray(data.options) ? data.options : [])
    .map((option) => {
      if (!option || typeof option !== 'object') return null
      const key = typeof option.key === 'string' ? option.key.trim() : String(option.key ?? '').trim()
      const content = typeof option.content === 'string' ? option.content : ''
      if (!key) return null
      return { key, content }
    })
    .filter(Boolean)
  if (!options.length) return null

  return {
    id: data.id ?? '',
    type: data.type === 'multiple_choice' ? 'multiple_choice' : 'single_choice',
    question,
    options,
  }
}

export function buildQuizAnswerMessage(id, answer) {
  return `测试题${id}学生给出答案：${answer}`
}
