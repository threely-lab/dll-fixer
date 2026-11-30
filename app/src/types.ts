export interface DllIssue {
  name: string;
  kind:
    | "missing"
    | "corrupt"
    | "runtime_missing"
    | "system_dir_missing"
    | "app_local";
  location: string;
  detail: string;
  severity: "critical" | "warning" | "info";
  repair: string;
  officialUrl: string;
  size: number;
  archHint: string;
}

export interface ScanResult {
  osName: string;
  osVersion: string;
  machineArch: string;
  pythonArch: string;
  isWindows: boolean;
  issues: DllIssue[];
  scannedDlls: number;
  notes: string[];
  criticalCount: number;
  warningCount: number;
}

export interface ResourceStatus {
  family: string;
  resourceDir: string;
  installed: "yes" | "no";
  installer: string;
}

export interface InstallResult {
  status: "pending" | "ok" | "error" | "timeout" | "unavailable" | "dry-run";
  message: string;
  installer?: string;
  returncode?: number;
}

export interface SidecarEnvelope<T> {
  ok: boolean;
  result?: T;
  error?: string;
}
