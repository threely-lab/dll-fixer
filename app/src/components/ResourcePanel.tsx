import type { InstallResult, ResourceStatus } from "../types";

interface ResourcePanelProps {
  resources: ResourceStatus[];
  installStatus: Record<string, InstallResult>;
  onInstall: (family: string) => void;
}

export default function ResourcePanel({
  resources,
  installStatus,
  onInstall,
}: ResourcePanelProps) {
  if (resources.length === 0) {
    return (
      <section className="card empty">
        <h2>离线资源状态</h2>
        <p>尚未扫描；运行库离线安装包的缓存状态将在扫描后显示在这里。</p>
      </section>
    );
  }

  return (
    <section className="card">
      <h2>离线资源状态</h2>
      <div className="resource-list">
        {resources.map((resource) => {
          const status = installStatus[resource.family];
          return (
            <article className="resource-row" key={resource.family}>
              <div>
                <strong>{resource.family}</strong>
                <p className="mono">{resource.resourceDir}</p>
              </div>
              <div className="resource-status">
                <span className={`badge ${resource.installed === "yes" ? "ok" : "warning"}`}>
                  {resource.installed === "yes" ? "已缓存" : "未缓存"}
                </span>
                <span>{resource.installer || "—"}</span>
                <button onClick={() => onInstall(resource.family)} disabled={!resource.installer}>
                  安装 / 修复
                </button>
                {status && (
                  <span className={`install-status install-status-${status.status}`}>
                    {status.message}
                  </span>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
