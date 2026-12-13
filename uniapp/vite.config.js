import fs from 'node:fs'
import path from 'node:path'
import { defineConfig } from 'vite'
import uni from '@dcloudio/vite-plugin-uni'

// uni-app 默认把 publicDir 设为不存在的 __static__，用来屏蔽 Vite 的 public 目录警告。
// 这里沿用 client 的 public/：favicon、icons.svg 和管理后台 /admin/ 都放在里面，
// H5 构建时由 Vite 原样复制到产物根目录，路径与 client 保持一致。
const publicDir = 'public'
const appTitle = '启问 · 一步一步想清楚'

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.otf': 'font/otf',
  '.wasm': 'application/wasm',
  '.txt': 'text/plain; charset=utf-8',
}

// uni-app 的 dev server 会把 Vite 自带的 public 中间件替换成只服务 src/static 的版本，
// 导致 public/ 在 dev 下全部 404。这里补一个只读的静态服务，让 /favicon.svg、/admin/
// 等路径在 dev 和 build 下表现一致。
function servePublicDir(dir) {
  return {
    name: 'serve-public-dir',
    configureServer(server) {
      const root = path.resolve(server.config.root, dir)

      server.middlewares.use((req, res, next) => {
        if (req.method !== 'GET' && req.method !== 'HEAD') return next()
        if (req.url?.startsWith('/@') || req.url?.startsWith('/__')) return next()

        let pathname
        try {
          pathname = decodeURIComponent((req.url || '').split('?')[0])
        } catch {
          return next()
        }
        if (!pathname.startsWith('/') || pathname.includes('\0')) return next()

        const file = path.resolve(root, `.${pathname}`)
        if (file !== root && !file.startsWith(root + path.sep)) return next()

        let stat
        try {
          stat = fs.statSync(file)
        } catch {
          return next()
        }

        const target = stat.isDirectory() ? path.join(file, 'index.html') : file
        if (stat.isDirectory()) {
          try {
            stat = fs.statSync(target)
          } catch {
            return next()
          }
        }
        if (!stat.isFile()) return next()

        res.setHeader('Content-Type', MIME_TYPES[path.extname(target).toLowerCase()] || 'application/octet-stream')
        res.setHeader('Content-Length', stat.size)
        res.setHeader('Cache-Control', 'no-cache')
        if (req.method === 'HEAD') {
          res.end()
          return
        }
        fs.createReadStream(target).pipe(res)
      })
    },
  }
}

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [
    uni(),
    servePublicDir(publicDir),
    // uni 的 H5 开发服务器会用 manifest 里的标题覆盖 index.html，
    // 而模板标题为空时会出现白板标题。这里统一回写，保证 dev/build 标题一致。
    {
      name: 'app-index-title',
      transformIndexHtml: {
        order: 'post',
        handler(html) {
          return html.replace(/<title>[\s\S]*?<\/title>/, `<title>${appTitle}</title>`)
        },
      },
    },
  ],
  publicDir,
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
