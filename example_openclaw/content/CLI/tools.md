---
title: tools
aliases:
  - tools
type: CLI
status: stable
created: 2026-03-06
infobox:
  用途: 管理工具：列出/测试/权限检查
  相关:
    - 工具
    - 工具沙箱
    - 权限模型
---

tools：管理工具：列出/测试/权限检查。

## 核心要点
- 先把边界写清楚：输入、输出、权限与失败策略。
- 尽量可重复：同输入应得到稳定结果（或可解释差异）。
- 先保守再扩展：宁可少做，不要越权。

## 示例
```bash
openclaw tools list
openclaw tools test --name filesystem
```

## 相关
- [[工具]]
- [[工具沙箱]]
- [[权限模型]]
