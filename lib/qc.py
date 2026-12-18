import os
import re
import tldextract
from colorama import init, Fore, Style

from lib.core.logger import logger

init()

# 403 结果文件的固定目录与命名约定（由 pass403.py / pass403_optimized.py 写入）：
# resources/qc_<域名>.txt，配合下方合法性校验，确保读取与删除的目标只可能是
# 本工具自己生成的文件，不会误删用户在当前目录的同名文件
QC_RESULT_DIR = "resources"


def _qc_result_path(domain):
    """
    生成 403 结果文件路径，并对域名做合法性校验。

    Args:
        domain (str): 从 URL 中提取的域名。

    Returns:
        str: 结果文件路径（resources/qc_<域名>.txt）。

    Raises:
        ValueError: 域名包含非法字符时抛出，防止路径穿越或误操作。
    """
    # 白名单：字母/数字/横线/下划线段 + 段间单点（兼容 IP 等含点域名），
    # 结构上排除 ".."、首尾点等路径穿越与隐藏写法
    if not re.fullmatch(r"[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*", domain or ""):
        raise ValueError(f"非法域名，跳过其结果文件处理: {domain!r}")
    return os.path.join(QC_RESULT_DIR, f"qc_{domain}.txt")

def pass403_qc():
    """
    处理403绕过结果，去除相同页面长度的无效结果并输出有效结果

    该函数主要功能包括：
    1. 读取resources/bypass403_url.txt和jsfind403list.txt中的URL
    2. 提取URL对应的域名文件，分析其中的响应数据
    3. 根据页面大小(SIZE)去重，过滤掉403和404状态码的结果
    4. 输出符合条件的有效结果，并删除临时域名文件

    参数: 无

    返回值: 无
    """
    urls=[]
    # 每次调用重置，避免模块级全局在多次扫描间累积导致去重错误
    re_lists=[]
    try:
        print(Fore.GREEN + Style.BRIGHT +'\nRemove invalid results with the same page length'+Style.RESET_ALL)
        # 读取主URL文件内容
        with open('resources/bypass403_url.txt') as f:
            url = f.read()
        urls.append(url)

        # 读取JS发现的URL列表
        with open('jsfind403list.txt') as js_f:
            js_url=js_f.readlines()
        for js_i in js_url:
            js_i=js_i.replace('\n','').replace('\r','')
            urls.append(js_i)

        # 遍历所有URL进行处理
        for url1 in urls:
            file_domain = tldextract.extract(url1).domain
            # 读取对应域名的结果文件（仅限 resources/qc_<域名>.txt，非法域名校验不通过则跳过）
            qc_file = _qc_result_path(file_domain)
            with open(qc_file) as f:
                f1 = f.readlines()

            # 提取每行中的SIZE信息用于去重
            for i in f1:
                i = i.replace('\n', '').replace('\r', '')
                if 'Header= {' in i:
                    re_i = re.findall('SIZE: (.*?)---Header=', i)
                    re_str = "".join(re_i)
                if 'Header= {' not in i:
                    re_str = i[i.rfind('SIZE: '):]
                if re_str != '':
                    re_lists.append(re_str)
            list2 = list(set(re_lists))

            # 根据去重后的SIZE值筛选并输出有效结果
            for ii in list2:
                for p in f1:
                    p = p.replace('\n', '')
                    if ii in p:
                        if "---Header= {" in p:
                            p = p.replace('---', '\n')
                            p = p+'\n'
                        if "STATUS: 403" in p:
                            pass
                        elif "STATUS: 404" in p:
                            pass
                        else:
                            print(p)
                        break
            # 删除已处理的域名结果文件（路径已由 _qc_result_path 校验）
            os.remove(qc_file)
    except Exception as e:
        logger.debug(f"403结果去重处理失败: {e}")

