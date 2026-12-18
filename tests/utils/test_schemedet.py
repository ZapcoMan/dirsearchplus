#  This program is free software; you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation; either version 2 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program; if not, write to the Free Software
#  Foundation, Inc., 51 Franklin Street, Boston,
#  MA 02110-1301, USA.
#
#  Author: Mauro Soria

from unittest import TestCase
from unittest.mock import MagicMock, patch

from lib.utils.schemedet import detect_scheme


class TestSchemedet(TestCase):
    """detect_scheme 单元测试。

    原实现依赖真实网络（对目标 host:port 发起 SSL 握手），example.com 等
    主机的 TLS 行为随时可能变化导致测试不稳定；现通过 mock SSL 套接字的
    connect 成败来覆盖两种判定分支，完全隔离网络。
    """

    def _patch_ssl_socket(self, connect_succeeds):
        """把 detect_scheme 内部的 SSL 连接替换为可控行为的 mock。"""
        mock_conn = MagicMock()
        if connect_succeeds:
            mock_conn.connect.return_value = None
        else:
            mock_conn.connect.side_effect = OSError("connection failed (mock)")

        mock_context = MagicMock()
        mock_context.wrap_socket.return_value = mock_conn

        return patch("lib.utils.schemedet.ssl.SSLContext", return_value=mock_context)

    def test_detect_scheme_https(self):
        """SSL 握手成功 → 判定为 https。"""
        with self._patch_ssl_socket(connect_succeeds=True):
            self.assertEqual(detect_scheme("example.com", 443), "https", "Incorrect scheme detected")

    def test_detect_scheme_http(self):
        """SSL 握手失败 → 回退判定为 http（如 80 端口、未提供 TLS 的端口）。"""
        with self._patch_ssl_socket(connect_succeeds=False):
            self.assertEqual(detect_scheme("example.com", 80), "http", "Incorrect scheme detected")
            self.assertEqual(detect_scheme("example.com", 1234), "http", "Incorrect scheme detected")

    def test_detect_scheme_empty_port(self):
        """空端口应抛出 ValueError。"""
        with self.assertRaises(ValueError):
            detect_scheme("example.com", None)
