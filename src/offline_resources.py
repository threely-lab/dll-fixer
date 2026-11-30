"""Offline resource layout and installer lookup for DLL Fixer.

The repaired machine may be offline, so runtime installers are kept in the
bundled `resources/` directory. This module locates, verifies and launches
the official installer for a runtime family. Individual system DLL files are
never copied or installed by this module.
"""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_default_resource_root = Path(__file__).resolve().parent.parent / "resources"
RESOURCE_ROOT = Path(
    os.environ.get("DLL_FIXER_RESOURCE_DIR", str(_default_resource_root))
)

RESOURCE_DIRS = {
    "VC++ 2015-2022 x64": RESOURCE_ROOT / "vc-redist",
    "VC++ 2015-2022 x86": RESOURCE_ROOT / "vc-redist",
    "VC++ 2013": RESOURCE_ROOT / "vc-redist",
    "DirectX": RESOURCE_ROOT / "directx",
    ".NET Runtime": RESOURCE_ROOT / "dotnet-runtime",
}

MANIFEST_PATH = RESOURCE_ROOT / "manifests" / "installer-manifest.json"

# Silent install arguments per official runtime installer. These are argv
# entries; no shell string is assembled.
INSTALLER_ARGS: dict[str, list[str]] = {
    "VC++ 2015-2022 x64": ["/quiet", "/norestart"],
    "VC++ 2015-2022 x86": ["/quiet", "/norestart"],
    "VC++ 2013": ["/quiet", "/norestart"],
    "DirectX": ["/Q"],
    ".NET Runtime": ["/install", "/quiet", "/norestart"],
}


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


def _is_windows() -> bool:
    return os.name == "nt" or sys.platform.startswith("win")


def _windows_is_windows() -> bool:
    return _is_windows()


def is_running_as_admin() -> bool:
    """Return True when the current Windows process has an elevated token."""
    if not _is_windows():
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _load_manifest() -> dict[str, object]:
    if not MANIFEST_PATH.exists():
        return {"runtimes": []}
    return json_load(MANIFEST_PATH)


def json_load(path: Path) -> dict[str, object]:
    import json

    return json.loads(path.read_text(encoding="utf-8"))


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _signature_check(path: Path) -> tuple[bool, str]:
    """Check Authenticode signature on Windows; skip it elsewhere."""
    if not _is_windows():
        return True, "非 Windows 预览环境，跳过发布者签名校验。"

    command = [
        "powershell",
        "-NoProfile",
        "-Command",
        f"(Get-AuthenticodeSignature -LiteralPath '{path}').Status",
    ]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    status = proc.stdout.strip()
    if proc.returncode != 0:
        return False, f"签名校验命令失败：{proc.stderr.strip()}"
    if status != "Valid":
        return False, f"安装包签名无效，状态：{status}"
    return True, "安装包发布者签名有效。"


def find_installer(family: str) -> Optional[InstallerResource]:
    """Return the local cached installer for a runtime family, if present."""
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

    fallback_names = [
        "vc_redist.x64.exe",
        "vc_redist.x86.exe",
        "vcredist_x64.exe",
        "vcredist_x86.exe",
    ]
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


def verify_installer(family: str) -> dict[str, object]:
    """Verify cached installer architecture, checksum and signature before launch."""
    installer = find_installer(family)
    arch = current_arch()
    problems: list[str] = []
    warnings: list[str] = []

    if installer is None or not installer.present:
        return {
            "ok": False,
            "installer": "",
            "arch": arch,
            "message": "resources 目录没有找到该运行库的官方安装包；请先放入安装包并填写清单。",
            "warnings": warnings,
        }

    if not installer.path.exists() or installer.path.stat().st_size == 0:
        problems.append("安装包不存在或文件为空。")

    if installer.arch not in (arch, "neutral"):
        problems.append(f"安装包架构 {installer.arch} 与当前系统 {arch} 不匹配。")

    if installer.sha256:
        actual_hash = _file_sha256(installer.path)
        if actual_hash.lower() != installer.sha256.lower():
            problems.append("SHA-256 校验不一致，安装包可能被改动。")
    else:
        warnings.append("清单未填写 SHA-256；加入离线安装包前应补齐校验值。")

    signature_ok, signature_message = _signature_check(installer.path)
    if not signature_ok:
        problems.append(signature_message)
    else:
        warnings.append(signature_message)

    return {
        "ok": not problems,
        "installer": installer.path.name,
        "arch": arch,
        "message": "；".join(problems) if problems else "安装包校验通过。",
        "warnings": warnings,
    }


def install_runtime(family: str) -> dict[str, object]:
    """Verify and launch the cached official runtime installer."""
    verification = verify_installer(family)
    installer = find_installer(family)

    if _is_windows() and not is_running_as_admin():
        return {
            "status": "error",
            "message": "当前进程不是管理员；运行库安装需要在管理员权限下启动本工具。",
            "installer": verification["installer"],
            "warnings": verification["warnings"],
        }

    if not verification["ok"]:
        return {
            "status": "unavailable",
            "message": verification["message"],
            "installer": verification["installer"],
            "warnings": verification["warnings"],
        }

    args = INSTALLER_ARGS.get(family, [])
    command = [str(installer.path), *args] if installer else []

    if not _is_windows():
        return {
            "status": "dry-run",
            "message": "非 Windows 预览环境；未真正启动安装包。",
            "installer": verification["installer"],
            "commands": command,
        }

    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        # VC++ installers return 3010 when a reboot is required and 1638
        # when the same or a newer runtime is already installed; both are
        # successful repair outcomes for the automatic pipeline.
        if proc.returncode in (0, 3010, 1638):
            status = "ok"
            if proc.returncode == 3010:
                message = "运行库已修复完成；安装程序提示需要重启电脑后生效。"
            elif proc.returncode == 1638:
                message = "相同或更新版本的运行库已经安装，无需重复安装。"
            else:
                message = f"官方运行库安装包已执行完成（退出码 {proc.returncode}）。"
        else:
            status = "error"
            message = f"安装包退出码 {proc.returncode}；请查看安装程序界面返回信息。"
        return {
            "status": status,
            "message": message,
            "installer": verification["installer"],
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "message": "安装包执行超过 5 分钟，已停止等待。",
            "installer": verification["installer"],
        }
    except OSError as exc:
        return {
            "status": "error",
            "message": str(exc),
            "installer": verification["installer"],
        }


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
