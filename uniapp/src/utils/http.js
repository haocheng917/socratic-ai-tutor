// 统一的网络错误信息处理，避免把 "Failed to fetch" 之类的原始报错直接展示给用户

const TUNNEL_RETRY_LIMIT = 3
const TUNNEL_RETRY_DELAY = 600

// 任何接口返回 401 都说明登录态已失效。这里用订阅的方式通知上层，
// 避免 http 工具直接依赖 Pinia / 组件，也方便 App 统一处理跳转。
const unauthorizedListeners = new Set()

export function onUnauthorized(listener) {
  unauthorizedListeners.add(listener)
  return () => unauthorizedListeners.delete(listener)
}

export function notifyUnauthorized() {
  for (const listener of [...unauthorizedListeners]) {
    try {
      listener()
    } catch (error) {
      console.error('处理登录失效失败：', error)
    }
  }
}

function getHeader(headers, name) {
  if (!headers) return ''
  const target = name.toLowerCase()
  for (const key of Object.keys(headers)) {
    if (key.toLowerCase() === target) return headers[key]
  }
  return ''
}

// 把 uni.request 的返回包装成 fetch Response 的最小可用子集，
// 让 fetchApi 的调用方（res.ok / res.status / res.json() / res.text()）不用改。
function createUniResponse({ statusCode, data, header }) {
  const text = typeof data === 'string'
    ? data
    : data === undefined || data === null
      ? ''
      : JSON.stringify(data)

  return {
    ok: statusCode >= 200 && statusCode < 300,
    status: statusCode,
    headers: {
      get: (name) => getHeader(header, name),
    },
    text: async () => text,
    json: async () => JSON.parse(text),
    body: {
      cancel: async () => {},
    },
  }
}

function uniRequest(input, init = {}) {
  return new Promise((resolve, reject) => {
    uni.request({
      url: input,
      method: (init.method || 'GET').toUpperCase(),
      header: init.headers || {},
      data: typeof init.body === 'string' ? init.body : init.body,
      dataType: 'text',
      timeout: 60000,
      success(response) {
        resolve(createUniResponse({
          statusCode: response.statusCode,
          data: response.data,
          header: response.header,
        }))
      },
      fail(error) {
        const failure = new TypeError(error?.errMsg || 'Network request failed')
        failure.cause = error
        reject(failure)
      },
    })
  })
}

// ChmlFrp 隧道空闲后，首个请求可能返回它自己的 HTML 404 页面。
// 这种请求没有到达后端，可以安全重试；后端自己的 404 是 JSON，不会误重试。
export async function fetchApi(input, init, { retries = TUNNEL_RETRY_LIMIT } = {}) {
  for (let attempt = 0; ; attempt += 1) {
    let response
    // #ifdef H5
    response = await fetch(input, init)
    // #endif
    // #ifndef H5
    response = await uniRequest(input, init)
    // #endif

    if (response.status === 401) {
      notifyUnauthorized()
    }

    const contentType = (response.headers.get('content-type') || '').toLowerCase()
    const isTunnel404 = response.status === 404 && contentType.includes('text/html')

    if (!isTunnel404 || attempt >= retries) {
      return response
    }

    // 不消费响应体会占着连接，先取消掉再重试
    try {
      await response.body?.cancel()
    } catch {
      // 响应体已经关闭
    }

    await new Promise((resolve) => {
      setTimeout(resolve, TUNNEL_RETRY_DELAY * (attempt + 1))
    })
  }
}

export async function readError(response, prefix) {
  let detail = `服务异常（HTTP ${response.status}）`
  const contentType = (response.headers.get('content-type') || '').toLowerCase()

  if (response.status === 404 && contentType.includes('text/html')) {
    detail = '网关暂时不可用，请稍后重试'
  } else if (response.status === 504) {
    detail = '请求超时，请稍后重试；图片较大时建议压缩后再上传'
  } else if (response.status === 401) {
    detail = '登录状态已失效，请重新登录'
  } else {
    try {
      const data = await response.json()
      const raw = data && data.detail
      if (typeof raw === 'string' && raw.trim()) {
        detail = raw
      } else if (Array.isArray(raw) && raw.length) {
        detail = raw.map((item) => item.msg || JSON.stringify(item)).join('；')
      } else if (raw) {
        detail = JSON.stringify(raw)
      }
    } catch {
      // 响应不是 JSON，保留状态码信息
    }
  }

  return prefix ? `${prefix}：${detail}` : detail
}

export function toErrorMessage(error, fallback = '操作失败，请稍后重试') {
  if (!error) return fallback
  const message = typeof error === 'string' ? error : error.message
  if (!message) return fallback
  if (error instanceof TypeError && /fetch|network|request:fail|timeout/i.test(message)) {
    return '无法连接服务器，请检查网络后重试'
  }
  return message
}
