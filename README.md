# N_m3u8DL-RE GUI

[English Version](README.en.md)

基于 PySide6 的 [N_m3u8DL-RE](https://github.com/nilaoda/N_m3u8DL-RE) 图形界面前端，完整覆盖所有命令行参数。

## 截图

> 启动后即可使用，所有选项通过 Tab 页分类组织。

## 功能特性

- **完整参数覆盖** — 6 个 Tab 页涵盖 N_m3u8DL-RE 全部 60+ 个命令行选项
- **中英双语** — 运行时一键切换，右键菜单同步本地化
- **任务队列** — 支持多任务排队、并发控制、停止/移除
- **实时终端** — 带日志级别着色的输出控制台，进度行自动覆盖刷新
- **stdin 交互** — 可向运行中的进程发送输入
- **拖拽支持** — 直接拖入文件或 URL 到窗口
- **流筛选器构建器** — 可视化构建 `for=best:res=1080.*:codecs=hvc1` 等复杂筛选表达式
- **混流导入对话框** — 结构化编辑 `path=xxx:lang=xxx:name=xxx` 格式
- **save-pattern 变量插入** — 下拉菜单快速插入 `<Resolution>`、`<Language>` 等模板变量
- **进度显示** — 任务队列实时显示下载百分比
- **设置持久化** — 常用设置自动保存，重启恢复

## 环境要求

- Python 3.10+
- PySide6
- N_m3u8DL-RE 可执行文件

## 安装与运行

```bash
# 安装依赖
pip install PySide6

# 运行
cd gui
python main.py
```

程序默认在上级目录查找 `N_m3u8DL-RE.exe`，也可在工具栏手动指定路径。

## 项目结构

```
gui/
├── main.py              # 主窗口 + 6个Tab页 + 事件处理
├── task_manager.py      # 任务队列 + QProcess 进程管理
├── command_builder.py   # UI状态 → CLI命令参数构建
├── widgets.py           # 自定义控件 (终端、路径选择、筛选器对话框等)
├── i18n.py              # 中英双语翻译
└── config.json          # 自动生成的配置文件
```

## Tab 页说明

| Tab | 内容 |
|-----|------|
| 基本设置 | 输入URL/文件、保存目录、文件名、save-pattern、临时目录、Base URL |
| 下载设置 | 线程数、重试、超时、限速、合并选项、并发下载 |
| 流选择 | 自动选择、视频/音频/字幕筛选器(带构建器)、自定义范围、广告过滤 |
| 加密与封装 | 解密密钥、解密引擎、HLS自定义加密、混流设置、混流导入 |
| 直播录制 | 点播模式、实时合并、管道混流、录制时长限制 |
| 高级设置 | 代理、Headers、日志、字幕格式、定时开始、更新检查 |

## 许可证

[MIT License](LICENSE) — 与上游 N_m3u8DL-RE 保持一致。
