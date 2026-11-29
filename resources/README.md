# resources 目录说明

这个目录用于缓存微软官方 Redistributable / Runtime 离线安装包，例如 VC++ Redistributable、DirectX End-User Runtime、.NET Runtime。目标修复电脑不需要联网，安装包随工具包一起拷贝过去。

放入前必须确认：

- 文件来自微软官方下载地址。
- 安装包发布者签名有效。
- 架构与目标系统匹配（x86 / x64 / ARM64）。
- 版本不低于运行该软件所需的工具集版本。
- 元数据填写到 `manifests/installer-manifest.json`，包括文件名、架构、版本、来源 URL 和 SHA-256。

不要从 Windows 系统目录复制单个系统 DLL 放到这里；系统 DLL 属于操作系统组件，损坏后通过 SFC、DISM 和 Windows Update 修复。
