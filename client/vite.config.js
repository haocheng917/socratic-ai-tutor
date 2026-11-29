import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    allowedHosts: [
      'qw.owo.lat',
    ],
    // 前端和 API 都走同一个 frp 域名，避免浏览器直连 API 隧道：
    // 1. 不再有跨域问题；2. 避开 frp 空闲后首个请求返回 404 的问题
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})