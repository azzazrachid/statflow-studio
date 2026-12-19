"""Collect the Windows build into release assets and (optionally) publish the GitHub release.

Assets (§11.3–11.4):
  StatFlow-Studio_<v>_x64-setup.exe      per-user NSIS installer (no admin rights)
  StatFlow-Studio-Setup-x64.exe          same file, stable name for .../releases/latest/download/...
  StatFlow-Studio_<v>_x64_en-US.msi      MSI for managed deployments
  StatFlow-Studio_<v>_x64-portable.zip   no installation (locked-down university PCs)
  SHA256SUMS.txt
  latest.json                            updater manifest (signature of the setup .exe, ADR 0022)

Usage: uv run python scripts/release/post_release.py --tag v0.2.0 [--publish]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TAURI = ROOT / "apps" / "desktop" / "src-tauri"
BUNDLE = TAURI / "target" / "release" / "bundle"
OUT = ROOT / "release-assets"
REPO_URL = "https://github.com/azzazrachid/statflow-studio"

PORTABLE_README = """StatFlow Studio {version} — portable edition
================================================

1. Extract this whole folder anywhere you can write (Desktop, USB stick, Documents).
2. Double-click "StatFlow Studio.exe".

No installation and no administrator rights are needed. Keep the "core" folder next to the .exe.
Requires Microsoft Edge WebView2 (already present on up-to-date Windows 10 and 11).
User data (uploads, logs) is stored in %LOCALAPPDATA%\\org.statflow.studio.

Licence: AGPL-3.0-or-later with plugin exception — {repo}
"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def one(pattern: str, where: Path) -> Path:
    found = sorted(where.glob(pattern))
    if len(found) != 1:
        raise SystemExit(f"expected exactly one {pattern} in {where}, found {found}")
    return found[0]


def stage_of(version: str) -> int | None:
    """Next-phase stage builds are '<x.y.z>-<stage>' (numeric, as MSI requires): 0.5.0-1 = Stage 1."""
    m = re.fullmatch(r"\d+\.\d+\.\d+-(\d+)", version)
    return int(m.group(1)) if m else None


def changelog_section(version: str) -> str:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(rf"^## \[{re.escape(version)}\].*?$(.*?)(?=^## \[|\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else "See CHANGELOG.md."


def collect(version: str) -> list[Path]:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    setup = one("*-setup.exe", BUNDLE / "nsis")
    msi = one("*.msi", BUNDLE / "msi")
    assets = [
        OUT / f"StatFlow-Studio_{version}_x64-setup.exe",
        OUT / "StatFlow-Studio-Setup-x64.exe",
        OUT / f"StatFlow-Studio_{version}_x64_en-US.msi",
        OUT / f"StatFlow-Studio_{version}_x64-portable.zip",
    ]
    shutil.copy2(setup, assets[0])
    shutil.copy2(setup, assets[1])
    shutil.copy2(msi, assets[2])

    exe = TAURI / "target" / "release" / "statflow-studio.exe"
    core = TAURI / "resources" / "core"
    top = f"StatFlow Studio {version}"
    with zipfile.ZipFile(assets[3], "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(exe, f"{top}/StatFlow Studio.exe")
        for f in sorted(core.rglob("*")):
            if f.is_file() and f.name != ".gitkeep":
                z.write(f, f"{top}/core/{f.relative_to(core).as_posix()}")
        z.writestr(f"{top}/README-portable.txt", PORTABLE_README.format(version=version, repo=REPO_URL))
        z.write(ROOT / "LICENSE", f"{top}/LICENSE.txt")

    sums = OUT / "SHA256SUMS.txt"
    sums.write_text("".join(f"{sha256(a)}  {a.name}\n" for a in assets), encoding="utf-8")
    assets.append(sums)
    for a in assets:
        print(f"{a.name:45s} {a.stat().st_size / 1e6:8.1f} MB")
    return assets


def updater_manifest(version: str, tag: str, signature: str, notes: str, now: datetime) -> dict:
    """Manifest read by the Tauri updater at releases/latest/download/latest.json."""
    entry = {
        "signature": signature.strip(),
        "url": f"{REPO_URL}/releases/download/{tag}/StatFlow-Studio_{version}_x64-setup.exe",
    }
    return {
        "version": version,
        "notes": notes,
        "pub_date": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platforms": {"windows-x86_64-nsis": entry, "windows-x86_64": entry},
    }


def write_manifest(version: str, tag: str, required: bool) -> Path | None:
    sigs = sorted((BUNDLE / "nsis").glob("*-setup.exe.sig"))
    if len(sigs) != 1:
        if required:
            raise SystemExit(
                "no signed update artifact (*-setup.exe.sig): set TAURI_SIGNING_PRIVATE_KEY for the build"
            )
        print("no *-setup.exe.sig: latest.json not written (local build without the updater key)")
        return None
    manifest = updater_manifest(
        version, tag, sigs[0].read_text(encoding="utf-8"), changelog_section(version), datetime.now(UTC)
    )
    out = OUT / "latest.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return out


def banner(version: str) -> str:
    stage = stage_of(version)
    if stage is not None:
        return (
            f"**Pre-release — Stage {stage}** of the next phase, for testing. The stable download link and "
            "automatic updates stay on the latest regular release. Unfinished features are marked *Preview*."
        )
    if version.startswith("0."):
        return (
            "**Preview** — phase build for testing (not yet v1.0). Unfinished features are marked *Preview*."
        )
    return ""


def notes(version: str, tag: str) -> str:
    sums = (OUT / "SHA256SUMS.txt").read_text(encoding="utf-8")
    return f"""{banner(version)}

## Download for Windows (10 and 11, 64-bit)

| | |
|---|---|
| **Installer (recommended)** — per-user, no admin rights | [StatFlow-Studio-Setup-x64.exe]({REPO_URL}/releases/download/{tag}/StatFlow-Studio-Setup-x64.exe) |
| Portable — no installation | [StatFlow-Studio_{version}_x64-portable.zip]({REPO_URL}/releases/download/{tag}/StatFlow-Studio_{version}_x64-portable.zip) |
| MSI — managed deployment | [StatFlow-Studio_{version}_x64_en-US.msi]({REPO_URL}/releases/download/{tag}/StatFlow-Studio_{version}_x64_en-US.msi) |

> The installer is **not yet code-signed**. Windows SmartScreen may show "Windows protected your PC":
> click **More info → Run anyway**. Verify the download with the SHA-256 checksums below.

## What's new

{changelog_section(version)}

## Feedback

Questions and ideas: [GitHub Discussions]({REPO_URL}/discussions) · Bugs: [Issues]({REPO_URL}/issues/new/choose)

## SHA-256 checksums

```
{sums}```
"""


def title(tag: str, version: str) -> str:
    stage = stage_of(version)
    if stage is not None:
        return f"StatFlow Studio {tag} (Preview — Stage {stage})"
    if not version.startswith("0."):
        return f"StatFlow Studio {tag}"
    phase = int(version.split(".")[1]) - 1  # v0.1 = Phase 0, v0.2 = Phase 1, ...
    return f"StatFlow Studio {tag} (Preview — Phase {phase})"


def publish(tag: str, version: str, assets: list[Path]) -> None:
    notes_file = OUT / "RELEASE_NOTES.md"
    notes_file.write_text(notes(version, tag), encoding="utf-8")
    exists = subprocess.run(["gh", "release", "view", tag], capture_output=True).returncode == 0
    if not exists:
        cmd = [
            "gh",
            "release",
            "create",
            tag,
            "--title",
            title(tag, version),
            "--notes-file",
            str(notes_file),
            "--verify-tag",
        ]
        # 0.x phase builds are normal releases labelled "(Preview)": releases/latest ignores pre-releases,
        # which would break the stable download link (ADR 0009). Stage builds are real pre-releases, so the
        # stable link and the updater (releases/latest/download/latest.json) stay on the last regular release.
        cmd.append("--prerelease" if stage_of(version) is not None else "--latest")
        subprocess.run(cmd, check=True)
    else:
        edit = ["gh", "release", "edit", tag, "--notes-file", str(notes_file), "--title", title(tag, version)]
        flags = ["--prerelease=true"] if stage_of(version) is not None else ["--prerelease=false", "--latest"]
        subprocess.run([*edit, *flags], check=True)
    subprocess.run(["gh", "release", "upload", tag, "--clobber", *map(str, assets)], check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--publish", action="store_true")
    args = ap.parse_args()
    version = args.tag.removeprefix("v")
    assets = collect(version)
    manifest = write_manifest(version, args.tag, required=args.publish)
    if manifest:
        assets.append(manifest)
    (OUT / "RELEASE_NOTES.md").write_text(notes(version, args.tag), encoding="utf-8")
    if args.publish:
        publish(args.tag, version, assets)


if __name__ == "__main__":
    main()
