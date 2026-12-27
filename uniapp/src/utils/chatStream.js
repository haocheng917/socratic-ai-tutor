import { notifyUnauthorized, readError } from './http.js'

const DONE = '[DONE]'
const TUNNEL_RETRY_LIMIT = 3

// 不同端拿到的 chunk 类型不一样：H5 是 Uint8Array，小程序/App 是 ArrayBuffer。
// 这里统一成 Uint8Array，再用 TextDecoder（没有就退回手写 UTF-8 解码）。
function toUint8Array(data) {
  if (data instanceof Uint8Array) return data
  if (data instanceof ArrayBuffer) return new Uint8Array(data)
  if (ArrayBuffer.isView(data)) return new Uint8Array(data.buffer, data.byteOffset, data.byteLength)
  return new Uint8Array(0)
}

function decodeUtf8(bytes) {
  if (typeof TextDecoder !== 'undefined') {
    return new TextDecoder('utf-8').decode(bytes)
  }

  // App/小程序的 JS 引擎不一定有 TextDecoder。这里按 UTF-8 规则解码，
  // 不完整的字节留到下一个 chunk 再处理（用 pending 数组保存）。
  let output = ''
  for (let i = 0; i < bytes.length;) {
    const byte = bytes[i]
    if (byte < 0x80) {
      output += String.fromCharCode(byte)
      i += 1
      continue
    }

    let size = 0
    let code = 0
    if ((byte & 0xe0) === 0xc0) {
      size = 2
      code = byte & 0x1f
    } else if ((byte & 0xf0) === 0xe0) {
      size = 3
      code = byte & 0x0f
    } else if ((byte & 0xf8) === 0xf0) {
      size = 4
      code = byte & 0x07
    } else {
      i += 1
      continue
    }

    if (i + size > bytes.length) break
    for (let j = 1; j < size; j += 1) {
      code = (code << 6) | (bytes[i + j] & 0x3f)
    }
    output += String.fromCodePoint(code)
    i += size
  }
  return output
}

function createHeaderGetter(header) {
  return (name) => {
    if (!header) return ''
    const target = name.toLowerCase()
    for (const key of Object.keys(header)) {
      if (key.toLowerCase() === target) return header[key]
    }
    return ''
  }
}

function createResponseLike(statusCode, header, text) {
  return {
    status: statusCode,
    ok: statusCode >= 200 && statusCode < 300,
    headers: { get: createHeaderGetter(header) },
    text: async () => text,
    json: async () => JSON.parse(text),
  }
}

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
  return new Promise((resolve, reject) => {
    let settled = false
    let receivedDone = false
    let statusCode = 0
    let responseHeader = {}
    let responseText = ''
    let buffer = ''
    let pendingBytes = new Uint8Array(0)
    let sawChunk = false

    function finish(callback, value) {
      if (settled) return
      settled = true
      callback(value)
    }

    function parseEvents() {
      let index = buffer.indexOf('\n\n')
      while (index !== -1) {
        const rawEvent = buffer.slice(0, index)
        buffer = buffer.slice(index + 2)
        index = buffer.indexOf('\n\n')

        const dataLines = rawEvent
          .split('\n')
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trimStart())

        if (!dataLines.length) continue
        const data = dataLines.join('\n')

        if (data === DONE) {
          receivedDone = true
          continue
        }

        let event
        try {
          event = JSON.parse(data)
        } catch (error) {
          console.warn('无法解析的 SSE 事件，已跳过：', data)
          continue
        }

        if (event.type === 'content' && typeof event.content === 'string') {
          onContent?.(event.content)
        } else if (event.type === 'title' && event.title) {
          onTitle?.(event.title)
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
          throw new Error(event.message || '服务端处理失败')
        }
      }
    }

    function onChunk(chunk) {
      const bytes = toUint8Array(chunk)
      if (!bytes.length) return
      sawChunk = true

      let all
      if (pendingBytes.length) {
        all = new Uint8Array(pendingBytes.length + bytes.length)
        all.set(pendingBytes, 0)
        all.set(bytes, pendingBytes.length)
      } else {
        all = bytes
      }

      // 只解码完整的 UTF-8 字符，末尾残缺的字节留到下一轮
      let complete = all.length
      const last = all[all.length - 1]
      let expected = 1
      if ((last & 0x80) === 0) {
        expected = 1
      } else if ((last & 0xe0) === 0xc0) {
        expected = 2
      } else if ((last & 0xf0) === 0xe0) {
        expected = 3
      } else if ((last & 0xf8) === 0xf0) {
        expected = 4
      }

      // 从末尾往前找最近一个字符的起始字节，判断是否完整
      let start = all.length - 1
      while (start >= 0 && (all[start] & 0xc0) === 0x80) start -= 1
      if (start >= 0) {
        const startByte = all[start]
        let size = 1
        if ((startByte & 0xe0) === 0xc0) size = 2
        else if ((startByte & 0xf0) === 0xe0) size = 3
        else if ((startByte & 0xf8) === 0xf0) size = 4
        if (all.length - start < size) complete = start
      }

      const text = decodeUtf8(all.subarray(0, complete))
      pendingBytes = all.subarray(complete)
      buffer += text
      responseText += text

      try {
        parseEvents()
      } catch (error) {
        finish(reject, error)
      }
    }

    const requestTask = uni.request({
      url: `${baseUrl}/tutor/chat`,
      method: 'POST',
      header: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream',
        'Authorization': `Bearer ${token}`,
      },
      data: JSON.stringify({
        conversation_id: conversationId,
        student_id: studentId,
        content,
        enable_tts: Boolean(enableTts),
      }),
      enableChunked: true,
      responseType: 'text',
      timeout: 300000,
      success(response) {
        statusCode = response.statusCode
        responseHeader = response.header || {}

        if (statusCode === 401) {
          notifyUnauthorized()
        }

        const contentType = (createHeaderGetter(responseHeader)('content-type') || '').toLowerCase()
        if (statusCode < 200 || statusCode >= 300) {
          const text = responseText || (typeof response.data === 'string' ? response.data : '')
          readError(createResponseLike(statusCode, responseHeader, text), '发送失败')
            .then((message) => finish(reject, new Error(message)))
            .catch(() => finish(reject, new Error('发送失败')))
          return
        }

        // App 端的 RequestTask 没有 onChunkReceived，只能在请求结束时拿到完整
        // SSE 文本，这里补一个非流式兜底：一次性解析，界面会等回复完再显示。
        if (!sawChunk && response.data) {
          const fullText = typeof response.data === 'string'
            ? response.data
            : decodeUtf8(toUint8Array(response.data))
          if (fullText) {
            buffer += fullText
            responseText += fullText
            try {
              parseEvents()
            } catch (error) {
              finish(reject, error)
              return
            }
          }
        }

        if (!contentType.includes('text/event-stream') && !responseText.includes('data:')) {
          finish(reject, new Error('服务端返回的不是流式响应'))
          return
        }

        if (!receivedDone) {
          finish(reject, new Error('回复没有正常结束，请重试'))
          return
        }

        finish(resolve)
      },
      fail(error) {
        finish(reject, new Error(error?.errMsg || '网络连接失败，请重试'))
      },
    })

    // H5/微信小程序支持在流结束前拿到响应头；App 端没有时靠 success 兜底
    requestTask.onHeadersReceived?.((response) => {
      statusCode = response.statusCode
      responseHeader = response.header || {}
      const contentType = (createHeaderGetter(responseHeader)('content-type') || '').toLowerCase()

      if (statusCode === 401) {
        notifyUnauthorized()
      }

      if (statusCode === 404 && contentType.includes('text/html')) {
        // 网关/隧道自己的 404，请求没有到达后端
        requestTask.abort?.()
        finish(reject, new Error('网关暂时不可用，请稍后重试'))
        return
      }

      if ((statusCode < 200 || statusCode >= 300) && !contentType.includes('text/event-stream')) {
        // 非流式错误响应：让 success 里的 readError 统一解析
        return
      }

      if (statusCode >= 200 && statusCode < 300 && !contentType.includes('text/event-stream')) {
        requestTask.abort?.()
        finish(reject, new Error('服务端返回的不是流式响应'))
      }
    })

    requestTask.onChunkReceived?.((response) => {
      if (settled) return
      onChunk(response.data)
    })

    if (signal) {
      if (signal.aborted) {
        requestTask.abort?.()
        finish(reject, new Error('请求已取消'))
      } else {
        signal.addEventListener?.('abort', () => {
          requestTask.abort?.()
          finish(reject, new Error('请求已取消'))
        }, { once: true })
      }
    }
  })
}
