// 平台差异统一收口：三端都用 uni API，H5 下 uni API 会退化成浏览器实现

export const PLATFORM = process.env.UNI_PLATFORM || 'h5'
export const isH5 = PLATFORM === 'h5' || PLATFORM === 'web'

// 页面/组件里需要根据窗口宽度判断抽屉是否打开
export function getWindowWidth() {
  try {
    return uni.getSystemInfoSync().windowWidth || 375
  } catch (error) {
    return 375
  }
}

export function getStorage(key, fallback = '') {
  try {
    const value = uni.getStorageSync(key)
    return value === '' || value === undefined || value === null ? fallback : value
  } catch (error) {
    return fallback
  }
}

export function setStorage(key, value) {
  try {
    uni.setStorageSync(key, value)
  } catch (error) {
    console.warn(`写入本地存储失败：${key}`, error)
  }
}

export function removeStorage(key) {
  try {
    uni.removeStorageSync(key)
  } catch (error) {
    console.warn(`删除本地存储失败：${key}`, error)
  }
}
