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

export interface AdminStatus {
  isWindows: boolean;
  isAdministrator: boolean;
}

export type RepairStatus =
  | "pending"
  | "ok"
  | "error"
  | "timeout"
  | "unavailable"
  | "dry-run"
  | "warning"
  | "unknown";

export interface InstallResult {
  status: RepairStatus;
  message: string;
  installer?: string;
  returncode?: number;
}

export interface RepairStep {
  type: "runtime" | "system" | "info";
  target: string;
  status: RepairStatus;
  message: string;
  installer?: string;
  returncode?: number;
  warnings?: string[];
}

export interface RepairReport {
  status: RepairStatus;
  summary: string;
  before: ScanResult;
  after: ScanResult;
  steps: RepairStep[];
  notes: string[];
  beforeCount: number;
  afterCount: number;
  fixedCount: number;
  unresolved: DllIssue[];
}

export interface SidecarEnvelope<T> {
  ok: boolean;
  result?: T;
  error?: string;
}
