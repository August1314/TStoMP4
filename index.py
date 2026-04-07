from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from converter import (
    BinaryNotFoundError,
    ConversionError,
    FFmpegBinaries,
    InvalidInputError,
    OutputDirectoryError,
    plan_output_paths,
    probe_duration_seconds,
    resolve_binaries,
)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    DND_FILES = None
    TkinterDnD = None


class TSConverterApp:
    def __init__(self) -> None:
        self.root = self._create_root()
        self.root.title("TS 转 MP4")
        self.root.geometry("920x560")
        self.root.minsize(820, 500)

        self.file_paths: list[Path] = []
        self.file_rows: dict[Path, str] = {}
        self.output_dir: Path | None = None
        self.output_plan: dict[Path, Path] = {}
        self.queue: queue.Queue[tuple] = queue.Queue()
        self.is_running = False
        self.binaries: FFmpegBinaries | None = None

        self.status_text = tk.StringVar(value="正在检测 FFmpeg 环境...")
        self.output_text = tk.StringVar(value="未选择输出目录")
        self.progress_value = tk.DoubleVar(value=0.0)

        self._configure_style()
        self._build_layout()
        self._bind_events()
        self._check_binaries()
        self._poll_queue()

    def run(self) -> None:
        self.root.mainloop()

    def _create_root(self) -> tk.Misc:
        if TkinterDnD is not None:
            return TkinterDnD.Tk()
        return tk.Tk()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Drop.TFrame", relief="solid", borderwidth=1)
        style.configure("Drop.TLabel", font=("SF Pro Text", 13))
        style.configure("Status.TLabel", foreground="#4b5563")

    def _build_layout(self) -> None:
        container = ttk.Frame(self.root, padding=16)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(1, weight=1)

        self.drop_frame = ttk.Frame(container, style="Drop.TFrame", padding=18)
        self.drop_frame.grid(row=0, column=0, sticky="ew")
        self.drop_frame.columnconfigure(0, weight=1)

        drop_hint = "拖拽 TS 文件到这里，或点击下方按钮选择文件"
        if TkinterDnD is None:
            drop_hint = "拖拽功能未启用，请先安装 requirements.txt 后重启程序"

        self.drop_label = ttk.Label(
            self.drop_frame,
            text=drop_hint,
            style="Drop.TLabel",
            anchor="center",
            justify="center",
        )
        self.drop_label.grid(row=0, column=0, sticky="ew")

        action_frame = ttk.Frame(self.drop_frame)
        action_frame.grid(row=1, column=0, pady=(12, 0))

        self.select_files_button = ttk.Button(
            action_frame,
            text="选择 TS 文件",
            command=self.select_files,
        )
        self.select_files_button.grid(row=0, column=0, padx=(0, 8))

        self.clear_button = ttk.Button(
            action_frame,
            text="清空列表",
            command=self.clear_files,
        )
        self.clear_button.grid(row=0, column=1)

        list_frame = ttk.Frame(container, padding=(0, 16, 0, 0))
        list_frame.grid(row=1, column=0, sticky="nsew")
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        columns = ("file", "status", "output")
        self.tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("file", text="输入文件")
        self.tree.heading("status", text="状态")
        self.tree.heading("output", text="输出文件")
        self.tree.column("file", width=320, anchor="w")
        self.tree.column("status", width=160, anchor="center")
        self.tree.column("output", width=360, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.file_name_label = ttk.Label(
            list_frame,
            text="文件列表为空",
            style="Status.TLabel",
            padding=(0, 8, 0, 0),
        )
        self.file_name_label.grid(row=1, column=0, columnspan=2, sticky="w")

        output_frame = ttk.LabelFrame(container, text="输出位置", padding=12)
        output_frame.grid(row=2, column=0, sticky="ew", pady=(16, 0))
        output_frame.columnconfigure(1, weight=1)

        ttk.Button(
            output_frame,
            text="选择输出目录",
            command=self.select_output_dir,
        ).grid(row=0, column=0, padx=(0, 12))
        ttk.Label(output_frame, textvariable=self.output_text).grid(
            row=0, column=1, sticky="w"
        )

        footer = ttk.Frame(container, padding=(0, 16, 0, 0))
        footer.grid(row=3, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)

        self.progress_bar = ttk.Progressbar(
            footer,
            mode="determinate",
            maximum=100,
            variable=self.progress_value,
        )
        self.progress_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        footer_actions = ttk.Frame(footer)
        footer_actions.grid(row=1, column=0, sticky="ew")
        footer_actions.columnconfigure(0, weight=1)

        self.status_label = ttk.Label(
            footer_actions,
            textvariable=self.status_text,
            style="Status.TLabel",
        )
        self.status_label.grid(row=0, column=0, sticky="w")

        self.start_button = ttk.Button(
            footer_actions,
            text="开始转换",
            command=self.start_conversion,
            state="disabled",
        )
        self.start_button.grid(row=0, column=1, sticky="e")

    def _bind_events(self) -> None:
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if TkinterDnD is not None and DND_FILES is not None:
            self.drop_frame.drop_target_register(DND_FILES)
            self.drop_frame.dnd_bind("<<Drop>>", self.handle_drop)

    def _check_binaries(self) -> None:
        try:
            self.binaries = resolve_binaries()
            self.status_text.set("FFmpeg 已就绪，请选择 TS 文件和输出目录。")
        except BinaryNotFoundError as error:
            self.binaries = None
            self.status_text.set(str(error))
            messagebox.showerror("缺少 FFmpeg", str(error))
        self._refresh_start_button()

    def select_files(self) -> None:
        file_paths = filedialog.askopenfilenames(
            title="选择 TS 文件",
            filetypes=[("TS 视频文件", "*.ts")],
        )
        self.add_files(file_paths)

    def handle_drop(self, event: tk.Event) -> None:
        candidates = self.root.tk.splitlist(event.data)
        self.add_files(candidates)

    def add_files(self, raw_paths: tuple[str, ...] | list[str]) -> None:
        added_count = 0
        ignored_count = 0

        for raw_path in raw_paths:
            candidate = Path(raw_path).expanduser()
            try:
                resolved = candidate.resolve()
            except OSError:
                ignored_count += 1
                continue

            if resolved.suffix.lower() != ".ts" or not resolved.is_file():
                ignored_count += 1
                continue

            if resolved in self.file_rows:
                continue

            self.file_paths.append(resolved)
            row_id = self.tree.insert(
                "",
                "end",
                values=(resolved.name, "待处理", "-"),
            )
            self.file_rows[resolved] = row_id
            added_count += 1

        if self.output_dir is not None:
            self._refresh_output_plan()
        else:
            self._refresh_file_rows()

        if added_count:
            self.status_text.set(f"已添加 {added_count} 个 TS 文件。")
        elif ignored_count:
            self.status_text.set("未添加任何文件，只接受 .ts 文件。")

        self._refresh_start_button()

    def clear_files(self) -> None:
        if self.is_running:
            return

        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        self.file_paths.clear()
        self.file_rows.clear()
        self.output_plan.clear()
        self.file_name_label.config(text="文件列表为空")
        self.progress_value.set(0.0)
        self.status_text.set("文件列表已清空。")
        self._refresh_start_button()

    def select_output_dir(self) -> None:
        directory = filedialog.askdirectory(title="选择 MP4 输出目录")
        if not directory:
            return

        self.output_dir = Path(directory).expanduser().resolve()
        self.output_text.set(str(self.output_dir))
        self._refresh_output_plan()
        self.status_text.set("输出目录已更新。")
        self._refresh_start_button()

    def start_conversion(self) -> None:
        if self.is_running:
            return

        if self.binaries is None:
            messagebox.showerror("缺少 FFmpeg", "未检测到 FFmpeg/FFprobe，请先安装后重试。")
            return

        if not self.file_paths:
            messagebox.showwarning("缺少文件", "请先选择至少一个 TS 文件。")
            return

        if self.output_dir is None:
            messagebox.showwarning("缺少输出目录", "请先选择 MP4 输出目录。")
            return

        try:
            self.output_plan = plan_output_paths(self.file_paths, self.output_dir)
        except (InvalidInputError, OutputDirectoryError) as error:
            messagebox.showerror("参数错误", str(error))
            return

        self.is_running = True
        self.progress_value.set(0.0)
        self.status_text.set("正在准备转换任务...")
        self._set_controls_enabled(False)
        self._refresh_file_rows()

        worker = threading.Thread(target=self._run_conversion, daemon=True)
        worker.start()

    def _run_conversion(self) -> None:
        assert self.binaries is not None
        files = list(self.file_paths)

        weights: dict[Path, float] = {}
        for file_path in files:
            weights[file_path] = probe_duration_seconds(file_path, self.binaries.ffprobe)

        total_weight = sum(weights.values()) or float(len(files)) or 1.0
        completed_weight = 0.0
        success_count = 0
        failure_count = 0

        for index, file_path in enumerate(files, start=1):
            output_path = self.output_plan[file_path]
            self.queue.put(("row", file_path, "转换中", output_path.name))
            self.queue.put(("status", f"正在转换第 {index}/{len(files)} 个文件：{file_path.name}"))

            def update_progress(file_progress: float) -> None:
                overall = ((completed_weight + file_progress * weights[file_path]) / total_weight) * 100
                self.queue.put(("progress", overall))

            try:
                from converter import convert_ts_to_mp4

                result = convert_ts_to_mp4(
                    input_path=file_path,
                    output_path=output_path,
                    binaries=self.binaries,
                    progress_callback=update_progress,
                )
                completed_weight += weights[file_path]
                success_count += 1

                status = "已完成"
                if result.mode == "reencode":
                    status = "已完成（重编码）"
                    self.queue.put(("warning", result.warning))

                self.queue.put(("row", file_path, status, result.output_path.name))
                self.queue.put(("progress", (completed_weight / total_weight) * 100))
            except ConversionError as error:
                completed_weight += weights[file_path]
                failure_count += 1
                self.queue.put(("row", file_path, "失败", output_path.name))
                self.queue.put(
                    ("warning", f"{file_path.name} 转换失败：{error}")
                )
                self.queue.put(("progress", (completed_weight / total_weight) * 100))

        summary = f"转换结束：成功 {success_count} 个，失败 {failure_count} 个。"
        self.queue.put(("done", summary, failure_count == 0))

    def _refresh_output_plan(self) -> None:
        if self.output_dir is None or not self.file_paths:
            self._refresh_file_rows()
            return

        try:
            self.output_plan = plan_output_paths(self.file_paths, self.output_dir)
        except (InvalidInputError, OutputDirectoryError):
            self.output_plan = {}

        self._refresh_file_rows()

    def _refresh_file_rows(self) -> None:
        if not self.file_paths:
            self.file_name_label.config(text="文件列表为空")
            return

        for file_path in self.file_paths:
            row_id = self.file_rows[file_path]
            values = self.tree.item(row_id, "values")
            current_status = values[1] if values else "待处理"
            output_name = self.output_plan.get(file_path, Path("-")).name
            self.tree.item(row_id, values=(file_path.name, current_status, output_name))

        self.file_name_label.config(
            text=f"已选择 {len(self.file_paths)} 个文件，支持单个或批量转换。"
        )

    def _refresh_start_button(self) -> None:
        enabled = bool(self.binaries and self.file_paths and self.output_dir and not self.is_running)
        self.start_button.config(state="normal" if enabled else "disabled")

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.select_files_button.config(state=state)
        self.clear_button.config(state=state)
        self.start_button.config(state=state if enabled else "disabled")

    def _poll_queue(self) -> None:
        while True:
            try:
                message = self.queue.get_nowait()
            except queue.Empty:
                break
            self._handle_queue_message(message)

        self.root.after(100, self._poll_queue)

    def _handle_queue_message(self, message: tuple) -> None:
        message_type = message[0]

        if message_type == "row":
            _, file_path, status, output_name = message
            row_id = self.file_rows[file_path]
            self.tree.item(row_id, values=(file_path.name, status, output_name))
            return

        if message_type == "status":
            _, text = message
            self.status_text.set(text)
            return

        if message_type == "progress":
            _, value = message
            self.progress_value.set(max(0.0, min(value, 100.0)))
            return

        if message_type == "warning":
            _, text = message
            self.status_text.set(text)
            return

        if message_type == "done":
            _, summary, success = message
            self.is_running = False
            self.status_text.set(summary)
            self._set_controls_enabled(True)
            self._refresh_start_button()
            if success:
                messagebox.showinfo("转换完成", summary)
            else:
                messagebox.showwarning("转换完成", summary)

    def on_close(self) -> None:
        if self.is_running:
            confirm = messagebox.askyesno(
                "任务仍在运行",
                "当前仍有转换任务在执行，关闭窗口会中断任务。是否继续关闭？",
            )
            if not confirm:
                return
        self.root.destroy()


def main() -> None:
    app = TSConverterApp()
    app.run()


if __name__ == "__main__":
    main()
