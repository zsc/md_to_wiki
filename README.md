# mdwiki

将一个目录里的多篇互相引用的 Markdown 文档构建成「Wikipedia 风格」的纯静态 HTML 站点（无网络依赖）。

## 快速开始

1) 准备内容目录（默认 `content/`），递归放置 `.md` 文件。

2) 构建：

```bash
python -m mdwiki build --src content --out html
```

或使用配置文件：

```bash
python -m mdwiki build --config mdwiki.example.yml
```

## 示例

- `example_test/`：小型示例内容（用于快速验证）
  - 构建：`python -m mdwiki build --config example_test/mdwiki.yml`
  - 输出：`example_test/html/index.html`
- `example_linux/`：中文 Linux 命令行工具百科（约 100 页，抓核心）
  - 构建：`python -m mdwiki build --config example_linux/mdwiki.yml`
  - 输出：`example_linux/html/index.html`
- `example_openclaw/`：中文 OpenClaw 概念百科（约 100 页，抓核心）
  - 构建：`python -m mdwiki build --config example_openclaw/mdwiki.yml`
  - 输出：`example_openclaw/html/index.html`

构建产物：

- `html/index.html`
- `html/assets/site.css`
- `html/assets/site.js`
- `html/assets/build-report.json`
- `html/*.html`（每篇 Markdown 对应一个页面）

## 配置

参考 `mdwiki.example.yml`。

常用项：

- `site_lang`: `zh-CN` 可启用中文 UI 文案
- 派生页（构建后会生成）：
  - `topic-index.html`（主题页索引）
  - `table-index.html`（表格视图索引）
  - `disambig-index.html`（消歧页索引）

## 测试

```bash
pytest
```
