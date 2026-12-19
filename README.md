# dirsearchPlus

<div align="center">

![Python](https://img.shields.io/badge/Python-3.7%2B-blue)
![Base](https://img.shields.io/badge/Powered%20by-dirsearch-orange)
![Modules](https://img.shields.io/badge/Modules-10%2B-brightgreen)
![License](https://img.shields.io/badge/License-MIT-yellow)

**基于 dirsearch 的 Web 安全扫描增强工具**

一键串联目录扫描、403 绕过、JS 信息收集、指纹识别、前端打包器检测、Swagger 未授权、子域名爆破等多个安全测试模块。

[快速开始](#-快速开始) • [运行开关](#-运行开关与安全选项) • [模块详解](docs/modules.md) • [API 扫描](docs/api-scanning.md) • [更新日志](docs/changelog.md)

</div>

---

## 📖 项目简介

dirsearchPlus 是一个增强版的 Web 路径扫描工具，在原版 [dirsearch](https://github.com/maurosoria/dirsearch) 基础上集成了多个安全测试模块，并将它们编排为一条可容错、可阶段化运行的扫描流水线。

### ✨ 核心特性

- 🛠️ **目录扫描**：基于 dirsearch，支持线程、字典、状态码过滤、递归、IPv4/IPv6 目标与 CIDR 等
- 🔓 **403 绕过**：头部伪造 + URL 重写，支持对单条路径单独绕过
- 🔍 **JS 信息收集**：从 JavaScript 中提取 URL、子域名与敏感信息
- 🧾 **指纹识别**：集成 EHole，识别目标技术框架
- 📦 **前端打包器检测**：集成 Packer-Fuzzer（Webpack 等）
- 🌐 **Swagger 未授权**：对发现的接口做未授权访问测试（支持 Swagger 1.2 与 OpenAPI 2/3）
- 🔍 **子域名爆破**：集成 SubFinder（subfinder-x）
- ⚠️ **参数污染检测**：HPP/HFP 行为差异分析（Packer-Fuzzer 内置，启用 `-p` 时随其运行）
- 🔥 **SSRF 深度探测** & 🧠 **动态 API 枚举**（基于行为推断，Packer-Fuzzer 内置，启用 `-p` 时随其运行）
- 🚀 **一键启用**：`-a` / `--all` 串联全部模块，单阶段异常不中断流水线
- 🔀 **Clash 自动切换IP**：扫描中通过 Clash 外部控制器后台轮转节点，自动更换出口 IP
- 📁 **工作目录无关**：报告与运行产物固定输出到项目目录，从任意工作目录启动均可

### 🧱 技术栈

| 分类 | 技术 / 组件 |
|------|-------------|
| **语言/运行时** | Python 3.7+（开发测试于 3.13） |
| **核心引擎** | dirsearch（`lib/` 下 connection / controller / parse / reports / utils / core） |
| **网络请求** | requests、urllib3、pyOpenSSL、ntlm-auth / requests_ntlm、pyspnego |
| **解析与匹配** | beautifulsoup4、tldextract、validators、chardet |
| **日志/输出** | loguru、colorama、pyfiglet、Jinja2 |
| **浏览器/报表**（可选） | Selenium、openpyxl（供 Swagger 扫描） |
| **外部工具** | EHole（指纹）、subfinder-x（子域名）、Packer-Fuzzer（打包器） |

---

## 🔄 运行流程

```
目录扫描 → JS 信息收集 → 403 绕过测试 → 指纹识别 → Packer-Fuzzer → 子域名爆破 → Swagger 扫描
```

各阶段以流水线方式串联：**单个阶段异常（含 `sys.exit`）不会中断整条流水线**，并会输出每个阶段的耗时。

---

## 🚀 快速开始

### 安装

```bash
# 核心依赖
pip install -r requirements.txt

# 可选：启用 Swagger 扫描的浏览器/报表能力
pip install -r requirements-browser.txt
```

> **环境要求**：最低 Python 3.7（启动时校验），当前开发与测试环境为 Python 3.13。`ehole`、`subfinder-x` 等二进制随仓库提供，执行前按 [SHA256SUMS](SHA256SUMS) 校验完整性（默认失败关闭）；`Packer-Fuzzer` 在首次启用时按需克隆并锁定到固定提交，其依赖会安装到**项目根目录的 `.venv`**，启用 `-p` 前请确保该虚拟环境已存在。

### 基础使用

```bash
# 基础目录扫描
python dirsearchplus.py -u "http://www.example.com/"

# 分别启用 403 绕过 / JS 收集 / 子域名爆破（模块开关为布尔参数，直接写出即启用）
python dirsearchplus.py -u "http://www.example.com/" -b -j --subfinder

# 一键启用所有模块
python dirsearchplus.py -u "http://www.example.com/" -a

# IPv6 目标与 CIDR 扫描（IPv6 URL 使用方括号写法）
python dirsearchplus.py -u "http://[::1]:8080/"
python dirsearchplus.py --cidr 2001:db8::/120
```

### 实战示例（完整流水线 + 递归 + 内容过滤）

```bash
python dirsearchplus.py -u https://target.com -a -r --deep-recursive \
  --recursion-status 200-399 \
  --exclude-text "404" --exclude-text "Not Found" --exclude-text "Error" \
  -t 50 --wordlists .\db\simple_dicc.txt
```

---

## ⚙️ 运行开关与安全选项

在 dirsearch 原有参数之外，本工具额外提供运行时开关，用于日志与 TLS 校验控制。这些开关已并入统一的命令行解析（可通过 `--help` 查看），与其他参数一同解析；也可通过环境变量设置。

| 开关 / 环境变量 | 说明 |
| --- | --- |
| `--debug` 或 `DIRSEARCHPLUS_DEBUG=1` | 启用控制台调试日志（将内部 logger 输出到终端），便于定位各阶段错误 |
| `--secure` 或 `DIRSEARCHPLUS_VERIFY_TLS=1` | 显式开启 TLS 证书校验（默认已开启；对全部扫描请求生效：主扫描引擎、403 绕过、Swagger 等统一跟随） |
| `--insecure` 或 `DIRSEARCHPLUS_INSECURE=1` | 显式关闭 TLS 证书校验（测试自签名/异常证书站点时使用；`DIRSEARCHPLUS_VERIFY_TLS=0` 等价）；与 `--secure` 互斥，同时传入会报错 |
| `DIRSEARCHPLUS_ALLOW_UNVERIFIED_BINARIES=1` | 显式允许放行未通过 `SHA256SUMS` 校验的二进制（默认失败关闭，仅排障/可信环境临时使用，不建议长期开启） |

> **TLS 校验默认开启**。仅在测试自签名/异常证书站点时按需使用 `--insecure`（或 `DIRSEARCHPLUS_INSECURE=1`）临时关闭校验。
>
> **运行日志**：使用 `--log <路径>` 开启日志文件；日志默认按 50MB 轮转（可由 `config.ini` 的 `[output] log-file-size` 覆盖，单位为字节；显式设为 `0` 时不轮转）。
>
> **运行产物路径**：`reports/`、`resources/bypass403_url.txt`、`403list.txt`、`jsfind403list.txt`、`dir_file_path.txt`、`lib/ehole/ehole.txt`、`debug.log` 等产物均按项目根目录解析，无论从哪个工作目录启动都会写入项目内。完整清单见 [docs/modules.md · 运行产物与路径约定](docs/modules.md#运行产物与路径约定)。

```bash
# 调试模式 + TLS 校验（默认开启，--secure 用于显式声明）
python dirsearchplus.py -u "https://www.example.com/" -a --debug --secure
```

---

## 🔀 Clash 自动切换IP模式

在长时间/大范围扫描时，单一出口 IP 容易被目标限流或封禁。本模式让所有扫描请求走本地
Clash 代理端口，并由后台线程按间隔自动切换 Clash 节点，从而**在扫描过程中自动更换出口 IP**。

### ⚠️ 前置条件（缺一不可，否则无法换 IP）

启用本模式前，必须在 **Clash（内核）** 中完成以下配置：

1. **开启外部控制器（external-controller）**：Clash 配置需启用外部控制器 RESTful API（默认端口 `9090`）。
2. **设置好「外部控制器监听地址」**：即 `external-controller` 的监听地址（默认 `http://127.0.0.1:9090`），需与下方 `--clash-api` 一致。
3. **设置好「外部控制器的 API 密钥（secret）」**：若 Clash 配置了 `secret`，必须提供正确的密钥，否则控制器会返回 401/403。
4. 此外还需知道 Clash 的**本地混合代理端口（mixed-port）**，扫描请求将通过它出口（默认 `7899`）。

> 程序在启动该模式时会**自动校验**上述控制器地址与密钥：连接失败或密钥错误会给出明确提示，并**自动降级为普通扫描模式**（不影响其余流水线阶段）。

### 🧊 参数

| 参数 | 说明 | 默认值 | 环境变量 / config.ini |
| --- | --- | --- | --- |
| `--clash` | 启用 Clash 自动切换IP模式 | 关闭 | `[clash] enable=true` |
| `--clash-api` | 外部控制器监听地址（external-controller） | `http://127.0.0.1:9090` | `DIRSEARCHPLUS_CLASH_API` / `[clash] api` |
| `--clash-secret` | 外部控制器 API 密钥（secret） | 空 | `DIRSEARCHPLUS_CLASH_SECRET` / `[clash] secret` |
| `--clash-port` | 本地混合代理端口（mixed-port） | `7899` | `[clash] port` |
| `--clash-interval` | 自动切换节点间隔（秒） | `30` | `[clash] interval` |

> 优先级：**命令行参数 > 环境变量 > `config.ini` 的 `[clash]` 段 > 内置默认**。出于安全考虑，建议通过环境变量或 `config.ini` 提供 secret，避免密钥出现在命令行历史中。

### 使用示例

```bash
# 指定控制器地址与密钥，扫描时每隔 20 秒自动换一个出口 IP
python dirsearchplus.py -u "https://www.example.com/" --clash \
  --clash-api "http://127.0.0.1:9090" --clash-secret "你的密钥" \
  --clash-port 7899 --clash-interval 20
```

```powershell
# 推荐：密钥放环境变量，命令行不暴露
$env:DIRSEARCHPLUS_CLASH_SECRET="你的密钥"; python dirsearchplus.py -u "https://www.example.com/" --clash
```

### 💡 运行提示

- **控制器地址可省略协议头**：`--clash-api "127.0.0.1:9090"` 会自动补全为 `http://127.0.0.1:9090`。
- **与其他代理参数互斥**：Clash 模式会接管扫描代理，若同时设置了 `--proxy/--proxy-file/--tor`，启动时会告警并**以 Clash 本地端口为准**。
- **查看每次切换详情**：加 `--debug`，后台线程每次轮换节点都会输出到控制台/日志。
- **启动即校验**：连接失败/超时/密钥错误(401、403)/无可用 Selector 策略组/节点不足 都会给出对应中文提示并**自动降级为普通扫描**；扫描结束会打印本次共成功/失败切换次数。
- **secret 不会回显**：启动提示仅显示“已提供/未提供”，不会打印密钥明文。

---

### 📦 依赖说明

- `requirements.txt`：核心运行依赖（直接 `pip install -r requirements.txt`；不含仅 Swagger 使用的浏览器/报表依赖）。
- `requirements-browser.txt`：可选的浏览器 / 报表依赖（Selenium、openpyxl 及 trio / trio-websocket / wsproto / websocket-client / h11 等传递依赖），主要供 **Swagger 扫描** 使用。未启用 Swagger 可不安装；缺依赖时 Swagger 阶段会自动优雅跳过，不影响整条流水线。

---

## 🧩 功能模块概览

| 模块 | 启用参数 | 作用 |
|------|----------|------|
| 目录扫描 | 默认 | 基于 dirsearch 的路径/目录爆破 |
| 403 绕过 | `-b` / `--bypass` | 对 403 状态路径进行绕过测试 |
| JS 信息收集 | `-j` / `--jsfind` | 从 JS 中提取 URL / 子域名 / 敏感信息 |
| 指纹识别 | `-z` / `--fingerprint` | 使用 EHole 识别技术框架 |
| Packer-Fuzzer | `-p` / `--packer-fuzzer` | 前端打包器检测与模糊测试 |
| Swagger 扫描 | `--swagger` | Swagger 接口未授权访问测试 |
| 子域名爆破 | `--subfinder` | 使用 SubFinder 爆破子域名 |
| 参数污染 / SSRF / 动态 API | 随 `-p`（Packer-Fuzzer 内置） | HPP/HFP、SSRF 与行为推断 API 枚举 |
| 全模块启动 | `-a` / `--all` | 一键启用上述所有模块 |

> 自 v1.5.13 起模块开关均为布尔参数（写出即启用），旧式 `-b yes` 写法仍兼容。注意 `-d` 是 dirsearch 的请求数据参数，与子域名无关，子域名请用 `--subfinder`。
>
> `-u` 与 `--cidr` 均支持 IPv4/IPv6（IPv6 URL 需写成 `http://[::1]:8080/`）。

👉 每个模块的详细用法、单路径绕过、注意事项见：**[docs/modules.md](docs/modules.md)**
👉 框架专用字典、API 响应过滤与认证策略见：**[docs/api-scanning.md](docs/api-scanning.md)**

---

## 📂 项目结构

```
dirsearchplus/
├── dirsearchplus.py            # 主入口（流水线编排 + 运行时开关）
├── config.ini                 # 扫描配置（含 [options] 依赖检查段与 [clash] 段）
├── requirements.txt            # 核心依赖
├── requirements-browser.txt    # 可选浏览器/报表依赖（Swagger）
├── db/                         # 字典、黑/白名单
│   ├── api-endpoints.txt / spring-boot-*.txt / ruoyi-endpoints.txt / grafana.txt
│   ├── simple_dicc.txt / dicc.txt / user-agents.txt
│   └── *_blacklist.txt / sensitive_whitelist.txt
├── resources/                  # 敏感词白名单（静态）与 bypass403_url.txt（运行时生成，已忽略）
├── reports/                    # 扫描报告输出目录（运行时生成，已忽略）
├── docs/                       # 详细文档（本目录）
│   ├── README.md / modules.md / api-scanning.md / changelog.md
├── script/                     # 辅助脚本
│   ├── single_403pass.py       # 单路径 403 绕过
│   ├── clash_proxy_rotator.py  # Clash 节点自动轮转（Clash 模式依赖库）
│   ├── swagger.py              # Swagger 扫描
│   └── test_*.py / local_test_site.py  # 手动冒烟与本地测试站点脚本
├── tests/                      # 单元测试（utils / parse / connection / reports / core / controller / subfinderX）
└── lib/                        # 核心库
    ├── core/                   # 设置、选项、日志、敏感信息正则
    ├── controller/             # 扫描调度与报告写入
    ├── connection/             # 请求 / DNS
    ├── parse/                  # URL / Header 解析
    ├── reports/                # 报告生成
    ├── utils/                  # 工具函数
    ├── ehole/                  # 指纹识别（EHole）
    ├── subfinderX/             # 子域名爆破（SubFinder）
    ├── Packer-Fuzzer/          # 前端打包器检测
    ├── JSFinder.py             # JS 信息收集
    ├── pass403.py / pass403_optimized.py   # 403 绕过
    └── qc.py                   # 403 绕过结果去重（质量检查）
```

---

## 🧪 测试说明

`tests/` 目录覆盖核心与增强模块的可测试逻辑（当前共 50 个用例），便于二次改动后回归：

| 目录 | 覆盖内容 |
|------|----------|
| `tests/utils/` | common、crawl、diff、integrity、mimetype、random、schemedet |
| `tests/parse/` | URL 解析、请求头解析 |
| `tests/connection/` | DNS 解析、Requester、Response |
| `tests/reports/` | 报告生成 |
| `tests/core/` | Fuzzer、TLS 默认值 |
| `tests/controller/` | Controller |
| `tests/subfinderX/` | SubFinder |

**运行：**

```bash
pip install pytest
pytest tests/                 # 运行全部单元测试
pytest tests/utils -v         # 运行指定目录
```

```powershell
# 使用项目虚拟环境（Windows）
.venv\Scripts\python.exe -m pytest tests/
```

> `script/` 下另有若干手动验证脚本（`local_test_site.py`、`test_subfinder.py`、`test_sensitive_filter.py`、`test_sensitive_info.py`、`test_packer_import.py`、`test_env.py` 等），用于对特定外部模块做冒烟测试或启动本地测试站点。

---

## 📚 更多文档

深入内容已抽离至 [`docs/`](docs/README.md)：

- **[docs/modules.md](docs/modules.md)** — 模块功能详解
- **[docs/api-scanning.md](docs/api-scanning.md)** — API 接口扫描指南
- **[docs/changelog.md](docs/changelog.md)** — 更新日志与历史提交

---

## 🙏 参考项目

本项目基于并参考了以下优秀开源项目：

- [dirsearch](https://github.com/maurosoria/dirsearch) — Web 路径扫描工具
- [403bypasser](https://github.com/yunemse48/403bypasser) — 403 绕过工具
- [JSFinder](https://github.com/Threezh1/JSFinder) — JavaScript 信息收集工具
- [EHole](https://github.com/EdgeSecurityTeam/EHole) — 指纹识别工具
- [Packer-Fuzzer](https://github.com/rtcatc/Packer-Fuzzer) — 前端打包器检测工具
- [SubFinder](https://github.com/kk12-30/subfinder-x) — 子域名爆破工具

---

## 📝 许可证

本项目基于 dirsearch 二次开发，遵循 [MIT License](LICENSE)，仅供学习交流与安全测试使用。

## 📬 联系方式

如有问题或建议，欢迎提交 Issue。

---
## Star History

<a href="https://www.star-history.com/?repos=zapcoman%2Fdirsearchplus&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=zapcoman/dirsearchplus&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=zapcoman/dirsearchplus&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=zapcoman/dirsearchplus&type=date&legend=top-left" />
 </picture>
</a>

---
*最后更新时间：2026-12-19*
*最近变更：IPv6 目标与 CIDR 支持、Swagger 1.2 识别、运行产物路径统一、403 去重与日志轮转修复（[1.5.13]，详见 [docs/changelog.md](docs/changelog.md)）*
