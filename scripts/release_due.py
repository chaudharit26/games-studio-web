#!/usr/bin/env python3
"""Hosted publisher (runs on GitHub Actions while the Mac sleeps).
Moves each approved reserve puzzle whose America/Chicago day has arrived into the live site,
only if its bytes match the sha256 approved on the studio Mac. Idempotent: re-running changes nothing.
Unapproved or mismatched files are never published."""
import hashlib, json, os, shutil, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
today = os.environ.get("RELEASE_DAY") or datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
changed = []
for game_dir in (ROOT / "reserve").glob("*"):
    manifest = json.loads((game_dir / "approved.json").read_text())
    live = ROOT / "site" / "play" / game_dir.name / "daily"
    live.mkdir(parents=True, exist_ok=True)
    for day, entry in sorted(manifest.items()):
        if day > today:
            continue
        dst = live / f"{day}.json"
        src = game_dir / f"{day}.json"
        if dst.exists():
            continue
        if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != entry["sha256"]:
            print(f"REFUSED {game_dir.name} {day}: missing or bytes differ from approval", file=sys.stderr)
            continue
        shutil.copy(src, dst)
        changed.append(f"{game_dir.name}:{day}")
    dates = sorted(p.stem for p in live.glob("20*.json"))
    cfg_path = live.parent / "live-config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    idx = {"dates": dates, "config": cfg}
    old = (live / "index.json").read_text() if (live / "index.json").exists() else ""
    new = json.dumps(idx, sort_keys=True)
    if old != new:
        (live / "index.json").write_text(new)
        changed.append(f"{game_dir.name}:index")
print("published:", changed or "nothing due")
Path(os.environ.get("GITHUB_OUTPUT", "/dev/null")).open("a").write(f"changed={'1' if changed else '0'}\n")
