---
title: Shell 工具
aliases:
  - shell tool
  - Shell 工具
type: 工具
status: stable
created: 2026-03-06
infobox:
  用途: 执行命令行并捕获 stdout/stderr
  相关:
    - 沙箱
    - 超时
    - 审计日志
---

Shell 工具：执行命令行并捕获 stdout/stderr。

## 核心要点
- 先把边界写清楚：输入、输出、权限与失败策略。
- 尽量可重复：同输入应得到稳定结果（或可解释差异）。
- 先保守再扩展：宁可少做，不要越权。

## 相关
- [[沙箱]]
- [[超时]]
- [[审计日志]]
