#!/usr/bin/env python3
"""Snapshot the knowledge base so it can be restored.

Backs up the vector store, processed text, sources and manifests. Does not back up
raw downloads (large, re-fetchable) unless --with-raw is passed.

Usage:
    python scripts/backup.py
    python scripts/backup.py --with-raw
    python scripts/backup.py --list
"""

from __future__ import annotations

import argparse
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import ROOT_DIR, get_settings

BACKUP_DIR = ROOT_DIR / "backups"


def human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def create_archive(with_raw: bool) -> Path:
    settings = get_settings()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    suffix = "_full" if with_raw else ""
    target = BACKUP_DIR / f"privacypal_kb_{stamp}{suffix}.tar.gz"

    included: list[tuple[Path, str]] = []
    if settings.chroma_path.exists():
        included.append((settings.chroma_path, "vectorstore"))
    if settings.sources_file.exists():
        included.append((settings.sources_file, "data/sources.json"))
    for name in ("processed", "manifests", "curated"):
        directory = settings.data_dir / name
        if directory.exists():
            included.append((directory, f"data/{name}"))
    if with_raw and settings.raw_dir.exists():
        included.append((settings.raw_dir, "data/raw"))

    if not included:
        print("Nothing to back up — run `make ingest` first.")
        return target

    with tarfile.open(target, "w:gz") as archive:
        for source, arcname in included:
            archive.add(source, arcname=arcname)
            print(f"  + {arcname}")

    return target


def list_archives() -> int:
    if not BACKUP_DIR.exists() or not any(BACKUP_DIR.iterdir()):
        print("No backups yet.")
        return 0
    print(f"\nBackups in {BACKUP_DIR}:\n")
    for path in sorted(BACKUP_DIR.glob("*.tar.gz")):
        stat = path.stat()
        when = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        print(f"  {path.name:<46} {human(stat.st_size):>10}  {when}")
    print()
    return 0


def restore(archive_path: Path) -> int:
    if not archive_path.exists():
        print(f"No such archive: {archive_path}")
        return 1
    settings = get_settings()
    print(f"\nRestoring {archive_path.name} into {ROOT_DIR}\n")
    with tarfile.open(archive_path, "r:gz") as archive:
        archive.extractall(ROOT_DIR, filter="data")
    print(f"Restored. Vector store at {settings.chroma_path}\n")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up or restore the knowledge base.")
    parser.add_argument("--with-raw", action="store_true", help="include downloaded source files")
    parser.add_argument("--list", action="store_true", help="list existing backups")
    parser.add_argument("--restore", metavar="ARCHIVE", help="restore a backup archive")
    args = parser.parse_args()

    if args.list:
        return list_archives()
    if args.restore:
        return restore(Path(args.restore))

    print("\nCreating knowledge-base backup\n")
    target = create_archive(args.with_raw)
    if target.exists():
        print(f"\nWritten: {target.relative_to(ROOT_DIR)}  ({human(target.stat().st_size)})\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
