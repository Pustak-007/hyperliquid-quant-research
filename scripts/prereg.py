"""Research pre-registration: `new` a hypothesis file, `lock` it (hash + timestamp into a tamper-evident
registry), `verify` that the registry is intact and no locked file was edited afterwards, `list` entries.

  python scripts/prereg.py new funding-gap-xvenue
  python scripts/prereg.py lock research/prereg/PR-20261010-funding-gap-xvenue.md
  python scripts/prereg.py verify
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from statarb.audit import AuditLog, verify as verify_chain  # noqa: E402

TEMPLATE = ROOT / "research" / "PREREG_TEMPLATE.md"
PREREG_DIR = ROOT / "research" / "prereg"
REGISTRY = ROOT / "research" / "registry.jsonl"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cmd_new(slug: str):
    slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-")
    pid = f"PR-{time.strftime('%Y%m%d')}-{slug}"
    out = PREREG_DIR / f"{pid}.md"
    if out.exists():
        sys.exit(f"{out} already exists")
    PREREG_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(TEMPLATE.read_text().replace("{{ID}}", pid).replace("{{DATE}}", time.strftime("%Y-%m-%d")))
    print(f"created {out}\nfill in every TODO, then: python scripts/prereg.py lock {out}")


def cmd_lock(path: str):
    p = Path(path).resolve()
    text = p.read_text()
    if "TODO" in text:
        sys.exit("refusing to lock: file still contains TODO placeholders")
    pid = p.stem
    for line in REGISTRY.read_text().splitlines() if REGISTRY.exists() else []:
        if json.loads(line)["data"].get("id") == pid:
            sys.exit(f"{pid} is already locked; create a new pre-registration for any change")
    rec = AuditLog(REGISTRY).append("prereg", {"id": pid, "file": str(p.relative_to(ROOT)), "sha256": sha256_file(p)})
    print(f"locked {pid}\n  sha256 {rec['data']['sha256']}\n  chain head {rec['hash'][:16]}  seq {rec['seq']}")
    print("tip: anchor the chain head outside this machine (git push, or email it to yourself).")


def check_locked(pid: str) -> tuple[bool, str]:
    """Used by the shadow runner: is `pid` locked, with the chain intact and the file unmodified?"""
    ok, _, msg = verify_chain(REGISTRY)
    if not ok:
        return False, f"registry corrupted: {msg}"
    for line in REGISTRY.read_text().splitlines() if REGISTRY.exists() else []:
        d = json.loads(line)["data"]
        if d.get("id") == pid:
            f = ROOT / d["file"]
            if not f.exists() or sha256_file(f) != d["sha256"]:
                return False, f"{pid}: file missing or modified since it was locked"
            return True, d["sha256"]
    return False, f"{pid} is not in the registry"


def cmd_verify():
    ok, n, msg = verify_chain(REGISTRY)
    print(f"registry chain: {'OK' if ok else 'BROKEN'} - {msg}")
    bad = 0
    for line in REGISTRY.read_text().splitlines() if REGISTRY.exists() else []:
        d = json.loads(line)["data"]
        good, why = check_locked(d["id"])
        bad += not good
        print(f"  {'ok ' if good else 'BAD'} {d['id']}" + ("" if good else f"  <- {why}"))
    sys.exit(0 if ok and not bad else 1)


def cmd_list():
    for line in REGISTRY.read_text().splitlines() if REGISTRY.exists() else []:
        r = json.loads(line)
        print(f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime(r['ts']))}Z  {r['data']['id']}  {r['data']['sha256'][:12]}")


if __name__ == "__main__":
    cmds = {"new": (cmd_new, 1), "lock": (cmd_lock, 1), "verify": (cmd_verify, 0), "list": (cmd_list, 0)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds or len(sys.argv) - 2 != cmds[sys.argv[1]][1]:
        sys.exit(__doc__)
    cmds[sys.argv[1]][0](*sys.argv[2:])
