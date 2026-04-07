# TStoMP4 for macOS

![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![Platform](https://img.shields.io/badge/Platform-macOS-lightgrey)
![FFmpeg](https://img.shields.io/badge/FFmpeg-required-green)
![GUI](https://img.shields.io/badge/GUI-Tkinter-orange)

A lightweight macOS GUI app to convert `.ts` transport stream videos to `.mp4` using FFmpeg.

一个面向 macOS 的轻量 TS 转 MP4 桌面工具，支持拖拽、批量选择、输出目录选择，以及自动回退重编码。

## Features

- Drag and drop `.ts` files into the GUI
- Select one or multiple `.ts` files with a file picker
- Choose an output folder for `.mp4` files
- Fast remux first for maximum speed and no unnecessary quality loss
- Automatic fallback to re-encode when remux is not compatible
- Safe output naming to avoid overwriting existing files
- Built for macOS with Anaconda Python and Tkinter

## 功能

- 支持拖拽 `.ts` 文件到窗口
- 支持通过文件选择器一次添加一个或多个 `.ts` 文件
- 支持选择 MP4 输出目录
- 默认先尝试无损快速封装
- 快速封装失败时自动回退为重编码
- 输出文件自动避让重名，不覆盖已有文件

## Search Keywords

`ts to mp4`, `mpeg-ts`, `transport stream`, `ffmpeg gui`, `mac video converter`, `tkinter gui`, `batch video conversion`, `ts converter for mac`, `ffmpeg macos app`

## Requirements

- macOS
- Python 3.12+
- Anaconda installed at `"/opt/anaconda3"`
- `ffmpeg` and `ffprobe` available from Anaconda

## 快速开始

### 0. 克隆仓库

```bash
git clone https://github.com/August1314/TStoMP4.git
cd TStoMP4
```

### 1. 安装依赖

```bash
sh setup_anaconda.sh
```

### 2. 启动 GUI

```bash
sh run.sh
```

## Usage

1. Start the app
2. Drag one or more `.ts` files into the window, or click `选择 TS 文件`
3. Click `选择输出目录` to choose where `.mp4` files will be saved
4. Click `开始转换`
5. Wait for the progress bar to finish and review per-file status

## 转换策略

程序固定使用两段式转换：

1. 优先快速封装：

```bash
ffmpeg -i input.ts -c copy -bsf:a aac_adtstoasc output.mp4
```

2. 如果快速封装失败，则自动回退：

```bash
ffmpeg -i input.ts -c:v libx264 -c:a aac -movflags +faststart output.mp4
```

## Project Structure

```text
.
├── index.py              # Tkinter GUI entry
├── converter.py          # FFmpeg conversion core
├── run.sh                # Start app with Anaconda Python
├── setup_anaconda.sh     # Install dependencies into Anaconda environment
├── requirements.txt      # Python dependencies
└── .github/              # GitHub repo automation and templates
```

## Verification

Basic checks used in this project:

```bash
/opt/anaconda3/bin/python -m py_compile index.py converter.py
sh -n run.sh setup_anaconda.sh
```

## Known Notes

- `tkinter` uses the Python build bundled with your environment
- Drag and drop depends on `tkinterdnd2`
- `run.sh` uses `"/opt/anaconda3/bin/python"`
- If dependencies are missing, `run.sh` will ask you to run `sh setup_anaconda.sh`

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

See [SECURITY.md](SECURITY.md).
