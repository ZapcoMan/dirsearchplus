# API 接口扫描指南

> 本文档从主 [README](../README.md) 抽离，专注 API 端点扫描的字典选择与响应过滤策略。
> 返回文档目录：[docs/README.md](README.md)

现代 Web 应用通常采用前后端分离架构，API 接口扫描已成为渗透测试的重要环节。dirsearchPlus 内置了多套面向常见 Java Web 框架的专用字典。

## 使用专门的字典文件

```bash
# 扫描常见 API 端点
python dirsearchplus.py -u https://target.com -w db/api-endpoints.txt -e json,xml

# 扫描 RESTful 资源
python dirsearchplus.py -u https://target.com --wordlists db/api-endpoints.txt

# 扫描 Spring Boot 应用
python dirsearchplus.py -u https://target.com --wordlists db/spring-boot-endpoints.txt

# 扫描 Spring Boot Actuator 端点
python dirsearchplus.py -u https://target.com --wordlists db/spring-boot-actuator.txt

# 扫描 RuoYI 框架应用
python dirsearchplus.py -u https://target.com --wordlists db/ruoyi-endpoints.txt
```

## 框架专用字典说明

本工具在 `db/` 目录下提供了多套 API 端点字典（条目数为当前仓库文件统计，随词库更新可能变化）：

| 字典文件 | 条目数（约） | 说明 |
|----------|--------------|------|
| `db/api-endpoints.txt` | 515 | 通用 API 端点路径，适用于各类 Web 应用的初步扫描 |
| `db/spring-boot-endpoints.txt` | 578 | Spring Boot 应用常见端点，涵盖 Actuator、业务 API、安全认证等路径 |
| `db/spring-boot-actuator.txt` | 63 | Spring Boot Actuator 管理端点，包含健康检查、监控、配置等敏感路径 |
| `db/ruoyi-endpoints.txt` | 313 | RuoYI 开源框架 API 端点，包含用户管理、角色权限、系统监控等模块路径 |
| `db/grafana.txt` | 40 | Grafana 常见路径，适用于 Grafana 目标探测 |

## 针对 API 响应特点的处理

由于现代 API 通常即使对于错误响应也返回 200 状态码，因此需要基于响应内容进行过滤：

```bash
# 排除常见的错误响应内容
python dirsearchplus.py -u https://target.com \
  --exclude-text "Not Found" \
  --exclude-text "Error" \
  --exclude-text "404" \
  --exclude-regex "\"error\":\s*true"

# 根据响应大小过滤
python dirsearchplus.py -u https://target.com \
  --exclude-sizes 0B,2KB \
  --exclude-text "页面不存在"
```

常用过滤参数速查：

| 参数 | 说明 |
|------|------|
| `-i, --include-status` | 仅保留指定状态码（支持范围，如 `200,300-399`） |
| `-x, --exclude-status` | 排除指定状态码（支持范围，如 `401,500-599`） |
| `--exclude-sizes` | 按响应大小排除（如 `0B,2KB`） |
| `--exclude-text` | 按响应文本排除，可重复传入 |
| `--exclude-regex` | 按正则表达式排除响应 |
| `--exclude-response` | 排除与指定页面响应相似的结果（如 `404.html`） |
| `--exclude-redirect` | 重定向 URL 匹配时排除 |
| `--min-response-size` / `--max-response-size` | 按响应长度阈值过滤 |

## RESTful API 扫描策略

```bash
# 扫描常见的 RESTful 资源和 HTTP 方法
python dirsearchplus.py -u https://target.com/api/ \
  -w db/api-endpoints.txt \
  --exclude-status 405

# 使用递归扫描深入 API 结构
python dirsearchplus.py -u https://target.com/api/ \
  -r --deep-recursive \
  --recursion-status 200-399
```

## 自定义请求头和认证

API 通常需要特定的请求头或认证。`-H` / `--header` 可重复传入，格式为 `名称: 值`：

```bash
# 添加 API 密钥或认证头
python dirsearchplus.py -u https://target.com/api/ \
  -H "Authorization: Bearer your-token-here" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key"

# 使用内置认证参数（--auth-type 可选值：basic、digest、bearer、ntlm、jwt、oauth2）
python dirsearchplus.py -u https://target.com/api/ \
  --auth "user:password" --auth-type basic

# 也可通过文件提供请求头或 Cookie
python dirsearchplus.py -u https://target.com/api/ \
  --header-file headers.txt --cookie "SESSIONID=abc123"
```

> 目标 URL 与 `--cidr` 均支持 IPv4/IPv6；IPv6 目标请使用方括号写法，例如 `http://[::1]:8080/api/`。

---

返回主文档：[README](../README.md) ｜ 文档目录：[docs/README.md](README.md)
