const MP3_MIME = 'audio/mpeg'

const BASE64_CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'

// 反向编码：App 端要把音频字节通过 renderjs 的 prop 传到 webview 层
export function bytesToBase64(bytes) {
  let output = ''
  for (let i = 0; i < bytes.length; i += 3) {
    const b1 = bytes[i]
    const b2 = i + 1 < bytes.length ? bytes[i + 1] : undefined
    const b3 = i + 2 < bytes.length ? bytes[i + 2] : undefined

    output += BASE64_CHARS[b1 >> 2]
    output += BASE64_CHARS[((b1 & 0x03) << 4) | (b2 === undefined ? 0 : b2 >> 4)]
    output += b2 === undefined
      ? '='
      : BASE64_CHARS[((b2 & 0x0f) << 2) | (b3 === undefined ? 0 : b3 >> 6)]
    output += b3 === undefined ? '=' : BASE64_CHARS[b3 & 0x3f]
  }
  return output
}

// 后端把 TTS 的音频块做 base64 后放在 SSE 里，这里还原成原始字节。
// 不能直接用 atob：App/小程序的逻辑层没有这个全局函数。
export function base64ToBytes(base64) {
  const clean = String(base64).replace(/[^A-Za-z0-9+/=]/g, '')
  const padding = clean.endsWith('==') ? 2 : clean.endsWith('=') ? 1 : 0
  const bytes = new Uint8Array(Math.max(0, Math.floor((clean.length * 3) / 4) - padding))

  let offset = 0
  for (let i = 0; i < clean.length; i += 4) {
    const a = BASE64_CHARS.indexOf(clean[i])
    const b = BASE64_CHARS.indexOf(clean[i + 1])
    const c = BASE64_CHARS.indexOf(clean[i + 2])
    const d = BASE64_CHARS.indexOf(clean[i + 3])

    bytes[offset] = (a << 2) | (b >> 4)
    offset += 1
    if (offset < bytes.length) {
      bytes[offset] = ((b & 0x0f) << 4) | (c >> 2)
      offset += 1
    }
    if (offset < bytes.length) {
      bytes[offset] = ((c & 0x03) << 6) | d
      offset += 1
    }
  }

  return bytes
}

function concatChunks(chunks) {
  const total = chunks.reduce((sum, chunk) => sum + chunk.byteLength, 0)
  const merged = new Uint8Array(total)

  let offset = 0
  for (const chunk of chunks) {
    merged.set(chunk, offset)
    offset += chunk.byteLength
  }

  return merged
}

// 同一路 MP3 流的 chunk 可以直接按字节拼接
export function mergeChunksToBytes(chunks) {
  return concatChunks(chunks)
}

export function mergeChunksToObjectUrl(chunks, mime = MP3_MIME) {
  return URL.createObjectURL(new Blob([concatChunks(chunks)], { type: mime }))
}

function writeAscii(view, offset, text) {
  for (let i = 0; i < text.length; i += 1) {
    view.setUint8(offset + i, text.charCodeAt(i))
  }
}

// 后端现在是 16bit 单声道 PCM，裸 PCM 浏览器无法直接播放，
// 需要在前面补一个 WAV 头。
export function pcmChunksToWavBytes(chunks, sampleRate = 24000) {
  const pcm = concatChunks(chunks)
  const bytesPerSample = 2
  // 后端理论上只会给完整采样，这里兜底丢掉可能被截断的最后一个字节
  const dataLength = pcm.byteLength - (pcm.byteLength % bytesPerSample)

  const header = new ArrayBuffer(44)
  const view = new DataView(header)

  writeAscii(view, 0, 'RIFF')
  view.setUint32(4, 36 + dataLength, true)
  writeAscii(view, 8, 'WAVE')
  writeAscii(view, 12, 'fmt ')
  view.setUint32(16, 16, true)                             // fmt chunk size
  view.setUint16(20, 1, true)                              // PCM
  view.setUint16(22, 1, true)                              // mono
  view.setUint32(24, sampleRate, true)                     // sample rate
  view.setUint32(28, sampleRate * bytesPerSample, true)    // byte rate
  view.setUint16(32, bytesPerSample, true)                 // block align
  view.setUint16(34, 16, true)                             // bits per sample
  writeAscii(view, 36, 'data')
  view.setUint32(40, dataLength, true)

  const wav = new Uint8Array(44 + dataLength)
  wav.set(new Uint8Array(header), 0)
  wav.set(pcm.subarray(0, dataLength), 44)
  return wav
}

export function pcmChunksToWavObjectUrl(chunks, sampleRate = 24000) {
  return URL.createObjectURL(new Blob(
    [pcmChunksToWavBytes(chunks, sampleRate)],
    { type: 'audio/wav' },
  ))
}

// App/小程序没有 Blob URL，把音频落到临时文件再交给 InnerAudioContext。
// 目前只实现微信小程序；App 端 plus.io 写二进制的兼容后续再补。
export function writeAudioTempFile(bytes, ext = 'mp3') {
  // #ifdef MP-WEIXIN
  try {
    const payload = bytes.byteOffset === 0 && bytes.byteLength === bytes.buffer.byteLength
      ? bytes.buffer
      : bytes.slice().buffer
    const filePath = `${wx.env.USER_DATA_PATH}/tts-${Date.now()}-${Math.random().toString(36).slice(2)}.${ext}`
    uni.getFileSystemManager().writeFileSync(filePath, payload)
    return filePath
  } catch (error) {
    console.warn('写入 TTS 临时文件失败：', error)
    return ''
  }
  // #endif
  // #ifndef MP-WEIXIN
  return ''
  // #endif
}

export function removeAudioTempFile(filePath) {
  if (!filePath) return
  // #ifdef MP-WEIXIN
  try {
    uni.getFileSystemManager().unlinkSync(filePath)
  } catch (error) {
    // 文件可能已经被清理
  }
  // #endif
}

// 非 H5 的音频播放：用 uni.createInnerAudioContext 播临时文件
export class NativeTtsAudioPlayer {
  constructor() {
    this.ctx = null
    this.path = ''
    this.playing = false
    this.onended = null
  }

  unlock() {
    return Promise.resolve()
  }

  playFile(filePath) {
    this.stop()
    if (!filePath) throw new Error('音频文件不可用')

    const ctx = uni.createInnerAudioContext()
    this.ctx = ctx
    this.path = filePath
    this.playing = true

    ctx.src = filePath
    ctx.onEnded(() => {
      if (this.ctx !== ctx) return
      this.playing = false
      this.cleanup()
      this.onended?.()
    })
    ctx.onError((error) => {
      console.warn('音频播放失败：', error)
      if (this.ctx !== ctx) return
      this.playing = false
      this.cleanup()
      this.onended?.()
    })
    ctx.play()
  }

  stop() {
    if (this.ctx) {
      try {
        this.ctx.stop()
        this.ctx.destroy()
      } catch {
        // 已经销毁
      }
      this.ctx = null
    }
    this.playing = false
    this.cleanup()
  }

  cleanup() {
    if (this.path) {
      removeAudioTempFile(this.path)
      this.path = ''
    }
  }

  close() {
    this.stop()
  }
}

// 用 Web Audio 播放音频：只要在用户手势里 unlock 过，
// 后续 TTS 返回时就可以直接自动播放，不受 <audio> 自动播放策略限制。
export class TtsAudioPlayer {
  constructor() {
    this.ctx = null
    this.source = null
    this.onended = null
  }

  async unlock() {
    if (!this.ctx) {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext
      if (!AudioContextClass) {
        throw new Error('当前浏览器不支持 Web Audio')
      }
      this.ctx = new AudioContextClass()
    }

    if (this.ctx.state !== 'running') {
      await this.ctx.resume()
    }

    // iOS 上仅 resume 有时还不够，播放一个静音 buffer 完成解锁
    const silent = this.ctx.createBuffer(1, 1, this.ctx.sampleRate)
    const source = this.ctx.createBufferSource()
    source.buffer = silent
    source.connect(this.ctx.destination)
    source.start()

    return this.ctx
  }

  async play(url) {
    const ctx = await this.unlock()
    this.stop()

    const data = await (await fetch(url)).arrayBuffer()
    const buffer = await ctx.decodeAudioData(data)

    const source = ctx.createBufferSource()
    source.buffer = buffer
    source.connect(ctx.destination)
    source.onended = () => {
      if (this.source === source) {
        this.source = null
        this.onended?.()
      }
    }

    this.source = source
    source.start()
  }

  stop() {
    if (!this.source) return
    try {
      this.source.stop()
    } catch {
      // 已经播放结束
    }
    this.source.disconnect()
    this.source = null
  }

  get playing() {
    return this.source !== null
  }

  async close() {
    this.stop()
    if (this.ctx) {
      await this.ctx.close()
      this.ctx = null
    }
  }
}
