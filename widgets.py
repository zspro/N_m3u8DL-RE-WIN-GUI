"""自定义复用控件"""
import re
import html as html_mod

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLineEdit, QPushButton, QFileDialog,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QHeaderView,
    QAbstractItemView, QTextBrowser, QDialog, QFormLayout,
    QDialogButtonBox, QComboBox, QLabel, QSpinBox,
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QTextCursor, QFont
from i18n import I18n

# ── ANSI 解析 ──────────────────────────────────────────
_ANSI_COLORS = {
    "30": "#000000", "31": "#cc0000", "32": "#4e9a06", "33": "#c4a000",
    "34": "#3465a4", "35": "#75507b", "36": "#06989a", "37": "#d3d7cf",
    "90": "#555753", "91": "#ef2929", "92": "#8ae234", "93": "#fce94f",
    "94": "#729fcf", "95": "#ad7fa8", "96": "#34e2e2", "97": "#eeeeec",
}
_ANSI_BG_COLORS = {
    "40": "#000000", "41": "#cc0000", "42": "#4e9a06", "43": "#c4a000",
    "44": "#3465a4", "45": "#75507b", "46": "#06989a", "47": "#d3d7cf",
    "100": "#555753", "101": "#ef2929", "102": "#8ae234", "103": "#fce94f",
    "104": "#729fcf", "105": "#ad7fa8", "106": "#34e2e2", "107": "#eeeeec",
}
_ANSI_ESC_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_ANSI_SGR_RE = re.compile(r"\x1b\[([0-9;]*)m")

# ── 源码颜色映射 (对应 C# Spectre.Console Markup) ─────────
# Logger 级别颜色 (Logger.cs)
#   INFO  = [underline #548c26]  WARN = [underline #a89022]
#   ERROR = [underline red1]     DEBUG = [underline grey]
_LEVEL_COLORS = {
    "INFO":  "#548c26",
    "WARN":  "#a89022",
    "ERROR": "#cd0000",   # Spectre red1
    "DEBUG": "#808080",   # Spectre grey
}
_LEVEL_RE = re.compile(r"\b(ERROR|WARN|INFO|DEBUG)\b")

# 进度列颜色 (Column/*.cs)
#   RecordingStatusColumn: Recording=Color.Default, Waiting=Color.Yellow
#   RecordingDurationColumn: 正常=Color.DarkGreen, 带总时长=Color.Grey
#   DownloadSpeedColumn: Color.Green
#   DownloadStatusColumn: Color.DarkCyan, 完成=Color.Green
#   MyPercentageColumn: 完成=Color.Green
#   RecordingSizeColumn: Color.DarkCyan
_STATUS_COLORS = {
    "Recording":  "#d4d4d4",  # Color.Default
    "Waiting":    "#c4a000",  # Color.Yellow
    "Merging":    "#d4d4d4",
    "Downloaded": "#4e9a06",  # Color.Green
}
_STATUS_RE = re.compile(r"\b(Recording|Waiting|Merging|Downloaded)\b")

# Markup 内联颜色 (源码中 MarkUp 调用)
#   [darkorange3_1] = #cd8500  用于警告详情
#   [deepskyblue1]  = #00afff  用于保存名称、命令
#   [grey]          = #808080  用于文件名、调试信息
#   [green]         = #008000  用于 OK 标记
#   [cyan]          = #00ffff  用于 Program Id、管道名
#   [steelblue]     = #4682b4  用于媒体信息
#   [red]           = #ff0000  用于加密标记

# 时间戳 HH:mm:ss.fff
_TIMESTAMP_RE = re.compile(r"^(\d{2}:\d{2}:\d{2}\.\d{3})")
# 进度行中的百分比 — MyPercentageColumn: Color.Green when done
_PERCENT_RE = re.compile(r"\b(\d{1,3}%)")
# 进度行中的速度 — DownloadSpeedColumn: Color.Green
_SPEED_RE = re.compile(r"(\d+\.?\d*(?:[KMGT]?Bps|[KMGT]B/s))")
# 进度行中的时间段 — RecordingDurationColumn: Color.DarkGreen
_DURATION_RE = re.compile(r"(\d+m\d+s/\d+m\d+s)")
# 进度行中的分片计数 n/m — 与状态关键词相邻
_SEG_COUNT_RE = re.compile(r"\b(\d+/\d+)\s+(?=Recording|Waiting|Merging|Downloaded)")
# 流描述行: Vid/Aud 分辨率 | 码率 — Mediainfo: [steelblue]
_STREAM_DESC_RE = re.compile(
    r"^((?:Vid|Aud)\s+\S+(?:\s*\|\s*\d+\s*Kbps)?)"
)
# 文件大小 如 1.23MB/4.56MB — DownloadStatusColumn: Color.DarkCyan
_FILESIZE_RE = re.compile(r"(\d+\.?\d*[KMGT]?B/\d+\.?\d*[KMGT]?B)")


def _has_ansi(text: str) -> bool:
    return "\x1b[" in text


def _escape(text: str) -> str:
    return html_mod.escape(text)


def ansi_to_html(text: str) -> str:
    """将含 ANSI 转义码的文本转为带 span 的 HTML"""
    # 先清除非 SGR 的 ANSI 转义（光标移动等），只保留颜色码 (m 结尾)
    text = re.sub(r"\x1b\[[0-9;]*[A-LN-Za-ln-z]", "", text)
    result = []
    pos = 0
    fg = bg = None
    bold = False
    for m in _ANSI_SGR_RE.finditer(text):
        before = text[pos:m.start()]
        if before:
            result.append(_wrap(before, fg, bg, bold))
        codes = m.group(1).split(";") if m.group(1) else ["0"]
        for code in codes:
            if code in ("0", ""):
                fg = bg = None; bold = False
            elif code == "1":
                bold = True
            elif code in _ANSI_COLORS:
                fg = _ANSI_COLORS[code]
            elif code in _ANSI_BG_COLORS:
                bg = _ANSI_BG_COLORS[code]
        pos = m.end()
    tail = text[pos:]
    if tail:
        result.append(_wrap(tail, fg, bg, bold))
    return "".join(result)


def colorize_by_level(text: str) -> str:
    """按照 C# 源码的 Spectre.Console 颜色方案着色"""
    escaped = _escape(text)

    # 时间戳 → 与源码 Logger 的时间戳保持一致，默认色
    # (Spectre 中时间戳无特殊颜色，保持默认前景)

    # 日志级别 → 对应 Logger.cs 中的 [underline #xxxxxx]LEVEL[/]
    def _level_repl(m):
        level = m.group(1)
        color = _LEVEL_COLORS.get(level, "#d4d4d4")
        return f'<span style="color:{color};text-decoration:underline">{level}</span>'
    escaped = _LEVEL_RE.sub(_level_repl, escaped)

    # 流描述 Vid/Aud — Mediainfo.ToStringMarkUp(): [steelblue]
    escaped = _STREAM_DESC_RE.sub(
        r'<span style="color:#4682b4">\1</span>', escaped)

    # 进度状态关键词 — RecordingStatusColumn
    def _status_repl(m):
        status = m.group(1)
        color = _STATUS_COLORS.get(status, "#d4d4d4")
        return f'<span style="color:{color}">{status}</span>'
    escaped = _STATUS_RE.sub(_status_repl, escaped)

    # 分片计数 n/m — 与状态关键词同列
    escaped = _SEG_COUNT_RE.sub(
        r'<span style="color:#008b8b">\1</span> ', escaped)  # DarkCyan

    # 百分比 — MyPercentageColumn (默认 plain, 完成时 Green)
    def _pct_repl(m):
        pct = m.group(1)
        val = int(pct.rstrip("%"))
        color = "#008000" if val >= 100 else "#d4d4d4"  # Green when done
        return f'<span style="color:{color}">{pct}</span>'
    escaped = _PERCENT_RE.sub(_pct_repl, escaped)

    # 速度 — DownloadSpeedColumn: Color.Green
    escaped = _SPEED_RE.sub(
        r'<span style="color:#008000">\1</span>', escaped)

    # 时间段 — RecordingDurationColumn: Color.DarkGreen
    escaped = _DURATION_RE.sub(
        r'<span style="color:#006400">\1</span>', escaped)

    # 文件大小 — DownloadStatusColumn: Color.DarkCyan
    escaped = _FILESIZE_RE.sub(
        r'<span style="color:#008b8b">\1</span>', escaped)

    return escaped


def format_line(text: str) -> str:
    """智能格式化：有 ANSI 用 ANSI 解析，否则按日志级别着色"""
    if _has_ansi(text):
        return ansi_to_html(text)
    return colorize_by_level(text)


def _wrap(text: str, fg, bg, bold) -> str:
    escaped = _escape(text)
    styles = []
    if fg:
        styles.append(f"color:{fg}")
    if bg:
        styles.append(f"background:{bg}")
    if bold:
        styles.append("font-weight:bold")
    if styles:
        return f'<span style="{";".join(styles)}">{escaped}</span>'
    return escaped


class AnsiConsole(QWidget):
    """终端控件：ANSI 颜色 + 日志级别着色 fallback，带 stdin 输入行"""
    input_submitted = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.browser = QTextBrowser()
        self.browser.setOpenLinks(False)
        self.browser.setFont(QFont("Consolas", 9))
        # white-space:pre-wrap 让空格原样显示，不需要 &nbsp;
        self.browser.document().setDefaultStyleSheet(
            "body { white-space: pre-wrap; }"
        )
        self.browser.setStyleSheet(
            "QTextBrowser { background-color: #1e1e1e; color: #d4d4d4; }"
        )
        self.browser.document().setMaximumBlockCount(8000)
        layout.addWidget(self.browser, 1)

        self.input_line = QLineEdit()
        self.input_line.setFont(QFont("Consolas", 9))
        self.input_line.setPlaceholderText("stdin >")
        self.input_line.setStyleSheet(
            "QLineEdit { background-color: #2d2d2d; color: #d4d4d4; "
            "border: 1px solid #555; padding: 3px; }"
        )
        self.input_line.returnPressed.connect(self._on_enter)
        layout.addWidget(self.input_line)

        self._last_was_progress = False

    def _on_enter(self):
        text = self.input_line.text()
        self.input_line.clear()
        self.append_html(
            f'<span style="color:#569cd6">&gt; {_escape(text)}</span>'
        )
        self._last_was_progress = False
        self.input_submitted.emit(text)

    def append_line(self, text: str, replace_last=False):
        if replace_last and self._last_was_progress:
            self._replace_last_block(format_line(text))
        else:
            self.append_html(format_line(text))
        self._last_was_progress = replace_last

    def append_html(self, html_str: str):
        self.browser.append(html_str)
        self._scroll_to_end()

    def _replace_last_block(self, html_str: str):
        """覆盖最后一行（用于进度更新）"""
        cursor = self.browser.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.movePosition(QTextCursor.StartOfBlock, QTextCursor.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertHtml(html_str)
        self._scroll_to_end()

    def _scroll_to_end(self):
        cursor = self.browser.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.browser.setTextCursor(cursor)

    def clear(self):
        self.browser.clear()
        self._last_was_progress = False


class PathSelector(QWidget):
    """文件/目录选择控件: QLineEdit + 浏览按钮"""
    path_changed = Signal(str)

    def __init__(self, mode="directory", file_filter="", parent=None):
        super().__init__(parent)
        self._mode = mode
        self._filter = file_filter
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.line_edit = QLineEdit()
        self.btn = QPushButton(I18n.t("btn.browse"))
        layout.addWidget(self.line_edit, 1)
        layout.addWidget(self.btn)
        self.btn.clicked.connect(self._browse)
        self.line_edit.textChanged.connect(self.path_changed.emit)
        I18n.on_language_changed(self._retranslate)

    def _browse(self):
        if self._mode == "directory":
            path = QFileDialog.getExistingDirectory(self, "")
        else:
            path, _ = QFileDialog.getOpenFileName(self, "", "", self._filter)
        if path:
            self.line_edit.setText(path)

    def text(self) -> str:
        return self.line_edit.text().strip()

    def setText(self, text: str):
        self.line_edit.setText(text)

    def _retranslate(self):
        self.btn.setText(I18n.t("btn.browse"))


class KeyValueTable(QWidget):
    """键值对表格，用于 HTTP Headers"""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(
            [I18n.t("label.header_key"), I18n.t("label.header_value")]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        self.btn_add = QPushButton(I18n.t("btn.add"))
        self.btn_remove = QPushButton(I18n.t("btn.remove"))
        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_remove)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.btn_add.clicked.connect(self._add_row)
        self.btn_remove.clicked.connect(self._remove_row)
        I18n.on_language_changed(self._retranslate)

    def _add_row(self):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(""))
        self.table.setItem(row, 1, QTableWidgetItem(""))

    def _remove_row(self):
        rows = sorted(set(i.row() for i in self.table.selectedItems()), reverse=True)
        for row in rows:
            self.table.removeRow(row)

    def get_headers(self) -> dict:
        headers = {}
        for row in range(self.table.rowCount()):
            key_item = self.table.item(row, 0)
            val_item = self.table.item(row, 1)
            if key_item and val_item:
                k = key_item.text().strip()
                v = val_item.text().strip()
                if k:
                    headers[k] = v
        return headers

    def set_headers(self, headers: dict):
        self.table.setRowCount(0)
        for k, v in headers.items():
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(k))
            self.table.setItem(row, 1, QTableWidgetItem(v))

    def _retranslate(self):
        self.table.setHorizontalHeaderLabels(
            [I18n.t("label.header_key"), I18n.t("label.header_value")]
        )
        self.btn_add.setText(I18n.t("btn.add"))
        self.btn_remove.setText(I18n.t("btn.remove"))


class MuxImportDialog(QDialog):
    """混流导入编辑对话框: path + lang + name"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(I18n.t("dialog.mux_import_title"))
        self.setMinimumWidth(500)
        form = QFormLayout(self)

        self.path_selector = PathSelector("file")
        form.addRow(I18n.t("label.mux_import_path"), self.path_selector)

        self.lang_edit = QLineEdit()
        self.lang_edit.setPlaceholderText("chi, eng, jpn ...")
        form.addRow(I18n.t("label.mux_import_lang"), self.lang_edit)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("中文 (简体)")
        form.addRow(I18n.t("label.mux_import_name"), self.name_edit)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        form.addRow(btn_box)

    def get_value(self) -> str:
        path = self.path_selector.text()
        if not path:
            return ""
        parts = [f"path={path}"]
        lang = self.lang_edit.text().strip()
        if lang:
            parts.append(f"lang={lang}")
        name = self.name_edit.text().strip()
        if name:
            parts.append(f"name={name}")
        return ":".join(parts)


# ── StreamFilterDialog ──

class StreamFilterDialog(QDialog):
    """流筛选器辅助构建对话框"""

    _REGEX_FIELDS = ("id", "lang", "name", "codecs", "res", "frame", "ch", "range", "url")

    def __init__(self, parent=None, initial_value=""):
        super().__init__(parent)
        self.setWindowTitle(I18n.t("dialog.stream_filter_title"))
        self.setMinimumWidth(450)
        form = QFormLayout(self)

        self.for_combo = QComboBox()
        self.for_combo.addItems(["", "best", "worst", "all",
                                  "best2", "best3", "worst2", "worst3"])
        form.addRow("for:", self.for_combo)

        self._fields = {}
        for name in self._REGEX_FIELDS:
            edit = QLineEdit()
            edit.setPlaceholderText(I18n.t("label.filter_regex_tip"))
            self._fields[name] = edit
            form.addRow(f"{name}:", edit)

        self.segs_min = QSpinBox()
        self.segs_min.setRange(0, 999999)
        self.segs_min.setSpecialValueText("-")
        form.addRow("segsMin:", self.segs_min)

        self.segs_max = QSpinBox()
        self.segs_max.setRange(0, 999999)
        self.segs_max.setSpecialValueText("-")
        form.addRow("segsMax:", self.segs_max)

        self.plist_dur_min = QLineEdit()
        self.plist_dur_min.setPlaceholderText("1h20m30s")
        form.addRow("plistDurMin:", self.plist_dur_min)

        self.plist_dur_max = QLineEdit()
        self.plist_dur_max.setPlaceholderText("1h00m00s")
        form.addRow("plistDurMax:", self.plist_dur_max)

        self.preview_edit = QLineEdit()
        self.preview_edit.setReadOnly(True)
        form.addRow(I18n.t("label.filter_preview"), self.preview_edit)

        # 实时预览
        self.for_combo.currentTextChanged.connect(self._update_preview)
        for edit in self._fields.values():
            edit.textChanged.connect(self._update_preview)
        self.segs_min.valueChanged.connect(self._update_preview)
        self.segs_max.valueChanged.connect(self._update_preview)
        self.plist_dur_min.textChanged.connect(self._update_preview)
        self.plist_dur_max.textChanged.connect(self._update_preview)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        form.addRow(btn_box)

        if initial_value:
            self._parse_initial(initial_value)
        self._update_preview()

    def _parse_initial(self, value: str):
        if "=" not in value:
            idx = self.for_combo.findText(value)
            if idx >= 0:
                self.for_combo.setCurrentIndex(idx)
            return
        for part in value.split(":"):
            if "=" not in part:
                continue
            k, v = part.split("=", 1)
            if k == "for":
                idx = self.for_combo.findText(v)
                if idx >= 0:
                    self.for_combo.setCurrentIndex(idx)
            elif k in self._fields:
                self._fields[k].setText(v)
            elif k == "segsMin" and v.isdigit():
                self.segs_min.setValue(int(v))
            elif k == "segsMax" and v.isdigit():
                self.segs_max.setValue(int(v))
            elif k == "plistDurMin":
                self.plist_dur_min.setText(v)
            elif k == "plistDurMax":
                self.plist_dur_max.setText(v)

    def _update_preview(self):
        self.preview_edit.setText(self.get_value())

    def get_value(self) -> str:
        parts = []
        for_val = self.for_combo.currentText()
        if for_val:
            parts.append(f"for={for_val}")
        for name, edit in self._fields.items():
            val = edit.text().strip()
            if val:
                parts.append(f"{name}={val}")
        if self.segs_min.value() > 0:
            parts.append(f"segsMin={self.segs_min.value()}")
        if self.segs_max.value() > 0:
            parts.append(f"segsMax={self.segs_max.value()}")
        dur_min = self.plist_dur_min.text().strip()
        if dur_min:
            parts.append(f"plistDurMin={dur_min}")
        dur_max = self.plist_dur_max.text().strip()
        if dur_max:
            parts.append(f"plistDurMax={dur_max}")
        return ":".join(parts)
