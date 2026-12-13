const MAX_DIMENSION = 2000
const COMPRESS_THRESHOLD = 800 * 1024
const JPEG_QUALITY = 0.85

function jpegName(name) {
  const base = (name || 'image').replace(/\.[^.]+$/, '') || 'image'
  return `${base}.jpg`
}

async function loadImage(file) {
  if (typeof createImageBitmap === 'function') {
    try {
      const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
      return {
        source: bitmap,
        width: bitmap.width,
        height: bitmap.height,
        release: () => bitmap.close?.(),
      }
    } catch {
      // Safari 旧版本可能不支持这些参数，退回 <img> 解码
    }
  }

  const url = URL.createObjectURL(file)
  try {
    const image = await new Promise((resolve, reject) => {
      const img = new Image()
      img.onload = () => resolve(img)
      img.onerror = () => reject(new Error('图片解码失败'))
      img.src = url
    })

    return {
      source: image,
      width: image.naturalWidth,
      height: image.naturalHeight,
      release: () => URL.revokeObjectURL(url),
    }
  } catch (error) {
    URL.revokeObjectURL(url)
    throw error
  }
}

// 手机照片动辄几 MB，经 frp 上传很容易超过网关超时。
// 上传前缩放并转成 JPEG，通常能把几 MB 压到几百 KB。
export async function compressImage(file) {
  if (!file?.type?.startsWith('image/')) return file
  if (file.type === 'image/gif' || file.type === 'image/svg+xml') return file
  if (file.size <= COMPRESS_THRESHOLD) return file

  let image
  try {
    image = await loadImage(file)
  } catch (error) {
    console.warn('图片解码失败，使用原图上传：', error)
    return file
  }

  try {
    const scale = Math.min(1, MAX_DIMENSION / Math.max(image.width, image.height))
    const width = Math.max(1, Math.round(image.width * scale))
    const height = Math.max(1, Math.round(image.height * scale))

    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height

    const ctx = canvas.getContext('2d')
    if (!ctx) return file

    // PNG 透明区域转 JPEG 后会变黑，先铺白底
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, width, height)
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(image.source, 0, 0, width, height)

    const blob = await new Promise((resolve) => {
      canvas.toBlob(resolve, 'image/jpeg', JPEG_QUALITY)
    })

    if (!blob || blob.size >= file.size) return file

    return new File([blob], jpegName(file.name), {
      type: 'image/jpeg',
      lastModified: Date.now(),
    })
  } finally {
    image.release()
  }
}
