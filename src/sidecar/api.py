"""JSON sidecar API for the Tauri React frontend.

The Python scanner remains the backend; this module exposes line-delimited
JSON commands over stdin/stdout so the Rust/Tauri shell does not need to
redistribute Python logic.

Commands:
    scan            {"extra_dirs": [...]}
    resource_status {}
    sfc_preview    {}
    run_sfc        {}

Output envelopes:
    {"ok": true, "result": ...}
    {"ok": false, "error": "..."}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Iterable

# Keep repository imports resolvable whether the sidecar runs from src/ or
# a packaged next to this file. In the repo layout the sibling modules live
# one level up (src/); in a packaged layout they sit beside this file.
SIDECAR_DIR = Path(__file__).resolve().parent
SRC_DIR = SIDECAR_DIR.parent
for _p in (SRC_DIR, SIDECAR_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import dll_scanner  # noqa: E402
import offline_resources  # noqa: E402


def _issue_dict(issue: dll_scanner.DllIssue) -> dict[str, Any]:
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


def _scan_result_dict(result: dll_scanner.ScanResult) -> dict[str, Any]:
    return {
        "osName": result.os_name,
        "osVersion": result.os_version,
        "machineArch": result.machine_arch,
        "pythonArch": result.python_arch,
        "isWindows": result.is_windows,
        "issues": [_issue_dict(issue) for issue in result.issues],
        "scannedDlls": result.scanned_dlls,
        "notes": result.notes,
        "criticalCount": result.critical_count,
        "warningCount": result.warning_count,
    }


def _scan(payload: dict[str, Any]) -> dict[str, Any]:
    extra_dirs = [Path(item) for item in payload.get("extra_dirs", []) if item]
    result = dll_scanner.scan_system(extra_app_dirs=extra_dirs)
    return _scan_result_dict(result)


def _resource_status(_payload: dict[str, Any]) -> dict[str, Any]:
    return {"resources": offline_resources.resource_status()}


def _sfc_preview(_payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "sfc": dll_scanner.sfc_command_preview(),
        "dism": dll_scanner.dism_command_preview(),
    }


def _run_sfc(_payload: dict[str, Any]) -> dict[str, Any]:
    return dll_scanner.run_system_repair()


def _run_dism(_payload: dict[str, Any]) -> dict[str, Any]:
    return dll_scanner.run_dism()


def _install_runtime(payload: dict[str, Any]) -> dict[str, Any]:
    family = str(payload.get("family", ""))
    return offline_resources.install_runtime(family)


HANDLERS = {
    "scan": _scan,
    "resource_status": _resource_status,
    "sfc_preview": _sfc_preview,
    "run_sfc": _run_sfc,
    "run_dism": _run_dism,
    "install_runtime": _install_runtime,
}


def handle_line(line: str) -> dict[str, Any]:
    try:
        request = json.loads(line)
        command = request.get("command")
        handler = HANDLERS.get(command)
        if not handler:
            return {"ok": False, "error": f"Unknown command: {command!r}"}
        result = handler(request.get("payload", {}) or {})
        return {"ok": True, "result": result}
    except Exception as exc:  # surface backend failures to the UI
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def main(argv: Iterable[str]) -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        sys.stdout.write(json.dumps(handle_line(line), ensure_ascii=False) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
