# DLL Fixer

Windows DLL 离线检测与修复桌面工具。工具在不能联网的电脑上运行：扫描本机 DLL 和运行库状态，使用随包携带的官方离线安装包修复缺失运行库；系统 DLL 损坏走 SFC、DISM 和 Windows Update。

## 技术栈（当前版本）

- **桌面外壳**：Tauri 2（Rust 壳，调用系统 WebView2，不打包 Chromium）
- **前端**：React 18 + TypeScript + Vite
- **后端扫描模块**：Python sidecar（`src/sidecar/api.py`），复用现有扫描、分类和离线资源查找逻辑
- **打包流水线**：GitHub Actions `windows-latest`，生成 NSIS / MSI 安装包构件

早期 PySide6 原型 UI 保留在 `src/main.py`，新界面以 `app/` 目录为准。

## 使用流程（离线场景）

1. 在打包阶段把官方 Redistributable / Runtime 安装包放入对应 `resources/` 子目录，并填写清单中的版本、架构和 SHA-256；安装包二进制不提交到 Git。
2. 打包生成 Windows 安装包（NSIS / MSI），拷贝到目标离线电脑。
3. 安装后启动工具，点击“开始扫描”检查 `System32`、`SysWOW64` 和用户添加的软件目录。
4. 点击“一键自动修复”：后端先安装校验通过的官方运行库安装包；发现系统 DLL 损坏或系统目录异常时，依次执行 DISM 组件存储修复和 SFC 系统文件扫描；最后自动复检并汇总消除项、剩余项和每一步结果。
5. 检测结果可导出 Markdown 或 HTML 报告（报告导出模块在后续迭代中接入新前端）。

## 它能做什么

- 扫描 `C:\Windows\System32` 和 `C:\Windows\SysWOW64` 下的 DLL 镜像。
- 扫描用户添加的游戏 / 软件安装目录，检查自带 DLL。
- 识别明显损坏的 DLL：空文件、体积过小、缺少 PE `MZ` 头。
- 识别常见 VC++ 运行库安装状态；DirectX 核心运行库属于 Windows 系统组件，不作为可单独下载的运行库处理。
- 从本地 `resources/` 目录查找对应官方离线安装包；安装包在启动前需校验版本、架构和签名。
- 一键自动流水线：扫描 → 官方运行库静默修复 → DISM → SFC → 自动复检并输出修复报告。
- 提供系统文件修复入口：`sfc /scannow`；必要时再运行 DISM。

## 修复边界（重要）

### 可以由工具调用官方安装包修复的内容

VC++ Redistributable、DirectX End-User Runtime、.NET Runtime 这类运行库，可以把微软官方安装包放在本地 `resources/` 缓存目录。检测到缺失后，工具校验安装包元数据、架构和签名，再调用官方安装程序完成修复。整个过程不依赖外网下载单个 DLL。

单个 VC++ DLL 是否能随工具分发，受 Microsoft REDIST 清单和软件许可条款约束；不要直接从 Windows 系统目录复制一批 DLL 放进仓库。

### 不能由工具内置 DLL 覆盖的内容

Windows 系统 DLL 属于操作系统组件。第三方工具不应复制自带 DLL 覆盖系统目录；系统文件损坏只能通过 SFC、DISM 和 Windows Update 修复。离线环境中如果没有 Windows Update 组件可用，工具会保留 SFC/DISM 提示和扫描报告。

### 应用目录 DLL

软件安装目录自带的 DLL 异常时，优先重装或修复对应软件，不建议手动替换网上下载的文件。

## 目录结构

```text
dll-fixer/
├── app/                          # Tauri 2 + React + TypeScript 前端与 Rust 壳
│   ├── src/
│   │   ├── App.tsx
│   │   ├── sidecar.ts            # 前端到 Python sidecar 的调用桥
│   │   ├── types.ts
│   │   ├── components/
│   │   └── styles.css
│   ├── src-tauri/
│   │   ├── src/main.rs           # Rust 命令：sidecar_command
│   │   ├── Cargo.toml
│   │   └── tauri.conf.json
│   ├── package.json
│   └── vite.config.ts
├── src/
│   ├── sidecar/api.py            # JSON stdin/stdout sidecar 入口
│   ├── dll_scanner.py            # DLL 扫描、问题分类、修复建议
│   ├── offline_resources.py      # 离线安装包目录查找与状态汇总
│   └── main.py                   # 早期 PySide6 原型（保留参考）
├── resources/
│   ├── vc-redist/
│   ├── directx/
│   ├── dotnet-runtime/
│   ├── manifests/installer-manifest.json
│   └── README.md
├── scripts/
│   ├── run.bat
│   └── package.bat
└── .github/workflows/build-release.yml
```

## 开发环境

- Windows 10 / Windows 11（目标系统）
- Node.js 22
- Rust stable
- Python 3.10+（sidecar 开发与自检；打包阶段由 CI 处理）

开发模式启动：

```powershell
scripts\run.bat
```

打包安装包：

```powershell
scripts\package.bat
```

前端单独构建检查：

```powershell
cd app
npm install
npm run build
```

## 离线资源与打包

- `resources/` 随安装包携带；官方安装包二进制不提交到 Git，清单只记录元数据。
- WebView2 采用 Tauri `offlineInstaller` 模式：打包时内嵌 Evergreen 离线安装包，目标机器没网也能装上运行时；不需要往仓库单独放运行时安装包。
- 打包产物先上传为 workflow artifact；Windows 构建成功后，流水线自动发布 GitHub Release（tag `v0.1.0`），附带 NSIS `.exe` 与 MSI `.msi` 安装包。

## 修复命令说明

### SFC

```powershell
sfc /scannow
```

### DISM（SFC 无法修复时使用）

```powershell
DISM /Online /Cleanup-Image /RestoreHealth
```

打包后的应用通过 Windows 应用清单声明 `requireAdministrator`，启动时弹出 UAC；Rust 主进程拉起的 sidecar 继承同一提权令牌。SFC、DISM 和运行库安装在执行前还会检查当前进程令牌；非管理员状态会直接返回明确错误，而不是让系统命令报权限拒绝。NSIS 安装模式同时设为 `perMachine`，使安装目录与系统级修复场景保持一致；该安装模式只影响安装期权限，不替代应用清单的运行期提权。MSI 的运行期权限同样由应用清单保证，安装包自身的安装目录策略不替代这一提权声明。

## 架构提示

- `System32` 存放 64 位系统库。
- `SysWOW64` 存放 32 位系统库。
- 目录名称容易误导：`SysWOW64` 不是 64 位目录。

## 开源发布注意事项

- License：当前为 MIT；第三方官方安装包和运行库文件需要单独遵守对应许可条款。
- 提交前在 Windows 实机跑一次扫描、官方安装包修复入口、SFC 入口和报告导出。
- Linux 环境只能做代码自检和前端构建预览，不能真实扫描 Windows 系统目录。
