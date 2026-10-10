"""Tamper-evident append-only log: each JSONL record carries the SHA-256 of its content plus the previous
record's hash, so editing, deleting or reordering any earlier line breaks every hash after it.

This proves *integrity* (nothing changed after the fact), not *authenticity* of the clock. For stronger
timestamp evidence, periodically anchor the latest hash somewhere you don't control (e.g. a git commit pushed
to a remote, or an email to yourself).
"""
import hashlib
import json
import os
import time
from pathlib import Path

GENESIS = "0" * 64


def _digest(rec: dict) -> str:
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class AuditLog:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.seq, self.prev = 0, GENESIS
        if self.path.exists() and self.path.stat().st_size:
            ok, n, msg = verify(self.path)
            if not ok:
                raise RuntimeError(f"refusing to append to a corrupted log: {msg}")
            last = self.path.read_text().strip().splitlines()[-1]
            rec = json.loads(last)
            self.seq, self.prev = rec["seq"] + 1, rec["hash"]

    def append(self, kind: str, data: dict) -> dict:
        rec = {"seq": self.seq, "ts": time.time(), "kind": kind, "data": data, "prev": self.prev}
        rec["hash"] = _digest(rec)
        with open(self.path, "a") as f:
            f.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
            f.flush()
            os.fsync(f.fileno())
        self.seq, self.prev = self.seq + 1, rec["hash"]
        return rec


def verify(path) -> tuple[bool, int, str]:
    """Return (ok, n_records, message)."""
    prev, n = GENESIS, 0
    p = Path(path)
    if not p.exists():
        return True, 0, "empty"
    for i, line in enumerate(p.read_text().splitlines()):
        rec = json.loads(line)
        if rec["seq"] != i:
            return False, n, f"line {i}: sequence break (found seq {rec['seq']})"
        if rec["prev"] != prev:
            return False, n, f"line {i}: broken chain link"
        if _digest(rec) != rec["hash"]:
            return False, n, f"line {i}: content hash mismatch (record was modified)"
        prev, n = rec["hash"], n + 1
    return True, n, f"ok, {n} records, head {prev[:12]}"
