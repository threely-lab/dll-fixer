import type { ResourceStatus } from "../types";

interface ResourcePanelProps {
  resources: ResourceStatus[];
}

export default function ResourcePanel({ resources }: ResourcePanelProps) {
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
