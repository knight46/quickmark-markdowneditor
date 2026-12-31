from __future__ import annotations

import json
import re
import shutil
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QIODevice, QLockFile, QSaveFile, QStandardPaths


DRAFT_ID = re.compile(r"[a-f0-9]{32}")


@contextmanager
def atomic_output(path):
    file = QSaveFile(str(path))
    if not file.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(file.errorString())
    try:
        yield file
    except Exception:
        file.cancelWriting()
        raise
    if not file.commit():
        raise OSError(file.errorString())


def write_bytes(file, data):
    if file.write(data) != len(data):
        raise OSError(file.errorString())


def file_stamp(path):
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_mtime_ns, stat.st_size


def recovery_root():
    directory = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    return Path(directory) / "recovery"


@dataclass(frozen=True)
class Snapshot:
    text: str
    path: str | None
    base: str | None
    encoding: str
    line_ending: str
    stamp: tuple[int, int] | None


class RecoveryDraft:
    def __init__(self, root, identifier=None):
        self.folder = root / (identifier or uuid4().hex)
        self.snapshot = self.folder / "draft.json"
        self.lock = QLockFile(str(self.folder / "draft.lock"))
        # An editing session can be idle for hours. A live process keeps its draft.
        self.lock.setStaleLockTime(0)

    def ensure_folder(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        if not self.lock.isLocked() and not self.lock.tryLock(0):
            raise OSError(f"无法锁定恢复草稿：{self.folder}")

    def store(self, snapshot):
        self.ensure_folder()
        data = json.dumps(asdict(snapshot), ensure_ascii=True, separators=(",", ":")).encode("utf-8")
        with atomic_output(self.snapshot) as file:
            write_bytes(file, data)

    def clear_snapshot(self):
        if self.lock.isLocked():
            self.snapshot.unlink(missing_ok=True)

    def discard(self):
        if self.lock.isLocked():
            try:
                self.clear_snapshot()
            finally:
                self.lock.unlock()
            # The manifest was removed before unlocking, so another instance cannot recover this draft.
            shutil.rmtree(self.folder, ignore_errors=True)

    @classmethod
    def pending(cls, root):
        candidates = []
        for entry in root.glob("*/draft.json"):
            if DRAFT_ID.fullmatch(entry.parent.name) and not entry.parent.is_symlink():
                try:
                    candidates.append((entry.stat().st_mtime_ns, entry.parent.name))
                except OSError:
                    continue
        for _, identifier in sorted(candidates, reverse=True):
            draft = cls(root, identifier)
            if not draft.lock.tryLock(0):
                continue
            try:
                data = json.loads(draft.snapshot.read_text(encoding="utf-8"))
                if not isinstance(data["text"], str) or data["encoding"] not in {"utf-8", "utf-8-sig"}:
                    raise ValueError("Invalid draft text or encoding")
                if data["line_ending"] not in {"\n", "\r\n", "\r"}:
                    raise ValueError("Invalid draft line ending")
                for key in ("path", "base"):
                    if data[key] is not None and not Path(data[key]).is_absolute():
                        raise ValueError("Invalid draft path")
                if data["stamp"] is not None:
                    data["stamp"] = tuple(data["stamp"])
                snapshot = Snapshot(**data)
            except (OSError, ValueError, TypeError, KeyError):
                draft.lock.unlock()
                continue
            yield draft, snapshot
