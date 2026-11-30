import { useState } from "react";
import {
  getResourceStatus,
  getSfcPreview,
  installRuntime,
  runDism,
  runSfc,
  scanSystem,
} from "./sidecar";
import type { InstallResult, ResourceStatus, ScanResult } from "./types";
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
      const [scan, resourceData, preview] = await Promise.all([
        scanSystem(dirs),
        getResourceStatus(),
        getSfcPreview(),
      ]);
      setResult(scan);
      setResources(resourceData.resources);
      setCommands(preview);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }

  async function handleRepairSystemFiles() {
    setRepairMessage("正在调用 SFC；系统文件修复需要管理员权限。");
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

  const scanned = result?.scannedDlls ?? 0;
  const critical = result?.criticalCount ?? 0;
  const warnings = result?.warningCount ?? 0;
  const arch = result?.machineArch || "—";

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
            <button className="primary" onClick={handleScan} disabled={loading}>
              {loading ? "扫描中…" : "开始扫描"}
            </button>
            <button onClick={handleRepairSystemFiles}>修复系统文件（SFC）</button>
          </div>
        </header>

        {error && <section className="notice error">{error}</section>}
        {repairMessage && (
          <section className="notice info">
            <pre>{repairMessage}</pre>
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
                placeholder="例如 D:\Games\MyGame&#10;C:\Program Files\App"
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
