import { invoke } from "@tauri-apps/api/core";
import type {
  AdminStatus,
  InstallResult,
  RepairReport,
  ResourceStatus,
  ScanResult,
  SidecarEnvelope,
} from "./types";

/**
 * Bridge to the Python sidecar. The Rust shell spawns src/sidecar/api.py and
 * returns each stdin/stdout JSON envelope from the `sidecar_command` command.
 */
async function callSidecar<T>(
  command: string,
  payload: Record<string, unknown> = {},
): Promise<T> {
  const envelope = await invoke<SidecarEnvelope<T>>("sidecar_command", {
    command,
    payload,
  });
  if (!envelope.ok) {
    throw new Error(envelope.error ?? "Sidecar command failed");
  }
  return envelope.result as T;
}

export function scanSystem(extraDirs: string[] = []): Promise<ScanResult> {
  return callSidecar<ScanResult>("scan", { extra_dirs: extraDirs });
}

export function getResourceStatus(): Promise<{ resources: ResourceStatus[] }> {
  return callSidecar<{ resources: ResourceStatus[] }>("resource_status");
}

export function getSfcPreview(): Promise<{ sfc: string[]; dism: string[] }> {
  return callSidecar<{ sfc: string[]; dism: string[] }>("sfc_preview");
}

export function runSfc(): Promise<Record<string, unknown>> {
  return callSidecar<Record<string, unknown>>("run_sfc");
}

export function runDism(): Promise<Record<string, unknown>> {
  return callSidecar<Record<string, unknown>>("run_dism");
}

export function installRuntime(family: string): Promise<InstallResult> {
  return callSidecar<InstallResult>("install_runtime", { family });
}

export function repairAll(extraDirs: string[] = []): Promise<RepairReport> {
  return callSidecar<RepairReport>("repair_all", { extra_dirs: extraDirs });
}

export function getAdminStatus(): Promise<AdminStatus> {
  return callSidecar<AdminStatus>("admin_status");
}
