"""学习资料文件的安全校验、存储与读取。

- 存储文件名由系统生成，完全忽略用户文件名中的路径部分；
- 扩展名白名单 + 文件头 / OOXML 内部结构检查；
- 所有读取均在受控目录内完成，越界路径一律视为不存在。
"""

from __future__ import annotations

import re
import secrets
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

ALLOWED_EXTENSIONS = (".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md")
TEXT_EXTENSIONS = (".txt", ".md")
OFFICE_REQUIRED_PARTS = {
    ".docx": "word/document.xml",
    ".pptx": "ppt/presentation.xml",
    ".xlsx": "xl/workbook.xml",
}
FILE_TYPE_LABELS = {
    ".pdf": "PDF",
    ".docx": "Word",
    ".pptx": "PPT",
    ".xlsx": "Excel",
    ".txt": "TXT",
    ".md": "Markdown",
}
MIMETYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
}
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
MAX_ORIGINAL_NAME = 255


class UploadError(ValueError):
    """文件校验失败，消息可直接展示给用户。"""


def sanitize_original_name(raw: str | None) -> str:
    """只保留文件名主体，去掉路径与控制字符，保留扩展名截断到 255 字符。"""
    name = (raw or "").replace("\\", "/").split("/")[-1]
    name = CONTROL_CHARS.sub("", name).strip()
    if not name:
        return "未命名文件"
    if len(name) > MAX_ORIGINAL_NAME:
        suffix = Path(name).suffix[:10]
        name = name[: MAX_ORIGINAL_NAME - len(suffix)] + suffix
    return name


def _stream_size(stream: BinaryIO) -> int:
    stream.seek(0, 2)
    size = stream.tell()
    stream.seek(0)
    return int(size)


def _check_signature(stream: BinaryIO, ext: str) -> None:
    """扩展名之外的必要格式检查，不进行任何解压。"""
    stream.seek(0)
    head = stream.read(8)
    if ext == ".pdf":
        if not head.startswith(b"%PDF-"):
            raise UploadError("文件内容不是有效的 PDF")
        return
    if ext in OFFICE_REQUIRED_PARTS:
        if not head.startswith(b"PK"):
            raise UploadError("文件内容不是有效的 Office 文档")
        try:
            stream.seek(0)
            with zipfile.ZipFile(stream) as archive:
                names = set(archive.namelist())
        except (zipfile.BadZipFile, OSError):
            raise UploadError("文件内容不是有效的 Office 文档") from None
        required = OFFICE_REQUIRED_PARTS[ext]
        if "[Content_Types].xml" not in names or required not in names:
            raise UploadError("文件内容不是有效的 Office 文档")
        return
    stream.seek(0)
    sample = stream.read(4096)
    if b"\x00" in sample:
        raise UploadError("文本文件包含二进制内容，已拒绝上传")


def _limit_text(max_bytes: int) -> str:
    if max_bytes % (1024 * 1024) == 0:
        return f"{max_bytes // (1024 * 1024)} MiB"
    return f"{max_bytes} 字节"


def validate_upload(file_storage, max_bytes: int) -> dict:
    """校验单个上传文件，返回元数据；不合法抛 UploadError。"""
    original_name = sanitize_original_name(getattr(file_storage, "filename", ""))
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadError(
            "不支持的文件类型；仅支持 PDF、DOCX、PPTX、XLSX、TXT、MD"
        )

    stream = file_storage.stream
    size = _stream_size(stream)
    if size == 0:
        raise UploadError("文件内容为空")
    if size > max_bytes:
        raise UploadError(f"文件超过单文件 {_limit_text(max_bytes)} 限制")

    _check_signature(stream, ext)
    stream.seek(0)
    return {
        "original_name": original_name,
        "file_ext": ext.lstrip("."),
        "file_size": size,
    }


def save_file(stream: BinaryIO, upload_dir: str | Path, ext: str, now: datetime) -> str:
    """把文件写入受控目录，返回相对路径（如 2026/12/ab12....pdf）。"""
    relative = f"{now:%Y/%m}/{secrets.token_hex(16)}.{ext.lstrip('.')}"
    target = Path(upload_dir) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    stream.seek(0)
    with target.open("wb") as handle:
        shutil.copyfileobj(stream, handle, length=1024 * 1024)
    return relative


def resolve_stored_path(upload_dir: str | Path, relative: str | None) -> Path | None:
    """把数据库中保存的相对路径解析为受控目录内的真实文件；越界返回 None。"""
    if not relative:
        return None
    root = Path(upload_dir).resolve()
    candidate = (root / relative).resolve()
    if candidate == root or not candidate.is_relative_to(root):
        return None
    if not candidate.is_file():
        return None
    return candidate


def delete_stored_file(upload_dir: str | Path, relative: str | None) -> tuple[bool, str]:
    """尽力删除受控目录内的文件副本，返回 (是否成功, 错误说明)。"""
    path = resolve_stored_path(upload_dir, relative)
    if path is None:
        return False, "文件不存在或路径不在受控目录内"
    try:
        path.unlink()
    except OSError as exc:
        return False, str(exc)
    return True, ""


def read_text(path: Path, limit: int) -> tuple[str, bool]:
    """读取纯文本文件的前 limit 个字符，返回 (文本, 是否被截断)。"""
    with path.open("rb") as handle:
        raw = handle.read(limit * 4 + 4)
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="ignore")
    truncated = len(text) > limit
    return text[:limit], truncated


def file_type_label(ext: str | None) -> str:
    return FILE_TYPE_LABELS.get(f".{(ext or '').lstrip('.')}".lower(), "文件")


def mimetype_for(ext: str | None) -> str:
    return MIMETYPES.get(f".{(ext or '').lstrip('.')}".lower(), "application/octet-stream")
