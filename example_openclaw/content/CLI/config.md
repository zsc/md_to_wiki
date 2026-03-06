---
title: config
aliases:
  - config
type: CLI
status: stable
created: 2026-03-06
infobox:
  用途: 查看生效配置（含覆盖来源）
  相关:
    - 配置约定
    - 审计日志
---

config：查看生效配置（含覆盖来源）。

## 核心要点
- 先把边界写清楚：输入、输出、权限与失败策略。
- 尽量可重复：同输入应得到稳定结果（或可解释差异）。
- 先保守再扩展：宁可少做，不要越权。

## 示例
```bash
openclaw config show
```

## 相关
- [[配置约定]]
- [[审计日志]]
