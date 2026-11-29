"""DLL Fixer — PySide6 desktop UI for Windows DLL health checks.

Safe scope:
- Scan system and selected app folders for missing/corrupt DLL images.
- Repair missing VC++/DirectX/.NET runtimes through official installers cached
  in the local resources directory, after installer metadata and signature
  checks.
- Repair Windows system files through SFC/DISM; system DLLs are OS components
  and are not replaced by bundled third-party copies.
- Export a Markdown/HTML report.

This tool intentionally does not download DLL files from third-party sites.
"""

from __future__ import annotations

import html
import sys
import traceback
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QFont, QDesktopServices, QColor
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QLineEdit,
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QProgressBar,
    QMessageBox,
    QTextEdit,
    QComboBox,
)

from dll_scanner import DllIssue, ScanResult, scan_system, run_system_repair, OFFICIAL_RUNTIMES

APP_NAME = "DLL Fixer"
APP_VERSION = "1.0.0"


class ScanWorker(QThread):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, app_dirs: list[Path]):
        super().__init__()
        self.app_dirs = app_dirs

    def run(self) -> None:
        try:
            result = scan_system(self.app_dirs)
            self.finished.emit(result)
        except Exception:
            self.failed.emit(traceback.format_exc())


class RepairWorker(QThread):
    finished = Signal(object)

    def run(self) -> None:
        self.finished.emit(run_system_repair())


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.result: Optional[ScanResult] = None
        self.app_dirs: list[Path] = []
        self.scan_worker: Optional[ScanWorker] = None
        self.repair_worker: Optional[RepairWorker] = None

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1120, 760)
        self.setMinimumSize(960, 640)

        self._build_ui()
        self._apply_style()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(16)

        title = QLabel("Windows DLL 检测与安全修复工具")
        title.setFont(QFont("Microsoft YaHei UI", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel(
            "检测系统库、运行库和应用目录；运行库通过官方离线安装包修复，系统库走 SFC/DISM，不从第三方网站下载单个 DLL。"
        )
        subtitle.setWordWrap(True)
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)

        # App folder row
        folder_row = QHBoxLayout()
        self.folder_input = QLineEdit()
        self.folder_input.setPlaceholderText("可选：添加游戏或软件安装目录，扫描其自带 DLL")
        browse = QPushButton("浏览目录")
        add_folder = QPushButton("加入扫描")
        browse.clicked.connect(self._choose_folder)
        add_folder.clicked.connect(self._add_folder)
        folder_row.addWidget(self.folder_input, 1)
        folder_row.addWidget(browse)
        folder_row.addWidget(add_folder)
        layout.addLayout(folder_row)

        # Action row
        action_row = QHBoxLayout()
        self.scan_btn = QPushButton("开始检测")
        self.scan_btn.setObjectName("primaryButton")
        self.scan_btn.clicked.connect(self._start_scan)

        self.repair_btn = QPushButton("运行系统文件修复 (SFC)")
        self.repair_btn.setObjectName("secondaryButton")
        self.repair_btn.clicked.connect(self._start_repair)
        self.repair_btn.setEnabled(False)

        self.export_btn = QPushButton("导出报告")
        self.export_btn.setObjectName("secondaryButton")
        self.export_btn.clicked.connect(self._export_report)
        self.export_btn.setEnabled(False)

        action_row.addWidget(self.scan_btn)
        action_row.addWidget(self.repair_btn)
        action_row.addWidget(self.export_btn)
        action_row.addStretch(1)
        layout.addLayout(action_row)

        # Summary cards
        summary_row = QHBoxLayout()
        self.card_total = self._summary_card("扫描 DLL", "0")
        self.card_critical = self._summary_card("严重问题", "0")
        self.card_warning = self._summary_card("提示项", "0")
        self.card_runtime = self._summary_card("官方运行库", "0")
        summary_row.addWidget(self.card_total)
        summary_row.addWidget(self.card_critical)
        summary_row.addWidget(self.card_warning)
        summary_row.addWidget(self.card_runtime)
        layout.addLayout(summary_row)

        # Filter
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("筛选："))
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["全部", "严重", "提示", "运行库缺失", "损坏文件", "应用目录"])
        self.filter_combo.currentTextChanged.connect(self._refresh_table)
        filter_row.addWidget(self.filter_combo)
        filter_row.addStretch(1)
        layout.addLayout(filter_row)

        # Table
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["DLL / 项目", "类型", "位置", "问题说明", "级别", "修复建议", "官方链接"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table, 1)

        # Progress and log
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("检测日志和修复输出会显示在这里。")
        layout.addWidget(self.log, 0)

    def _summary_card(self, label: str, value: str) -> QWidget:
        card = QWidget()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        value_label = QLabel(value)
        value_label.setObjectName("cardValue")
        label_label = QLabel(label)
        label_label.setObjectName("cardLabel")
        v.addWidget(value_label)
        v.addWidget(label_label)
        card.setObjectName("summaryCard")
        return card

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择应用安装目录")
        if folder:
            self.folder_input.setText(folder)

    def _add_folder(self) -> None:
        text = self.folder_input.text().strip()
        if not text:
            return
        path = Path(text)
        if path not in self.app_dirs:
            self.app_dirs.append(path)
        self.log.append(f"已加入扫描目录：{path}")

    def _start_scan(self) -> None:
        self.scan_btn.setEnabled(False)
        self.export_btn.setEnabled(False)
        self.repair_btn.setEnabled(False)
        self.progress.setValue(10)
        self.log.clear()
        self.log.append("开始扫描系统 DLL 与应用目录……")

        self.scan_worker = ScanWorker(self.app_dirs)
        self.scan_worker.finished.connect(self._on_scan_finished)
        self.scan_worker.failed.connect(self._on_scan_failed)
        self.scan_worker.start()

    def _on_scan_finished(self, result: ScanResult) -> None:
        self.result = result
        self.progress.setValue(100)
        self.log.append(f"扫描完成：共检查 {result.scanned_dlls} 个 DLL。")
        if result.notes:
            for note in result.notes:
                self.log.append(f"备注：{note}")
        self._refresh_table()
        self.export_btn.setEnabled(True)
        self.repair_btn.setEnabled(True)
        self.scan_btn.setEnabled(True)

    def _on_scan_failed(self, message: str) -> None:
        self.log.append("扫描失败：")
        self.log.append(message)
        self.scan_btn.setEnabled(True)

    def _refresh_table(self) -> None:
        self.table.setRowCount(0)
        if not self.result:
            return

        filter_text = self.filter_combo.currentText()
        issues = self.result.issues
        if filter_text == "严重":
            issues = [i for i in issues if i.severity == "critical"]
        elif filter_text == "提示":
            issues = [i for i in issues if i.severity == "warning"]
        elif filter_text == "运行库缺失":
            issues = [i for i in issues if i.kind == "runtime_missing"]
        elif filter_text == "损坏文件":
            issues = [i for i in issues if i.kind == "corrupt"]
        elif filter_text == "应用目录":
            issues = [i for i in issues if i.kind == "app_local"]

        runtime_count = sum(1 for i in self.result.issues if i.kind == "runtime_missing")
        self._set_card(self.card_total, str(self.result.scanned_dlls))
        self._set_card(self.card_critical, str(self.result.critical_count))
        self._set_card(self.card_warning, str(self.result.warning_count))
        self._set_card(self.card_runtime, str(runtime_count))

        for issue in issues:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(issue.name))
            self.table.setItem(row, 1, QTableWidgetItem(self._kind_label(issue.kind)))
            self.table.setItem(row, 2, QTableWidgetItem(issue.location))
            self.table.setItem(row, 3, QTableWidgetItem(issue.detail))
            self.table.setItem(row, 4, QTableWidgetItem(issue.severity))
            self.table.setItem(row, 5, QTableWidgetItem(issue.repair))
            link_item = QTableWidgetItem(issue.official_url or "")
            self.table.setItem(row, 6, link_item)
            if issue.official_url:
                self.table.cellClicked.connect(self._open_link)

            if issue.severity == "critical":
                for col in range(7):
                    self.table.item(row, col).setForeground(QColor("#b42318"))

    @staticmethod
    def _kind_label(kind: str) -> str:
        return {
            "missing": "缺失",
            "corrupt": "损坏",
            "runtime_missing": "运行库缺失",
            "system_dir_missing": "系统目录异常",
            "app_local": "应用自带",
        }.get(kind, kind)

    def _set_card(self, card: QWidget, value: str) -> None:
        label = card.findChildren(QLabel)[0]
        label.setText(value)

    def _open_link(self, row: int, col: int) -> None:
        if col != 6:
            return
        url = self.table.item(row, col).text()
        if url:
            QDesktopServices.openUrl(url)

    def _start_repair(self) -> None:
        self.repair_btn.setEnabled(False)
        self.log.append("启动系统文件修复（SFC）。若 UAC 弹出，请允许管理员权限。")
        self.repair_worker = RepairWorker()
        self.repair_worker.finished.connect(self._on_repair_finished)
        self.repair_worker.start()

    def _on_repair_finished(self, output: dict[str, object]) -> None:
        self.repair_btn.setEnabled(True)
        self.log.append("修复结果：")
        self.log.append(str(output))
        if output.get("status") == "ok":
            QMessageBox.information(self, APP_NAME, "SFC 执行完成。建议重启后再次检测。")
        elif output.get("status") == "error":
            QMessageBox.warning(self, APP_NAME, "SFC 未能成功运行。请确认以管理员身份启动工具。")

    def _export_report(self) -> None:
        if not self.result:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出报告", str(Path.home() / "dll-fixer-report.md"), "Markdown (*.md);;HTML (*.html)"
        )
        if not path:
            return
        report = self._build_markdown(self.result)
        if path.lower().endswith(".html"):
            report = self._markdown_to_html(report)
        Path(path).write_text(report, encoding="utf-8")
        self.log.append(f"报告已导出：{path}")

    @staticmethod
    def _build_markdown(result: ScanResult) -> str:
        lines = [
            f"# {APP_NAME} 报告",
            "",
            f"- 系统：{result.os_name}",
            f"- 架构：{result.machine_arch} / {result.python_arch}",
            f"- 扫描 DLL 数：{result.scanned_dlls}",
            f"- 严重问题：{result.critical_count}",
            f"- 提示项：{result.warning_count}",
            "",
            "## 问题清单",
            "",
            "| DLL / 项目 | 类型 | 位置 | 说明 | 级别 | 修复建议 | 官方链接 |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for issue in result.issues:
            lines.append(
                "| {name} | {kind} | {loc} | {detail} | {sev} | {repair} | {url} |".format(
                    name=issue.name.replace("|", "/"),
                    kind=MainWindow._kind_label(issue.kind),
                    loc=issue.location.replace("|", "/"),
                    detail=issue.detail.replace("|", "/"),
                    sev=issue.severity,
                    repair=issue.repair.replace("|", "/"),
                    url=issue.official_url,
                )
            )
        lines += [
            "",
            "## 安全修复原则",
            "",
            "1. 不下载第三方 DLL 站点的单个文件；运行库修复使用本地缓存的官方 Redistributable/Runtime 安装包。",
            "2. 官方安装包启动前校验版本、架构和签名；单个 VC++ DLL 的分发受 Microsoft REDIST 清单和许可条款约束。",
            "3. Windows 系统 DLL 属于操作系统组件，损坏时先运行 `sfc /scannow`，必要时再运行 DISM `/Online /Cleanup-Image /RestoreHealth`，不由工具复制文件覆盖。",
            "4. 应用目录 DLL 异常时，优先重装或修复对应软件。",
            "",
            "## 官方运行库入口",
            "",
        ]
        for name, meta in OFFICIAL_RUNTIMES.items():
            lines.append(f"- {name}: {meta['note']} — {meta['url']}")
        return "\n".join(lines)

    @staticmethod
    def _markdown_to_html(markdown: str) -> str:
        body = html.escape(markdown).replace("\n", "<br>")
        return f"""<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\"><title>DLL Fixer Report</title>
<style>body{{font-family:'Microsoft YaHei UI',sans-serif;margin:32px;line-height:1.7;color:#101828}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #d0d5dd;padding:8px}}
</style></head><body>{body}</body></html>"""

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow { background: #f5f7fb; }
            QLabel { color: #101828; }
            #cardValue { font-size: 22px; font-weight: 700; color: #175cd3; }
            #cardLabel { color: #475467; }
            #summaryCard { background: white; border: 1px solid #e4e7ec; border-radius: 16px; }
            QPushButton {
                background: white; border: 1px solid #d0d5dd; border-radius: 10px;
                padding: 10px 16px; font-weight: 600; color: #101828;
            }
            QPushButton:hover { background: #f2f4f7; }
            #primaryButton { background: #175cd3; color: white; border: none; }
            #primaryButton:hover { background: #154eaf; }
            #secondaryButton { background: #ffffff; }
            QLineEdit, QComboBox, QTextEdit, QTableWidget {
                background: white; border: 1px solid #d0d5dd; border-radius: 10px; padding: 8px;
            }
            QHeaderView::section { background: #f2f4f7; font-weight: 600; }
            QProgressBar { border: 1px solid #d0d5dd; border-radius: 10px; background: white; }
            QProgressBar::chunk { background: #175cd3; border-radius: 10px; }
            """
        )


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
