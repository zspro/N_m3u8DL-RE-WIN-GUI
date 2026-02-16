# N_m3u8DL-RE GUI

[中文版本](README.md)

A PySide6-based graphical frontend for [N_m3u8DL-RE](https://github.com/nilaoda/N_m3u8DL-RE), covering all CLI options.

## Features

- **Full CLI Coverage** — 6 tabs covering all 60+ command-line options
- **Bilingual UI** — Switch between Chinese and English at runtime, including context menus
- **Task Queue** — Multi-task queuing, concurrency control, stop/remove tasks
- **Live Terminal** — Log-level colorized output console with progress line auto-refresh
- **stdin Input** — Send input to running processes
- **Drag & Drop** — Drop files or URLs directly onto the window
- **Stream Filter Builder** — Visual dialog to build complex filter expressions like `for=best:res=1080.*:codecs=hvc1`
- **Mux Import Dialog** — Structured editor for `path=xxx:lang=xxx:name=xxx` format
- **save-pattern Variables** — Dropdown menu to insert template variables like `<Resolution>`, `<Language>`
- **Progress Display** — Real-time download percentage in the task queue
- **Settings Persistence** — Common settings auto-saved and restored on restart

## Requirements

- Python 3.10+
- PySide6
- N_m3u8DL-RE executable

## Installation & Usage

```bash
# Install dependencies
pip install PySide6

# Run
cd gui
python main.py
```

The program looks for `N_m3u8DL-RE.exe` in the parent directory by default. You can also set the path manually in the toolbar.

## Project Structure

```
gui/
├── main.py              # Main window + 6 tabs + event handling
├── task_manager.py      # Task queue + QProcess management
├── command_builder.py   # UI state → CLI argument builder
├── widgets.py           # Custom widgets (terminal, path selector, filter dialog, etc.)
├── i18n.py              # Chinese/English translations
└── config.json          # Auto-generated config file
```

## Tab Overview

| Tab | Contents |
|-----|----------|
| Basic | Input URL/file, save directory, filename, save-pattern, temp dir, Base URL |
| Download | Thread count, retry, timeout, speed limit, merge options, concurrent download |
| Stream Selection | Auto select, video/audio/subtitle filters (with builder), custom range, ad filtering |
| Encryption & Muxing | Decryption keys, engine, custom HLS encryption, mux settings, mux imports |
| Live Recording | VOD mode, real-time merge, pipe mux, record duration limit |
| Advanced | Proxy, headers, logging, subtitle format, scheduled start, update check |

## License

[MIT License](LICENSE) — consistent with upstream N_m3u8DL-RE.
