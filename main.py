"""N_m3u8DL-RE PySide6 GUI 主窗口"""
import sys
import os
import json

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QLineEdit, QSpinBox, QDoubleSpinBox,
    QCheckBox, QComboBox, QPushButton, QPlainTextEdit, QSplitter,
    QTableWidget, QTableWidgetItem, QHeaderView, QFormLayout,
    QGroupBox, QFileDialog, QMessageBox, QDialog, QDialogButtonBox,
    QDateTimeEdit, QListWidget, QAbstractItemView, QToolBar,
    QScrollArea, QMenu, QToolButton,
)
from PySide6.QtCore import Qt, QDateTime, QTranslator, QLibraryInfo, QLocale
from PySide6.QtGui import QAction

# 确保 gui 目录在 path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from i18n import I18n
from widgets import PathSelector, KeyValueTable, AnsiConsole, MuxImportDialog, StreamFilterDialog
from command_builder import build_command
from task_manager import TaskManager, DownloadTask, TaskStatus

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
DEFAULT_EXE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "N_m3u8DL-RE.exe")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.exe_path = DEFAULT_EXE
        self.task_manager = TaskManager(parent=self)
        self._selected_task_id = None
        self._cfg = {}

        self._load_config()
        self._setup_ui()
        self._apply_config()
        self._connect_signals()
        self._retranslate()
        I18n.on_language_changed(self._retranslate)

    # ── UI 构建 ──────────────────────────────────────────
    def _setup_ui(self):
        self.setMinimumSize(900, 700)

        # 工具栏
        toolbar = QToolBar()
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["中文", "English"])
        if I18n.get_language() == "en-US":
            self.lang_combo.setCurrentIndex(1)
        self.lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        self.lang_label = QLabel()
        toolbar.addWidget(self.lang_label)
        toolbar.addWidget(self.lang_combo)
        toolbar.addSeparator()

        self.exe_action = QAction("", self)
        self.exe_action.triggered.connect(self._select_exe)
        toolbar.addAction(self.exe_action)

        # 主布局
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        splitter = QSplitter(Qt.Vertical)
        main_layout.addWidget(splitter)

        # 上部: Tab + 按钮
        top_widget = QWidget()
        top_layout = QVBoxLayout(top_widget)
        top_layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        self._build_tab_basic()
        self._build_tab_download()
        self._build_tab_stream()
        self._build_tab_encryption()
        self._build_tab_live()
        self._build_tab_advanced()
        top_layout.addWidget(self.tabs)

        # 操作按钮
        btn_layout = QHBoxLayout()
        self.btn_add_queue = QPushButton()
        self.btn_start_now = QPushButton()
        self.btn_preview = QPushButton()
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_add_queue)
        btn_layout.addWidget(self.btn_start_now)
        btn_layout.addWidget(self.btn_preview)
        top_layout.addLayout(btn_layout)
        splitter.addWidget(top_widget)

        # 中部: 输出日志
        output_widget = QWidget()
        output_layout = QVBoxLayout(output_widget)
        output_layout.setContentsMargins(0, 0, 0, 0)
        out_header = QHBoxLayout()
        self.output_label = QLabel()
        self.btn_clear_log = QPushButton()
        out_header.addWidget(self.output_label)
        out_header.addStretch()
        out_header.addWidget(self.btn_clear_log)
        output_layout.addLayout(out_header)
        self.output_console = AnsiConsole()
        self.output_console.input_submitted.connect(self._on_stdin_input)
        output_layout.addWidget(self.output_console)
        splitter.addWidget(output_widget)

        # 下部: 任务队列
        self.task_table = QTableWidget(0, 4)
        self.task_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.task_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.task_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        splitter.addWidget(self.task_table)

        splitter.setSizes([400, 180, 120])
        self.setAcceptDrops(True)

    def _add_scrollable_tab(self, widget, tab_text=""):
        """将 widget 包裹在 QScrollArea 中再添加到 Tab"""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        self.tabs.addTab(scroll, tab_text)

    def _make_filter_row(self, line_edit):
        """为筛选器 QLineEdit 创建带 '...' 按钮的行"""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(line_edit, 1)
        btn = QPushButton("...")
        btn.setFixedWidth(30)
        btn.clicked.connect(lambda: self._open_filter_dialog(line_edit))
        lay.addWidget(btn)
        return w

    def _open_filter_dialog(self, line_edit):
        dlg = StreamFilterDialog(self, initial_value=line_edit.text().strip())
        if dlg.exec() == QDialog.Accepted:
            value = dlg.get_value()
            if value:
                line_edit.setText(value)

    # ── Tab 1: 基本设置 ──
    def _build_tab_basic(self):
        w = QWidget()
        form = QFormLayout(w)
        # Input
        input_layout = QHBoxLayout()
        self.input_edit = QLineEdit()
        self.input_browse = QPushButton()
        self.input_browse.clicked.connect(self._browse_input)
        input_layout.addWidget(self.input_edit, 1)
        input_layout.addWidget(self.input_browse)
        input_widget = QWidget()
        input_widget.setLayout(input_layout)
        self.lbl_input = QLabel()
        form.addRow(self.lbl_input, input_widget)

        self.save_dir = PathSelector("directory")
        self.lbl_save_dir = QLabel()
        form.addRow(self.lbl_save_dir, self.save_dir)

        self.save_name = QLineEdit()
        self.lbl_save_name = QLabel()
        form.addRow(self.lbl_save_name, self.save_name)

        self.save_pattern = QLineEdit()
        self.lbl_save_pattern = QLabel()
        pattern_layout = QHBoxLayout()
        pattern_layout.setContentsMargins(0, 0, 0, 0)
        pattern_layout.addWidget(self.save_pattern, 1)
        self.btn_insert_var = QToolButton()
        self.btn_insert_var.setText("{ }")
        self.btn_insert_var.setPopupMode(QToolButton.InstantPopup)
        self._pattern_menu = QMenu(self)
        for var in ("<SaveName>", "<Id>", "<Codecs>", "<Language>", "<Resolution>",
                     "<Bandwidth>", "<MediaType>", "<Channels>", "<FrameRate>",
                     "<VideoRange>", "<GroupId>"):
            self._pattern_menu.addAction(var, lambda v=var: self.save_pattern.insert(v))
        self.btn_insert_var.setMenu(self._pattern_menu)
        pattern_layout.addWidget(self.btn_insert_var)
        pattern_widget = QWidget()
        pattern_widget.setLayout(pattern_layout)
        form.addRow(self.lbl_save_pattern, pattern_widget)

        self.tmp_dir = PathSelector("directory")
        self.lbl_tmp_dir = QLabel()
        form.addRow(self.lbl_tmp_dir, self.tmp_dir)

        self.base_url = QLineEdit()
        self.lbl_base_url = QLabel()
        form.addRow(self.lbl_base_url, self.base_url)

        self._add_scrollable_tab(w)

    # ── Tab 2: 下载设置 ──
    def _build_tab_download(self):
        w = QWidget()
        form = QFormLayout(w)

        self.thread_count = QSpinBox()
        self.thread_count.setRange(0, 128)
        self.thread_count.setValue(0)
        self.thread_count.setSpecialValueText("Auto")
        self.lbl_thread = QLabel()
        form.addRow(self.lbl_thread, self.thread_count)

        self.retry_count = QSpinBox()
        self.retry_count.setRange(0, 100)
        self.retry_count.setValue(0)
        self.retry_count.setSpecialValueText("Auto (3)")
        self.lbl_retry = QLabel()
        form.addRow(self.lbl_retry, self.retry_count)

        self.http_timeout = QDoubleSpinBox()
        self.http_timeout.setRange(0, 9999)
        self.http_timeout.setValue(0)
        self.http_timeout.setSpecialValueText("Auto (100s)")
        self.lbl_timeout = QLabel()
        form.addRow(self.lbl_timeout, self.http_timeout)

        self.max_speed = QLineEdit()
        self.max_speed.setPlaceholderText("15M / 100K")
        self.lbl_speed = QLabel()
        form.addRow(self.lbl_speed, self.max_speed)

        self.chk_skip_download = QCheckBox()
        self.chk_skip_merge = QCheckBox()
        self.chk_binary_merge = QCheckBox()
        self.chk_ffmpeg_concat = QCheckBox()
        self.chk_concurrent = QCheckBox()
        self.chk_del_after = QCheckBox()
        self.chk_del_after.setChecked(True)
        self.chk_append_url = QCheckBox()

        for chk in [self.chk_skip_download, self.chk_skip_merge, self.chk_binary_merge,
                     self.chk_ffmpeg_concat, self.chk_concurrent, self.chk_del_after,
                     self.chk_append_url]:
            form.addRow("", chk)

        self._add_scrollable_tab(w)

    # ── Tab 3: 流选择 ──
    def _build_tab_stream(self):
        w = QWidget()
        form = QFormLayout(w)

        self.chk_auto_select = QCheckBox()
        self.chk_sub_only = QCheckBox()
        form.addRow("", self.chk_auto_select)
        form.addRow("", self.chk_sub_only)

        self.select_video = QLineEdit()
        self.select_video.setPlaceholderText("best / for=best:res=1080.*")
        self.lbl_sv = QLabel()
        form.addRow(self.lbl_sv, self._make_filter_row(self.select_video))

        self.select_audio = QLineEdit()
        self.lbl_sa = QLabel()
        form.addRow(self.lbl_sa, self._make_filter_row(self.select_audio))

        self.select_subtitle = QLineEdit()
        self.lbl_ss = QLabel()
        form.addRow(self.lbl_ss, self._make_filter_row(self.select_subtitle))

        self.drop_video = QLineEdit()
        self.lbl_dv = QLabel()
        form.addRow(self.lbl_dv, self._make_filter_row(self.drop_video))

        self.drop_audio = QLineEdit()
        self.lbl_da = QLabel()
        form.addRow(self.lbl_da, self._make_filter_row(self.drop_audio))

        self.drop_subtitle = QLineEdit()
        self.lbl_ds = QLabel()
        form.addRow(self.lbl_ds, self._make_filter_row(self.drop_subtitle))

        self.custom_range = QLineEdit()
        self.custom_range.setPlaceholderText("0-100 / 01:00:00-02:30:00")
        self.lbl_range = QLabel()
        form.addRow(self.lbl_range, self.custom_range)

        self.ad_keywords = QPlainTextEdit()
        self.ad_keywords.setMaximumHeight(80)
        self.lbl_ad = QLabel()
        form.addRow(self.lbl_ad, self.ad_keywords)

        self._add_scrollable_tab(w)

    # ── Tab 4: 加密与封装 ──
    def _build_tab_encryption(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        # 加密组
        enc_group = QGroupBox()
        self.enc_group = enc_group
        enc_form = QFormLayout(enc_group)

        self.keys_edit = QPlainTextEdit()
        self.keys_edit.setMaximumHeight(80)
        self.lbl_keys = QLabel()
        enc_form.addRow(self.lbl_keys, self.keys_edit)

        self.key_text_file = PathSelector("file", "Text Files (*.txt);;All Files (*)")
        self.lbl_key_file = QLabel()
        enc_form.addRow(self.lbl_key_file, self.key_text_file)

        self.decrypt_engine = QComboBox()
        self.decrypt_engine.addItems(["MP4DECRYPT", "FFMPEG", "SHAKA_PACKAGER"])
        self.lbl_dec_engine = QLabel()
        enc_form.addRow(self.lbl_dec_engine, self.decrypt_engine)

        self.decrypt_bin_path = PathSelector("file")
        self.lbl_dec_bin = QLabel()
        enc_form.addRow(self.lbl_dec_bin, self.decrypt_bin_path)

        self.chk_mp4_rt = QCheckBox()
        enc_form.addRow("", self.chk_mp4_rt)

        self.hls_method = QComboBox()
        self.hls_method.addItems(["", "AES_128", "AES_128_ECB", "CENC", "CHACHA20", "SAMPLE_AES", "SAMPLE_AES_CTR", "UNKNOWN"])
        self.lbl_hls_method = QLabel()
        enc_form.addRow(self.lbl_hls_method, self.hls_method)

        self.hls_key = QLineEdit()
        self.lbl_hls_key = QLabel()
        enc_form.addRow(self.lbl_hls_key, self.hls_key)

        self.hls_iv = QLineEdit()
        self.lbl_hls_iv = QLabel()
        enc_form.addRow(self.lbl_hls_iv, self.hls_iv)

        layout.addWidget(enc_group)

        # 封装组
        mux_group = QGroupBox()
        self.mux_group = mux_group
        mux_form = QFormLayout(mux_group)

        self.chk_mux = QCheckBox()
        mux_form.addRow("", self.chk_mux)

        self.mux_format = QComboBox()
        self.mux_format.addItems(["MP4", "MKV", "TS"])
        self.lbl_mux_fmt = QLabel()
        mux_form.addRow(self.lbl_mux_fmt, self.mux_format)

        self.muxer = QComboBox()
        self.muxer.addItems(["ffmpeg", "mkvmerge"])
        self.lbl_muxer = QLabel()
        mux_form.addRow(self.lbl_muxer, self.muxer)

        self.chk_mux_keep = QCheckBox()
        self.chk_mux_skip_sub = QCheckBox()
        mux_form.addRow("", self.chk_mux_keep)
        mux_form.addRow("", self.chk_mux_skip_sub)

        self.ffmpeg_path = PathSelector("file")
        self.lbl_ffmpeg = QLabel()
        mux_form.addRow(self.lbl_ffmpeg, self.ffmpeg_path)

        self.mkvmerge_path = PathSelector("file")
        self.lbl_mkvmerge = QLabel()
        mux_form.addRow(self.lbl_mkvmerge, self.mkvmerge_path)

        # 混流导入
        self.lbl_mux_imports = QLabel()
        mux_form.addRow(self.lbl_mux_imports, QLabel(""))
        self.mux_imports_list = QListWidget()
        self.mux_imports_list.setMaximumHeight(80)
        mux_form.addRow("", self.mux_imports_list)
        imp_btns = QHBoxLayout()
        self.btn_add_import = QPushButton()
        self.btn_remove_import = QPushButton()
        imp_btns.addWidget(self.btn_add_import)
        imp_btns.addWidget(self.btn_remove_import)
        imp_btns.addStretch()
        mux_form.addRow("", imp_btns)
        self.btn_add_import.clicked.connect(self._add_mux_import)
        self.btn_remove_import.clicked.connect(self._remove_mux_import)

        self.chk_no_date = QCheckBox()
        mux_form.addRow("", self.chk_no_date)

        layout.addWidget(mux_group)
        self._add_scrollable_tab(w)

    # ── Tab 5: 直播录制 ──
    def _build_tab_live(self):
        w = QWidget()
        form = QFormLayout(w)

        self.chk_live_vod = QCheckBox()
        self.chk_live_merge = QCheckBox()
        self.chk_live_keep = QCheckBox()
        self.chk_live_keep.setChecked(True)
        self.chk_live_pipe = QCheckBox()
        self.chk_live_fix_vtt = QCheckBox()

        for chk in [self.chk_live_vod, self.chk_live_merge, self.chk_live_keep,
                     self.chk_live_pipe, self.chk_live_fix_vtt]:
            form.addRow("", chk)

        self.live_record_limit = QLineEdit()
        self.live_record_limit.setPlaceholderText("HH:mm:ss")
        self.lbl_live_limit = QLabel()
        form.addRow(self.lbl_live_limit, self.live_record_limit)

        self.live_wait_time = QSpinBox()
        self.live_wait_time.setRange(0, 99999)
        self.live_wait_time.setSpecialValueText("Auto")
        self.lbl_live_wait = QLabel()
        form.addRow(self.lbl_live_wait, self.live_wait_time)

        self.live_take_count = QSpinBox()
        self.live_take_count.setRange(0, 9999)
        self.live_take_count.setValue(0)
        self.live_take_count.setSpecialValueText("Auto (16)")
        self.lbl_live_take = QLabel()
        form.addRow(self.lbl_live_take, self.live_take_count)

        self._add_scrollable_tab(w)

    # ── Tab 6: 高级设置 ──
    def _build_tab_advanced(self):
        w = QWidget()
        form = QFormLayout(w)

        self.chk_sys_proxy = QCheckBox()
        self.chk_sys_proxy.setChecked(True)
        form.addRow("", self.chk_sys_proxy)

        self.custom_proxy = QLineEdit()
        self.custom_proxy.setPlaceholderText("http://host:port")
        self.lbl_proxy = QLabel()
        form.addRow(self.lbl_proxy, self.custom_proxy)

        self.headers_table = KeyValueTable()
        self.headers_table.setMaximumHeight(120)
        self.lbl_headers = QLabel()
        form.addRow(self.lbl_headers, self.headers_table)

        self.log_level = QComboBox()
        self.log_level.addItems(["INFO", "DEBUG", "WARN", "ERROR", "OFF"])
        self.lbl_log_level = QLabel()
        form.addRow(self.lbl_log_level, self.log_level)

        self.log_file_path = PathSelector("file")
        self.lbl_log_path = QLabel()
        form.addRow(self.lbl_log_path, self.log_file_path)

        self.chk_no_log = QCheckBox()
        form.addRow("", self.chk_no_log)

        self.sub_format = QComboBox()
        self.sub_format.addItems(["SRT", "VTT"])
        self.lbl_sub_fmt = QLabel()
        form.addRow(self.lbl_sub_fmt, self.sub_format)

        self.chk_auto_sub_fix = QCheckBox()
        self.chk_auto_sub_fix.setChecked(True)
        form.addRow("", self.chk_auto_sub_fix)

        self.chk_check_seg = QCheckBox()
        self.chk_check_seg.setChecked(True)
        self.chk_write_meta = QCheckBox()
        self.chk_write_meta.setChecked(True)
        self.chk_disable_update = QCheckBox()
        self.chk_allow_multi_ext = QCheckBox()

        for chk in [self.chk_check_seg, self.chk_write_meta,
                     self.chk_disable_update, self.chk_allow_multi_ext]:
            form.addRow("", chk)

        self.task_start_at = QDateTimeEdit()
        self.task_start_at.setCalendarPopup(True)
        self.task_start_at.setDateTime(QDateTime.currentDateTime())
        self.task_start_at.setDisplayFormat("yyyyMMddHHmmss")
        self.chk_task_start = QCheckBox()
        start_layout = QHBoxLayout()
        start_layout.addWidget(self.chk_task_start)
        start_layout.addWidget(self.task_start_at, 1)
        start_widget = QWidget()
        start_widget.setLayout(start_layout)
        self.lbl_start_at = QLabel()
        form.addRow(self.lbl_start_at, start_widget)

        self.url_processor_args = QLineEdit()
        self.lbl_url_proc = QLabel()
        form.addRow(self.lbl_url_proc, self.url_processor_args)

        self.chk_force_ansi = QCheckBox()
        self.chk_no_ansi_color = QCheckBox()
        form.addRow("", self.chk_force_ansi)
        form.addRow("", self.chk_no_ansi_color)

        self.ui_language = QComboBox()
        self.ui_language.addItems(["", "zh-CN", "en-US", "zh-TW"])
        self.lbl_ui_language = QLabel()
        form.addRow(self.lbl_ui_language, self.ui_language)

        self._add_scrollable_tab(w)

    # ── 信号连接 ──
    def _connect_signals(self):
        self.btn_add_queue.clicked.connect(self._on_add_queue)
        self.btn_start_now.clicked.connect(self._on_start_now)
        self.btn_preview.clicked.connect(self._on_preview)
        self.btn_clear_log.clicked.connect(self.output_console.clear)
        self.task_manager.output_received.connect(self._on_output)
        self.task_manager.task_added.connect(self._refresh_table)
        self.task_manager.task_updated.connect(self._refresh_table)
        self.task_manager.task_removed.connect(lambda _: self._refresh_table())
        self.task_manager.task_finished.connect(self._on_task_finished)
        self.task_table.cellClicked.connect(self._on_task_clicked)

    # ── 翻译刷新 ──
    def _retranslate(self):
        t = I18n.t
        self.setWindowTitle(t("window.title"))
        self.lang_label.setText(t("toolbar.language") + ": ")
        self.exe_action.setText(t("toolbar.exe_path"))
        self.btn_add_queue.setText(t("btn.add_queue"))
        self.btn_start_now.setText(t("btn.start_now"))
        self.btn_preview.setText(t("btn.preview_cmd"))
        self.btn_clear_log.setText(t("btn.clear_log"))
        self.output_label.setText(t("output.title"))
        tab_keys = ["tab.basic", "tab.download", "tab.stream",
                     "tab.encryption", "tab.live", "tab.advanced"]
        for i, key in enumerate(tab_keys):
            self.tabs.setTabText(i, t(key))
        self.task_table.setHorizontalHeaderLabels(
            [t("queue.url"), t("queue.status"), t("queue.progress"), t("queue.actions")]
        )
        # Tab1
        self.lbl_input.setText(t("label.input"))
        self.input_browse.setText(t("btn.browse"))
        self.lbl_save_dir.setText(t("label.save_dir"))
        self.lbl_save_name.setText(t("label.save_name"))
        self.lbl_save_pattern.setText(t("label.save_pattern"))
        self.btn_insert_var.setToolTip(t("btn.insert_variable"))
        self.lbl_tmp_dir.setText(t("label.tmp_dir"))
        self.lbl_base_url.setText(t("label.base_url"))
        # Tab2
        self.lbl_thread.setText(t("label.thread_count"))
        self.lbl_retry.setText(t("label.retry_count"))
        self.lbl_timeout.setText(t("label.http_timeout"))
        self.lbl_speed.setText(t("label.max_speed"))
        self.chk_skip_download.setText(t("label.skip_download"))
        self.chk_skip_merge.setText(t("label.skip_merge"))
        self.chk_binary_merge.setText(t("label.binary_merge"))
        self.chk_ffmpeg_concat.setText(t("label.ffmpeg_concat"))
        self.chk_concurrent.setText(t("label.concurrent_download"))
        self.chk_del_after.setText(t("label.del_after_done"))
        self.chk_append_url.setText(t("label.append_url_params"))
        # Tab3
        self.chk_auto_select.setText(t("label.auto_select"))
        self.chk_sub_only.setText(t("label.sub_only"))
        self.lbl_sv.setText(t("label.select_video"))
        self.lbl_sa.setText(t("label.select_audio"))
        self.lbl_ss.setText(t("label.select_subtitle"))
        self.lbl_dv.setText(t("label.drop_video"))
        self.lbl_da.setText(t("label.drop_audio"))
        self.lbl_ds.setText(t("label.drop_subtitle"))
        self.lbl_range.setText(t("label.custom_range"))
        self.lbl_ad.setText(t("label.ad_keywords"))
        # Tab4
        self.enc_group.setTitle(t("group.encryption"))
        self.mux_group.setTitle(t("group.muxing"))
        self.lbl_keys.setText(t("label.keys"))
        self.lbl_key_file.setText(t("label.key_text_file"))
        self.lbl_dec_engine.setText(t("label.decrypt_engine"))
        self.lbl_dec_bin.setText(t("label.decrypt_bin_path"))
        self.chk_mp4_rt.setText(t("label.mp4_rt_decrypt"))
        self.lbl_hls_method.setText(t("label.custom_hls_method"))
        self.lbl_hls_key.setText(t("label.custom_hls_key"))
        self.lbl_hls_iv.setText(t("label.custom_hls_iv"))
        self.chk_mux.setText(t("label.mux_after_done"))
        self.lbl_mux_fmt.setText(t("label.mux_format"))
        self.lbl_muxer.setText(t("label.muxer"))
        self.chk_mux_keep.setText(t("label.mux_keep_files"))
        self.chk_mux_skip_sub.setText(t("label.mux_skip_sub"))
        self.lbl_ffmpeg.setText(t("label.ffmpeg_path"))
        self.lbl_mkvmerge.setText(t("label.mkvmerge_path"))
        self.lbl_mux_imports.setText(t("label.mux_imports"))
        self.btn_add_import.setText(t("btn.add"))
        self.btn_remove_import.setText(t("btn.remove"))
        self.chk_no_date.setText(t("label.no_date_info"))
        # Tab5
        self.chk_live_vod.setText(t("label.live_as_vod"))
        self.chk_live_merge.setText(t("label.live_rt_merge"))
        self.chk_live_keep.setText(t("label.live_keep_segs"))
        self.chk_live_pipe.setText(t("label.live_pipe_mux"))
        self.chk_live_fix_vtt.setText(t("label.live_fix_vtt"))
        self.lbl_live_limit.setText(t("label.live_record_limit"))
        self.lbl_live_wait.setText(t("label.live_wait_time"))
        self.lbl_live_take.setText(t("label.live_take_count"))
        # Tab6
        self.chk_sys_proxy.setText(t("label.use_system_proxy"))
        self.lbl_proxy.setText(t("label.custom_proxy"))
        self.lbl_headers.setText(t("label.headers"))
        self.lbl_log_level.setText(t("label.log_level"))
        self.lbl_log_path.setText(t("label.log_file_path"))
        self.chk_no_log.setText(t("label.no_log"))
        self.lbl_sub_fmt.setText(t("label.sub_format"))
        self.chk_auto_sub_fix.setText(t("label.auto_sub_fix"))
        self.chk_check_seg.setText(t("label.check_seg_count"))
        self.chk_write_meta.setText(t("label.write_meta_json"))
        self.chk_disable_update.setText(t("label.disable_update_check"))
        self.chk_allow_multi_ext.setText(t("label.allow_hls_multi_ext"))
        self.lbl_start_at.setText(t("label.task_start_at"))
        self.chk_task_start.setText(t("label.task_start_at"))
        self.lbl_url_proc.setText(t("label.url_processor_args"))
        self.chk_force_ansi.setText(t("label.force_ansi_console"))
        self.chk_no_ansi_color.setText(t("label.no_ansi_color"))
        self.lbl_ui_language.setText(t("label.ui_language"))

    # ── 收集表单选项 ──
    def _collect_options(self) -> dict:
        opts = {}
        # Tab1
        opts["input"] = self.input_edit.text().strip()
        opts["save_dir"] = self.save_dir.text()
        opts["save_name"] = self.save_name.text().strip()
        opts["save_pattern"] = self.save_pattern.text().strip()
        opts["tmp_dir"] = self.tmp_dir.text()
        opts["base_url"] = self.base_url.text().strip()
        # Tab2
        tc = self.thread_count.value()
        opts["thread_count"] = tc if tc > 0 else None
        rc = self.retry_count.value()
        opts["retry_count"] = rc if rc > 0 else None
        ht = self.http_timeout.value()
        opts["http_timeout"] = ht if ht > 0 else None
        opts["max_speed"] = self.max_speed.text().strip()
        opts["skip_download"] = self.chk_skip_download.isChecked()
        opts["skip_merge"] = self.chk_skip_merge.isChecked()
        opts["binary_merge"] = self.chk_binary_merge.isChecked()
        opts["ffmpeg_concat"] = self.chk_ffmpeg_concat.isChecked()
        opts["concurrent_download"] = self.chk_concurrent.isChecked()
        opts["del_after_done"] = self.chk_del_after.isChecked()
        opts["append_url_params"] = self.chk_append_url.isChecked()
        # Tab3
        opts["auto_select"] = self.chk_auto_select.isChecked()
        opts["sub_only"] = self.chk_sub_only.isChecked()
        opts["select_video"] = self.select_video.text().strip()
        opts["select_audio"] = self.select_audio.text().strip()
        opts["select_subtitle"] = self.select_subtitle.text().strip()
        opts["drop_video"] = self.drop_video.text().strip()
        opts["drop_audio"] = self.drop_audio.text().strip()
        opts["drop_subtitle"] = self.drop_subtitle.text().strip()
        opts["custom_range"] = self.custom_range.text().strip()
        opts["ad_keywords"] = self.ad_keywords.toPlainText().strip()
        # Tab4
        opts["keys"] = self.keys_edit.toPlainText().strip()
        opts["key_text_file"] = self.key_text_file.text()
        opts["decrypt_engine"] = self.decrypt_engine.currentText()
        opts["decrypt_bin_path"] = self.decrypt_bin_path.text()
        opts["mp4_rt_decrypt"] = self.chk_mp4_rt.isChecked()
        hls_m = self.hls_method.currentText()
        opts["custom_hls_method"] = hls_m if hls_m else ""
        opts["custom_hls_key"] = self.hls_key.text().strip()
        opts["custom_hls_iv"] = self.hls_iv.text().strip()
        opts["mux_after_done"] = self.chk_mux.isChecked()
        opts["mux_format"] = self.mux_format.currentText()
        opts["muxer"] = self.muxer.currentText()
        opts["mux_keep_files"] = self.chk_mux_keep.isChecked()
        opts["mux_skip_sub"] = self.chk_mux_skip_sub.isChecked()
        opts["ffmpeg_path"] = self.ffmpeg_path.text()
        opts["mkvmerge_path"] = self.mkvmerge_path.text()
        imports = []
        for i in range(self.mux_imports_list.count()):
            imports.append(self.mux_imports_list.item(i).text())
        opts["mux_imports"] = imports
        opts["no_date_info"] = self.chk_no_date.isChecked()
        # Tab5
        opts["live_as_vod"] = self.chk_live_vod.isChecked()
        opts["live_rt_merge"] = self.chk_live_merge.isChecked()
        opts["live_keep_segs"] = self.chk_live_keep.isChecked()
        opts["live_pipe_mux"] = self.chk_live_pipe.isChecked()
        opts["live_fix_vtt"] = self.chk_live_fix_vtt.isChecked()
        opts["live_record_limit"] = self.live_record_limit.text().strip()
        wt = self.live_wait_time.value()
        opts["live_wait_time"] = wt if wt > 0 else None
        ltc = self.live_take_count.value()
        opts["live_take_count"] = ltc if ltc > 0 else None
        # Tab6
        opts["use_system_proxy"] = self.chk_sys_proxy.isChecked()
        opts["custom_proxy"] = self.custom_proxy.text().strip()
        opts["headers"] = self.headers_table.get_headers()
        opts["log_level"] = self.log_level.currentText()
        opts["log_file_path"] = self.log_file_path.text()
        opts["no_log"] = self.chk_no_log.isChecked()
        opts["sub_format"] = self.sub_format.currentText()
        opts["auto_sub_fix"] = self.chk_auto_sub_fix.isChecked()
        opts["check_seg_count"] = self.chk_check_seg.isChecked()
        opts["write_meta_json"] = self.chk_write_meta.isChecked()
        opts["disable_update_check"] = self.chk_disable_update.isChecked()
        opts["allow_hls_multi_ext"] = self.chk_allow_multi_ext.isChecked()
        if self.chk_task_start.isChecked():
            opts["task_start_at"] = self.task_start_at.dateTime().toString("yyyyMMddHHmmss")
        else:
            opts["task_start_at"] = ""
        opts["url_processor_args"] = self.url_processor_args.text().strip()
        opts["force_ansi_console"] = self.chk_force_ansi.isChecked()
        opts["no_ansi_color"] = self.chk_no_ansi_color.isChecked()
        ui_lang = self.ui_language.currentText()
        opts["ui_language"] = ui_lang if ui_lang else ""
        return opts

    def _build_cmd(self) -> list[str] | None:
        opts = self._collect_options()
        if not opts["input"]:
            QMessageBox.warning(self, I18n.t("dialog.error"), I18n.t("dialog.input_required"))
            return None
        if not os.path.isfile(self.exe_path):
            QMessageBox.warning(self, I18n.t("dialog.error"), I18n.t("dialog.exe_not_found"))
            return None
        return build_command(self.exe_path, opts)

    # ── 事件处理 ──
    def _on_lang_changed(self, index):
        lang = "zh-CN" if index == 0 else "en-US"
        I18n.set_language(lang)

    def _select_exe(self):
        path, _ = QFileDialog.getOpenFileName(
            self, I18n.t("toolbar.exe_path_tip"), "",
            "Executable (*.exe);;All Files (*)"
        )
        if path:
            self.exe_path = path
            self._save_config()

    def _browse_input(self):
        path, _ = QFileDialog.getOpenFileName(self, "", "", "All Files (*)")
        if path:
            self.input_edit.setText(path)

    def _add_mux_import(self):
        dlg = MuxImportDialog(self)
        if dlg.exec() == QDialog.Accepted:
            value = dlg.get_value()
            if value:
                self.mux_imports_list.addItem(value)

    def _remove_mux_import(self):
        for item in self.mux_imports_list.selectedItems():
            self.mux_imports_list.takeItem(self.mux_imports_list.row(item))

    def _on_add_queue(self):
        cmd = self._build_cmd()
        if not cmd:
            return
        task = DownloadTask(
            url=self.input_edit.text().strip(),
            command=cmd,
        )
        self.task_manager.add_task(task)

    def _on_start_now(self):
        cmd = self._build_cmd()
        if not cmd:
            return
        task = DownloadTask(
            url=self.input_edit.text().strip(),
            command=cmd,
        )
        self.output_console.clear()
        self._selected_task_id = task.id
        self.task_manager.start_task_now(task)

    def _on_preview(self):
        cmd = self._build_cmd()
        if not cmd:
            return
        cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd)
        dlg = QDialog(self)
        dlg.setWindowTitle(I18n.t("dialog.preview_title"))
        dlg.setMinimumWidth(600)
        layout = QVBoxLayout(dlg)
        text = QPlainTextEdit(cmd_str)
        text.setReadOnly(True)
        layout.addWidget(text)
        btn_box = QHBoxLayout()
        copy_btn = QPushButton(I18n.t("btn.copy_cmd"))
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(cmd_str))
        btn_box.addStretch()
        btn_box.addWidget(copy_btn)
        layout.addLayout(btn_box)
        dlg.exec()

    def _on_output(self, task_id: str, line: str, is_cr: bool):
        if self._selected_task_id is None or task_id == self._selected_task_id:
            self.output_console.append_line(line, replace_last=is_cr)
        # 更新进度列
        if is_cr:
            for row, task in enumerate(self.task_manager.tasks):
                if task.id == task_id and task.progress:
                    item = self.task_table.item(row, 2)
                    if item:
                        item.setText(task.progress)
                    break

    def _on_task_finished(self, task_id: str, exit_code: int):
        t = I18n.t
        task = self.task_manager._find_task(task_id)
        if task:
            status_key = f"status.{task.status.value}"
            self.output_console.append_line(
                f"\n--- {t(status_key)} (exit code: {exit_code}) ---"
            )

    def _on_task_clicked(self, row, col):
        if row < len(self.task_manager.tasks):
            task = self.task_manager.tasks[row]
            self._selected_task_id = task.id
            self.output_console.clear()
            for line in task.output_log:
                self.output_console.append_line(line)

    def _on_stdin_input(self, text: str):
        """将用户输入发送到当前选中任务的 stdin"""
        if self._selected_task_id:
            self.task_manager.write_stdin(self._selected_task_id, text)

    def _refresh_table(self, _=None):
        t = I18n.t
        tasks = self.task_manager.tasks
        self.task_table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            self.task_table.setItem(row, 0, QTableWidgetItem(task.url))
            status_key = f"status.{task.status.value}"
            self.task_table.setItem(row, 1, QTableWidgetItem(t(status_key)))
            self.task_table.setItem(row, 2, QTableWidgetItem(""))

            # 操作按钮
            btn_widget = QWidget()
            btn_layout = QHBoxLayout(btn_widget)
            btn_layout.setContentsMargins(2, 2, 2, 2)
            if task.status == TaskStatus.RUNNING:
                stop_btn = QPushButton(t("btn.stop"))
                stop_btn.clicked.connect(lambda _, tid=task.id: self.task_manager.stop_task(tid))
                btn_layout.addWidget(stop_btn)
            else:
                rm_btn = QPushButton(t("btn.remove_task"))
                rm_btn.clicked.connect(lambda _, tid=task.id: self.task_manager.remove_task(tid))
                btn_layout.addWidget(rm_btn)
            self.task_table.setCellWidget(row, 3, btn_widget)

    # ── 配置持久化 ──
    def _load_config(self):
        if not os.path.isfile(CONFIG_FILE):
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                self._cfg = json.load(f)
            lang = self._cfg.get("language", "zh-CN")
            I18n._lang = lang
            self.exe_path = self._cfg.get("exe_path", self.exe_path)
        except Exception:
            pass

    def _apply_config(self):
        cfg = self._cfg
        if not cfg:
            return
        # Tab1
        if cfg.get("save_dir"):
            self.save_dir.setText(cfg["save_dir"])
        if cfg.get("save_name"):
            self.save_name.setText(cfg["save_name"])
        if cfg.get("save_pattern"):
            self.save_pattern.setText(cfg["save_pattern"])
        if cfg.get("tmp_dir"):
            self.tmp_dir.setText(cfg["tmp_dir"])
        # Tab2
        if "thread_count" in cfg:
            self.thread_count.setValue(cfg["thread_count"])
        if "retry_count" in cfg:
            self.retry_count.setValue(cfg["retry_count"])
        if "http_timeout" in cfg:
            self.http_timeout.setValue(cfg["http_timeout"])
        if cfg.get("max_speed"):
            self.max_speed.setText(cfg["max_speed"])
        # bool 恢复
        _bool_map = [
            ("chk_skip_download", "skip_download"),
            ("chk_skip_merge", "skip_merge"),
            ("chk_binary_merge", "binary_merge"),
            ("chk_ffmpeg_concat", "ffmpeg_concat"),
            ("chk_concurrent", "concurrent_download"),
            ("chk_del_after", "del_after_done"),
            ("chk_append_url", "append_url_params"),
            ("chk_auto_select", "auto_select"),
            ("chk_sub_only", "sub_only"),
            ("chk_mux", "mux_after_done"),
            ("chk_mux_keep", "mux_keep_files"),
            ("chk_mux_skip_sub", "mux_skip_sub"),
            ("chk_no_date", "no_date_info"),
            ("chk_live_keep", "live_keep_segs"),
            ("chk_sys_proxy", "use_system_proxy"),
            ("chk_auto_sub_fix", "auto_sub_fix"),
            ("chk_check_seg", "check_seg_count"),
            ("chk_write_meta", "write_meta_json"),
            ("chk_disable_update", "disable_update_check"),
        ]
        for attr, key in _bool_map:
            if key in cfg:
                getattr(self, attr).setChecked(cfg[key])
        # ComboBox
        for attr, key in [("decrypt_engine", "decrypt_engine"),
                           ("mux_format", "mux_format"), ("muxer", "muxer"),
                           ("log_level", "log_level"), ("sub_format", "sub_format")]:
            if key in cfg:
                getattr(self, attr).setCurrentIndex(cfg[key])
        # 路径
        if cfg.get("custom_proxy"):
            self.custom_proxy.setText(cfg["custom_proxy"])
        if cfg.get("ffmpeg_path"):
            self.ffmpeg_path.setText(cfg["ffmpeg_path"])
        if cfg.get("mkvmerge_path"):
            self.mkvmerge_path.setText(cfg["mkvmerge_path"])
        if cfg.get("headers"):
            self.headers_table.set_headers(cfg["headers"])

    def _save_config(self):
        cfg = {
            "language": I18n.get_language(),
            "exe_path": self.exe_path,
            "save_dir": self.save_dir.text(),
            "save_name": self.save_name.text().strip(),
            "save_pattern": self.save_pattern.text().strip(),
            "tmp_dir": self.tmp_dir.text(),
            "thread_count": self.thread_count.value(),
            "retry_count": self.retry_count.value(),
            "http_timeout": self.http_timeout.value(),
            "max_speed": self.max_speed.text().strip(),
            "skip_download": self.chk_skip_download.isChecked(),
            "skip_merge": self.chk_skip_merge.isChecked(),
            "binary_merge": self.chk_binary_merge.isChecked(),
            "ffmpeg_concat": self.chk_ffmpeg_concat.isChecked(),
            "concurrent_download": self.chk_concurrent.isChecked(),
            "del_after_done": self.chk_del_after.isChecked(),
            "append_url_params": self.chk_append_url.isChecked(),
            "auto_select": self.chk_auto_select.isChecked(),
            "sub_only": self.chk_sub_only.isChecked(),
            "decrypt_engine": self.decrypt_engine.currentIndex(),
            "mux_after_done": self.chk_mux.isChecked(),
            "mux_format": self.mux_format.currentIndex(),
            "muxer": self.muxer.currentIndex(),
            "mux_keep_files": self.chk_mux_keep.isChecked(),
            "mux_skip_sub": self.chk_mux_skip_sub.isChecked(),
            "ffmpeg_path": self.ffmpeg_path.text(),
            "mkvmerge_path": self.mkvmerge_path.text(),
            "no_date_info": self.chk_no_date.isChecked(),
            "live_keep_segs": self.chk_live_keep.isChecked(),
            "use_system_proxy": self.chk_sys_proxy.isChecked(),
            "custom_proxy": self.custom_proxy.text().strip(),
            "headers": self.headers_table.get_headers(),
            "log_level": self.log_level.currentIndex(),
            "sub_format": self.sub_format.currentIndex(),
            "auto_sub_fix": self.chk_auto_sub_fix.isChecked(),
            "check_seg_count": self.chk_check_seg.isChecked(),
            "write_meta_json": self.chk_write_meta.isChecked(),
            "disable_update_check": self.chk_disable_update.isChecked(),
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def dragEnterEvent(self, event):
        md = event.mimeData()
        if md.hasUrls() or md.hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        md = event.mimeData()
        if md.hasUrls():
            url = md.urls()[0]
            path = url.toLocalFile()
            self.input_edit.setText(path if path else url.toString())
        elif md.hasText():
            text = md.text().strip()
            if text:
                self.input_edit.setText(text)
        event.acceptProposedAction()

    def closeEvent(self, event):
        self._save_config()
        # 停止所有运行中的任务
        for task in self.task_manager.tasks:
            if task.status == TaskStatus.RUNNING:
                self.task_manager.stop_task(task.id)
        super().closeEvent(event)


def _qt_locale(lang: str) -> QLocale:
    """将 GUI 语言映射为 QLocale"""
    if lang == "zh-CN":
        return QLocale(QLocale.Chinese, QLocale.China)
    return QLocale(QLocale.English, QLocale.UnitedStates)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # 加载 Qt 内置控件翻译（右键菜单等）
    qt_translator = QTranslator()
    translations_path = QLibraryInfo.path(QLibraryInfo.TranslationsPath)

    def load_qt_translation():
        app.removeTranslator(qt_translator)
        locale = _qt_locale(I18n.get_language())
        if qt_translator.load(locale, "qtbase", "_", translations_path):
            app.installTranslator(qt_translator)

    load_qt_translation()
    I18n.on_language_changed(load_qt_translation)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
