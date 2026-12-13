// src/utils/markdown.js
import MarkdownIt from 'markdown-it';
import { katex } from '@mdit/plugin-katex';
// #ifdef H5
import DOMPurify from 'dompurify';
// #endif
// 千万别删这行，否则公式会变成乱码字体
import 'katex/dist/katex.min.css';

// 1. 初始化 markdown-it
const md = new MarkdownIt({
    html: true,      // 允许 HTML 标签
    linkify: true,   // 自动把网址转成链接
    breaks: true,    // 允许直接回车换行（聊天场景必备！）
});

// 2. 挂载 KaTeX 插件
md.use(katex, {
    throwOnError: false, // AI 生成了一半的公式语法错误时，不阻断整个渲染
    delimiters: 'all',
});

// 3. 代码块里的 SVG 也要还原成图片
// 模型经常把整张图写成 ```svg / ```xml / ```html 代码块，markdown-it 会把它当代码转义，
// 页面上只剩一堆源码。这里把「内容以 <svg 开头的代码块」直接输出成真正的 SVG。
const defaultFence = md.renderer.rules.fence;
md.renderer.rules.fence = (tokens, idx, options, env, self) => {
    const content = tokens[idx].content || '';
    if (/^\s*(?:<\?xml[^>]*>\s*)?<svg[\s>]/i.test(content)) {
        return `<div class="svg-figure">${content}</div>\n`;
    }
    return defaultFence(tokens, idx, options, env, self);
};

// 4. 规范化裸 <svg> 块
// markdown-it 的 HTML 块遇到空行就结束。模型生成的 SVG 内部经常夹空行，
// 或者紧跟在「如下图：」后面（行内 HTML 不会开启 HTML 块），
// 结果 <svg> 被拆成好几段、标签被浏览器提前闭合，整张图就渲染不出来。
// 这里统一把 SVG 压成「前后有空行、内部无空行」的独立块。
const SVG_BLOCK = /<svg\b[^>]*>[\s\S]*?<\/svg>/gi;

function normalizeSvgBlocks(text) {
    return text.replace(SVG_BLOCK, (svg) => {
        const compact = svg.replace(/\r\n?/g, '\n').replace(/\n[ \t]*\n+/g, '\n');
        return `\n\n${compact}\n\n`;
    });
}

// 5. 放开 SVG 常用属性/命名空间，避免 DOMPurify 把图形细节清掉
const SANITIZE_CONFIG = {
    ADD_ATTR: [
        'xmlns',
        'xmlns:xlink',
        'xlink:href',
        'viewBox',
        'preserveAspectRatio',
        'dominant-baseline',
        'text-anchor',
        'marker-start',
        'marker-mid',
        'marker-end',
        'paint-order',
        'vector-effect',
        'shape-rendering',
        'color-interpolation-filters',
    ],
};

// 6. 导出渲染函数
export function renderMarkdown(text) {
    if (!text) return '';
    const rawHtml = md.render(normalizeSvgBlocks(String(text)));
    // H5 用 DOMPurify 清洗；App/小程序的逻辑层没有 DOM，DOMPurify 不可用
    // #ifdef H5
    return DOMPurify.sanitize(rawHtml, SANITIZE_CONFIG);
    // #endif
    // #ifndef H5
    return rawHtml;
    // #endif
}
