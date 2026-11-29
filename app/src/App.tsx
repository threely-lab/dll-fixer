import { useState } from "react";
import { getResourceStatus, getSfcPreview, runSfc, scanSystem } from "./sidecar";
import type { ResourceStatus, ScanResult } from "./types";
import IssueTable from "./components/IssueTable";
import ResourcePanel from "./components/ResourcePanel";

function formatSize(bytes: number): string {
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function App() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ScanResult | null>(null);
  const [resources, setResources] = useState<ResourceStatus[]>([]);
  const [extraDirs, setExtraDirs] = useState("");
  const [repairMessage, setRepairMessage] = useState("");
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

  return (
    <main className="shell">
      <header className="hero">
        <div>
          <p className="eyebrow">Offline Windows DLL Fixer</p>
          <h1>DLL Fixer</h1>
          <p className="subtitle">
            扫描系统目录和软件目录中的 DLL，识别运行库缺失与损坏文件；离线官方安装包修复运行库，系统文件走 SFC / DISM。
          </p>
        </div>
        <div className="actions">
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

      {result && (
        <>
          <section className="summary-grid">
            <article className="card">
              <span className="card-number">{result.scannedDlls}</span>
              <span>已扫描 DLL</span>
            </article>
            <article className="card critical">
              <span className="card-number">{result.criticalCount}</span>
              <span>严重问题</span>
            </article>
            <article className="card warning">
              <span className="card-number">{result.warningCount}</span>
              <span>警告项</span>
            </article>
            <article className="card">
              <span className="card-number">{result.machineArch || "—"}</span>
              <span>系统架构</span>
            </article>
          </section>

          {result.notes.length > 0 && (
            <section className="notes">
              {result.notes.map((note) => (
                <p key={note}>• {note}</p>
              ))}
            </section>
          )}

          <IssueTable issues={result.issues} formatSize={formatSize} />
          <ResourcePanel resources={resources} />

          <section className="card commands">
            <h2>系统文件修复命令</h2>
            <p>SFC：<code>{commands.sfc.join(" ")}</code></p>
            <p>DISM（SFC 无法修复时使用）：<code>{commands.dism.join(" ")}</code></p>
          </section>
        </>
      )}
    </main>
  );
}
