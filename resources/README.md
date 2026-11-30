# resources 目录说明

这个目录缓存微软官方 Redistributable / Runtime 安装包，供工具在离线电脑上一键修复运行库。Tauri 打包时会把整个 `resources/` 目录复制到安装包内。

## 目录和文件名

| 运行库 | 目录 | 清单文件名 | 官方来源 |
| --- | --- | --- | --- |
| VC++ 2015-2022 x64 | `resources/vc-redist/` | `vc_redist.x64.exe` | https://aka.ms/vc14/vc_redist.x64.exe |
| VC++ 2015-2022 x86 | `resources/vc-redist/` | `vc_redist.x86.exe` | https://aka.ms/vc14/vc_redist.x86.exe |
| DirectX End-User Runtime | `resources/directx/` | `dxwebsetup.exe` | https://www.microsoft.com/download/details.aspx?id=35 |
| .NET Desktop Runtime x64 | `resources/dotnet-runtime/` | `windowsdesktop-runtime-win-x64.exe` | https://dotnet.microsoft.com/download/dotnet |

放入前必须确认：

- 文件来自微软官方下载地址。
- 安装包发布者签名有效。
- 架构与目标系统匹配（x86 / x64 / ARM64）。
- 版本不低于目标软件要求的运行库版本。
- 元数据填写到 `manifests/installer-manifest.json`，包括文件名、架构、版本、来源 URL 和 SHA-256。

## 打包边界（必须遵守）

- 这里放的是官方安装包，不放从系统目录复制出来的零散 DLL。
- VC++、DirectX、.NET 的 DLL 由官方安装包安装到正确目录；工具只在校验架构、哈希和签名后启动安装包。
- Windows 系统 DLL 属于操作系统组件，损坏后通过 SFC、DISM 和 Windows Update 修复，不能用第三方 DLL 覆盖 `System32` 或 `SysWOW64`。
- 应用目录自带 DLL 异常时，优先重装或修复对应软件。

## 离线限制说明

- `dxwebsetup.exe` 是 DirectX Web Installer；它只下载旧版 DirectX SDK 的 side-by-side 组件，核心 DirectX Runtime 属于 Windows 操作系统组件，不能单独安装或卸载。
- .NET 要先区分 Desktop Runtime（WinForms / WPF 桌面应用）和基础 .NET Runtime（控制台等应用），并按 x64 / x86 / ARM64 选择对应安装包。
- 安装包二进制被 `.gitignore` 排除，不提交到 Git；在打包电脑或 CI 构建阶段放入对应目录，Tauri 打包时才会随安装包携带。
