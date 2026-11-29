"""Offline resource layout and installer lookup for DLL Fixer.

The repaired machine may be offline, so runtime installers are kept in the
bundled `resources/` directory. This module only locates and describes them;
actual signature, version, and architecture validation must run before an
installer is launched on Windows.

Resource layout:

```text
resources/
├── vc-redist/
├── directx/
├── dotnet-runtime/
└── manifests/
    └── installer-manifest.json
```

The manifest records official installer metadata: file name, publisher,
target architecture, product version, source URL, and SHA-256 checksum.
"""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

RESOURCE_ROOT = Path(__file__).resolve().parent.parent / "resources"

RESOURCE_DIRS = {
    "VC++ 2015-2022 x64": RESOURCE_ROOT / "vc-redist",
    "VC++ 2015-2022 x86": RESOURCE_ROOT / "vc-redist",
    "VC++ 2013": RESOURCE_ROOT / "vc-redist",
    "DirectX": RESOURCE_ROOT / "directx",
    ".NET Runtime": RESOURCE_ROOT / "dotnet-runtime",
}

MANIFEST_PATH = RESOURCE_ROOT / "manifests" / "installer-manifest.json"


@dataclass
class InstallerResource:
    family: str
    path: Path
    arch: str
    version: str
    publisher: str
    source_url: str
    sha256: str
    present: bool


def current_arch() -> str:
    machine = platform.machine().lower()
    if machine in ("amd64", "x86_64"):
        return "x64"
    if machine in ("x86", "i386", "i686"):
        return "x86"
    if machine in ("arm64", "aarch64"):
        return "arm64"
    return machine


def _load_manifest() -> dict[str, object]:
    if not MANIFEST_PATH.exists():
        return {"runtimes": []}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def find_installer(family: str) -> Optional[InstallerResource]:
    """Return the local cached installer for a runtime family, if present.

    Matching first follows the manifest entry for the family and current
    architecture. If the manifest is absent, the directory is scanned for a
    known installer file name as a fallback.
    """
    resource_dir = RESOURCE_DIRS.get(family)
    if resource_dir is None or not resource_dir.exists():
        return None

    arch = current_arch()
    manifest = _load_manifest()

    for entry in manifest.get("runtimes", []):
        if entry.get("family") != family:
            continue
        if entry.get("arch") not in (arch, "neutral"):
            continue
        installer_path = resource_dir / entry.get("file", "")
        if installer_path.exists():
            return InstallerResource(
                family=family,
                path=installer_path,
                arch=entry.get("arch", arch),
                version=entry.get("version", ""),
                publisher=entry.get("publisher", ""),
                source_url=entry.get("source_url", ""),
                sha256=entry.get("sha256", ""),
                present=True,
            )

    fallback_names = ["vc_redist.x64.exe", "vc_redist.x86.exe", "vcredist_x64.exe", "vcredist_x86.exe"]
    for file in resource_dir.iterdir():
        if file.is_file() and (file.name in fallback_names or file.suffix.lower() == ".exe"):
            return InstallerResource(
                family=family,
                path=file,
                arch=arch,
                version="",
                publisher="",
                source_url="",
                sha256="",
                present=True,
            )
    return None


def resource_status() -> list[dict[str, str]]:
    """Summarize bundled resources for the report and UI status panel."""
    status: list[dict[str, str]] = []
    for family, directory in RESOURCE_DIRS.items():
        installer = find_installer(family)
        status.append(
            {
                "family": family,
                "resource_dir": str(directory),
                "installed": "yes" if installer and installer.present else "no",
                "installer": installer.path.name if installer else "",
            }
        )
    return status
