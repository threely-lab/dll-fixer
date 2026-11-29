# DLL Fixer

Windows DLL 检测与安全修复工具，带桌面 UI。源码可作为 GitHub 开源项目公开查看。

## 它能做什么

- 扫描 `C:\Windows\System32` 和 `C:\Windows\SysWOW64` 下的 DLL 镜像。
- 扫描用户添加的游戏 / 软件安装目录，检查自带 DLL。
- 识别明显损坏的 DLL：空文件、体积过小、缺少 PE `MZ` 头。
- 识别常见 VC++、DirectX 运行库缺失情况，并给出官方安装入口。
- 提供系统文件修复入口：`sfc /scannow`；必要时再运行 DISM。
- 导出 Markdown 或 HTML 检测报告。

## 安全边界（重要）

本工具**不从第三方 DLL 网站下载单个 DLL 文件**。

原因：
- 第三方 DLL 站点文件可能被重新打包、缺少签名、版本混乱。
- 32 位和 64 位 DLL 放错目录会继续报错。
- 直接覆盖系统目录文件可能破坏系统稳定性。

正确修复方向：
1. 系统库损坏：先运行 `sfc /scannow`；SFC 无法修复时再运行 DISM。
2. VC++ / DirectX / .NET 缺失：安装官方 Redistributable / Runtime。
3. 应用目录 DLL 异常：重装或修复对应软件，不复制网上下载的 DLL。

## 目录结构

```text
dll-fixer/
├── src/
│   ├── main.py          # PySide6 桌面 UI
│   └── dll_scanner.py   # DLL 扫描、问题分类、修复建议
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

生成的程序在 `dist\DLLFixer` 目录。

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

## License

MIT License, see `LICENSE`.
