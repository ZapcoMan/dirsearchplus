"""本地测试靶站：用于验证 dirsearchplus 全流水线（仅监听 127.0.0.1）。

提供可被各扫描模块命中的典型元素：
- 目录扫描: /admin /secret 返回 403（进入 403list），/login /robots.txt 返回 200
- JSFinder: 首页引用 /static/app.js，内含 URL 与敏感信息模式
- Swagger: /v2/api-docs 返回 OpenAPI JSON，/swagger-ui 返回入口页
- 403 绕过: 对 /admin 的各种头组合仍返回 403（记录完整请求日志）

用法: python script/local_test_site.py  (Ctrl+C 停止)
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HTML_PAGE = """<!DOCTYPE html>
<html><head><title>Local Test Portal</title></head>
<body>
<h1>Local Test Portal</h1>
<a href="/admin">Admin Console</a>
<a href="/uploads/">Files</a>
<script src="/static/app.js"></script>
<script>
  var config = {apiKey: "AKIA1234EXAMPLE", accessToken: "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"};
</script>
</body></html>"""

APP_JS = """// app.js - bundled frontend config
var API_BASE = "http://api.localtest.internal/v2";
var AUTH_URL = "http://auth.localtest.internal/oauth/token";
var CDN = "http://cdn.localtest.internal/static/";
// NOTE: debug backdoor token, DO NOT ship
var debugToken = "sk-test1234567890abcdefghij";
fetch(API_BASE + "/users");
"""

SWAGGER_JSON = json.dumps({
    "swagger": "2.0",
    "info": {"title": "Local Test API", "version": "1.0"},
    "host": "127.0.0.1:8765",
    "basePath": "/v2",
    "paths": {
        "/users": {"get": {"summary": "List users"}},
        "/admin/config": {"get": {"summary": "Get admin config"}},
    },
}).encode()

ROBOTS = b"User-agent: *\nDisallow: /admin\nDisallow: /secret\n"

UPLOADS_PAGE = b"<html><body><ul><li><a href='/backup.zip'>backup.zip</a></li></ul></body></html>"
SWAGGER_UI_PAGE = b"<html><body><h1>Swagger UI</h1><script src='/v2/api-docs'></script></body></html>"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # 请求日志写入本地文件，便于与扫描日志对照
        with open(os.path.join(_PROJECT_ROOT, "local_target_access.log"), "a", encoding="utf-8") as f:
            f.write("%s - %s\n" % (self.address_string(), fmt % args))

    def do_GET(self):
        # dirsearch 默认会对字典条目做首字母大写变换，靶站统一按小写匹配
        path = self.path.split("?")[0].rstrip("/").lower() or "/"
        if path in ("/admin", "/secret"):
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = {
            "/": HTML_PAGE.encode(),
            "/login": b"<html><body>Login Page</body></html>",
            "/robots.txt": ROBOTS,
            "/static/app.js": APP_JS.encode(),
            "/static/": b"<html><body>static dir</body></html>",
            "/v2": b"<html><body>api v2</body></html>",
            "/v2/api-docs": SWAGGER_JSON,
            "/swagger-ui": SWAGGER_UI_PAGE,
            "/uploads": UPLOADS_PAGE,
            "/api": b"<html><body>api index</body></html>",
            "/config": b"<html><body>config placeholder</body></html>",
            "/test": b"<html><body>test page</body></html>",
        }.get(path)
        if body is None:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html" if path != "/v2/api-docs" else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Local test target listening on http://127.0.0.1:8765/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
