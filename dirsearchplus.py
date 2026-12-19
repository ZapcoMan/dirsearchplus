#!/usr/bin/env python3

import hashlib
import re
import time
from colorama import init, Fore, Style

import lib
from lib.controller.controller import Controller
from lib.pass403_optimized import OptimizedArguments as Arguments, OptimizedProgram as Program
from lib.qc import pass403_qc

import queue

# 403 路径收集队列：定义为模块级单例，避免依赖 __main__ 局部变量造成的隐式耦合
q = queue.Queue()

import sys,os


from lib.core.data import options
from lib.core.exceptions import FailedDependenciesInstallation
from lib.core.logger import logger
from lib.core.installation import (
    check_dependencies,
    install_dependencies,
    DistributionNotFound,
    VersionConflict,
)
from lib.core.settings import (
    DEFAULT_BYPASS403_MAX_WORKERS,
    DEFAULT_SUBFINDER_DICT_FILE,
    OPTIONS_FILE,
    SCRIPT_PATH,
)
from lib.parse.config import ConfigParser
from lib.utils.common import sanitize_text
from lib.view.colors import set_color
from lib.view.terminal import output

init()


def _bypass403_workers():
    """从配置读取 403 绕过并发数，非法值回退到默认常量。"""
    try:
        value = int(options.get("thread_count", DEFAULT_BYPASS403_MAX_WORKERS))
        return value if value > 0 else DEFAULT_BYPASS403_MAX_WORKERS
    except (TypeError, ValueError):
        return DEFAULT_BYPASS403_MAX_WORKERS


# Packer-Fuzzer 供应链固定引用：锁定 v2.0.1 对应的完整提交 SHA，
# 不再信任可移动的 tag，也不允许环境变量覆盖为任意分支/SHA。
PACKER_FUZZER_REPO = 'https://github.com/rtcatc/Packer-Fuzzer.git'
PACKER_FUZZER_COMMIT = '330feb9250468b72f9fbd7d264efcad8cf2e11de'

# 基于项目根解析运行产物路径，避免依赖启动时的当前工作目录
BYPASS403_URL_FILE = os.path.join(SCRIPT_PATH, 'resources', 'bypass403_url.txt')
LIST_403_FILE = os.path.join(SCRIPT_PATH, '403list.txt')
JS_LIST_403_FILE = os.path.join(SCRIPT_PATH, 'jsfind403list.txt')


def _safe_size(path):
    """文件不存在时返回 0，避免 getsize 抛 FileNotFoundError。"""
    return os.path.getsize(path) if os.path.isfile(path) else 0

# 运行时开关(--debug/--secure/--insecure)已统一到 lib/parse/cmdline.py，
# TLS 校验状态由 lib/core/options.py 写入 settings.VERIFY_TLS

if sys.version_info < (3, 7):
    sys.stdout.write("抱歉，dirsearch需要Python 3.7或更高版本\n")
    sys.exit(1)

config = ConfigParser()
# config.ini 含中文注释（UTF-8），显式指定编码，避免 Windows GBK 默认编码下解析崩溃
config.read(OPTIONS_FILE, encoding="utf-8")

if config.safe_getboolean("options", "check-dependencies", False):
    try:
        check_dependencies()
    except (DistributionNotFound, VersionConflict):
        option = input("缺少运行所需的依赖项。\n"
                       "您希望dirsearch自动安装它们吗？[Y/n] ")

        if option.lower() == 'y':
            print("正在安装所需的依赖项...")

            try:
                install_dependencies()
            except FailedDependenciesInstallation:
                print("无法安装dirsearch依赖项，请尝试手动安装。")
                exit(1)
        else:
            print("已跳过依赖安装，继续使用当前环境运行。")


##

def bypass():
    """优化的403bypass函数"""
    with open(BYPASS403_URL_FILE, encoding='utf-8') as f:
        bypass403_url = f.read().strip()

    # 收集所有需要处理的路径
    paths_to_process = []
    while not q.empty():
        path_403 = q.get()
        paths_to_process.append(path_403)

    if not paths_to_process:
        return
    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}] 开始处理 {len(paths_to_process)} 个403路径" + '\n'
    print(set_color(message, fore="green"), end='')


    # 使用优化版本处理
    try:
        argument = Arguments(bypass403_url, None, None, None)
        program = Program(argument.return_urls(), paths_to_process, max_workers=_bypass403_workers())
        program.initialise()
    except Exception as e:
        print(f"bypass处理出错: {e}")
        logger.debug(f"批量403bypass处理失败，回退为逐个处理: {e}")
        # 如果处理失败，尝试逐个处理
        for path_403 in paths_to_process:
            try:
                argument = Arguments(bypass403_url, None, path_403, None)
                program = Program(argument.return_urls(), argument.return_dirs())
                program.initialise()
            except Exception as e:
                logger.debug(f"单个403路径 {path_403} bypass失败: {e}")


def run_bypass403():
    if not options.get("bypass"):
        return

    size = _safe_size(LIST_403_FILE)
    size_js = _safe_size(JS_LIST_403_FILE)

    if size == 0 and size_js == 0:
        current_time = time.strftime("%H:%M:%S")
        message = f"[{current_time}] 没有403状态码存在！" + '\n'
        print(set_color(message, fore="yellow"), end='')
        return

    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}] 开始403bypass！" + '\n'
    print(set_color(message, fore="green"), end='')

    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}] 使用优化的403bypass模式！！" + '\n'
    print(set_color(message, fore="green"), end='')

    # 处理403list.txt路径
    with open(LIST_403_FILE, encoding='utf-8') as f1:
        list_403 = f1.readlines()
    for path_403 in list_403:
        path_403 = path_403.replace('\n', '').replace('\r', '')
        q.put(path_403)

    # 使用优化的bypass函数
    bypass()

    # 处理jsfind403list.txt路径，使用优化模式
    if size_js > 0:
        try:
            with open(JS_LIST_403_FILE, encoding='utf-8') as js1:
                jsf = js1.readlines()

            # 收集所有JS发现的URL和路径
            js_urls = []
            js_paths = []

            from urllib.parse import urlparse
            for ff in jsf:
                ff = ff.replace('\n', '').replace('\r', '').strip()
                if not ff:
                    continue
                # jsfind403list.txt 每行是完整URL（如 https://host/admin/secret），
                # 旧代码用 split('/') 取 split[3] 作为路径，既丢失前导 '/' 又截断多级路径，
                # 导致 url+path 拼成 https://hostadmin 这类畸形地址使绕过全部失败；
                # 改用 urlparse 正确拆出 host 与带前导斜杠的完整 path
                parsed = urlparse(ff)
                if not parsed.netloc:
                    continue
                js_url = f"{parsed.scheme}://{parsed.netloc}"
                js_path = parsed.path or '/'
                if len(js_path) > 1:
                    js_path = js_path.rstrip('/') or '/'

                if js_url not in js_urls:
                    js_urls.append(js_url)
                if js_path not in js_paths:
                    js_paths.append(js_path)

            # 使用优化模式处理JS发现的路径
            if js_urls and js_paths:
                print(f"开始处理 {len(js_paths)} 个JS发现的403路径")
                argument = Arguments(None, None, None, None)
                argument.urls = js_urls
                argument.dirs = js_paths
                program = Program(argument.return_urls(), argument.return_dirs(), max_workers=_bypass403_workers())
                program.initialise()

        except Exception as e:
            print(f"处理jsfind403list.txt时出错: {sanitize_text(e)}")

    pass403_qc()


def jsfind():
    if not options.get("jsfind"):
        return

    import lib.JSFinder
    from lib.view.terminal import output
    from lib.view.colors import set_color
    import time

    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}] 开始JsFind！"
    output.new_line(set_color(message, fore="green", style="bright"))
    _js_urls = options.get("urls") or []
    if not _js_urls or not _js_urls[0]:
        from lib.view.terminal import output
        output.error("JSFind: 无可用目标URL，跳过JS分析")
        return
    url = _js_urls[0]
    urls = lib.JSFinder.find_by_url(url)
    lib.JSFinder.giveresult(urls, url)


def ehole():
    """
    启动ehole指纹识别功能：按 options["fingerprint"] 门控，启用则调用 start_ehole()
    """
    if not options.get("fingerprint"):
        return

    from lib.view.terminal import output
    from lib.view.colors import set_color
    import time

    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}]  指纹识别！"
    output.new_line(set_color(message, fore="green", style="bright"))
    import lib.ehole.ehole
    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}]  正在启动指纹识别..！"
    output.new_line(set_color(message, fore="green", style="bright"))
    lib.ehole.ehole.start_ehole()



def hhh():
    open(LIST_403_FILE, 'w').close()
    open(JS_LIST_403_FILE, 'w').close()

def swagger_scan():
    # 检查 --swagger 模块开关
    if not options.get("swagger"):
        return

    # 延迟导入 swagger：仅在实际启用时才需要 selenium/openpyxl 等浏览器依赖，
    # 缺依赖时优雅降级而非 sys.exit 拖垮整条流水线
    try:
        from script import swagger
    except (ImportError, SystemExit) as e:
        logger.debug(f"导入 swagger 失败(缺少浏览器依赖): {e}")
        current_time = time.strftime("%H:%M:%S")
        print(set_color(f"[{current_time}] Swagger 依赖未安装，跳过扫描。如需启用请执行: pip install -r requirements-browser.txt", fore="yellow"))
        return

    # 查找所有可能的 swagger 相关路径
    swagger_paths = []
    try:
        # 从扫描结果中读取所有找到的路径（基于项目根定位，避免依赖启动工作目录）
        dir_file_path = os.path.join(SCRIPT_PATH, 'dir_file_path.txt')
        if os.path.exists(dir_file_path):
            with open(dir_file_path, 'r', encoding='utf-8') as f:
                report_path = f.read().strip()

            # 尝试读取报告文件中的路径
            if os.path.exists(report_path):
                with open(report_path, 'r') as f:
                    content = f.read()
                    # 检测 swagger 相关路径
                    swagger_patterns = ['swagger-ui', 'api-docs', 'swagger-resources', 'swagger.json', 'openapi.json']
                    for line in content.split('\n'):
                        # 跳过空行
                        if not line.strip():
                            continue

                        # 跳过注释行（以#开头）
                        if line.strip().startswith('#'):
                            continue

                        # 检查行是否包含任何swagger模式
                        if any(pattern in line.lower() for pattern in swagger_patterns):
                            try:
                                # 按空白字符分割行
                                parts = line.strip().split()

                                # 检查第一部分是否为状态码
                                if len(parts) >= 1:
                                    # 尝试解析状态码
                                    try:
                                        status_code = int(parts[0])
                                        # 只包含200状态码的路径
                                        if status_code != 200:
                                            logger.debug(f"跳过非200状态码路径: {line.strip()}")
                                            continue
                                    except ValueError:
                                        # 如果第一部分不是状态码，则跳过此行
                                        logger.debug(f"无法从行解析状态码: {line.strip()}")
                                        continue

                                # 完整URL应该是第三个元素或最后一个元素
                                # 根据报告的格式而定
                                if len(parts) >= 3:
                                    # URL可能是第三部分，或者如果有空格在URL中可能是最后一部分
                                    # 让我们找到第一个以'http'开头的部分
                                    url_part = None
                                    for part in parts:
                                        if part.startswith('http'):
                                            url_part = part
                                            break

                                    if url_part:
                                        swagger_paths.append(url_part)
                                    else:
                                        # 回退：使用最后一部分作为URL
                                        swagger_paths.append(parts[-1])
                                else:
                                    # 简单情况：直接使用整行作为URL
                                    swagger_paths.append(line.strip())
                            except Exception as e:
                                logger.debug(f"从行提取URL时出错: {line}。错误: {e}")
                                pass
    except Exception as e:
        logger.debug(f"读取swagger路径时出错: {e}")
        pass

    # 如果找到了 swagger 路径，调用 swagger.py 进行扫描
    if swagger_paths:
        import argparse
        print(Fore.GREEN + Style.BRIGHT + f'找到 {len(swagger_paths)} 个swagger相关路径，开始swagger扫描...' + Style.RESET_ALL)

        # 创建 swagger.py 需要的参数对象
        args = argparse.Namespace()
        args.target_url = None
        args.url_file = None
        args.debug = False
        args.force_domain = False
        args.custom_path_prefix = ''
        args.header_list = []
        # 获取 dirsearch 的 headers 并传递给 swagger 扫描
        args.custom_headers = options.get('headers', {})

        # 对每个找到的 swagger 路径进行扫描
        for swagger_url in swagger_paths:
            print(Fore.GREEN + f'扫描swagger路径: {swagger_url}' + Style.RESET_ALL)
            swagger.run(swagger_url, args)

        # 扫描完成后保存Excel文件
        try:
            base_name = "ScanReport"
            # 尝试从第一个swagger路径中提取域名作为文件名
            if swagger_paths:
                try:
                    from urllib.parse import urlparse
                    domain = urlparse(swagger_paths[0]).netloc
                    safe_domain = re.sub(r'[.:\\/*?"<>|]', '_', domain)
                    base_name = safe_domain
                except Exception:
                    pass
            swagger.save_workbook(base_name)
        except Exception as e:
            print(f"保存swagger扫描结果到Excel时出错: {e}")
    else:
        print(Fore.YELLOW + '未找到swagger相关路径。' + Style.RESET_ALL)

def packer_fuzzer():
    import os
    import sys
    import subprocess
    import time
    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}] packer_fuzzer ----------------------------------"
    output.new_line(set_color(message, fore="cyan"))
    # 检查 --packer-fuzzer 模块开关
    if not options.get("packer_fuzzer"):
        return

    message = f"[{current_time}] 开始Packer-Fuzzer扫描！"
    print(set_color(message, fore="blue"), end='')
    # print(Fore.GREEN + Style.BRIGHT + "开始Packer-Fuzzer扫描！" + Style.RESET_ALL)
    # current_time = time.strftime("%H:%M:%S")

    try:
        # 检查 resources/bypass403_url.txt 文件是否存在并读取URL
        if os.path.isfile(BYPASS403_URL_FILE):
            with open(BYPASS403_URL_FILE, 'r', encoding='utf-8') as f:
                url = f.read().strip()

            if url:
                # print(f"扫描URL: {url}")
                message = f"\n[{current_time}] 扫描URL: {sanitize_text(url)}"
                print(set_color(message, fore="blue"), end='')
                # 检查是否已经安装了 Packer-Fuzzer
                # 更新路径为 script/Packer-Fuzzer
                packer_fuzzer_base_dir = os.path.join(SCRIPT_PATH, 'lib')
                packer_fuzzer_dir = os.path.join(packer_fuzzer_base_dir, 'Packer-Fuzzer')

                if not os.path.exists(packer_fuzzer_dir):
                    message = f"[{current_time}] 未找到Packer-Fuzzer -- 正在从GitHub克隆并锁定提交 {PACKER_FUZZER_COMMIT}...！"
                    print(set_color(message, fore="blue"), end='')
                    if not os.path.exists(packer_fuzzer_base_dir):
                        os.makedirs(packer_fuzzer_base_dir)
                    # 完整克隆后再检出固定提交，避免浅克隆无法拉取指定 SHA
                    subprocess.run(['git', 'clone', PACKER_FUZZER_REPO],
                                   cwd=packer_fuzzer_base_dir, check=True)
                    subprocess.run(['git', 'checkout', PACKER_FUZZER_COMMIT],
                                   cwd=packer_fuzzer_dir, check=True)

                # 对 Git 工作副本校验 HEAD，防止执行被切换到其他提交/分支的代码
                git_dir = os.path.join(packer_fuzzer_dir, '.git')
                if os.path.exists(git_dir):
                    head = subprocess.run(
                        ['git', 'rev-parse', 'HEAD'], cwd=packer_fuzzer_dir,
                        check=True, capture_output=True, text=True
                    ).stdout.strip()
                    if head != PACKER_FUZZER_COMMIT:
                        message = (f"[{current_time}] Packer-Fuzzer HEAD({head}) 与锁定提交"
                                   f"({PACKER_FUZZER_COMMIT}) 不一致，已中止以避免执行未固定代码")
                        print(set_color(message, fore="red"), end='')
                        logger.error(f"Packer-Fuzzer HEAD mismatch: {head} != {PACKER_FUZZER_COMMIT}")
                        return

                # 完整性校验：确认入口脚本存在，避免执行克隆失败或被篡改的目录
                entry_script = os.path.join(packer_fuzzer_dir, 'PackerFuzzer.py')
                if not os.path.isfile(entry_script):
                    message = f"[{current_time}] Packer-Fuzzer 入口脚本缺失({entry_script})，已中止以避免执行不完整的代码"
                    print(set_color(message, fore="red"), end='')
                    logger.error(f"Packer-Fuzzer entry not found: {entry_script}")
                    return

                # 上游 Packer-Fuzzer 源码普遍使用 verify=False；此处仅提示风险，不修改第三方代码
                warning = ("Packer-Fuzzer 上游代码普遍禁用 TLS 证书校验(verify=False)，"
                           "扫描流量存在被中间人篡改风险；请仅在授权/可控网络中使用")
                logger.warning(warning)
                print(set_color(f"[{current_time}] 警告: {warning}", fore="yellow"), end='')

                # 上游仓库未随附 logs/ 目录（被 .gitignore 排除），而运行时会向其中写日志，
                # 缺失会导致 [Errno 2] 崩溃，故在执行前补建
                os.makedirs(os.path.join(packer_fuzzer_dir, 'logs'), exist_ok=True)

                # 使用项目根目录下的.venv虚拟环境
                project_root = SCRIPT_PATH
                current_time = time.strftime("%H:%M:%S")
                message =  f"\n[{current_time}] 使用项目根目录下的.venv虚拟环境: {project_root}" + Style.RESET_ALL
                print(set_color(message, fore="blue"), end='')
                message = f"\n[{current_time}] ---------------------------------------------------------------" + Style.RESET_ALL
                print(set_color(message, fore="blue"), end='')
                # print(Fore.GREEN + f"使用项目根目录下的.venv虚拟环境: {project_root}" + Style.RESET_ALL)
                if sys.platform == "win32":
                    venv_python = os.path.join(project_root, '.venv', 'Scripts', 'python.exe')
                    venv_pip = os.path.join(project_root, '.venv', 'Scripts', 'pip.exe')
                else:
                    venv_python = os.path.join(project_root, '.venv', 'bin', 'python')
                    venv_pip = os.path.join(project_root, '.venv', 'bin', 'pip')

                # 检查项目虚拟环境是否存在
                if not os.path.exists(os.path.join(project_root, '.venv')):
                    message = f"[{current_time}] 项目虚拟环境(.venv)不存在，请先创建项目虚拟环境"
                    print(set_color(message, fore="blue"), end='')
                    # print(Fore.RED + "" + Style.RESET_ALL)
                    return

                # 确保 Packer-Fuzzer 的报告目录存在
                reports_dir = os.path.join(packer_fuzzer_dir, 'reports')
                res_dir = os.path.join(reports_dir, 'res')
                if not os.path.exists(reports_dir):
                    os.makedirs(reports_dir)
                if not os.path.exists(res_dir):
                    os.makedirs(res_dir)

                # 优化依赖检查逻辑 - 只在必要时安装依赖
                requirements_file = os.path.join(packer_fuzzer_dir, 'requirements.txt')
                installed_flag = os.path.join(packer_fuzzer_dir, '.installed')

                # 使用 requirements.txt 内容哈希判断是否需要安装，避免仅靠时间戳绕过
                requirements_hash = ''
                if os.path.isfile(requirements_file):
                    with open(requirements_file, 'rb') as f:
                        requirements_hash = hashlib.sha256(f.read()).hexdigest()
                recorded_hash = ''
                if os.path.isfile(installed_flag):
                    with open(installed_flag, 'r') as f:
                        recorded_hash = f.read().strip()
                need_install = bool(requirements_hash) and recorded_hash != requirements_hash

                if need_install:
                    # print(Fore.GREEN + "正在项目虚拟环境中安装Packer-Fuzzer依赖..." + Style.RESET_ALL)
                    message = f"\n[{current_time}] 正在项目虚拟环境中安装Packer-Fuzzer依赖..."
                    print(set_color(message, fore="blue"), end='')
                    # 使用项目根目录下的虚拟环境pip来安装Packer-Fuzzer目录中的requirements.txt
                    subprocess.run([
                        venv_pip, 'install', '-r', os.path.join(packer_fuzzer_dir, 'requirements.txt')
                    ], cwd=project_root, check=True)

                    # 记录 requirements 内容哈希作为安装标记
                    with open(installed_flag, 'w') as f:
                        f.write(requirements_hash)
                else:
                    # print(Fore.GREEN + "Packer-Fuzzer依赖已安装，跳过安装步骤" + Style.RESET_ALL)
                    message = f"\n[{current_time}] Packer-Fuzzer依赖已安装，跳过安装步骤"
                    print(set_color(message, fore="blue"), end='')

                # 设置环境变量以解决编码问题
                env = os.environ.copy()
                env['PYTHONIOENCODING'] = 'utf-8'
                if sys.platform == "win32":
                    env['PYTHONLEGACYWINDOWSFSENCODING'] = '1'

                # 运行 Packer-Fuzzer 扫描，使用 errors='ignore' 或 errors='replace' 来处理编码问题
                message = f"\n[{current_time}] 正在运行Packer-Fuzzer扫描..."
                print(set_color(message, fore="blue"), end='')
                # print(Fore.GREEN + "" + Style.RESET_ALL)
                result = subprocess.run([
                    venv_python, 'PackerFuzzer.py', '-u', url,'-t','adv'
                ], cwd=packer_fuzzer_dir,  # 使用完整的 Packer-Fuzzer 目录路径
                   capture_output=True, text=True, env=env,
                   errors='replace', encoding='utf-8')  # 添加 encoding='utf-8' 参数

                # 查找生成的HTML报告
                import glob
                # 更新报告路径为 script/Packer-Fuzzer/reports
                report_files = glob.glob(os.path.join(packer_fuzzer_dir, 'reports', '*.html'))
                if report_files:
                    latest_report = max(report_files, key=os.path.getctime)
                    message = f"\n[{current_time}]  Packer-Fuzzer扫描报告已找到:"
                    print(set_color(message, fore="blue"), end='')
                    # print(Fore.GREEN + "\nPacker-Fuzzer扫描报告已找到:" + Style.RESET_ALL)
                    message = f"[{current_time}] 报告路径: {latest_report}"
                    print(set_color(message, fore="blue"), end='')
                    message = f"\n [{current_time}] 您可以在浏览器中打开此HTML报告查看详细的扫描结果。"
                    print(set_color(message, fore="blue"), end='')
                    # print(Fore.CYAN + "\n您可以在浏览器中打开此HTML报告查看详细的扫描结果。" + Style.RESET_ALL)
                    message = f"[{current_time}] 报告包含检测到的漏洞、API端点和其他发现的信息。"
                    print(set_color(message, fore="blue"), end='')
                    # print(Fore.CYAN + "报告包含检测到的漏洞、API端点和其他发现的信息。" + Style.RESET_ALL)
                else:
                    # print(Fore.YELLOW + "\n未找到HTML报告。检查Packer-Fuzzer是否成功完成。" + Style.RESET_ALL)
                    message = f"\n[{current_time}] 未找到HTML报告。检查Packer-Fuzzer是否成功完成。"
                    print(set_color(message, fore="yellow"), end='')
                # 输出结果
                # print(Fore.GREEN + "\nPacker-Fuzzer扫描结果:" + Style.RESET_ALL)
                message = f"\n[{current_time}] Packer-Fuzzer扫描结果:"
                print(set_color(message, fore="green"), end='')
                # print(f"[{current_time}]"+ result.stdout)
                message = f"\n[{current_time}]" + sanitize_text(result.stdout)
                print(set_color(message, fore="green"), end='')

                if result.stderr:
                    pass
                    # print(Fore.RED + "Packer-Fuzzer:" + Style.RESET_ALL)
                    message = f"\n[{current_time}] Packer-Fuzzer"
                    print(set_color(message, fore="yellow"), end='')

                    print(set_color(f"\n[{current_time}]" + sanitize_text(result.stderr), fore="green"), end='')
                    # print(result.stderr)
            else:
                # print(Fore.RED + "resources/bypass403_url.txt中未找到URL" + Style.RESET_ALL)
                message = f"[{current_time}] bypass403_url.txt中未找到URL"
                print(set_color(message, fore="red"), end='')
        else:
            message = f"[{current_time}] 未找到bypass403_url.txt"
            print(set_color(message, fore="red"), end='')
            # print(Fore.RED + "未找到resources/bypass403_url.txt" + Style.RESET_ALL)
    except Exception as e:
        message = f"[{current_time}] Packer-Fuzzer扫描期间出错: {sanitize_text(e)}"
        print(set_color(message, fore="red"), end='')
        # print(Fore.RED + f"Packer-Fuzzer扫描期间出错: {sanitize_text(e)}" + Style.RESET_ALL)


def subfinder_scan():
    """
    调用 subfinder 子域名扫描模块（按 options["subfinder"] 门控）
    """
    import os
    import time
    from lib.view.colors import set_color

    if not options.get("subfinder"):
        return

    current_time = time.strftime("%H:%M:%S")
    message = f"[{current_time}] 开始SubFinder子域名扫描..."
    print(set_color(message, fore="blue"))
    
    try:
        # 检查 resources/bypass403_url.txt 文件是否存在并读取URL
        if os.path.isfile(BYPASS403_URL_FILE):
            with open(BYPASS403_URL_FILE, 'r', encoding='utf-8') as f:
                url = f.read().strip()

            if url:
                safe_url = sanitize_text(url)
                url = url.replace("https://", "").replace("http://", "")
                url = url.rstrip("/")
                # 回环/纯IP目标（含端口）做子域名枚举无意义，且其在线API查询在受限网络下会长时间挂起，直接跳过
                from urllib.parse import urlparse
                _host = urlparse(url if "//" in url else f"http://{url}").hostname or ""
                if _host == "localhost" or (_host and _host.replace(".", "").isdigit()):
                    current_time = time.strftime("%H:%M:%S")
                    message = f"[{current_time}] 目标 {safe_url} 为回环/IP地址，跳过子域名扫描"
                    print(set_color(message, fore="yellow"))
                    return
                message = f"[{current_time}]扫描目标: {safe_url}"
                print(set_color(message, fore="blue"))
                # 导入并调用 subfinder 模块
                from lib.subfinderX.subfinder import run_subfinder
                
                # 调用 subfinder 进行扫描
                run_subfinder(
                    domain=url,
                    deep=5,
                    dict_file=DEFAULT_SUBFINDER_DICT_FILE,
                    enable_http=True,
                    random_check=True
                )
                
                current_time = time.strftime("%H:%M:%S")
                message = f"[{current_time}] SubFinder扫描完成"
                print(set_color(message, fore="green"))
            else:
                current_time = time.strftime("%H:%M:%S")
                message = f"[{current_time}] bypass403_url.txt中未找到有效URL"
                print(set_color(message, fore="red"))
        else:
            current_time = time.strftime("%H:%M:%S")
            message = f"[{current_time}] 未找到 resources/bypass403_url.txt文件"
            print(set_color(message, fore="red"))
            
    except Exception as e:
        current_time = time.strftime("%H:%M:%S")
        message = f"[{current_time}] SubFinder扫描期间出错: {sanitize_text(e)}"
        print(set_color(message, fore="red"))


def _run_stage(name, func):
    """执行单个扫描阶段：捕获异常并计时，任一阶段失败不影响后续阶段"""
    start = time.time()
    current_time = time.strftime("%H:%M:%S")
    print(set_color(f"[{current_time}] 开始阶段: {name}", fore="blue"))
    try:
        func()
    except KeyboardInterrupt:
        raise
    except (Exception, SystemExit) as e:
        # 连 SystemExit 一并捕获，避免个别模块内部 sys.exit 中断整条流水线
        elapsed = time.time() - start
        current_time = time.strftime("%H:%M:%S")
        print(set_color(f"[{current_time}] 阶段 {name} 出错(已跳过，耗时 {elapsed:.1f}s): {e}", fore="red"))
        logger.debug(f"stage '{name}' failed: {e}", exc_info=True)
        return
    elapsed = time.time() - start
    current_time = time.strftime("%H:%M:%S")
    print(set_color(f"[{current_time}] 阶段 {name} 完成，耗时 {elapsed:.1f}s", fore="green"))


def _setup_clash_mode():
    """启用 Clash 自动切换IP模式。

    校验外部控制器前置条件、启动后台节点轮转线程，并把本地混合代理端口注入
    options["proxies"]（dirsearch 的 Requester 会让每个请求都走该端口，后台线程
    负责按间隔切换节点，从而实现扫描中自动更换出口 IP）。

    返回已启动的 rotator；未启用或前置校验失败时返回 None（自动降级为普通扫描）。
    """
    if not options.get("clash_mode"):
        return None

    from script.clash_proxy_rotator import ClashProxyRotator, ClashControllerError

    current_time = time.strftime("%H:%M:%S")
    secret = options.get("clash_secret") or ""
    print(set_color(f"[{current_time}] 已启用 Clash 自动切换IP模式", fore="cyan", style="bright"))
    print(set_color(
        f"[{current_time}] 前置要求：Clash 必须已开启外部控制器(external-controller)，"
        f"并已正确设置『外部控制器监听地址』与『外部控制器 API 密钥(secret)』。",
        fore="cyan"))
    print(set_color(
        f"[{current_time}] 当前配置：控制器={options['clash_api']} | "
        f"本地代理端口={options['clash_port']} | 切换间隔={options['clash_interval']}s | "
        f"secret={'已提供' if secret else '未提供(若Clash配了secret会报401/403)'}",
        fore="cyan"))

    # 冲突提醒：Clash 模式会接管 options["proxies"]，与手动代理参数互斥
    conflicting = []
    if options.get("proxies"):
        conflicting.append("--proxy/--proxy-file")
    if options.get("tor"):
        conflicting.append("--tor")
    if conflicting:
        print(set_color(
            f"[{current_time}] 警告：检测到已设置 {'、'.join(conflicting)}，"
            "Clash 模式会用本地代理端口覆盖这些代理设置。",
            fore="yellow"))

    rotator = ClashProxyRotator(
        clash_api=options["clash_api"],
        clash_secret=options["clash_secret"],
        clash_proxy_port=options["clash_port"],
        switch_interval=options["clash_interval"],
    )

    try:
        rotator.check_prerequisites()
    except ClashControllerError as e:
        print(set_color(f"[{current_time}] Clash 模式启动失败：{e}", fore="red"))
        print(set_color("已自动降级为普通扫描模式（不使用 Clash 换 IP）。", fore="yellow"))
        return None

    rotator.start()
    # 注入本地代理：所有扫描请求经该端口，节点由后台线程轮转
    options["proxies"] = [rotator.get_proxy_url()]
    print(set_color(f"[{current_time}] Clash 轮转已运行：{rotator.describe()}", fore="green"))
    print(set_color(f"[{current_time}] 提示：加 --debug 可在控制台查看每次节点切换详情。", fore="cyan"))
    return rotator


def run():
    """
    主函数，负责执行一系列安全扫描和检测功能

    该函数按顺序调用多个安全检测模块。每个阶段独立容错：
    单个阶段失败仅跳过该阶段，不会中断整条流水线。
    """
    from lib.core.options import parse_options, write_bypass403_url_file

    # 命令行只解析一次，结果写入全局 options 供各阶段复用
    options.update(parse_options())

    # --debug / DIRSEARCHPLUS_DEBUG=1 启用控制台日志
    if options.get("debug_mode"):
        from lib.core.logger import enable_console_logging
        enable_console_logging()

    # 执行基础初始化操作
    hhh()

    # 下游模块(403绕过/指纹/Packer-Fuzzer/子域名)按单个URL读取该文件，
    # 使用首个目标避免多URL被粘连成非法字符串；仅在启动时写一次
    if options.get("urls"):
        write_bypass403_url_file(options["urls"][0])

    # Clash 自动切换IP模式：在扫描前启动后台轮转并注入代理
    _clash_rotator = _setup_clash_mode()

    try:
        # 各阶段独立容错执行
        _run_stage("目录扫描(Controller)", Controller)
        _run_stage("JavaScript文件查找和分析", jsfind)
        _run_stage("403 Forbidden状态码绕过测试", run_bypass403)
        _run_stage("EHole指纹识别工具", ehole)
        _run_stage("打包器模糊测试(Packer-Fuzzer)", packer_fuzzer)
        _run_stage("SubFinder子域名扫描", subfinder_scan)
        _run_stage("Swagger接口扫描", swagger_scan)
    finally:
        if _clash_rotator is not None:
            _clash_rotator.stop()
            current_time = time.strftime("%H:%M:%S")
            print(set_color(f"[{current_time}] Clash 自动切换IP模式已停止：{_clash_rotator.describe()}", fore="cyan"))

if __name__ == "__main__":
    run()
