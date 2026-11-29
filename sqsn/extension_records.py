"""Durable records shared by the feasibility worker and its external watchdog."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def digest(path):
    with Path(path).open("rb") as handle:
        return sha256(handle.read()).hexdigest()


def atomic(path, write):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".pending-", delete=False) as handle:
        pending = Path(handle.name)
        try:
            write(handle)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(pending, path)
            parent = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
        finally:
            pending.unlink(missing_ok=True)


def write_json(path, value):
    atomic(path, lambda handle: handle.write(
        (json.dumps(value, allow_nan=False, sort_keys=True) + "\n").encode()))


def read_json(path):
    return json.loads(Path(path).read_text())


def append(path, value):
    with Path(path).open("ab") as handle:
        handle.write((json.dumps(value, allow_nan=False, sort_keys=True) + "\n").encode())
        handle.flush()
        os.fsync(handle.fileno())


def checkpoint(path, identity, write):
    """A verified sidecar closes each stage. An orphan payload cannot be reused."""
    path = Path(path)
    sidecar = path.with_suffix(path.suffix + ".json")
    if sidecar.exists():
        record = read_json(sidecar)
        if record["identity"] != identity or not path.is_file() or digest(path) != record["sha256"]:
            raise ValueError(f"incompatible or corrupted checkpoint {path}")
        return record
    if path.exists():
        path.rename(path.with_name(f"{path.name}.orphan-{os.getpid()}"))
    atomic(path, write)
    record = {"identity": identity, "sha256": digest(path), "bytes": path.stat().st_size}
    write_json(sidecar, record)
    return record
