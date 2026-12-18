"""二进制完整性校验工具。

仓库根目录的 SHA256SUMS 登记了随仓库分发的可执行文件（chromedriver、
ehole、subfinder-x 等）的 SHA256。执行前调用本模块校验，可发现克隆后
被篡改/损坏的二进制，降低供应链风险。

约定：
- SHA256SUMS 存在时执行硬校验：文件缺失登记或哈希不符视为校验失败；
- SHA256SUMS 不存在时默认失败关闭，禁止执行未校验二进制；
- 仅当显式设置 DIRSEARCHPLUS_ALLOW_UNVERIFIED_BINARIES=1 时才允许降级放行。
"""

import hashlib
import os

from lib.core.logger import logger

# SHA256SUMS 位于仓库根目录（本文件位于 lib/utils/，向上回退两级）
SUMS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "SHA256SUMS")
ALLOW_UNVERIFIED_ENV = "DIRSEARCHPLUS_ALLOW_UNVERIFIED_BINARIES"


def _load_expected():
    """
    解析 SHA256SUMS，返回 {相对路径: sha256} 映射。

    Returns:
        dict or None: 校验清单；清单文件不存在时返回 None。
    """
    if not os.path.isfile(SUMS_FILE):
        return None

    expected = {}
    with open(SUMS_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            sha256, path = parts[0].lower(), parts[1].strip()
            # sha256sum 的二进制模式前缀
            if path.startswith("*"):
                path = path[1:]
            expected[path.replace("\\", "/")] = sha256
    return expected


def _sha256_of(path):
    """计算文件 SHA256，按 1MB 分块读取。"""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_binary(path):
    """
    校验单个二进制文件的完整性。

    Args:
        path (str): 待执行的二进制文件路径（相对或绝对）。

    Returns:
        bool: True 表示校验通过（或显式允许未校验执行）；False 表示校验失败。
    """
    expected = _load_expected()
    if expected is None:
        if os.environ.get(ALLOW_UNVERIFIED_ENV) == "1":
            logger.warning(f"SHA256SUMS 不存在，按显式配置放行未校验二进制: {path}")
            return True
        logger.error(
            f"完整性校验失败: SHA256SUMS 不存在，禁止执行未校验二进制 {path}；"
            f"如确需放行请设置 {ALLOW_UNVERIFIED_ENV}=1"
        )
        return False

    if not os.path.isfile(path):
        logger.error(f"完整性校验失败: {path} 不存在，禁止执行")
        return False

    rel = os.path.relpath(os.path.abspath(path), os.path.dirname(SUMS_FILE)).replace("\\", "/")
    expected_hash = expected.get(rel)

    if expected_hash is None:
        logger.error(f"完整性校验失败: {rel} 未登记于 SHA256SUMS，禁止执行")
        return False

    actual_hash = _sha256_of(path)
    if actual_hash != expected_hash:
        logger.error(f"完整性校验失败: {rel} 哈希不符（期望 {expected_hash[:16]}...，实际 {actual_hash[:16]}...），文件可能被篡改或损坏")
        return False

    logger.debug(f"完整性校验通过: {rel}")
    return True
