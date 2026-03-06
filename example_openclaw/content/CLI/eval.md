---
title: eval
aliases:
  - eval
type: CLI
status: stable
created: 2026-03-06
infobox:
  用途: 运行评测集，输出回归对比
  相关:
    - 评测与回归
---

eval：运行评测集，输出回归对比。

## 核心要点
- 先把边界写清楚：输入、输出、权限与失败策略。
- 尽量可重复：同输入应得到稳定结果（或可解释差异）。
- 先保守再扩展：宁可少做，不要越权。

## 示例
```bash
openclaw eval --suite core
```

## 相关
- [[评测与回归]]
