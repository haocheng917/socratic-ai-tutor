import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// public/ 下的文件不参与 SPA 路由。访问 /admin/ 时 Vite 会把它 fallback 成主应用
// 的 index.html，这里在 dev server 里改成命中 public/admin/index.html。
// 生产环境由 nginx 的 try_files $uri $uri/ 直接返回目录下的 index.html。
function adminIndexFallback() {
  return {
    name: 'admin-index-fallback',
    configureServer(server) {
      server.middlewares.use((req, _res, next) => {
        const path = (req.url || '').split('?')[0]
        if (path === '/admin' || path === '/admin/') {
          req.url = '/admin/index.html'
        }
        next()
      })
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), adminIndexFallback()],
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