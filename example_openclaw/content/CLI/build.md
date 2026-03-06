---
title: build
aliases:
  - build
type: CLI
status: stable
created: 2026-03-06
infobox:
  用途: 构建/打包技能与工具元数据（可选）
  相关:
    - 技能打包
    - 工具 Schema
---

build：构建/打包技能与工具元数据（可选）。

## 核心要点
- 先把边界写清楚：输入、输出、权限与失败策略。
- 尽量可重复：同输入应得到稳定结果（或可解释差异）。
- 先保守再扩展：宁可少做，不要越权。

## 示例
```bash
openclaw build
```

## 相关
- [[技能打包]]
- [[工具 Schema]]
