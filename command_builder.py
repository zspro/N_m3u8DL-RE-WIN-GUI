"""从UI状态构建CLI命令参数列表"""
import os


def build_command(exe_path: str, options: dict) -> list[str]:
    """构建 N_m3u8DL-RE 命令行参数列表。

    Args:
        exe_path: N_m3u8DL-RE.exe 的路径
        options: 从UI表单收集的所有选项值

    Returns:
        完整的命令参数列表
    """
    cmd = [exe_path]

    # GUI 的 stdin/stdout 被重定向, Spectre.Console 交互式选择会崩溃
    # 如果用户没有指定任何流筛选器, 自动注入 --auto-select 跳过交互
    has_filter = any(
        options.get(k, "").strip()
        for k in ("select_video", "select_audio", "select_subtitle",
                   "drop_video", "drop_audio", "drop_subtitle")
    )
    if not has_filter and not options.get("auto_select"):
        cmd.append("--auto-select")

    # 必填: input
    input_val = options.get("input", "").strip()
    if input_val:
        cmd.append(input_val)

    # 字符串选项 (非空时添加)
    _add_str(cmd, options, "save_dir", "--save-dir")
    _add_str(cmd, options, "save_name", "--save-name")
    _add_str(cmd, options, "save_pattern", "--save-pattern")
    _add_str(cmd, options, "tmp_dir", "--tmp-dir")
    _add_str(cmd, options, "base_url", "--base-url")
    _add_str(cmd, options, "max_speed", "-R")
    _add_str(cmd, options, "custom_range", "--custom-range")
    _add_str(cmd, options, "custom_proxy", "--custom-proxy")
    _add_str(cmd, options, "log_file_path", "--log-file-path")
    _add_str(cmd, options, "url_processor_args", "--urlprocessor-args")
    _add_str(cmd, options, "key_text_file", "--key-text-file")
    _add_str(cmd, options, "decrypt_bin_path", "--decryption-binary-path")
    _add_str(cmd, options, "ffmpeg_path", "--ffmpeg-binary-path")
    _add_str(cmd, options, "custom_hls_key", "--custom-hls-key")
    _add_str(cmd, options, "custom_hls_iv", "--custom-hls-iv")
    _add_str(cmd, options, "live_record_limit", "--live-record-limit")

    # 数值选项
    _add_int(cmd, options, "thread_count", "--thread-count")
    _add_int(cmd, options, "retry_count", "--download-retry-count")
    _add_float(cmd, options, "http_timeout", "--http-request-timeout")
    _add_int(cmd, options, "live_wait_time", "--live-wait-time")
    _add_int(cmd, options, "live_take_count", "--live-take-count")

    # 默认为 False 的 bool 选项 (True 时添加)
    _add_bool_true(cmd, options, "auto_select", "--auto-select")
    _add_bool_true(cmd, options, "sub_only", "--sub-only")
    _add_bool_true(cmd, options, "skip_download", "--skip-download")
    _add_bool_true(cmd, options, "skip_merge", "--skip-merge")
    _add_bool_true(cmd, options, "binary_merge", "--binary-merge")
    _add_bool_true(cmd, options, "ffmpeg_concat", "--use-ffmpeg-concat-demuxer")
    _add_bool_true(cmd, options, "concurrent_download", "--concurrent-download")
    _add_bool_true(cmd, options, "append_url_params", "--append-url-params")
    _add_bool_true(cmd, options, "mp4_rt_decrypt", "--mp4-real-time-decryption")
    _add_bool_true(cmd, options, "no_date_info", "--no-date-info")
    _add_bool_true(cmd, options, "no_log", "--no-log")
    _add_bool_true(cmd, options, "disable_update_check", "--disable-update-check")
    _add_bool_true(cmd, options, "allow_hls_multi_ext", "--allow-hls-multi-ext-map")
    _add_bool_true(cmd, options, "live_as_vod", "--live-perform-as-vod")
    _add_bool_true(cmd, options, "live_rt_merge", "--live-real-time-merge")
    _add_bool_true(cmd, options, "live_pipe_mux", "--live-pipe-mux")
    _add_bool_true(cmd, options, "live_fix_vtt", "--live-fix-vtt-by-audio")
    _add_bool_true(cmd, options, "no_ansi_color", "--no-ansi-color")

    # 默认为 True 的 bool 选项 (False 时添加 false)
    _add_bool_default_true(cmd, options, "del_after_done", "--del-after-done")
    _add_bool_default_true(cmd, options, "auto_sub_fix", "--auto-subtitle-fix")
    _add_bool_default_true(cmd, options, "check_seg_count", "--check-segments-count")
    _add_bool_default_true(cmd, options, "write_meta_json", "--write-meta-json")
    _add_bool_default_true(cmd, options, "use_system_proxy", "--use-system-proxy")
    _add_bool_default_true(cmd, options, "live_keep_segs", "--live-keep-segments")

    # 枚举选项
    log_level = options.get("log_level", "INFO")
    if log_level and log_level != "INFO":
        cmd.extend(["--log-level", log_level])

    sub_format = options.get("sub_format", "SRT")
    if sub_format and sub_format != "SRT":
        cmd.extend(["--sub-format", sub_format])

    decrypt_engine = options.get("decrypt_engine", "MP4DECRYPT")
    if decrypt_engine and decrypt_engine != "MP4DECRYPT":
        cmd.extend(["--decryption-engine", decrypt_engine])

    custom_hls_method = options.get("custom_hls_method", "")
    if custom_hls_method:
        cmd.extend(["--custom-hls-method", custom_hls_method])

    ui_language = options.get("ui_language", "")
    if ui_language:
        cmd.extend(["--ui-language", ui_language])

    # 流筛选器
    _add_str(cmd, options, "select_video", "-sv")
    _add_str(cmd, options, "select_audio", "-sa")
    _add_str(cmd, options, "select_subtitle", "-ss")
    _add_str(cmd, options, "drop_video", "-dv")
    _add_str(cmd, options, "drop_audio", "-da")
    _add_str(cmd, options, "drop_subtitle", "-ds")

    # 解密密钥 (多个 --key)
    keys_text = options.get("keys", "").strip()
    if keys_text:
        for line in keys_text.splitlines():
            line = line.strip()
            if line:
                cmd.extend(["--key", line])

    # 广告关键词 (多个 --ad-keyword)
    ad_text = options.get("ad_keywords", "").strip()
    if ad_text:
        for line in ad_text.splitlines():
            line = line.strip()
            if line:
                cmd.extend(["--ad-keyword", line])

    # Headers
    headers = options.get("headers", {})
    for k, v in headers.items():
        cmd.extend(["-H", f"{k}: {v}"])

    # 混流选项 (复杂格式)
    if options.get("mux_after_done"):
        mux_parts = []
        mux_format = options.get("mux_format", "MP4")
        mux_parts.append(f"format={mux_format}")
        muxer = options.get("muxer", "ffmpeg")
        mux_parts.append(f"muxer={muxer}")
        if options.get("mux_keep_files"):
            mux_parts.append("keep=true")
        if options.get("mux_skip_sub"):
            mux_parts.append("skip_sub=true")
        mkvmerge_path = options.get("mkvmerge_path", "").strip()
        if muxer == "mkvmerge" and mkvmerge_path:
            mux_parts.append(f"bin_path={mkvmerge_path}")
        cmd.extend(["-M", ":".join(mux_parts)])

    # 混流导入文件
    mux_imports = options.get("mux_imports", [])
    for imp in mux_imports:
        cmd.extend(["--mux-import", imp])

    # 定时开始
    task_start = options.get("task_start_at", "").strip()
    if task_start:
        cmd.extend(["--task-start-at", task_start])

    return cmd


def _add_str(cmd, options, key, flag):
    val = options.get(key, "").strip() if isinstance(options.get(key), str) else ""
    if val:
        cmd.extend([flag, val])


def _add_int(cmd, options, key, flag):
    val = options.get(key)
    if val is not None:
        cmd.extend([flag, str(int(val))])


def _add_float(cmd, options, key, flag):
    val = options.get(key)
    if val is not None:
        cmd.extend([flag, str(val)])


def _add_bool_true(cmd, options, key, flag):
    if options.get(key):
        cmd.append(flag)


def _add_bool_default_true(cmd, options, key, flag):
    val = options.get(key)
    if val is not None and not val:
        cmd.extend([flag, "false"])
