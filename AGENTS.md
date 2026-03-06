# SPEC: 将一组互相引用的 Markdown 转换为 Wikipedia 风格的静态 HTML 站点

## 1. 目标

把一个目录中的多篇 Markdown 文档程序化转换成一个静态站点，输出到 `html/` 目录。

站点特征：

- 每篇 Markdown 生成一个独立 HTML 页面。
- 生成一个首页 `html/index.html`。
- 页面整体风格接近 Wikipedia：正文区、右侧 infobox、目录、站内导航、页内锚点、交叉链接。
- 支持文档之间的互相引用，不要求源文档必须使用严格的 WikiWord 标题或严格 WikiWord 形态的提及。
- 对“未显式链接但明显是在提及其他页面”的文本，做尽可能稳妥的自动链接。
- 构建结果应为纯静态站点，可直接本地打开或部署到任意静态托管环境。

---

## 2. 背景与核心问题

现有 Markdown 文档是“类似 wiki 的知识库”，但并不规范：

- 有的文档标题不是 WikiWord。
- 有的提及不是 `[[WikiWord]]` 或标准化页面名，而是自然语言提法、别名、中文名称、带空格名称、大小写不同、带标点或括号的变体。
- 文档之间可能已经存在标准 Markdown 链接，也可能只有纯文本提及。

因此，这个项目不能依赖“严格 WikiWord 才能建链”的假设，必须建立**标题/别名索引 + 文本规范化 + 稳妥的自动链接策略**。

---

## 3. 范围

### 3.1 必做

1. 递归扫描输入目录中的 `.md` 文件。
2. 解析每个文档的标题、front matter、正文、链接、标题层级。
3. 为每个文档建立 canonical page record（规范页面记录）。
4. 生成站点级页面索引与别名索引。
5. 将文档渲染为 HTML。
6. 把内部链接统一改写为站内 HTML 链接。
7. 对未显式链接的纯文本提及进行自动链接（仅在“高置信且无歧义”时）。
8. 生成 Wikipedia 风格页面布局，包括：
   - 顶部页面标题
   - 右侧 infobox（若存在可抽取结构化信息）
   - 自动目录 TOC
   - 正文内容
   - 站内导航
   - 指向页面 / 被引用页面区块
9. 生成首页 `html/index.html`，展示站点说明、页面目录、分类/分组导航。
10. 生成构建报告，列出：
    - 总页面数
    - 成功解析的链接数
    - 自动链接数
    - 未解析引用
    - 歧义引用
    - 缺失标题页面

### 3.2 可选但推荐

1. 客户端全文搜索（纯前端，基于生成的 JSON 索引）。
2. 页面别名跳转页。
3. “最近更新”区块。
4. 简单分类系统（基于 front matter 或目录结构）。
5. 反向链接（backlinks）统计展示。

### 3.3 非目标

1. 不做在线 CMS。
2. 不做数据库。
3. 不做服务端渲染。
4. 不依赖外部网络资源才能正常浏览。
5. 不使用 LLM 在构建时“臆造”页面关系或 infobox 字段。

---

## 4. 实现约束

1. **优先遵循现有仓库技术栈。**
   - 如果仓库已经明显是 Node/TypeScript 项目，则沿用该栈。
   - 如果没有明确栈，默认用 Python 实现。
2. **必须使用成熟的 Markdown 解析器**，不要用纯正则直接解析整篇 Markdown。
3. 运行时不得依赖网络。
4. 输出必须是静态文件：HTML/CSS/JS/图片/JSON。
5. 生成结果必须可重复构建。
6. 代码应包含基础测试，至少覆盖：
   - 标题解析
   - 内链改写
   - 别名匹配
   - 自动链接避错
   - 中文/CJK 文本中的提及识别
7. 构建脚本必须可通过一个明确命令运行。

---

## 5. 输入与输出

### 5.1 输入

假设输入为一个目录，例如：

```text
content/
  Alpha.md
  People/
    张三.md
  Concepts/
    Event Loop.md
    异步模型.md
```

源 Markdown 可能包含：

- YAML front matter
- ATX 标题（`# 标题`）
- 标准 Markdown 链接（`[text](./foo.md)`）
- wiki 风格链接（如 `[[Foo]]`，若仓库里原本有）
- 纯文本提及（未加链接）
- 图片、表格、引用块、代码块

### 5.2 输出

输出目录结构至少应为：

```text
html/
  index.html
  assets/
    site.css
    site.js
    search-index.json        # 可选
    build-report.json
  Alpha.html
  Zhang-San.html
  Event-Loop.html
  Yi-Bu-Mo-Xing.html         # 或其他稳定 slug
```

要求：

- 首页固定为 `html/index.html`
- 每篇文档一个 HTML 页面
- slug 必须稳定、可重复、可 URL 安全
- CSS 与 JS 本地化

---

## 6. 页面数据模型

为每个 Markdown 页面建立如下逻辑数据结构：

```ts
Page {
  sourcePath: string
  outputPath: string
  canonicalTitle: string
  slug: string
  aliases: string[]
  summary?: string
  category?: string
  headings: Heading[]
  rawMarkdown: string
  htmlContent: string
  infobox: Record<string, string | string[]>
  outgoingLinks: Link[]
  incomingLinks: Link[]
  unresolvedMentions: Mention[]
}
```

### 6.1 canonicalTitle 规则

按以下优先级确定页面规范标题：

1. YAML front matter 中的 `title`
2. 文档第一个 H1
3. 文件名（去扩展名）

### 6.2 aliases 规则

页面别名至少应包括：

1. `aliases` front matter（若存在）
2. 文件名原文
3. canonicalTitle
4. canonicalTitle 去括号版本
5. 大小写/全半角/空白规范化后的等价变体（逻辑匹配时使用，不一定都要写回）

### 6.3 slug 规则

- slug 与标题解耦。
- slug 一旦生成必须稳定。
- 推荐优先使用文件相对路径派生，避免同名页面冲突。
- 需要做 URL 安全处理。
- 中文 slug 可以：
  - 直接 URL encode；或
  - 转拼音；或
  - 转稳定 hash 前缀 + 可读文本。
- 不论采用哪种方案，都必须**全站一致**且可重复。

推荐：

- 若仓库已有现成 slug 约定，则沿用。
- 否则优先使用“相对路径 + 规范化”的 slug，避免标题改动导致链接漂移。

---

## 7. 链接解析与自动链接策略

这是本项目最重要的部分。

### 7.1 必须支持的内部链接来源

1. 标准 Markdown 内链
   - `[Foo](./Foo.md)`
   - `[概念](../Concepts/Event Loop.md)`
2. wiki 链接（若存在）
   - `[[Foo]]`
   - `[[Foo|显示文本]]`
3. 纯文本提及
   - 例如正文出现“事件循环”“张三”“异步模型”，即使没有显式链接，也应该在高置信条件下自动链接到对应页面。

### 7.2 解析优先级

对一个潜在提及，按以下优先级决策：

1. **显式 Markdown / wiki 链接优先**，绝不覆盖。
2. 别名精确匹配（规范化后）
3. 别名最长匹配优先
4. 同长度时优先 canonicalTitle 精确命中
5. 若仍冲突，则判定为歧义，不自动链接，只写入报告

### 7.3 文本规范化规则

建立一个统一的 normalize 函数，用于标题、别名、纯文本提及匹配：

1. Unicode NFKC 规范化
2. 大小写折叠（casefold）
3. 去除首尾空白
4. 合并连续空白为单空格
5. 处理中英文常见标点等价形式
6. 可选：去掉标题末尾括号补充信息用于弱匹配
   - 例如 `Foo (library)` → `Foo`
   - 但只能作为次级匹配，不能覆盖更精确结果

### 7.4 CJK / 中文支持

不能假设文本按空格分词。

自动链接必须支持中文、日文、韩文以及中英混排场景。不能只依赖英文单词边界（word boundary）。

推荐实现：

1. 先建立别名词典（alias trie 或 Aho-Corasick 自动机）。
2. 在**纯文本节点**上做最长匹配扫描。
3. 跳过以下区域：
   - 代码块
   - 行内代码
   - 已有链接文本
   - URL
   - HTML 标签属性
   - 标题锚点生成逻辑中不应改写的区域
4. 对命中的候选别名做歧义消解。

### 7.5 自动链接安全规则

只在以下条件同时满足时进行自动链接：

1. 命中某个页面别名
2. 该别名对应唯一页面，或有明确优先级可稳定消解
3. 命中位置不在代码、链接、URL、HTML 属性中
4. 不是明显的普通词误伤
5. 不会在同一小段文本中产生密度过高的重复链接

### 7.6 自动链接频率限制

为避免页面“满屏蓝链”：

- 同一页面别名在同一段落首次出现时优先链接。
- 后续重复出现可不链接，或只在相隔较远段落再次链接。
- 页面标题本身如果已经是 H1，不要在 H1 内再自链接。

### 7.7 歧义处理

当一个提及可能指向多个页面时：

- 不自动链接
- 在 `build-report.json` 中记录：
  - 提及文本
  - 出现页面
  - 候选目标列表
  - 原文上下文片段

### 7.8 缺失页面处理

若源文档显式链接到不存在页面：

- 仍保留可见文本
- 将链接渲染为 `class="broken-link"` 的不可跳转样式，或跳转到站内“未找到”说明页
- 在构建报告中记录 broken links

---

## 8. Infobox 抽取规则

### 8.1 抽取来源优先级

1. YAML front matter 中的结构化字段
2. 文档开头的“键值表”或 Markdown 表格
3. 明确标记为 metadata / infobox 的区块

### 8.2 推荐 front matter 形式

支持类似：

```yaml
---
title: 事件循环
aliases:
  - Event Loop
  - event loop
type: 概念
status: stable
created: 2024-01-01
related:
  - 异步模型
infobox:
  领域: 编程语言
  适用范围: JavaScript, Python
  关键词:
    - 调度
    - 非阻塞
---
```

### 8.3 Infobox 渲染规则

- 页面右侧展示
- 如果没有结构化数据，则不强行生成
- 支持字符串、列表、日期、内部链接值
- 若值能匹配到站内页面，应渲染为内部链接
- 空值字段不显示

### 8.4 自动抽取边界

- 不要从普通正文里“猜测” infobox 字段
- 不要使用启发式把大段自然语言硬拆成键值
- 无法可靠抽取时宁可省略 infobox

---

## 9. 页面布局与视觉风格

整体风格参考 Wikipedia，但不需要逐像素复刻。

### 9.1 每页结构

```text
Top bar / site header
Left or top navigation
Main content column
Right infobox column
Footer
```

### 9.2 页面元素

每个页面至少包含：

1. 站点标题 / 返回首页入口
2. 页面标题
3. 页面元信息（可选：源文件路径、分类、更新时间）
4. 目录 TOC
5. 正文
6. 右侧 infobox（若有）
7. “链接到此页 / 相关页面 / 反向链接”区块
8. 页脚

### 9.3 样式要求

- 尽量简洁、可读、偏百科风格
- 正文宽度适中
- 链接颜色、表格、引用块、代码块样式清晰
- infobox 有明显边框与标题区
- broken links 有明显但不过分刺眼的样式
- 支持深色模式可选，但不是必需

### 9.4 目录锚点

- 所有标题生成可跳转锚点
- TOC 自动生成
- 同名标题锚点需去重

---

## 10. 首页要求

生成 `html/index.html`，内容至少包括：

1. 站点名称
2. 站点简介（若有 README / front matter / 配置文件可提取，否则用简短默认文案）
3. 全站页面列表（按字母、目录或分类分组）
4. 热门/核心页面（可按链接度排序）
5. 分类导航或目录树导航
6. 构建时间与统计信息

可选：

- 最近更新页面
- 标签云
- 全文搜索框

---

## 11. 资源处理

### 11.1 图片

- 保留 Markdown 图片
- 复制或重写资源路径到 `html/assets/` 或等效目录
- 相对路径必须在输出站点中有效

### 11.2 代码块

- 保持原样渲染
- 支持基本高亮（可选）
- 代码块内不进行自动链接

### 11.3 表格

- 正常渲染为 HTML table
- 若表格被识别为 infobox 来源，则正文中可避免重复渲染同一份元数据

---

## 12. 配置能力

提供一个简单配置文件，例如：

```yaml
site_name: My Wiki
source_dir: content
output_dir: html
base_url: /
auto_link_plain_mentions: true
max_auto_links_per_paragraph: 3
infobox_frontmatter_keys:
  - infobox
  - type
  - status
  - created
ignore_dirs:
  - .git
  - node_modules
ignore_files: []
```

配置项至少支持：

- 源目录
- 输出目录
- 站点名称
- 是否启用纯文本自动链接
- 忽略目录/文件
- 首页分组方式
- slug 策略（若需要）

---

## 13. 构建流程

构建流程应清晰分层，不要把所有逻辑塞进一个脚本。

推荐阶段：

1. **Discover**
   - 扫描 Markdown 文件
2. **Parse**
   - 解析 front matter、标题、链接、正文 AST
3. **Index**
   - 构建页面索引、slug 索引、alias 索引
4. **Resolve**
   - 解析显式链接
   - 识别纯文本提及
   - 做歧义消解
5. **Render**
   - 生成 HTML
   - 注入 TOC、infobox、导航、backlinks
6. **Emit**
   - 写入 `html/`
   - 输出 CSS/JS/JSON 报告
7. **Validate**
   - 检查 broken links、slug 冲突、空标题页面

---

## 14. CLI / 命令要求

必须提供一个明确的本地构建命令。若没有现有项目规范，默认满足以下之一：

### Python 方案

```bash
python -m mdwiki build --src content --out html
```

或

```bash
python build_wiki.py --src content --out html
```

### Node 方案

```bash
npm run build-wiki -- --src content --out html
```

命令执行后必须：

- 清理或更新输出目录
- 重新生成所有页面
- 输出 build report
- 在终端打印摘要统计

---

## 15. 验收标准

以下条件全部满足才算完成：

1. 输入目录中的每个 Markdown 页面都生成对应 HTML 页面。
2. 存在 `html/index.html`。
3. 显式内部链接被正确改写为站内 HTML 链接。
4. 对非 WikiWord 的标题和提及，能通过标题/别名索引完成稳妥建链。
5. 中文/CJK 内容中的页面提及可以被识别，不依赖空格分词。
6. 歧义提及不会乱链，而是记录到报告中。
7. 不会在代码块、URL、已存在链接内重复自动加链。
8. 页面具有基础 Wikipedia 风格布局，包括导航、TOC、infobox（若可抽取）。
9. 构建结果纯静态、无网络依赖。
10. 提供基础测试与使用说明。

---

## 16. 建议测试用例

至少覆盖以下场景：

### 16.1 标题来源

- front matter 有 `title`
- 没有 `title` 但有 H1
- 两者都没有，只能回退到文件名

### 16.2 显式链接改写

- 相对路径链接到同目录
- 链接到父目录页面
- 链接带锚点

### 16.3 非 WikiWord 自动链接

- 标题为 `Event Loop`
- 文中出现 `event loop`
- 文中出现 `事件循环`
- 三者都指向同一页面

### 16.4 中文别名匹配

- 页面标题：`异步模型`
- 文中句子：`这种异步模型适合 IO 密集任务`
- 应能正确链接

### 16.5 歧义

- 两个页面都拥有别名 `Apple`
- 正文出现 `Apple`
- 不自动链接，写入歧义报告

### 16.6 误伤规避

- 代码块中的 `Event Loop`
- URL 中的 `Event-Loop`
- 已有链接文本中的 `Event Loop`
- 均不重复自动链接

---

## 17. 交付物

完成后应至少包含：

1. 构建器源码
2. 配置文件样例
3. `README` 使用说明
4. `html/` 输出结果（或可通过命令生成）
5. `build-report.json`
6. 基础测试

---

## 18. Agent 执行指令

1. 先阅读仓库结构，判断现有主技术栈。
2. 若已有站点生成框架，优先在现有框架中实现，而不是重复造轮子。
3. 若没有明确框架，按本 SPEC 独立实现最小可用构建器。
4. 先完成“索引 + 链接解析 + HTML 渲染”主链路，再补充搜索和美化。
5. 任何不确定之处，优先选择：
   - 稳定
   - 可重复
   - 不误链
   - 不臆造内容
6. 自动链接的设计原则是：**宁可少链，不可乱链。**
7. 输出时务必附带构建报告，方便人工审查别名冲突与未解析项。

---

## 19. 最小里程碑

### M1

- 扫描 Markdown
- 解析标题
- 生成每页 HTML
- 生成首页

### M2

- 显式内部链接改写
- slug 稳定化
- 基本导航与 TOC

### M3

- 别名索引
- 纯文本自动链接
- 歧义报告

### M4

- infobox 抽取
- backlinks
- 样式优化
- 测试补全

---

## 20. 一句话定义成功结果

给定一堆“不完全规范、互相提及、含中文/别名/非 WikiWord 标题”的 Markdown 文档，执行一次构建命令后，可以得到一个带首页、页面导航、右侧 infobox、正确内链、可审计自动链接结果的 Wikipedia 风格静态 HTML 站点。
