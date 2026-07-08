"""Size-based rotation with gzip compression."""

import gzip
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_SUFFIX = "%Y%m%dT%H%M%S"
CHUNK = 1 << 16


@dataclass(frozen=True)
class Rotation:
    """One archived log file."""

    source: Path
    archive: Path
    bytes_in: int


def parse_size(text):
    """Turn a byte count like 10485760 or 10m into an int."""
    cleaned = str(text).strip().lower()
    if not cleaned:
        raise ValueError("empty size")
    multiplier = 1
    if cleaned[-1] in "kmg":
        multiplier = {"k": 1024, "m": 1024 ** 2, "g": 1024 ** 3}[cleaned[-1]]
        cleaned = cleaned[:-1]
    try:
        value = int(cleaned)
    except ValueError as exc:
        raise ValueError(f"not a size: {text!r}") from exc
    if value < 0:
        raise ValueError(f"negative size: {text!r}")
    return value * multiplier


def should_rotate(path, max_bytes):
    """True when the file exists and sits at or above the threshold."""
    try:
        return Path(path).stat().st_size >= max_bytes
    except FileNotFoundError:
        return False


def archive_name(path, stamp=None, suffix=DEFAULT_SUFFIX):
    """Build the .gz path that sits next to the live file."""
    stamp = stamp or datetime.now(timezone.utc).strftime(suffix)
    target = Path(path)
    return target.with_name(f"{target.name}.{stamp}.gz")


def gzip_copy(source, target):
    """Stream source into a gzip archive and return the byte count."""
    source = Path(source)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with source.open("rb") as src, gzip.open(target, "wb", compresslevel=6) as dst:
        while True:
            block = src.read(CHUNK)
            if not block:
                break
            written += len(block)
            dst.write(block)
    return written


def rotate(path, max_bytes, stamp=None):
    """Compress path and truncate the live file in place."""
    path = Path(path)
    if not should_rotate(path, max_bytes):
        return None
    size = path.stat().st_size
    target = archive_name(path, stamp=stamp)
    gzip_copy(path, target)
    with path.open("wb"):
        pass
    return Rotation(source=path, archive=target, bytes_in=size)


def rotate_dir(directory, pattern, max_bytes, stamp=None):
    """Rotate every live file in directory that matches pattern."""
    results = []
    for entry in sorted(Path(directory).glob(pattern)):
        if not entry.is_file() or entry.name.endswith(".gz"):
            continue
        rotation = rotate(entry, max_bytes, stamp=stamp)
        if rotation is not None:
            results.append(rotation)
    return results
