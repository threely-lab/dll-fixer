"""Automatic scan-and-repair orchestration for DLL Fixer.

The one-click repair sequence lives here. This module never downloads or copies
individual third-party DLL files:

- Runtime missing/corrupted packages are repaired through verified official
  installers cached under ``resources/``.
- Corrupt Windows system files are repaired through DISM followed by SFC.
- Application-local DLL problems are reported for reinstall/repair of the
  owning application; this tool does not replace those files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import dll_scanner
import offline_resources


def _issue_key(issue: dll_scanner.DllIssue) -> str:
    return f"{issue.kind}|{issue.name}|{issue.location}"


def _step(step_type: str, target: str, result: dict[str, Any]) -> dict[str, Any]:
    message = result.get("message") or ""
    if not message:
        returncode = result.get("returncode")
        if returncode is not None:
            message = f"命令退出码：{returncode}"
    return {
        "type": step_type,
        "target": target,
        "status": result.get("status", "unknown"),
        "message": message,
        "installer": result.get("installer"),
        "returncode": result.get("returncode"),
        "stdout": result.get("stdout"),
        "stderr": result.get("stderr"),
        "warnings": result.get("warnings", []),
    }


def repair_all(extra_app_dirs: list[Path] | None = None) -> dict[str, Any]:
    """Scan, repair the items the tool can safely automate, then rescan."""

    before = dll_scanner.scan_system(extra_app_dirs or [])
    steps: list[dict[str, Any]] = []
    notes: list[str] = []

    runtime_issues = [issue for issue in before.issues if issue.kind == "runtime_missing"]
    installed_families: set[str] = set()
    for issue in runtime_issues:
        if issue.name in installed_families:
            continue
        installed_families.add(issue.name)
        install_result = offline_resources.install_runtime(issue.name)
        steps.append(_step("runtime", issue.name, install_result))

    system_issues = [
        issue
        for issue in before.issues
        if issue.kind in {"corrupt", "system_dir_missing"}
    ]
    if system_issues:
        dism_result = dll_scanner.run_dism()
        steps.append(_step("system", "DISM 组件存储修复", dism_result))
        sfc_result = dll_scanner.run_system_repair()
        steps.append(_step("system", "SFC 系统文件扫描修复", sfc_result))

    app_local_issues = [issue for issue in before.issues if issue.kind == "app_local"]
    if app_local_issues:
        notes.append(
            "应用目录自带的 DLL 不能由本工具替换；请重装或修复对应软件，不要从第三方 DLL 站点下载文件。"
        )

    after = dll_scanner.scan_system(extra_app_dirs or [])
    before_keys = {_issue_key(issue) for issue in before.issues}
    after_keys = {_issue_key(issue) for issue in after.issues}
    fixed_count = len(before_keys - after_keys)

    failed_steps = [step for step in steps if step["status"] in {"error", "timeout"}]
    unavailable_steps = [step for step in steps if step["status"] == "unavailable"]

    if not before.is_windows:
        status = "dry-run"
        notes.append("当前不是 Windows；修复步骤为预览模式，未真实安装运行库或修改系统文件。")
    elif failed_steps:
        status = "error"
    elif unavailable_steps or after.issues:
        status = "warning"
    else:
        status = "ok"

    if status == "ok":
        summary = "自动修复完成，复检未发现剩余 DLL 或运行库问题。"
    elif status == "dry-run":
        summary = "预览模式：已生成自动修复步骤；真实效果需要在 Windows 实机上执行。"
    elif status == "error":
        summary = "部分修复步骤失败，请查看步骤日志和复检后的剩余问题。"
    else:
        summary = "可自动处理的项目已执行；剩余项目请按建议重装软件，或在管理员权限下复查系统文件。"

    return {
        "status": status,
        "summary": summary,
        "before": dll_scanner.scan_result_dict(before),
        "after": dll_scanner.scan_result_dict(after),
        "steps": steps,
        "notes": notes,
        "beforeCount": len(before.issues),
        "afterCount": len(after.issues),
        "fixedCount": fixed_count,
        "unresolved": [dll_scanner.issue_dict(issue) for issue in after.issues],
    }
