"""JSON sidecar API for the Tauri React frontend.

The Python scanner remains the backend; this module exposes line-delimited
JSON commands over stdin/stdout so the Rust/Tauri shell does not need to
redistribute Python logic.

Commands:
    scan            {"extra_dirs": [...]}
    repair_all      {"extra_dirs": [...]}
    resource_status {}
    sfc_preview    {}
    run_sfc        {}
    run_dism       {}
    install_runtime {}
    admin_status   {}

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
import repair_orchestrator  # noqa: E402


def _admin_status(_payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "isWindows": offline_resources._windows_is_windows(),
        "isAdministrator": offline_resources.is_running_as_admin(),
    }


def _scan(payload: dict[str, Any]) -> dict[str, Any]:
    extra_dirs = [Path(item) for item in payload.get("extra_dirs", []) if item]
    result = dll_scanner.scan_system(extra_app_dirs=extra_dirs)
    return dll_scanner.scan_result_dict(result)


def _repair_all(payload: dict[str, Any]) -> dict[str, Any]:
    extra_dirs = [Path(item) for item in payload.get("extra_dirs", []) if item]
    return repair_orchestrator.repair_all(extra_app_dirs=extra_dirs)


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
    "repair_all": _repair_all,
    "resource_status": _resource_status,
    "sfc_preview": _sfc_preview,
    "run_sfc": _run_sfc,
    "run_dism": _run_dism,
    "install_runtime": _install_runtime,
    "admin_status": _admin_status,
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
