const MP3_MIME = 'audio/mpeg'

// 后端把 TTS 的音频块做 base64 后放在 SSE 里，这里还原成原始字节
export function base64ToBytes(base64) {
  const binary = atob(base64)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i)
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

// 同一路 MP3 流的 chunk 可以直接按字节拼接，拼好后生成可播放的 blob URL
export function mergeChunksToObjectUrl(chunks, mime = MP3_MIME) {
  return URL.createObjectURL(new Blob([concatChunks(chunks)], { type: mime }))
}

function writeAscii(view, offset, text) {
  for (let i = 0; i < text.length; i += 1) {
    view.setUint8(offset + i, text.charCodeAt(i))
  }
}

// 后端现在是 16bit 单声道 PCM，裸 PCM 浏览器无法直接播放，
// 需要在前面补一个 WAV 头，再交给 <audio> / blob URL。
export function pcmChunksToWavObjectUrl(chunks, sampleRate = 24000) {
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

  return URL.createObjectURL(new Blob(
    [header, pcm.subarray(0, dataLength)],
    { type: 'audio/wav' },
  ))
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
