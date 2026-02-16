"""任务队列与进程管理"""
import re
import uuid
from dataclasses import dataclass, field
from enum import Enum

from PySide6.QtCore import QObject, QProcess, Signal

# 匹配 N_m3u8DL-RE 的进度行，如:
#   Vid 3840x2160 | 15000 Kbps 00m00s/00m12s 1/3 Recording  33% 2.50MBps
#   Vid 3840x2160 | 15000 Kbps 00m12s/00m12s 3/3 Waiting   100% -
_PROGRESS_RE = re.compile(
    r"^\s*\S+.*\d+/\d+\s+(?:Recording|Waiting|Merging|Downloaded)\s+\d+%"
)


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


@dataclass
class DownloadTask:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    url: str = ""
    command: list = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    output_log: list = field(default_factory=list)
    progress: str = ""


class TaskManager(QObject):
    """管理下载任务队列，使用 QProcess 执行"""

    task_added = Signal(object)       # DownloadTask
    task_updated = Signal(object)     # DownloadTask
    task_removed = Signal(str)        # task_id
    output_received = Signal(str, str, bool)  # task_id, line, is_cr (覆盖当前行)
    task_finished = Signal(str, int)    # task_id, exit_code

    def __init__(self, max_concurrent=1, parent=None):
        super().__init__(parent)
        self.tasks: list[DownloadTask] = []
        self.max_concurrent = max_concurrent
        self._processes: dict[str, QProcess] = {}

    def add_task(self, task: DownloadTask):
        self.tasks.append(task)
        self.task_added.emit(task)
        self._start_next()

    def remove_task(self, task_id: str):
        self.stop_task(task_id)
        self.tasks = [t for t in self.tasks if t.id != task_id]
        self.task_removed.emit(task_id)

    def stop_task(self, task_id: str):
        proc = self._processes.get(task_id)
        if proc and proc.state() != QProcess.NotRunning:
            proc.kill()
            proc.waitForFinished(3000)
        task = self._find_task(task_id)
        if task and task.status == TaskStatus.RUNNING:
            task.status = TaskStatus.STOPPED
            self.task_updated.emit(task)

    def write_stdin(self, task_id: str, text: str):
        """向运行中的进程写入 stdin"""
        proc = self._processes.get(task_id)
        if proc and proc.state() == QProcess.Running:
            proc.write((text + "\n").encode("utf-8"))

    def start_task_now(self, task: DownloadTask):
        """立即启动任务，不受并发限制"""
        self.tasks.append(task)
        self.task_added.emit(task)
        self._launch(task)

    def _start_next(self):
        running = sum(1 for t in self.tasks if t.status == TaskStatus.RUNNING)
        if running >= self.max_concurrent:
            return
        for task in self.tasks:
            if task.status == TaskStatus.PENDING:
                self._launch(task)
                break

    def _launch(self, task: DownloadTask):
        if not task.command:
            return
        task.status = TaskStatus.RUNNING
        self.task_updated.emit(task)

        proc = QProcess(self)
        proc.setProgram(task.command[0])
        proc.setArguments(task.command[1:])
        proc.setProcessChannelMode(QProcess.MergedChannels)

        proc.readyReadStandardOutput.connect(
            lambda tid=task.id, p=proc: self._on_output(tid, p)
        )
        proc.finished.connect(
            lambda exit_code, _exit_status, tid=task.id: self._on_finished(tid, exit_code)
        )

        self._processes[task.id] = proc
        proc.start()

    def _on_output(self, task_id: str, proc: QProcess):
        data = proc.readAllStandardOutput().data()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("gbk", errors="replace")

        for line in text.split("\n"):
            if not line:
                continue
            # 处理 \r: 取最后一段
            parts = line.split("\r")
            parts = [p for p in parts if p]
            if not parts:
                continue
            content = parts[-1]

            # 判断是否为进度行（应覆盖上一行）
            is_progress = bool(_PROGRESS_RE.match(content))
            # 也检测 \r 覆盖
            is_cr = len(parts) > 1 or line.startswith("\r")
            should_replace = is_progress or is_cr

            task = self._find_task(task_id)
            if task:
                if should_replace and task.output_log and _PROGRESS_RE.match(task.output_log[-1]):
                    task.output_log[-1] = content
                else:
                    task.output_log.append(content)
                # 提取百分比
                if is_progress:
                    pct_m = re.search(r"(\d{1,3})%", content)
                    if pct_m:
                        task.progress = pct_m.group(0)
            self.output_received.emit(task_id, content, should_replace)

    def _on_finished(self, task_id: str, exit_code: int):
        task = self._find_task(task_id)
        if task and task.status == TaskStatus.RUNNING:
            task.status = TaskStatus.COMPLETED if exit_code == 0 else TaskStatus.FAILED
            self.task_updated.emit(task)
        self._processes.pop(task_id, None)
        self.task_finished.emit(task_id, exit_code)
        self._start_next()

    def _find_task(self, task_id: str) -> DownloadTask | None:
        for t in self.tasks:
            if t.id == task_id:
                return t
        return None
