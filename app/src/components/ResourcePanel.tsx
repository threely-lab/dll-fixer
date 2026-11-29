import type { ResourceStatus } from "../types";

interface ResourcePanelProps {
  resources: ResourceStatus[];
}

export default function ResourcePanel({ resources }: ResourcePanelProps) {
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
        {resources.map((resource) => (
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
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
