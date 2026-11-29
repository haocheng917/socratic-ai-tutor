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

// 同一路 MP3 流的 chunk 可以直接按字节拼接，拼好后生成可播放的 blob URL
export function mergeChunksToObjectUrl(chunks, mime = MP3_MIME) {
  const total = chunks.reduce((sum, chunk) => sum + chunk.byteLength, 0)
  const merged = new Uint8Array(total)

  let offset = 0
  for (const chunk of chunks) {
    merged.set(chunk, offset)
    offset += chunk.byteLength
  }

  return URL.createObjectURL(new Blob([merged], { type: mime }))
}
