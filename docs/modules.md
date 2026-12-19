# 模块功能详解

> 本文档从主 [README](../README.md) 抽离，收录 dirsearchPlus 各增强模块的详细说明。
> 返回文档目录：[docs/README.md](README.md)

dirsearchPlus 在 dirsearch 基础上集成了多个安全测试模块。下表为总览，随后是每个模块的使用方式。

| 模块 | 启用参数 | 作用 |
|------|----------|------|
| 目录扫描 | 默认 | 基于 dirsearch 的路径/目录爆破 |
| 403 绕过 | `-b` / `--bypass` | 对扫描结果中 403 状态的路径进行绕过测试 |
| JS 信息收集 | `-j` / `--jsfind` | 从 JS 文件中提取 URL 与子域名 |
| 指纹识别 | `-z` / `--fingerprint`（别名 `--zwsb`） | 使用 EHole 识别目标技术框架 |
| Packer-Fuzzer | `-p` / `--packer-fuzzer` | 前端打包器（Webpack 等）检测与模糊测试 |
| Swagger 扫描 | `--swagger` | 对发现的 Swagger 接口进行未授权访问测试 |
| 子域名爆破 | `--subfinder` | 使用 SubFinder 进行子域名爆破 |
| 参数污染检测 | 随 Packer-Fuzzer（`-p`） | HPP/HFP 行为差异检测 |
| SSRF 深度探测 | 随 Packer-Fuzzer（`-p`） | 服务端请求伪造漏洞自动探测 |
| 动态 API 枚举 | 随 Packer-Fuzzer（`-p`） | 基于行为推断发现隐藏 API |
| 全模块启动 | `-a` / `--all` | 一键启用上述所有模块 |

> **提示**：自 v1.5.13 起，模块开关均为**布尔参数**，直接写出开关即启用（如 `-b`）。
> 旧版本的 `-b yes` / `-z yes` 等写法仍兼容（`yes/no` 不区分大小写），但**不建议混用**——重复传参（如 `-b yes -b no`）会以最后一次为准；传入 `yes/no` 之外的值会直接报错。
>
> 参数污染检测、SSRF 深度探测与动态 API 枚举由 `lib/Packer-Fuzzer` 上游内置实现，**没有独立开关**，仅在启用 Packer-Fuzzer（`-p`）时随其运行。

---

## 目录扫描 (dirsearch)

基础目录扫描功能，支持多种自定义选项（线程、字典、状态码过滤、递归等）。

```bash
python dirsearchplus.py -u "http://www.example.com/"
```

- 目标与 `--cidr` 均支持 IPv4/IPv6；IPv6 URL 需使用方括号写法（如 `http://[::1]:8080/`）。
- 默认报告输出到项目根 `reports/`（可在 `config.ini` 的 `[output] autosave-report-folder` 调整）。
- 使用 `--log <路径>` 开启日志文件时，默认按 50MB 轮转（`config.ini` 的 `[output] log-file-size` 可覆盖，单位字节）。

```bash
# IPv4 / IPv6 CIDR 扫描示例
python dirsearchplus.py --cidr 192.168.1.0/30
python dirsearchplus.py --cidr 2001:db8::/126
```

## 403 绕过测试 (-b)

对扫描结果中 403 状态的路径进行绕过测试。

```bash
python dirsearchplus.py -u "http://www.example.com/" -b
```

单独对指定目录进行绕过测试：

```bash
python script/single_403pass.py -u "http://www.example.com/" -p "/index.php"
```

> **数据流**：目录扫描 / JS 收集发现的 403 路径分别写入项目根 `403list.txt`、`jsfind403list.txt`；绕过原始结果写入 `resources/qc_<域名>.txt`，随后由 `lib/qc.py` 按响应 `SIZE` 数值去重并过滤 `STATUS: 403/404` 的行，输出有效结果后删除该临时文件。上述路径均固定到项目根，不依赖启动时的工作目录。

## JS 信息收集 (-j)

从目标网站的 JavaScript 文件中提取 URL 和子域名信息。

```bash
python dirsearchplus.py -u "http://www.example.com/" -j
```

- 扫描结果与敏感信息保存到项目根 `reports/`（敏感信息文件为 `reports/<域名>_sensitive_info.txt`）。
- 从 JS 中发现的 403 URL 会追加到项目根 `jsfind403list.txt`，供后续 403 绕过阶段读取。

## 指纹识别 (-z)

使用 EHole 进行网站指纹识别，识别目标使用的技术框架。

```bash
python dirsearchplus.py -u "http://www.example.com/" -z
```

- 执行 `lib/ehole/ehole(.exe)` 前会按 `SHA256SUMS` 做完整性校验，校验失败时本阶段中止。
- 待扫描 URL 列表写入 `lib/ehole/ehole.txt`（运行时生成，已 `.gitignore`）；Windows 下指纹结果输出到 `reports/<域名>.json`。

## Packer-Fuzzer (-p)

针对前端打包器（如 Webpack）的检测和模糊测试工具。

```bash
python dirsearchplus.py -u "http://www.example.com/" -p
```

注意：

- 首次启用时若本地无该模块，会从 GitHub 克隆到 `lib/Packer-Fuzzer/` 并**固定检出提交 `330feb9250468b72f9fbd7d264efcad8cf2e11de`**（不跟踪 tag/分支，也不支持通过环境变量覆盖）；执行前会校验 `HEAD` 与锁定提交一致，防止执行被切换过的代码。
- 运行依赖通过**项目根 `.venv`** 安装（该虚拟环境不存在时会中止）；安装完成后写入标记文件 `lib/Packer-Fuzzer/.installed`（内容为 requirements 的 SHA256）。如依赖异常，可删除该标记文件后重新运行以触发重装。
- 该阶段内部还会运行上游内置的参数污染检测（HPP/HFP）、SSRF 深度探测与动态 API 枚举，均无独立开关，随 `-p` 一起执行。
- 已知上游遗留风险：其内嵌工具代码存在 `os.popen('md5 %s' % file_path)` 命令拼接写法（`lib/Packer-Fuzzer/lib/common/utils.py`）。当前调用方为内部复制目录流程，`file_path` 来源受控、不可被远端直接注入；且该目录由克隆产生，本地修补会在重新克隆时被上游覆盖，故不做本地 patch，仅在此标注。
- 上游代码普遍使用 `verify=False` 禁用 TLS 证书校验，扫描流量存在被中间人篡改风险；建议仅在授权/可控网络中使用。
- 生成的 HTML 报告位于 `lib/Packer-Fuzzer/reports/`。

## Swagger 扫描 (--swagger)

对发现的 Swagger 接口进行未授权访问测试。

```bash
python dirsearchplus.py -u "http://www.example.com/" --swagger
```

> Swagger 模块依赖浏览器/报表相关可选依赖（`requirements-browser.txt`：Selenium、openpyxl 等）。若未安装，该阶段会自动优雅跳过，不影响整条流水线。
>
> - **识别范围**：OpenAPI 2/3（含 `openapi`/`swagger` 与 `paths`）、`swagger-resources` 列表，以及含 `apis` 字段的 **Swagger 1.2 资源列表**。
> - **产物位置**：Excel 报告保存到项目根 `reports/<YYYYMMDDHHMM>_<域名>.xlsx`；调试日志写到项目根 `debug.log`。
> - 也可独立运行：`python script/swagger.py -u "http://www.example.com/api-docs"`。

## 子域名爆破 (--subfinder)

使用 SubFinder 进行子域名爆破，发现目标的子域名信息。

```bash
python dirsearchplus.py -u "http://www.example.com/" --subfinder
```

> **注意**：旧文档中的 `-d yes` 写法**从未真正启用过子域名**（`-d` 实际是 dirsearch 的 HTTP 请求数据参数 `--data`，`-d yes` 会把 `yes` 当作 POST body 发送）。自 v1.5.13 起请使用 `--subfinder` 启用该模块。

该模块会自动从 `resources/bypass403_url.txt` 文件中读取目标域名，并进行子域名扫描。扫描结果将显示发现的子域名及其相关信息。

> 回环地址或纯 IP 目标（如 `localhost`、`127.0.0.1`）会跳过子域名扫描；扫描结果文件生成在 `lib/subfinderX/output/`。

## 参数污染检测 (HPP/HFP)

> 该功能为 Packer-Fuzzer 内置（`lib/Packer-Fuzzer/lib/ParameterPollutionDetector.py`），需通过 `-p` / `--packer-fuzzer` 启用 Packer-Fuzzer 后随其自动运行，没有独立开关。

自动检测 HTTP 参数污染漏洞，包括：

- URL 参数重复 key 行为差异
- JSON 重复字段行为差异
- 表单 key 重复行为差异
- 数组展开解析差异
- Spring MVC 参数绑定漏洞

输出示例：同样 `/api/user?id=1&id=2`，不同框架差异巨大，可触发越权。

## SSRF 深度探测

> 该功能为 Packer-Fuzzer 内置（`lib/Packer-Fuzzer/lib/vuln/SSRFTest.py`），随 `-p` 启用 Packer-Fuzzer 后自动运行。

自动化 SSRF 深度探测功能，用于检测服务端请求伪造漏洞：

* 检测所有可能的 URL 参数（包括隐藏字段）
* 对参数注入内部网探测 payload
* 分析响应时间、错误差异、DNS 出站等间接特征

## 动态 API 枚举（基于行为推断）

> 该功能为 Packer-Fuzzer 内置（`lib/Packer-Fuzzer/lib/BehavioralApiDiscovery.py`），随 `-p` 启用 Packer-Fuzzer 后自动运行。

基于行为推断的动态 API 枚举功能，替代传统的字典扫描方式：

* 根据前端 JS、请求链路、按钮事件推测后端 API 结构
* 通过 BFS 推导出隐藏 API
* 提高 API 发现的准确性和覆盖率

该功能会自动分析目标网站的 JavaScript 代码、请求模式和 DOM 事件，通过行为推断生成候选 API 路径，然后进行验证。

## 全模块启动 (-a)

使用单一参数启用上述所有功能模块（bypass、jsfind、fingerprint、packer-fuzzer、subfinder、swagger）。

```bash
python dirsearchplus.py -u "http://www.example.com/" -a
```

---

## 运行产物与路径约定

以下产物均基于 `SCRIPT_PATH`（项目根目录）定位，无论从哪个工作目录启动程序，都会写入项目内对应位置。

| 路径（相对项目根） | 产生模块 | 说明 |
| --- | --- | --- |
| `reports/` | 目录扫描 / JSFinder / EHole / Swagger | 扫描报告、CSV、JSON、Excel 等（可用 `config.ini` 的 `[output] autosave-report-folder` 调整） |
| `resources/bypass403_url.txt` | 主程序启动时 | 当前目标 URL，供 403 绕过 / EHole / Packer-Fuzzer / SubFinder 读取 |
| `resources/qc_<域名>.txt` | 403 绕过 | 单域名绕过结果临时文件，由 `lib/qc.py` 去重输出后删除 |
| `403list.txt` | 目录扫描 | 目录扫描中返回 403 的路径清单 |
| `jsfind403list.txt` | JSFinder | JS 中发现并返回 403 的 URL 清单 |
| `dir_file_path.txt` | 目录扫描 | 最近一次目录扫描报告路径，供 EHole / Swagger 读取 |
| `lib/ehole/ehole.txt` | EHole | 传给 EHole 的待扫描 URL 列表（每次运行重写，已忽略） |
| `lib/Packer-Fuzzer/reports/*.html` | Packer-Fuzzer | 上游生成的 HTML 报告（位于第三方目录内） |
| `lib/subfinderX/output/` | SubFinder | 子域名扫描结果 |
| `debug.log` | Swagger | Swagger 调试日志（项目根，已忽略） |

> 除上述运行产物外，仓库根 `SHA256SUMS` 登记了随仓库分发的二进制（`chromedriver`、`ehole`、`ehole.exe`、`subfinder-x` 等）的 SHA256；执行前校验，缺失清单或哈希不符默认拒绝执行（仅 `DIRSEARCHPLUS_ALLOW_UNVERIFIED_BINARIES=1` 时允许放行）。

---

返回主文档：[README](../README.md) ｜ 文档目录：[docs/README.md](README.md)
