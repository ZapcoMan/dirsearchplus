import os
import gc
import time
import re

from urllib.parse import urlparse

from lib.connection.dns import cache_dns
from lib.connection.requester import Requester
from lib.core.data import blacklists, options
from lib.core.decorators import locked
from lib.core.dictionary import Dictionary, get_blacklists
from lib.core.exceptions import (
    InvalidRawRequest,
    InvalidURLException,
    RequestException,
    SkipTargetInterrupt,
    QuitInterrupt,
    UnpicklingError,
)
from lib.core.fuzzer import Fuzzer
from lib.core.logger import enable_logging, logger
from lib.core.settings import (
    BANNER,
    DEFAULT_HEADERS,
    DEFAULT_SESSION_FILE,
    EXTENSION_RECOGNITION_REGEX,
    MAX_CONSECUTIVE_REQUEST_ERRORS,
    NEW_LINE,
    SCRIPT_PATH,
    STANDARD_PORTS,
    PAUSING_WAIT_TIMEOUT,
    UNKNOWN,
)
from lib.parse.rawrequest import parse_raw
from lib.parse.url import clean_path, parse_path
from lib.reports.csv_report import CSVReport
from lib.reports.html_report import HTMLReport
from lib.reports.json_report import JSONReport
from lib.reports.markdown_report import MarkdownReport
from lib.reports.plain_text_report import PlainTextReport
from lib.reports.simple_report import SimpleReport
from lib.reports.xml_report import XMLReport
from lib.reports.sqlite_report import SQLiteReport
from lib.utils.common import get_valid_filename, lstrip_once, sanitize_text
from lib.utils.file import FileUtils
from lib.utils.pickle import pickle, unpickle
from lib.utils.schemedet import detect_scheme
from lib.view.colors import set_color
from lib.view.terminal import output


class Controller:
    """
    控制器类，用于管理整个扫描流程。

    负责初始化配置、处理会话恢复与保存、设置请求对象和字典、运行扫描任务等核心功能。
    """

    def __init__(self):
        """
        初始化控制器实例。

        根据是否提供会话文件决定是从旧会话加载还是进行全新设置，并启动主运行循环。
        """
        if options["session_file"]:
            self._import(options["session_file"])
            self.old_session = True
        else:
            self.setup()
            self.old_session = False

        self.run()

    def _import(self, session_file):
        """
        从指定的会话文件中导入之前的状态信息。

        参数:
            session_file (str): 会话文件路径

        异常:
            UnpicklingError: 当会话文件格式无效或版本过旧时抛出
        """
        try:
            with open(session_file, "rb") as fd:
                indict, last_output, opt = unpickle(fd)
                options.update(opt)
        except UnpicklingError:
            output.error(
                f"{session_file} is not a valid session file or it's in an old format"
            )
            exit(1)

        self.__dict__ = {**indict, **vars(self)}
        print(last_output)

    def _export(self, session_file):
        """
        将当前状态导出到会话文件以供后续恢复使用。

        参数:
            session_file (str): 目标会话文件路径
        """
        # Save written output
        last_output = output.buffer.rstrip()

        # Can't pickle Fuzzer class due to _thread.lock objects
        del self.fuzzer

        with open(session_file, "wb") as fd:
            pickle((vars(self), last_output, options), fd)

    def setup(self):
        """
        设置初始环境变量及组件。

        包括黑名单更新、原始请求解析（如适用）、请求头设定、认证信息配置、日志记录启用、报告目录创建等。
        """
        blacklists.update(get_blacklists())

        if options["raw_file"]:
            try:
                options.update(
                    zip(
                        ["urls", "http_method", "headers", "data"],
                        parse_raw(options["raw_file"]),
                    )
                )
            except InvalidRawRequest as e:
                print(str(e))
                exit(1)
        else:
            options["headers"] = {**DEFAULT_HEADERS, **options["headers"]}

            if options["user_agent"]:
                options["headers"]["user-agent"] = options["user_agent"]

            if options["cookie"]:
                options["headers"]["cookie"] = options["cookie"]

        self.requester = Requester()
        self.dictionary = Dictionary(files=options["wordlists"])
        self.results = []
        # 防御性拷贝：扫描过程会 pop 消费 targets，若直接引用 options["urls"]
        # 会把全局配置里的目标列表清空，导致后续阶段(JSFind等)拿不到目标
        self.targets = list(options["urls"])
        self.start_time = time.time()
        self.passed_urls = set()
        self.directories = []
        self.report = None
        self.batch = False
        self.jobs_processed = 0
        self.errors = 0
        self.consecutive_errors = 0

        if options["auth"]:
            self.requester.set_auth(options["auth_type"], options["auth"])

        if options["proxy_auth"]:
            self.requester.set_proxy_auth(options["proxy_auth"])

        if options["log_file"]:
            options["log_file"] = FileUtils.get_abs_path(options["log_file"])

            try:
                FileUtils.create_dir(FileUtils.parent(options["log_file"]))
                if not FileUtils.can_write(options["log_file"]):
                    raise Exception

                enable_logging()

            except Exception:
                output.error(
                    f'Couldn\'t create log file at {options["log_file"]}'
                )
                exit(1)

        if options["autosave_report"]:
            self.report_path = options["output_path"] or FileUtils.build_path(
                SCRIPT_PATH, "reports"
            )

            try:
                FileUtils.create_dir(self.report_path)
                if not FileUtils.can_write(self.report_path):
                    raise Exception

            except Exception:
                output.error(
                    f"Couldn't create report folder at {self.report_path}"
                )
                exit(1)

        output.header(BANNER)
        output.config(len(self.dictionary))

        self.setup_reports()

        if options["log_file"]:
            output.log_file(options["log_file"])

    def run(self):
        """
        主执行循环，依次处理所有目标URL。

        每个目标都会被分配一个Fuzzer实例来执行实际的探测工作。根据不同的异常类型采取相应的错误处理策略。
        """
        # match_callbacks and not_found_callbacks callback values:
        #  - *args[0]: lib.connection.Response() object
        #
        # error_callbacks callback values:
        #  - *args[0]: exception
        match_callbacks = (
            self.match_callback, self.reset_consecutive_errors
        )
        not_found_callbacks = (
            self.update_progress_bar, self.reset_consecutive_errors
        )
        error_callbacks = (self.raise_error, self.append_error_log)

        while self.targets:
            url = self.targets[0]
            self.fuzzer = Fuzzer(
                self.requester,
                self.dictionary,
                match_callbacks=match_callbacks,
                not_found_callbacks=not_found_callbacks,
                error_callbacks=error_callbacks,
            )

            try:
                self.set_target(url)

                if not self.directories:
                    for subdir in options["subdirs"]:
                        self.add_directory(self.base_path + subdir)

                if not self.old_session:
                    output.target(self.url)

                self.start()

            except (
                InvalidURLException,
                RequestException,
                SkipTargetInterrupt,
                KeyboardInterrupt,
            ) as e:
                self.directories.clear()
                self.dictionary.reset()

                if e.args:
                    output.error(str(e))

            except QuitInterrupt as e:
                output.error(e.args[0])
                exit(0)

            finally:
                self.targets.pop(0)
        current_time = time.strftime("%H:%M:%S")
        message = set_color("Task Completed", fore="yellow", style="bright")
        output.warning(f"[{current_time}] {message}")

        if options["session_file"]:
            try:
                os.remove(options["session_file"])
            except Exception:
                output.error("Failed to delete old session file, remove it to free some space")

    def start(self):
        """
        开始对当前目标的所有目录进行扫描。

        循环遍历待扫描目录列表，每次调用Fuzzer开始一次新的扫描过程并处理结果。
        """
        while self.directories:
            try:
                gc.collect()

                current_directory = self.directories[0]

                if not self.old_session:
                    current_time = time.strftime("%H:%M:%S")
                    msg = f"{NEW_LINE}[{current_time}] Starting: {current_directory}"

                    output.warning(msg)

                self.fuzzer.set_base_path(current_directory)
                self.fuzzer.start()
                self.process()

            except KeyboardInterrupt:
                pass

            finally:
                self.dictionary.reset()
                self.directories.pop(0)

                self.jobs_processed += 1
                self.old_session = False

    def set_target(self, url):
        """
        解析并设置当前要扫描的目标URL。

        处理协议识别、端口默认值填充、凭据提取以及DNS缓存等功能。

        参数:
            url (str): 用户输入的目标地址字符串
        """
        # If no scheme specified, unset it first
        if "://" not in url:
            url = f'{options["scheme"] or UNKNOWN}://{url}'
        if not url.endswith("/"):
            url += "/"

        parsed = urlparse(url)
        self.base_path = lstrip_once(parsed.path, "/")

        # Credentials in URL：用 rsplit 支持密码中包含 @，并正确替换不可变 namedtuple 字段
        if "@" in parsed.netloc:
            cred, netloc_without_cred = parsed.netloc.rsplit("@", 1)
            parsed = parsed._replace(netloc=netloc_without_cred)
            self.requester.set_auth("basic", cred)

        # 用 urlparse 解析主机与端口，正确处理 IPv6 字面量（如 [::1]:8080）
        host = parsed.hostname or ""
        url_host = f"[{host}]" if ":" in host else host

        if parsed.scheme not in (UNKNOWN, "https", "http"):
            raise InvalidURLException(f"Unsupported URI scheme: {parsed.scheme}")

        # If no port specified, set default (80, 443)
        try:
            port = parsed.port
        except ValueError:
            raise InvalidURLException(
                f"Invalid port number: {parsed.netloc.rsplit(':', 1)[-1]}"
            )

        if port is None:
            port = STANDARD_PORTS.get(parsed.scheme, None)
        elif not 0 < port < 65536:
            raise InvalidURLException(f"Invalid port number: {port}")

        if options["ip"]:
            cache_dns(host, port, options["ip"])

        try:
            # If no scheme is found, detect it by port number
            scheme = (
                parsed.scheme
                if parsed.scheme != UNKNOWN
                else detect_scheme(host, port)
            )
        except ValueError:
            # If the user neither provides the port nor scheme, guess them based
            # on standard website characteristics
            scheme = detect_scheme(host, 443)
            port = STANDARD_PORTS[scheme]

        self.url = f"{scheme}://{url_host}"

        if port != STANDARD_PORTS[scheme]:
            self.url += f":{port}"

        self.url += "/"

        self.requester.set_url(self.url)

    def setup_batch_reports(self):
        """
        创建批量报告存储目录。

        返回:
            str: 新建的批处理报告目录绝对路径
        """
        """Create batch report folder"""

        self.batch = True
        current_time = time.strftime("%y-%m-%d_%H-%M-%S")
        batch_session = f"BATCH-{current_time}"
        batch_directory_path = FileUtils.build_path(self.report_path, batch_session)

        try:
            FileUtils.create_dir(batch_directory_path)
        except Exception:
            output.error(f"Couldn't create batch folder at {batch_directory_path}")
            exit(1)

        return batch_directory_path

    def get_output_extension(self):
        """
        获取输出文件扩展名。

        返回:
            str: 对应于所选输出格式的文件后缀
        """
        if options["output_format"] in ("plain", "simple"):
            return "txt"

        return options["output_format"]

    def setup_reports(self):
        """
        配置报告文件路径及相关属性。

        若启用了自动保存且未手动指定输出文件，则自动生成唯一命名规则下的报告文件路径。
        """
        """Create report file"""

        output_file = options["output_file"]


        if options["autosave_report"] and not output_file:
            if len(self.targets) > 1:
                directory_path = self.setup_batch_reports()
                filename = "BATCH." + self.get_output_extension()
            else:
                parsed = urlparse(self.targets[0])

                if not parsed.netloc:
                    parsed = urlparse(f"//{self.targets[0]}")

                filename = get_valid_filename(f"{parsed.path}_")
                filename += time.strftime("%y-%m-%d_%H-%M-%S")
                filename += f".{self.get_output_extension()}"
                safe_netloc = sanitize_text(f"//{parsed.netloc}").lstrip("/").rsplit("@", 1)[-1]
                directory_path = FileUtils.build_path(
                    self.report_path, get_valid_filename(f"{parsed.scheme}_{safe_netloc}")
                )

            output_file = FileUtils.get_abs_path((FileUtils.build_path(directory_path, filename)))
            if FileUtils.exists(output_file):
                i = 2
                while FileUtils.exists(f"{output_file}_{i}"):
                    i += 1

                output_file += f"_{i}"

            # 必须在文件名去重调整之后再记录路径，确保 dir_file_path.txt 指向报告实际保存的位置，
            # 供后续 swagger/ehole 阶段读取；旧实现在调整前写入，重复运行时路径会指向不存在的基础文件
            try:
                with open(os.path.join(SCRIPT_PATH, 'dir_file_path.txt'), 'w', encoding='utf-8') as f:
                    f.write(output_file)
            except Exception:
                logger.debug("写入 dir_file_path.txt 失败", exc_info=True)

            try:
                FileUtils.create_dir(directory_path)
            except Exception:
                output.error(
                    f"Couldn't create the reports folder at {directory_path}"
                )
                exit(1)

        if not output_file:
            return

        if options["output_format"] == "plain":
            self.report = PlainTextReport(output_file)
        elif options["output_format"] == "json":
            self.report = JSONReport(output_file)
        elif options["output_format"] == "xml":
            self.report = XMLReport(output_file)
        elif options["output_format"] == "md":
            self.report = MarkdownReport(output_file)
        elif options["output_format"] == "csv":
            self.report = CSVReport(output_file)
        elif options["output_format"] == "html":
            self.report = HTMLReport(output_file)
        elif options["output_format"] == "sqlite":
            self.report = SQLiteReport(output_file)
        else:
            self.report = SimpleReport(output_file)

        output.output_file(output_file)

    def reset_consecutive_errors(self, response):
        """
        重置连续错误计数器。

        参数:
            response: 响应对象（虽然未直接使用但符合回调接口要求）
        """
        self.consecutive_errors = 0

    def match_callback(self, response):
        """
        成功匹配响应后的回调函数。

        执行包括跳过特定状态码检查、输出状态报告、递归扫描子路径、重放代理请求以及将结果写入报告等操作。

        参数:
            response: 接收到的有效HTTP响应对象
        """
        if response.status in options["skip_on_status"]:
            raise SkipTargetInterrupt(
                f"Skipped the target due to {response.status} status code"
            )

        output.status_report(response, options["full_url"])

        # 如果状态码是403，写入到403list.txt文件（固定到项目根，避免依赖当前工作目录）
        if response.status == 403:
            try:
                with open(os.path.join(SCRIPT_PATH, '403list.txt'), 'a+', encoding='utf-8') as f:
                    f.write(response.full_path + '\n')
            except Exception:
                pass

        if response.status in options["recursion_status_codes"] and any(
            (
                options["recursive"],
                options["deep_recursive"],
                options["force_recursive"],
            )
        ):
            if response.redirect:
                new_path = clean_path(parse_path(response.redirect))
                added_to_queue = self.recur_for_redirect(response.path, new_path)
            elif len(response.history):
                old_path = clean_path(parse_path(response.history[0]))
                added_to_queue = self.recur_for_redirect(old_path, response.path)
            else:
                added_to_queue = self.recur(response.path)

            if added_to_queue:
                output.new_directories(added_to_queue)

        if options["replay_proxy"]:
            # Replay the request with new proxy
            self.requester.request(response.full_path, proxy=options["replay_proxy"])

        if self.report:
            self.results.append(response)
            self.report.save(self.results)

    def update_progress_bar(self, response):
        """
        更新进度条显示信息。

        计算已完成/剩余的工作量比例，并刷新终端界面中的进度展示。

        参数:
            response: HTTP响应对象（仅作为回调参数传递）
        """
        jobs_count = (
            # Jobs left for unscanned targets
            len(options["subdirs"]) * (len(self.targets) - 1)
            # Jobs left for the current target
            + len(self.directories)
            # Finished jobs
            + self.jobs_processed
        )

        output.last_path(
            self.dictionary.index,
            len(self.dictionary),
            self.jobs_processed + 1,
            jobs_count,
            self.requester.rate,
            self.errors,
        )

    def raise_error(self, exception):
        """
        错误发生时触发的回调方法。

        判断是否需要立即退出程序；否则增加错误计数并在超过阈值时中断当前目标扫描。

        参数:
            exception: 发生的具体异常对象
        """
        if options["exit_on_error"]:
            raise QuitInterrupt("Canceled due to an error")

        self.errors += 1
        self.consecutive_errors += 1

        if self.consecutive_errors > MAX_CONSECUTIVE_REQUEST_ERRORS:
            raise SkipTargetInterrupt("Too many request errors")

    def append_error_log(self, exception):
        """
        将发生的异常详细信息追加至日志系统。

        参数:
            exception: 异常对象，其traceback会被记录下来
        """
        logger.exception(exception)

    def handle_pause(self):
        """
        处理用户按下Ctrl+C暂停命令的情况。

        提供交互式菜单让用户选择继续、跳转下一个目录、切换目标或退出程序。
        """
        output.warning(
            "CTRL+C detected: Pausing threads, please wait...", do_save=False
        )
        self.fuzzer.pause()

        start_time = time.time()
        while True:
            is_timed_out = time.time() - start_time > PAUSING_WAIT_TIMEOUT
            if self.fuzzer.is_stopped() or is_timed_out:
                break

            time.sleep(0.2)

        while True:
            msg = "[q]uit / [c]ontinue"

            if len(self.directories) > 1:
                msg += " / [n]ext"

            if len(self.targets) > 1:
                msg += " / [s]kip target"

            output.in_line(msg + ": ")

            option = input()

            if option.lower() == "q":
                output.in_line("[s]ave / [q]uit without saving: ")

                option = input()

                if option.lower() == "s":
                    msg = f'Save to file [{options["session_file"] or DEFAULT_SESSION_FILE}]: '

                    output.in_line(msg)

                    session_file = (
                        input() or options["session_file"] or DEFAULT_SESSION_FILE
                    )

                    self._export(session_file)
                    raise QuitInterrupt(f"Session saved to: {session_file}")
                elif option.lower() == "q":
                    raise QuitInterrupt("Canceled by the user")

            elif option.lower() == "c":
                self.fuzzer.resume()
                return

            elif option.lower() == "n" and len(self.directories) > 1:
                self.fuzzer.stop()
                return

            elif option.lower() == "s" and len(self.targets) > 1:
                raise SkipTargetInterrupt("Target skipped by the user")

    def is_timed_out(self):
        """
        检查是否已超出最大允许运行时间限制。

        返回:
            bool: 是否超时标志位
        """
        return time.time() - self.start_time > options["max_time"] > 0

    def process(self):
        """
        等待当前Fuzzer完成一轮扫描周期。

        在等待期间持续检测是否达到超时条件或接收到键盘中断信号。
        """
        while True:
            try:
                while not self.fuzzer.wait(0.25):
                    if self.is_timed_out():
                        raise SkipTargetInterrupt(
                            "Runtime exceeded the maximum set by the user"
                        )

                break

            except KeyboardInterrupt:
                self.handle_pause()

    def add_directory(self, path):
        """
        添加一个新的目录路径进入递归扫描队列。

        参数:
            path (str): 待加入的相对路径字符串
        """
        """Add directory to the recursion queue"""

        # Pass if path is in exclusive directories
        if any(
            "/" + dir in path for dir in options["exclude_subdirs"]
        ):
            return

        url = self.url + path

        if (
            path.count("/") - self.base_path.count("/") > options["recursion_depth"] > 0
            or url in self.passed_urls
        ):
            return

        self.directories.append(path)
        self.passed_urls.add(url)

    @locked
    def recur(self, path):
        """
        根据递归选项决定如何展开给定路径。

        参数:
            path (str): 当前发现的路径

        返回:
            list[str]: 新增进队列的目录路径集合
        """
        dirs_count = len(self.directories)
        path = clean_path(path)

        if options["force_recursive"] and not path.endswith("/"):
            path += "/"

        if options["deep_recursive"]:
            i = 0
            for _ in range(path.count("/")):
                i = path.index("/", i) + 1
                self.add_directory(path[:i])
        elif (
            options["recursive"]
            and path.endswith("/")
            and re.search(EXTENSION_RECOGNITION_REGEX, path[:-1]) is None
        ):
            self.add_directory(path)

        # Return newly added directories
        return self.directories[dirs_count:]

    def recur_for_redirect(self, path, redirect_path):
        """
        特殊情况下针对重定向路径执行递归逻辑。

        参数:
            path (str): 原始访问路径
            redirect_path (str): 实际跳转到的新路径

        返回:
            list[str]: 若满足条件则返回新增路径列表，否则为空数组
        """
        if redirect_path == path + "/":
            return self.recur(redirect_path)

        return []
