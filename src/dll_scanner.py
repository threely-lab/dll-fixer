"""DLL inventory and health scanner for Windows.

Design rules:
- Never download a single DLL from a third-party DLL site. Those files are
  often repackaged, unsigned, or 32/64-bit mismatched.
- Detect missing/corrupt runtime libraries, system directories, and
  common app-local dependencies.
- Runtime repair uses official Redistributable/Runtime installers cached in
  the local resources directory; the installer metadata, architecture, and
  signature are checked before launch.
- Windows system DLLs are OS components. They are repaired through SFC,
  DISM, and Windows Update, not by copying bundled DLLs over system files.
"""

from __future__ import annotations

import os
import platform
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import offline_resources
from offline_resources import find_installer

# Common redistributable DLL families. These are repaired through official
# installers, not by copying individual files.
RUNTIME_DLL_PATTERNS = [
    ("VC++ 2015-2022 x64", re.compile(r"^vcruntime140(_1)?\.dll$", re.I)),
    ("VC++ 2015-2022 x64", re.compile(r"^msvcp140(_1)?\.dll$", re.I)),
    ("VC++ 2015-2022 x64", re.compile(r"^concrt140\.dll$", re.I)),
    ("VC++ 2013", re.compile(r"^msvcr120\.dll$", re.I)),
    ("VC++ 2012", re.compile(r"^msvcr110\.dll$", re.I)),
    ("VC++ 2010", re.compile(r"^msvcr100\.dll$", re.I)),
    ("VC++ 2008", re.compile(r"^msvcr90\.dll$", re.I)),
    ("DirectX", re.compile(r"^d3dx9(_\d{2})?\.dll$", re.I)),
    ("DirectX", re.compile(r"^xinput(_\d{1,2})?\.dll$", re.I)),
    ("DirectX", re.compile(r"^dxgi\.dll$", re.I)),
    ("DirectX", re.compile(r"^d3dcompiler(_\d{1,2})?\.dll$", re.I)),
]

SYSTEM_DIRS = [
    Path(r"C:\Windows\System32"),
    Path(r"C:\Windows\SysWOW64"),
]

# Known official runtime installer family names and download pages.
# The local resources cache may hold the matching official installer. The
# installer must be verified by publisher signature, version, and architecture
# before it is launched; individual VC++ DLL redistribution follows the
# Microsoft REDIST list and license terms.
OFFICIAL_RUNTIMES = {
    "VC++ 2015-2022 x64": {
        "installer_hint": "vc_redist.x64.exe",
        "resource_dir": "resources/vc-redist",
        "url": "https://aka.ms/vc14/vc_redist.x64.exe",
        "note": "Microsoft Visual C++ Redistributable x64",
    },
    "VC++ 2015-2022 x86": {
        "installer_hint": "vc_redist.x86.exe",
        "resource_dir": "resources/vc-redist",
        "url": "https://aka.ms/vc14/vc_redist.x86.exe",
        "note": "Microsoft Visual C++ Redistributable x86",
    },
    "VC++ 2013": {
        "installer_hint": "vcredist_x64.exe / vcredist_x86.exe",
        "resource_dir": "resources/vc-redist",
        "url": "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist",
        "note": "Visual C++ 2013 Redistributable",
    },
    "DirectX": {
        "installer_hint": "dxwebsetup.exe or DirectX End-User Runtime",
        "resource_dir": "resources/directx",
        "url": "https://www.microsoft.com/download/details.aspx?id=35",
        "note": "DirectX End-User Runtime",
    },
    ".NET Runtime": {
        "installer_hint": "windowsdesktop-runtime-win-x64.exe",
        "resource_dir": "resources/dotnet-runtime",
        "url": "https://dotnet.microsoft.com/download/dotnet",
        "note": ".NET Desktop Runtime x64（WinForms / WPF 桌面应用）",
    },
}


@dataclass
class DllIssue:
    name: str
    kind: str  # missing | corrupt | runtime_missing | system_dir_missing | app_local
    location: str
    detail: str
    severity: str = "warning"
    repair: str = ""
    official_url: str = ""
    size: int = 0
    arch_hint: str = ""


@dataclass
class ScanResult:
    os_name: str = ""
    os_version: str = ""
    machine_arch: str = ""
    python_arch: str = ""
    is_windows: bool = False
    issues: list[DllIssue] = field(default_factory=list)
    scanned_dlls: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def critical_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "critical")

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")


def issue_dict(issue: DllIssue) -> dict[str, object]:
    return {
        "name": issue.name,
        "kind": issue.kind,
        "location": issue.location,
        "detail": issue.detail,
        "severity": issue.severity,
        "repair": issue.repair,
        "officialUrl": issue.official_url,
        "size": issue.size,
        "archHint": issue.arch_hint,
    }


def scan_result_dict(result: ScanResult) -> dict[str, object]:
    return {
        "osName": result.os_name,
        "osVersion": result.os_version,
        "machineArch": result.machine_arch,
        "pythonArch": result.python_arch,
        "isWindows": result.is_windows,
        "issues": [issue_dict(issue) for issue in result.issues],
        "scannedDlls": result.scanned_dlls,
        "notes": result.notes,
        "criticalCount": result.critical_count,
        "warningCount": result.warning_count,
    }


def _is_windows() -> bool:
    return os.name == "nt" or sys.platform.startswith("win")


def _arch_label() -> str:
    bits = "64" if sys.maxsize > 2**32 else "32"
    return f"{bits}-bit Python on {platform.machine()}"


def _detect_runtime_family(dll_name: str) -> Optional[str]:
    for family, pattern in RUNTIME_DLL_PATTERNS:
        if pattern.match(dll_name):
            return family
    return None


def _runtime_family_for_path(dll_name: str, directory: Path) -> Optional[str]:
    family = _detect_runtime_family(dll_name)
    if family and family.startswith("VC++") and directory == Path(r"C:\Windows\SysWOW64"):
        return "VC++ 2015-2022 x86"
    return family


def _vc_redist_installed(arch: str) -> bool:
    """Check the VC++ 2015-2022 registry marker on Windows."""
    if not _is_windows():
        return False
    try:
        import winreg

        registry_path = rf"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\{arch}"
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            registry_path,
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ) as key:
            installed, _ = winreg.QueryValueEx(key, "Installed")
            return int(installed) == 1
    except OSError:
        return False


def _file_looks_corrupt(path: Path) -> tuple[bool, str]:
    """Heuristic corruption check.

    A real PE file starts with MZ. Empty or tiny files are suspicious.
    This does not replace SFC/Win32 signature validation; it flags obvious
    broken files for follow-up system repair.
    """
    try:
        size = path.stat().st_size
        if size == 0:
            return True, "file is empty"
        if size < 64:
            return True, "file is too small to be a valid DLL"
        with path.open("rb") as fh:
            header = fh.read(2)
        if header != b"MZ":
            return True, "PE header missing (not a valid DLL image)"
        return False, ""
    except OSError as exc:
        return True, f"cannot read file: {exc}"


def scan_system(extra_app_dirs: list[Path] | None = None) -> ScanResult:
    result = ScanResult(
        os_name=platform.platform(),
        os_version=platform.version(),
        machine_arch=platform.machine(),
        python_arch=_arch_label(),
        is_windows=_is_windows(),
    )

    if not result.is_windows:
        result.notes.append(
            "Current OS is not Windows. Scanner runs in demo mode: it validates "
            "project structure and report generation, not live system DLLs."
        )
        return result

    # System directories themselves.
    for directory in SYSTEM_DIRS:
        if not directory.exists():
            result.issues.append(
                DllIssue(
                    name=directory.name,
                    kind="system_dir_missing",
                    location=str(directory),
                    detail="Required Windows system directory is missing.",
                    severity="critical",
                    repair="Run SFC and DISM from an elevated command prompt.",
                )
            )

    seen_runtime_families: set[str] = set()

    for directory in SYSTEM_DIRS:
        if not directory.exists():
            continue
        for dll_path in directory.iterdir():
            if not (dll_path.is_file() and dll_path.suffix.lower() == ".dll"):
                continue
            result.scanned_dlls += 1
            corrupt, reason = _file_looks_corrupt(dll_path)
            family = _runtime_family_for_path(dll_path.name, directory)

            if corrupt:
                result.issues.append(
                    DllIssue(
                        name=dll_path.name,
                        kind="corrupt",
                        location=str(dll_path),
                        detail=reason,
                        severity="critical",
                        repair="Run `sfc /scannow`; if SFC cannot repair, run DISM "
                        "`/Online /Cleanup-Image /RestoreHealth`, then SFC again.",
                        size=dll_path.stat().st_size,
                    )
                )
            if family:
                seen_runtime_families.add(family)

    # Missing runtime families are inferred from registry markers and common
    # VC++ DLL names. DirectX core runtime is an OS component, so it is not
    # reported as a separately missing redistributable here.
    expected: list[str] = []
    if not _vc_redist_installed("x64"):
        expected.append("VC++ 2015-2022 x64")
    if not _vc_redist_installed("x86"):
        expected.append("VC++ 2015-2022 x86")
    for family in expected:
        if family not in seen_runtime_families:
            meta = OFFICIAL_RUNTIMES.get(family, {})
            installer = find_installer(family)
            offline_ready = bool(installer and installer.present)
            repair = (
                f"Run the cached official {family} installer from resources; offline repair uses the bundled installer bundle."
                if offline_ready
                else f"Install the official {family} redistributable; offline bundle currently has no cached installer for this family."
            )
            result.issues.append(
                DllIssue(
                    name=family,
                    kind="runtime_missing",
                    location="Windows System32 / SysWOW64",
                    detail=f"Core runtime DLLs for {family} were not found.",
                    severity="warning",
                    repair=repair,
                    official_url=meta.get("url", ""),
                )
            )

    # Optional app-local directories: user can add game/app folders in UI.
    for app_dir in extra_app_dirs or []:
        if not app_dir.exists():
            result.issues.append(
                DllIssue(
                    name=app_dir.name,
                    kind="app_local",
                    location=str(app_dir),
                    detail="Added application folder does not exist.",
                    severity="warning",
                )
            )
            continue
        for entry in app_dir.rglob("*.dll"):
            result.scanned_dlls += 1
            corrupt, reason = _file_looks_corrupt(entry)
            if corrupt:
                result.issues.append(
                    DllIssue(
                        name=entry.name,
                        kind="app_local",
                        location=str(entry),
                        detail=reason,
                        severity="warning",
                        repair="Reinstall or repair the application that shipped this DLL; "
                        "do not copy random DLLs from the internet.",
                        size=entry.stat().st_size,
                    )
                )

    return result


def sfc_command_preview() -> list[str]:
    return ["sfc", "/scannow"]


def dism_command_preview() -> list[str]:
    return [
        "DISM",
        "/Online",
        "/Cleanup-Image",
        "/RestoreHealth",
    ]


def run_system_repair() -> dict[str, object]:
    """Run SFC when on Windows. Returns structured status for the UI.

    SFC requires elevation. On non-Windows it returns a dry-run preview.
    """
    if _is_windows() and not offline_resources.is_running_as_admin():
        return {
            "status": "error",
            "message": "当前进程不是管理员；SFC 需要在管理员权限下启动本工具。",
        }

    if not _is_windows():
        return {
            "status": "dry-run",
            "commands": [sfc_command_preview(), dism_command_preview()],
            "message": "Not Windows; repair commands are preview only.",
        }

    try:
        proc = subprocess.run(
            sfc_command_preview(),
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "message": "SFC timed out after 10 minutes."}
    except OSError as exc:
        return {"status": "error", "message": str(exc)}


def run_dism() -> dict[str, object]:
    """Run DISM component-store repair when on Windows."""
    if _is_windows() and not offline_resources.is_running_as_admin():
        return {
            "status": "error",
            "message": "当前进程不是管理员；DISM 需要在管理员权限下启动本工具。",
        }

    if not _is_windows():
        return {
            "status": "dry-run",
            "commands": [dism_command_preview()],
            "message": "Not Windows; DISM repair command is preview only.",
        }

    try:
        proc = subprocess.run(
            dism_command_preview(),
            capture_output=True,
            text=True,
            timeout=900,
            check=False,
        )
        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "message": "DISM timed out after 15 minutes."}
    except OSError as exc:
        return {"status": "error", "message": str(exc)}
