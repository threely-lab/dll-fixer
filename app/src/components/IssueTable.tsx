import type { DllIssue } from "../types";

interface IssueTableProps {
  issues: DllIssue[];
  formatSize: (bytes: number) => string;
  onInstall: (family: string) => void;
}

const KIND_LABELS: Record<DllIssue["kind"], string> = {
  missing: "缺失",
  corrupt: "损坏",
  runtime_missing: "运行库缺失",
  system_dir_missing: "系统目录缺失",
  app_local: "应用自带",
};

export default function IssueTable({ issues, formatSize, onInstall }: IssueTableProps) {
  if (issues.length === 0) {
    return (
      <section className="card empty">
        <h2>问题清单</h2>
        <p>尚未扫描。点击右上角“开始扫描”后，这里列出检测到的 DLL 缺失、损坏和运行库问题。</p>
      </section>
    );
  }

  return (
    <section className="card">
      <h2>问题清单（{issues.length}）</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>名称</th>
              <th>类型</th>
              <th>位置</th>
              <th>详情</th>
              <th>大小</th>
              <th>修复建议</th>
            </tr>
          </thead>
          <tbody>
            {issues.map((issue, index) => (
              <tr key={`${issue.name}-${issue.location}-${index}`}>
                <td className="issue-name">{issue.name}</td>
                <td>
                  <span className={`badge ${issue.severity}`}>
                    {KIND_LABELS[issue.kind]}
                  </span>
                </td>
                <td className="mono">{issue.location}</td>
                <td>{issue.detail}</td>
                <td>{formatSize(issue.size)}</td>
                <td className="repair">
                  <p>{issue.repair}</p>
                  {issue.kind === "runtime_missing" && (
                    <button onClick={() => onInstall(issue.name)}>安装 / 修复运行库</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
