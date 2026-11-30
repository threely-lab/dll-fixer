import { useState } from "react";
import {
  getAdminStatus,
  getResourceStatus,
  getSfcPreview,
  installRuntime,
  repairAll,
  runDism,
  runSfc,
  scanSystem,
} from "./sidecar";
import type {
  AdminStatus,
  InstallResult,
  RepairReport,
  ResourceStatus,
  ScanResult,
} from "./types";
import IssueTable from "./components/IssueTable";
import ResourcePanel from "./components/ResourcePanel";

type TabKey = "overview" | "issues" | "resources" | "commands";

function formatSize(bytes: number): string {
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

const NAV_ITEMS: { key: TabKey; label: string; glyph: string }[] = [
  { key: "overview", label: "概览", glyph: "▣" },
  { key: "issues", label: "DLL 问题", glyph: "⚠" },
  { key: "resources", label: "运行库状态", glyph: "▤" },
  { key: "commands", label: "修复命令", glyph: "⌘" },
];

const REPAIR_STATUS_LABELS: Record<string, string> = {
  ok: "完成",
  warning: "需复查",
  error: "失败",
  timeout: "超时",
  unavailable: "缺少安装包",
  "dry-run": "预览",
  pending: "等待",
  unknown: "未知",
};

export default function App() {
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ScanResult | null>(null);
  const [resources, setResources] = useState<ResourceStatus[]>([]);
  const [extraDirs, setExtraDirs] = useState("");
  const [repairMessage, setRepairMessage] = useState("");
  const [installStatus, setInstallStatus] = useState<Record<string, InstallResult>>({});
  const [dismMessage, setDismMessage] = useState("");
  const [repairing, setRepairing] = useState(false);
  const [repairReport, setRepairReport] = useState<RepairReport | null>(null);
  const [adminStatus, setAdminStatus] = useState<AdminStatus | null>(null);
  const [commands, setCommands] = useState<{ sfc: string[]; dism: string[] }>({
    sfc: [],
    dism: [],
  });

  async function handleScan() {
    setLoading(true);
    setError("");
    setRepairMessage("");
    try {
      const dirs = extraDirs
        .split(/[\n,;]+/)
        .map((dir) => dir.trim())
        .filter(Boolean);
      const [scan, resourceData, preview, admin] = await Promise.all([
        scanSystem(dirs),
        getResourceStatus(),
        getSfcPreview(),
        getAdminStatus(),
      ]);
      setResult(scan);
      setResources(resourceData.resources);
      setCommands(preview);
      setAdminStatus(admin);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }

  async function handleRepairSystemFiles() {
    setRepairMessage("正在调用 SFC；应用清单已要求管理员权限，sidecar 会继承同一提权令牌。");
    try {
      const status = await runSfc();
      setRepairMessage(JSON.stringify(status, null, 2));
    } catch (exc) {
      setRepairMessage(exc instanceof Error ? exc.message : String(exc));
    }
  }

  async function handleInstallRuntime(family: string) {
    setInstallStatus((prev) => ({
      ...prev,
      [family]: { status: "pending", message: "正在校验并启动官方安装包…" },
    }));
    try {
      const result = await installRuntime(family);
      setInstallStatus((prev) => ({ ...prev, [family]: result }));
    } catch (exc) {
      setInstallStatus((prev) => ({
        ...prev,
        [family]: { status: "error", message: exc instanceof Error ? exc.message : String(exc) },
      }));
    }
  }

  async function handleDism() {
    setDismMessage("正在执行 DISM 组件存储修复…");
    try {
      const result = await runDism();
      const code = (result.returncode as number | undefined) ?? "—";
      const stderr = typeof result.stderr === "string" ? result.stderr : "";
      setDismMessage(`DISM 退出码 ${code}。${stderr ? `\n${stderr}` : ""}`);
    } catch (exc) {
      setDismMessage(exc instanceof Error ? exc.message : String(exc));
    }
  }

  async function handleRepairAll() {
    setRepairing(true);
    setError("");
    setRepairReport(null);
    setRepairMessage("");
    setDismMessage("");
    try {
      const dirs = extraDirs
        .split(/[\n,;]+/)
        .map((dir) => dir.trim())
        .filter(Boolean);
      const report = await repairAll(dirs);
      setRepairReport(report);
      setResult(report.after);
      const resourceData = await getResourceStatus();
      setResources(resourceData.resources);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setRepairing(false);
    }
  }

  const scanned = result?.scannedDlls ?? 0;
  const critical = result?.criticalCount ?? 0;
  const warnings = result?.warningCount ?? 0;
  const arch = result?.machineArch || "—";
  const adminMessage =
    adminStatus && adminStatus.isWindows
      ? adminStatus.isAdministrator
        ? "当前已以管理员权限运行。"
        : "当前不是管理员；SFC、DISM 和运行库安装会被拒绝。请关闭后右键“以管理员身份运行”。"
      : "当前为非 Windows 预览环境。";

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">▣</span>
          <span>DLL Fixer</span>
        </div>
        <nav className="side-nav">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              className={`nav-item ${activeTab === item.key ? "active" : ""}`}
              onClick={() => setActiveTab(item.key)}
            >
              <span className="glyph">{item.glyph}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
      </aside>

      <section className="main">
        <header className="topbar">
          <div className="menubar">
            <span className="menu-item">文件</span>
            <span className="menu-item">视图</span>
            <span className="menu-item">工具</span>
            <span className="menu-item">帮助</span>
          </div>
          <div className="top-actions">
            <button onClick={handleScan} disabled={loading || repairing}>
              {loading ? "扫描中…" : "开始扫描"}
            </button>
            <button
              className="primary"
              onClick={handleRepairAll}
              disabled={loading || repairing}
            >
              {repairing ? "自动修复中…" : "一键自动修复"}
            </button>
            <button onClick={handleRepairSystemFiles} disabled={repairing}>
              修复系统文件（SFC）
            </button>
          </div>
        </header>

        {error && <section className="notice error">{error}</section>}
        {repairMessage && (
          <section className="notice info">
            <pre>{repairMessage}</pre>
          </section>
        )}

        {repairReport && (
          <section className="card repair-report">
            <div className="report-head">
              <h2>自动修复结果</h2>
              <span className={`badge report-status-${repairReport.status}`}>
                {REPAIR_STATUS_LABELS[repairReport.status] ?? repairReport.status}
              </span>
            </div>
            <p className="report-summary-text">{repairReport.summary}</p>
            <div className="report-counts">
              <span>修复前：{repairReport.beforeCount} 项</span>
              <span>复检剩余：{repairReport.afterCount} 项</span>
              <span>本次消除：{repairReport.fixedCount} 项</span>
            </div>
            <ol className="repair-steps">
              {repairReport.steps.map((step, index) => (
                <li key={`${step.target}-${index}`}>
                  <div className="step-title">
                    <strong>{step.target}</strong>
                    <span className={`badge step-status-${step.status}`}>
                      {REPAIR_STATUS_LABELS[step.status] ?? step.status}
                    </span>
                  </div>
                  <p>{step.message}</p>
                  {step.warnings && step.warnings.length > 0 && (
                    <p className="step-warnings">{step.warnings.join("；")}</p>
                  )}
                </li>
              ))}
            </ol>
            {repairReport.notes.length > 0 && (
              <div className="report-notes">
                {repairReport.notes.map((note) => (
                  <p key={note}>• {note}</p>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === "overview" && (
          <>
            <section className="controls">
              <label htmlFor="extra-dirs">附加软件目录（每行或用逗号分隔）</label>
              <textarea
                id="extra-dirs"
                rows={3}
                value={extraDirs}
                onChange={(event) => setExtraDirs(event.target.value)}
                placeholder="例如 D:\\Games\\MyGame&#10;C:\\Program Files\\App"
              />
            </section>

            <section className="summary-grid">
              <article className="card">
                <span className="card-number">{scanned}</span>
                <span>已扫描 DLL</span>
              </article>
              <article className="card critical">
                <span className="card-number">{critical}</span>
                <span>严重问题</span>
              </article>
              <article className="card warning">
                <span className="card-number">{warnings}</span>
                <span>警告项</span>
              </article>
              <article className="card">
                <span className="card-number">{arch}</span>
                <span>系统架构</span>
              </article>
            </section>

            <section className="notes">
              <p>• {adminMessage}</p>
            </section>

            {result && result.notes.length > 0 && (
              <section className="notes">
                {result.notes.map((note) => (
                  <p key={note}>• {note}</p>
                ))}
              </section>
            )}

            <IssueTable
              issues={result?.issues ?? []}
              formatSize={formatSize}
              onInstall={handleInstallRuntime}
            />
            <ResourcePanel
              resources={resources}
              installStatus={installStatus}
              onInstall={handleInstallRuntime}
            />

            <section className="card commands">
              <h2>系统文件修复命令</h2>
              <p>SFC：<code>{commands.sfc.join(" ") || "等待扫描后生成"}</code></p>
              <p>DISM（SFC 无法修复时使用）：<code>{commands.dism.join(" ") || "等待扫描后生成"}</code></p>
              <button onClick={handleDism}>执行 DISM 修复</button>
              {dismMessage && <pre className="repair-output">{dismMessage}</pre>}
            </section>
          </>
        )}

        {activeTab === "issues" && (
          <IssueTable
            issues={result?.issues ?? []}
            formatSize={formatSize}
            onInstall={handleInstallRuntime}
          />
        )}

        {activeTab === "resources" && (
          <ResourcePanel
            resources={resources}
            installStatus={installStatus}
            onInstall={handleInstallRuntime}
          />
        )}

        {activeTab === "commands" && (
          <section className="card commands">
            <h2>系统文件修复命令</h2>
            <p>SFC：<code>{commands.sfc.join(" ") || "等待扫描后生成"}</code></p>
            <p>DISM（SFC 无法修复时使用）：<code>{commands.dism.join(" ") || "等待扫描后生成"}</code></p>
            <button onClick={handleDism}>执行 DISM 修复</button>
            {dismMessage && <pre className="repair-output">{dismMessage}</pre>}
          </section>
        )}
      </section>
    </div>
  );
}
