# test_subfinder_scan.py
import sys
import os

# 添加项目根目录到Python路径
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _PROJECT_ROOT)

# 创建测试用的 bypass403_url.txt 文件
_RESOURCES_DIR = os.path.join(_PROJECT_ROOT, 'resources')
os.makedirs(_RESOURCES_DIR, exist_ok=True)
with open(os.path.join(_RESOURCES_DIR, 'bypass403_url.txt'), 'w', encoding='utf-8') as f:
    f.write('example.com')

# 导入并调用函数
from dirsearchplus import subfinder_scan

if __name__ == "__main__":
    # subfinder_scan()
    url = "http://www.baidu.com/"  # 测试用的 url
    # 去掉 url 前面的 https:// 或者 http:// 以及最后的 /
    url = url.replace("https://", "").replace("http://", "")
    url = url.rstrip("/")
    print(url)
