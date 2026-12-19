# dirsearchPlus 文档中心

<div align="center">

**dirsearchPlus 详细说明文档目录**

从主 [README](../README.md) 抽离的深入内容，按主题归档于此。

</div>

---

## 📚 文档目录

| 文档 | 内容 | 适合谁 |
|------|------|--------|
| [modules.md](modules.md) | 各增强模块详解：403 绕过、JS 收集、指纹、Packer-Fuzzer、Swagger、子域名、参数污染、SSRF、动态 API；含 IPv6、产物路径约定与完整性校验 | 想逐个了解模块用法与产物落盘位置 |
| [api-scanning.md](api-scanning.md) | API 接口扫描指南：框架专用字典规模、响应过滤参数、RESTful 策略、认证头与请求头 | 扫描前后端分离 / Java 框架目标 |
| [changelog.md](changelog.md) | 更新日志与历史提交记录（当前版本 [1.5.13]，已与代码 `VERSION` 对齐；含 2026-12-19 稳定性修复） | 想了解版本演进与最近的修复 |

## 🔗 快速跳转

- 返回项目主页：[../README.md](../README.md)
- 环境要求与安装：[README · 快速开始](../README.md#-快速开始)
- 运行开关与安全选项：[README · 运行开关与安全选项](../README.md#-运行开关与安全选项)
- 模块功能详解：[modules.md](modules.md)
- 运行产物与路径约定：[modules.md · 运行产物与路径约定](modules.md#运行产物与路径约定)

## 🗂️ 相关资源

- 字典文件目录：[`db/`](../db)
- 内置词库与白名单：[`db/*_blacklist.txt`](../db)、[`db/sensitive_whitelist.txt`](../db)
- 外部工具：[`lib/ehole`](../lib/ehole)、[`lib/subfinderX`](../lib/subfinderX)、[`lib/Packer-Fuzzer`](../lib/Packer-Fuzzer)
- 二进制完整性清单：[`SHA256SUMS`](../SHA256SUMS)
- 运行产物忽略规则：[`.gitignore`](../.gitignore)

---

*文档同步日期：2026-12-19｜本目录随主 README 维护；新增专题文档时请在上表登记。*
