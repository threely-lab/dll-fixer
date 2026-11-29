# DLL Fixer

Windows DLL 检测与修复工具，带桌面 UI。源码可作为 GitHub 开源项目公开查看。

## 它能做什么

- 扫描 `C:\Windows\System32` 和 `C:\Windows\SysWOW64` 下的 DLL 镜像。
- 扫描用户添加的游戏 / 软件安装目录，检查自带 DLL。
- 识别明显损坏的 DLL：空文件、体积过小、缺少 PE `MZ` 头。
- 识别常见 VC++、DirectX、.NET 运行库缺失情况。
- 运行库修复使用本地缓存的官方 Redistributable / Runtime 安装包；安装包在启动前校验版本、架构和签名。
- 提供系统文件修复入口：`sfc /scannow`；必要时再运行 DISM。
- 导出 Markdown 或 HTML 检测报告。

## 修复边界（重要）

### 可以由工具调用官方安装包修复的内容

VC++ Redistributable、DirectX End-User Runtime、.NET Runtime 这类运行库，可以把微软官方安装包放在本地 `resources/` 缓存目录。检测到缺失后，工具校验安装包元数据、架构和签名，再调用官方安装程序完成修复。

单个 VC++ DLL 是否能随工具分发，受 Microsoft REDIST 清单和软件许可条款约束；不要直接从 Windows 系统目录复制一批 DLL 放进仓库。

### 不能由工具内置 DLL 覆盖的内容

Windows 系统 DLL 属于操作系统组件。第三方工具不应复制自带 DLL 覆盖系统目录；系统文件损坏只能通过 SFC、DISM 和 Windows Update 修复。

### 应用目录 DLL

软件安装目录自带的 DLL 异常时，优先重装或修复对应软件，不建议手动替换网上下载的文件。

## 目录结构

```text
dll-fixer/
├── src/
│   ├── main.py          # PySide6 桌面 UI
│   └── dll_scanner.py   # DLL 扫描、问题分类、修复建议
├── resources/           # 官方离线安装包缓存（需单独校验后放入）
│   ├── vc-redist/
│   ├── directx/
│   └── dotnet-runtime/
├── requirements.txt
├── scripts/
│   ├── run.bat
│   └── package.bat
└── README.md
```

## 运行环境

- Windows 10 / Windows 11
- Python 3.10+
- 依赖：`PySide6`

安装依赖：

```powershell
python -m pip install -r requirements.txt
```

启动：

```powershell
python src\main.py
```

## 打包成单文件 EXE（可选）

在 Windows 上安装 PyInstaller：

```powershell
python -m pip install pyinstaller
pyinstaller --noconfirm --windowed --name DLLFixer src\main.py
```

生成的程序在 `dist\DLLFixer` 目录。打包时如果包含 `resources/` 目录，需要在 PyInstaller 配置中带上资源文件。

## 修复命令说明

### SFC

```powershell
sfc /scannow
```

### DISM（SFC 无法修复时使用）

```powershell
DISM /Online /Cleanup-Image /RestoreHealth
```

这两个命令建议在管理员权限终端中运行。

## 架构提示

- `System32` 存放 64 位系统库。
- `SysWOW64` 存放 32 位系统库。
- 目录名称容易误导：`SysWOW64` 不是 64 位目录。

## 开源发布注意事项

- License：当前为 MIT；第三方官方安装包和运行库文件需要单独遵守对应许可条款。
- 仓库描述：`Windows DLL health checker; official runtime installer repair and SFC/DISM guidance.`
- 提交前在 Windows 实机跑一次扫描、官方安装包修复入口、SFC 入口和报告导出。
- Linux 环境只能做代码自检和 UI 结构预览，不能真实扫描 Windows 系统目录。
