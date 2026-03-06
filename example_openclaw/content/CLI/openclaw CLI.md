---
title: openclaw CLI
aliases:
  - cli
  - openclaw CLI
type: CLI
status: stable
created: 2026-03-06
infobox:
  用途: 统一入口：init/run/build/eval 等子命令
  相关:
    - init
    - run
    - build
    - config
    - doctor
---

openclaw CLI：统一入口：init/run/build/eval 等子命令。

## 核心要点
- 先把边界写清楚：输入、输出、权限与失败策略。
- 尽量可重复：同输入应得到稳定结果（或可解释差异）。
- 先保守再扩展：宁可少做，不要越权。

## 常见用法
```bash
openclaw --help
openclaw run
openclaw eval
```

## 相关
- [[init]]
- [[run]]
- [[build]]
- [[config]]
- [[doctor]]
