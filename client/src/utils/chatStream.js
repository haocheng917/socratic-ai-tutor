import { fetchEventSource } from '@microsoft/fetch-event-source'
import { notifyUnauthorized, readError } from './http.js'

const DONE = '[DONE]'
const TUNNEL_RETRY_LIMIT = 3

// ChmlFrp 隧道空闲后偶尔会返回它自己的 HTML 404 页面，请求根本没到后端。
// 这种错误可以安全重试；后端自己的 404 是 JSON，不会走到这里。
class TunnelUnavailableError extends Error {}

// 调 /tutor/chat 并消费后端 SSE 事件：
//   data: {"type":"content","content":"..."}
//   data: {"type":"title","title":"..."}
//   data: {"type":"audio_start","format":"pcm","sample_rate":24000}
//   data: {"type":"audio","audio":"<base64>"}
//   data: {"type":"event","event":{"type":"add_knowledge_point","data":{...}}}
//   data: [DONE]
export async function streamChat({
  baseUrl,
  token,
  conversationId,
  studentId,
  content,
  enableTts,
  onContent,
  onTitle,
  onAudioStart,
  onAudio,
  onEvent,
  signal,
}) {
  let receivedDone = false
  let tunnelRetries = 0

  await fetchEventSource(`${baseUrl}/tutor/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'text/event-stream',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify({
      conversation_id: conversationId,
      student_id: studentId,
      content,
      enable_tts: Boolean(enableTts),
    }),
    signal,
    // 这个库默认在页面隐藏时断开、切回来再重连；聊天请求不能这样
    openWhenHidden: true,

    async onopen(response) {
      const contentType = (response.headers.get('content-type') || '').toLowerCase()

      if (!response.ok) {
        // 隧道/网关的 HTML 404：请求没有到达后端，重试不会产生重复消息
        const isGateway404 = response.status === 404 && contentType.includes('text/html')
        if (isGateway404 && tunnelRetries < TUNNEL_RETRY_LIMIT) {
          // 先把 404 的响应体取消，避免占着连接影响重试
          try {
            await response.body?.cancel()
          } catch {
            // 响应体已经关闭
          }
          console.warn(`网关 404，正在重试（${tunnelRetries + 1}/${TUNNEL_RETRY_LIMIT}）`)
          throw new TunnelUnavailableError('隧道连接暂时不可用')
        }

        // 流式接口不经过 fetchApi，401 需要在这里单独上报，回到登录页
        if (response.status === 401) {
          notifyUnauthorized()
        }

        // 401 登录失效、404 会话不存在等，在这里就能拿到状态码和 detail
        throw new Error(await readError(response, '发送失败'))
      }

      if (!contentType.includes('text/event-stream')) {
        throw new Error('服务端返回的不是流式响应')
      }
    },

    onmessage(message) {
      if (message.data === DONE) {
        receivedDone = true
        return
      }

      let event
      try {
        event = JSON.parse(message.data)
      } catch {
        // 单个脏事件不打断整个回复
        console.warn('无法解析的 SSE 事件，已跳过：', message.data)
        return
      }

      if (event.type === 'content' && typeof event.content === 'string') {
        onContent(event.content)
      } else if (event.type === 'title' && event.title) {
        onTitle(event.title)
      } else if (event.type === 'audio_start') {
        onAudioStart?.({
          format: typeof event.format === 'string' ? event.format : '',
          sampleRate: Number(event.sample_rate || event.sampleRate) || 0,
        })
      } else if (event.type === 'audio' && typeof event.audio === 'string') {
        onAudio?.(event.audio)
      } else if (event.type === 'event' && event.event != null) {
        onEvent?.(event.event)
      } else if (event.type === 'error') {
        // 后端以后如果用事件传业务错误，这里能接住
        throw new Error(event.message || '服务端处理失败')
      }
    },

    onclose() {
      // 连接正常关闭，但没收到 [DONE]：说明流被截断了
      if (!receivedDone) {
        throw new Error('回复没有正常结束，请重试')
      }
    },

    // 关键：这个库默认失败后每 1 秒自动重连。
    // /chat 每次调用都会把用户消息写进数据库，重连会造成重复消息，
    // 所以除了“请求没到后端”的隧道 404，其他错误必须抛错阻止重试。
    onerror(error) {
      if (error instanceof TunnelUnavailableError) {
        tunnelRetries += 1
        return 600 * tunnelRetries
      }
      throw error
    },
  })
}
