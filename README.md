# TStoMP4 for macOS

一个面向 macOS 的轻量 TS 转 MP4 桌面工具。

## 功能

- 支持拖拽 `.ts` 文件到窗口
- 支持通过文件选择器一次添加一个或多个 `.ts` 文件
- 支持选择 MP4 输出目录
- 默认先尝试无损快速封装
- 快速封装失败时自动回退为重编码
- 输出文件自动避让重名，不覆盖已有文件

## 环境要求

- macOS
- Python 3.12+
- 已安装 `ffmpeg` 与 `ffprobe`
- 已安装 Conda，且你的 FFmpeg 位于：
  - `/opt/anaconda3/bin/ffmpeg`
  - `/opt/anaconda3/bin/ffprobe`

## 安装

如果你希望直接使用 Anaconda 环境，按下面方式即可：

```bash
cd "/Users/lianglihang/Downloads/TStoMP4"
sh setup_anaconda.sh
```

## 启动

```bash
cd "/Users/lianglihang/Downloads/TStoMP4"
sh run.sh
```

## 使用说明

1. 启动程序
2. 拖拽一个或多个 `.ts` 文件到窗口，或者点击“选择 TS 文件”
3. 点击“选择输出目录”，指定 MP4 保存位置
4. 点击“开始转换”
5. 等待进度条完成，查看每个文件的转换状态

## 转换策略

程序固定使用两段式转换：

1. 先尝试快速封装：

```bash
ffmpeg -i input.ts -c copy -bsf:a aac_adtstoasc output.mp4
```

2. 如果失败，则自动回退：

```bash
ffmpeg -i input.ts -c:v libx264 -c:a aac -movflags +faststart output.mp4
```

## 已知说明

- `tkinter` 使用系统自带版本
- 拖拽功能依赖 `tkinterdnd2`
- `run.sh` 固定使用 `"/opt/anaconda3/bin/python"` 启动
- 如果当前 Anaconda 环境缺少依赖，`run.sh` 会提示你先执行 `sh setup_anaconda.sh`
