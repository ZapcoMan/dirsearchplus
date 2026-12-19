# 更新日志 (Change Log)

> 本文档从主 [README](../README.md) 抽离，集中记录 dirsearchPlus 的版本变更与历史提交。
> 返回文档目录：[docs/README.md](README.md)

格式参考 [Keep a Changelog](https://keepachangelog.com/)，版本号与代码中 `lib/core/settings.py` 的 `VERSION` 保持一致（`<主>.<次>.<修订>`）。

> **编号说明**：所有版本号以代码 `lib/core/settings.py` 的 `VERSION` 为准，并按发布顺序从当前版本依次递减 1 排布（当前 `[1.5.13]`，上一版 `[1.5.12]`，以此类推）。早期文档中的 `0.1.x`、以及 dirsearch 引擎时期的 `3.x` / `2023.x` 记录，均已统一映射到该连续序列。

## [1.5.13] - 命令行选项整合与稳定性修复

### 新增功能
- 模块开关统一为布尔参数：`-b` / `-j` / `-z`（`--fingerprint`，别名 `--zwsb`）/ `-p` / `--swagger` 直接写出即启用，兼容旧式 `yes/no` 写法（不区分大小写，非法值报错）
- 新增 `--subfinder` 开关：子域名爆破可单独启用/关闭，`-a` / `--all` 现包含全部 6 个模块（含子域名）
- `--debug` / `--secure` / `--insecure` 并入统一命令行解析（可在 `--help` 中查看），不再于启动时从 argv 手工剥离；`--secure` 与 `--insecure` 互斥

### 缺陷修复
- 修复 `--secure` / `DIRSEARCHPLUS_VERIFY_TLS=1` 对主扫描引擎不生效的问题（`requester.py` 硬编码 `verify=False`）；403 绕过（`pass403.py`）与 Swagger 扫描的请求现统一跟随 `VERIFY_TLS` 开关
- 修复 Clash 模式 SSL 错误提示中环境变量语义写反的问题（原提示照做会适得其反）
- Swagger 扫描的 chromedriver 改为优先从项目根目录解析，避免在不可信工作目录中被同名文件劫持
- 修正 `docs` 与 README 中 `-d yes` 启用子域名的错误说法（`-d` 实为 `--data` 请求数据参数）
- 修复 `config.ini` 配置 `[connection] proxy` 时代理字符串被按字符拆分（`list()`）导致请求失效的问题
- 修复 `resources/bypass403_url.txt` 写入与 `dir_file_path.txt` 读取依赖当前工作目录的问题，统一基于 `SCRIPT_PATH` 定位
- 统一全部运行产物路径到项目根（`SCRIPT_PATH`）：`403list.txt`、`jsfind403list.txt`、`reports/`（JSFinder CSV 与敏感信息报告）、`resources/qc_<域名>.txt`、Swagger 的 `debug.log` 与 Excel 报表，消除从任意工作目录启动时的断链（涉及 `controller` / `JSFinder` / `pass403` / `pass403_optimized` / `qc` / `options` / `swagger`）
- 修复 IPv6 目标不可用：`Controller.set_target` 改用 `urlparse` 的 `hostname`/`port` 解析并保留 URL 方括号写法；`common.iprange` 先判断 IPv6 再构造网络，修复 `--cidr` 解析 IPv6 CIDR 报错
- 修复 Swagger 1.2 资源列表无法识别：`check_url_type` 将 `apis` 分支提级，含 `apis` 的 Swagger 1.2 资源列表可正确路由到 `resource_v1`
- 修复 403 结果去重异常：`qc.py` 按 `SIZE` 数值精确匹配（避免 `SIZE: 12` 误匹配 `SIZE: 123`），按域名重置去重集合并跳过空 URL
- 移除 `lib/utils/crawl.py` 三个无上限 `@lru_cache(maxsize=None)`，避免长扫描时缓存响应体导致内存持续增长
- 修复日志轮转默认不生效：`log_file_size` 默认改为 `50000000`（50MB），`data.py` 与 `options.py` 读取配置的默认值同步
- 运行产物 `lib/ehole/ehole.txt` 取消 git 跟踪并加入 `.gitignore`
- 修正默认请求头 `accept-rncoding` 拼写为 `accept-encoding`
- 将仅 Swagger 使用的浏览器/报表依赖（selenium、openpyxl 及 trio/websocket 等传递依赖）从 `requirements.txt` 移出，统一由 `requirements-browser.txt` 提供

### 改进优化
- 主流程只解析一次命令行选项并传递给各阶段，移除各阶段重复解析及反复清空重写 `resources/bypass403_url.txt` 的副作用
- 删除 `swagger.py` 中重复的 `__main__` 参数解析死代码块
- 配置来源收敛：依赖检查段 `[options]` 并入 `config.ini`，移除废弃的 `options.ini`
- 补齐 `lib/core/data.py` 默认配置键（模块开关 / Clash 相关），修正 `maxtime` → `max_time` 键名不一致
- 文档同步：README/docs 中 TLS 校验默认值更正为默认开启；移除已废弃的 `PACKER_FUZZER_REF` 覆盖说明，改为固定提交锁定描述；补齐 IPv6、运行产物路径约定、完整性校验、日志轮转、认证/过滤参数、字典规模与内置模块归属等说明（2026-12-19）

## [1.5.12] - 稳定性与安全加固

### 新增功能
- 新增运行时开关 `--debug` / `--secure` / `--insecure` 及环境变量 `DIRSEARCHPLUS_DEBUG` / `DIRSEARCHPLUS_INSECURE` / `DIRSEARCHPLUS_VERIFY_TLS`，集中控制日志与 TLS 校验（该版本 TLS 默认不校验，自 1.5.13 起改为默认开启）
- 新增 `PACKER_FUZZER_REF` 以锁定 Packer-Fuzzer 克隆来源，并对运行时克隆做浅克隆 + 入口脚本完整性校验（该环境变量覆盖能力已在 1.5.13 移除，改为锁定固定提交 SHA）
- 新增 `requirements-browser.txt`，将浏览器/报表相关可选依赖与核心依赖分离
- 扫描流水线阶段化容错：单个阶段异常（含 `sys.exit`）不再中断整条流水线，并输出各阶段耗时

### 缺陷修复
- 修复 403 绕过（`pass403.py`）`createNewHeaders` 空实现导致头部绕过静默失效；修正 `locals()` 动态赋值不可靠问题
- 修复 JS 发现的 403 路径拼接丢失前导斜杠且截断多级路径，导致绕过请求命中畸形 URL 的问题（改用 `urlparse`）
- 修复 SubFinder 子进程管道死锁：`Popen` 只 poll 不读取管道，大输出会挂起（改为流式读取并合并 stderr）
- 修复报告路径文件 `dir_file_path.txt` 在文件名去重调整之前写入、导致指向错误文件的问题
- 修复 JSFinder 在 `reports/` 目录缺失时写 CSV/敏感信息文件崩溃的问题（自动创建目录）
- 将多处静默 `except: pass` 补充为日志记录；`single_403pass.py` 不再吞掉异常
- 修正 README 中错误的入口文件名（`dirsearchX.py` → `dirsearchplus.py`）

## [1.5.11] - 新功能集成

### 新增功能
- 集成参数污染检测模块（HPP/HFP），用于检测 URL 参数重复 key、JSON 重复字段、表单 key 重复、数组展开解析差异及 Spring MVC 参数绑定漏洞等场景
- 集成 SubFinder 子域名扫描模块，用于发现目标的子域名信息
- 添加 `-d yes` 参数启用子域名扫描功能（历史说明有误：`-d` 实为 `--data`，并未启用子域名，见 [1.5.13] 更正）
- 集成 SSRF 深度探测功能，自动检测服务端请求伪造漏洞
- 集成动态 API 枚举功能，基于行为推断发现隐藏 API
- 优化各模块间的数据传递和协调工作

## [1.5.10] - by ZapcoMan

### 新增功能
- 集成 SubFinder 子域名扫描模块，用于发现目标的子域名信息
- 添加 `-d yes` 参数启用子域名扫描功能（历史说明有误：`-d` 实为 `--data`，并未启用子域名，见 [1.5.13] 更正）
- 优化各模块间的数据传递和协调工作

## [1.5.9] - by ZapcoMan

### 新增功能
- 集成 Packer-Fuzzer 模块，用于前端打包器检测和模糊测试
- 集成 Swagger 未授权访问扫描功能
- 添加多个专用 API 字典文件：
  - `db/api-endpoints.txt`：通用 API 端点字典
  - `db/spring-boot-endpoints.txt`：Spring Boot 专用字典
  - `db/spring-boot-actuator.txt`：Spring Boot Actuator 字典
  - `db/ruoyi-endpoints.txt`：RuoYI 框架字典

### 改进优化
- 优化 403 绕过功能，提供单独路径绕过能力
- 改进 JSFinder 模块，增强子域名发现功能
- 统一各模块日志输出格式，与 dirsearch 保持一致
- 修复 ehole 模块中"系统找不到指定的路径"错误问题
- 修复 Packer-Fuzzer 模块导入错误问题

### 使用说明更新
- 添加 `-p yes` 参数启用 Packer-Fuzzer 模块
- 添加 `--swagger yes` 参数启用 Swagger 扫描
- 添加 `-a` 或 `--all` 参数一键启用所有模块
- 更新 API 接口扫描指南和使用示例

## [1.5.8] - 全模块一键启用

### 新增功能
- 添加 `-a` 或 `--all` 参数，可一键启用所有功能模块

## [1.5.7] - Packer-Fuzzer 与 Swagger 集成

### 新增功能
- 集成 Packer-Fuzzer 模块，用于前端打包器检测和模糊测试
- 集成 Swagger 未授权访问扫描功能

## [1.5.6] - 单路径 403 绕过

### 改进优化
- 优化原版 403bypasser，支持单独对某一指定路径进行 403 绕过
- 添加 `single_403pass.py` 脚本，可对单个 URL 的指定路径进行 403 绕过

## 历史提交记录

根据 git 历史记录，主要更新包括：

1. **feat(ParameterPollution)**：集成参数污染检测功能
   - 添加 ParameterPollutionDetector 模块，用于 HTTP 参数污染检测
   - 实现 URL 参数重复 key、JSON 重复字段、表单 key 重复、数组展开解析差异及 Spring MVC 参数绑定漏洞检测
   - 集成到 Packer-Fuzzer 扫描流程中，自动检测参数处理差异引起的安全问题

2. **feat(SubFinder)**：集成子域名扫描功能
   - 添加 SubFinder 模块，用于子域名爆破扫描
   - 集成 subfinder-x.exe 工具，支持 HTTP 扫描和指纹识别
   - 优化文件路径处理，确保在不同环境下都能正确运行
   - 统一控制台输出格式，增强可读性与调试便利性

3. **feat(Packer-Fuzzer)**：集成自定义日志系统并优化错误处理
   - 在多个模块中引入并使用 Packer-Fuzzer 自带的 CreatLog 日志系统
   - 为 HTML 检查过程添加异常捕获和错误日志记录
   - 统一控制台输出格式，增强可读性与调试便利性
   - 更新语言配置文件中的提示文本内容
   - 优化代理测试模块的异常处理逻辑
   - 规范化代码注释与日志输出内容的表述方式

4. **feat(cli)**：添加全模块启动选项
   - 添加 `-a` 或 `--all` 参数，可一键启用所有功能模块（bypass, jsfind, zwsb, packer-fuzzer, swagger, subfinder）

5. **feat(core)**：增强终端输出功能并优化日志显示

6. **feat(dirsearchplus)**：优化 JsFind 和 Packer-Fuzzer 功能并改进输出格式

7. **feat(ehole)**：更新指纹识别规则并优化扫描输出格式

---

返回主文档：[README](../README.md) ｜ 文档目录：[docs/README.md](README.md)
