from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

DEFAULT_FFMPEG_PATH = Path("/opt/anaconda3/bin/ffmpeg")
DEFAULT_FFPROBE_PATH = Path("/opt/anaconda3/bin/ffprobe")


class ConverterError(Exception):
    """Base exception for converter errors."""


class BinaryNotFoundError(ConverterError):
    """Raised when ffmpeg or ffprobe is missing."""


class InvalidInputError(ConverterError):
    """Raised when the input file is invalid."""


class OutputDirectoryError(ConverterError):
    """Raised when the output directory is invalid."""


class ConversionError(ConverterError):
    """Raised when conversion fails."""


@dataclass(frozen=True)
class FFmpegBinaries:
    ffmpeg: str
    ffprobe: str


@dataclass(frozen=True)
class ConversionResult:
    output_path: Path
    mode: str
    warning: str | None = None


def resolve_binaries() -> FFmpegBinaries:
    """Resolve ffmpeg and ffprobe paths."""
    ffmpeg = _resolve_binary(DEFAULT_FFMPEG_PATH, "ffmpeg")
    ffprobe = _resolve_binary(DEFAULT_FFPROBE_PATH, "ffprobe")
    return FFmpegBinaries(ffmpeg=ffmpeg, ffprobe=ffprobe)


def validate_input_file(input_path: str | Path) -> Path:
    """Validate the input TS file."""
    resolved = Path(input_path).expanduser().resolve()
    if not resolved.exists() or not resolved.is_file():
        raise InvalidInputError(f"输入文件不存在：{resolved}")
    if resolved.suffix.lower() != ".ts":
        raise InvalidInputError(f"仅支持 .ts 文件：{resolved.name}")
    if not os.access(resolved, os.R_OK):
        raise InvalidInputError(f"输入文件不可读：{resolved}")
    return resolved


def validate_output_directory(output_dir: str | Path) -> Path:
    """Validate the output directory."""
    resolved = Path(output_dir).expanduser().resolve()
    if not resolved.exists() or not resolved.is_dir():
        raise OutputDirectoryError(f"输出目录不存在：{resolved}")
    if not os.access(resolved, os.W_OK):
        raise OutputDirectoryError(f"输出目录不可写：{resolved}")
    return resolved


def probe_duration_seconds(input_path: str | Path, ffprobe_path: str) -> float:
    """Probe media duration in seconds."""
    command = [
        ffprobe_path,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(input_path),
    ]

    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
        return max(float(result.stdout.strip()), 1.0)
    except (subprocess.CalledProcessError, ValueError):
        return 1.0


def plan_output_paths(
    input_paths: Iterable[str | Path],
    output_dir: str | Path,
) -> dict[Path, Path]:
    """Plan unique output paths without overwriting existing files."""
    target_dir = validate_output_directory(output_dir)
    planned_paths: dict[Path, Path] = {}
    reserved_names: set[str] = set()

    for input_path in input_paths:
        source = validate_input_file(input_path)
        planned = build_output_path(source, target_dir, reserved_names)
        planned_paths[source] = planned
        reserved_names.add(planned.name)

    return planned_paths


def convert_ts_to_mp4(
    input_path: str | Path,
    output_path: str | Path,
    binaries: FFmpegBinaries,
    progress_callback: Callable[[float], None] | None = None,
) -> ConversionResult:
    """Convert a TS file to MP4 with a fast-path remux first."""
    source = validate_input_file(input_path)
    target = Path(output_path).expanduser().resolve()
    validate_output_directory(target.parent)

    total_duration = probe_duration_seconds(source, binaries.ffprobe)
    progress_callback = progress_callback or (lambda _progress: None)
    progress_callback(0.0)

    remux_command = [
        binaries.ffmpeg,
        "-y",
        "-nostdin",
        "-i",
        str(source),
        "-c",
        "copy",
        "-bsf:a",
        "aac_adtstoasc",
        "-progress",
        "pipe:1",
        "-loglevel",
        "error",
        str(target),
    ]

    try:
        _run_ffmpeg(remux_command, total_duration, progress_callback)
        progress_callback(1.0)
        return ConversionResult(output_path=target, mode="copy")
    except ConversionError as first_error:
        _safe_unlink(target)
        progress_callback(0.0)

        fallback_command = [
            binaries.ffmpeg,
            "-y",
            "-nostdin",
            "-i",
            str(source),
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            "-progress",
            "pipe:1",
            "-loglevel",
            "error",
            str(target),
        ]

        try:
            _run_ffmpeg(fallback_command, total_duration, progress_callback)
            progress_callback(1.0)
            return ConversionResult(
                output_path=target,
                mode="reencode",
                warning=f"快速封装失败，已自动回退重编码：{first_error}",
            )
        except ConversionError as second_error:
            _safe_unlink(target)
            raise ConversionError(
                f"快速封装失败：{first_error}\n回退重编码失败：{second_error}"
            ) from second_error


def build_output_path(
    input_path: str | Path,
    output_dir: str | Path,
    reserved_names: set[str] | None = None,
) -> Path:
    """Build a unique MP4 output path."""
    source = validate_input_file(input_path)
    target_dir = validate_output_directory(output_dir)
    reserved_names = reserved_names or set()

    stem = source.stem
    candidate = target_dir / f"{stem}.mp4"
    index = 1

    while candidate.exists() or candidate.name in reserved_names:
        candidate = target_dir / f"{stem}_{index}.mp4"
        index += 1

    return candidate


def _resolve_binary(preferred_path: Path, fallback_name: str) -> str:
    if preferred_path.exists():
        return str(preferred_path)

    discovered = shutil.which(fallback_name)
    if discovered:
        return discovered

    raise BinaryNotFoundError(f"未找到 {fallback_name}，请先在 Conda 环境中安装 FFmpeg。")


def _run_ffmpeg(
    command: list[str],
    total_duration: float,
    progress_callback: Callable[[float], None],
) -> None:
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    stderr_lines: list[str] = []
    last_progress = 0.0

    assert process.stdout is not None
    for line in process.stdout:
        if line.startswith("out_time_ms=") and total_duration > 0:
            try:
                out_time_ms = int(line.split("=", 1)[1].strip())
            except ValueError:
                continue
            progress = min(max(out_time_ms / 1_000_000 / total_duration, 0.0), 1.0)
            if progress >= last_progress:
                last_progress = progress
                progress_callback(progress)

    if process.stderr is not None:
        stderr_lines = process.stderr.read().splitlines()

    return_code = process.wait()
    if return_code != 0:
        error_message = "\n".join(line for line in stderr_lines if line.strip())
        raise ConversionError(error_message or "FFmpeg 执行失败。")


def _safe_unlink(path: Path) -> None:
    if path.exists():
        path.unlink()
