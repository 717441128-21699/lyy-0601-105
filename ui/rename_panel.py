from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QGroupBox, QComboBox, QTextEdit, QSpinBox, QCheckBox
)
from PySide6.QtCore import Qt, Signal


class RenamePanel(QWidget):
    rename_requested = Signal(str)
    preview_requested = Signal(str, list)

    PATTERNS = [
        ("原始文件名", "{name}{ext}"),
        ("日期 + 原始名", "{date}_{name}{ext}"),
        ("日期时间", "{datetime}{ext}"),
        ("日期 + 序号", "{date}_{index}{ext}"),
        ("项目名 + 序号", "{name}_{index}{ext}"),
        ("序号", "{index}{ext}"),
        ("分辨率 + 原始名", "{resolution}_{name}{ext}"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("批量重命名")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        pattern_group = QGroupBox("命名模式")
        pattern_layout = QVBoxLayout(pattern_group)

        preset_layout = QHBoxLayout()
        preset_layout.addWidget(QLabel("预设模式:"))
        self._preset_combo = QComboBox()
        for name, _ in self.PATTERNS:
            self._preset_combo.addItem(name)
        self._preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        preset_layout.addWidget(self._preset_combo, 1)
        pattern_layout.addLayout(preset_layout)

        pattern_layout.addWidget(QLabel("自定义模式:"))
        self._pattern_edit = QLineEdit()
        self._pattern_edit.setPlaceholderText("{name} - 原始文件名, {date} - 日期, {index} - 序号...")
        self._pattern_edit.setText("{name}{ext}")
        pattern_layout.addWidget(self._pattern_edit)

        help_text = QLabel(
            "可用变量:\n"
            "  {name} - 原始文件名(不含扩展名)\n"
            "  {ext} - 扩展名\n"
            "  {date} - 拍摄日期 (YYYYMMDD)\n"
            "  {time} - 拍摄时间 (HHMMSS)\n"
            "  {datetime} - 日期+时间\n"
            "  {index} - 4位序号\n"
            "  {index2} - 2位序号\n"
            "  {width} / {height} - 宽/高\n"
            "  {resolution} - 分辨率 (WxH)"
        )
        help_text.setStyleSheet("color: #666; font-size: 11px; padding: 8px; background: #f5f5f5; border-radius: 4px;")
        pattern_layout.addWidget(help_text)

        layout.addWidget(pattern_group)

        options_group = QGroupBox("选项")
        options_layout = QVBoxLayout(options_group)

        start_layout = QHBoxLayout()
        start_layout.addWidget(QLabel("起始序号:"))
        self._start_index = QSpinBox()
        self._start_index.setRange(0, 99999)
        self._start_index.setValue(1)
        start_layout.addWidget(self._start_index)
        options_layout.addLayout(start_layout)

        self._keep_only_check = QCheckBox("仅重命名'保留'的照片")
        self._keep_only_check.setChecked(False)
        options_layout.addWidget(self._keep_only_check)

        layout.addWidget(options_group)

        preview_group = QGroupBox("预览 (前5个)")
        preview_layout = QVBoxLayout(preview_group)
        self._preview_text = QTextEdit()
        self._preview_text.setReadOnly(True)
        self._preview_text.setMaximumHeight(120)
        preview_layout.addWidget(self._preview_text)

        preview_btn_layout = QHBoxLayout()
        preview_btn = QPushButton("更新预览")
        preview_btn.clicked.connect(self._on_preview)
        preview_btn_layout.addStretch()
        preview_btn_layout.addWidget(preview_btn)
        preview_layout.addLayout(preview_btn_layout)

        layout.addWidget(preview_group)

        action_layout = QHBoxLayout()
        action_layout.addStretch()
        self._rename_btn = QPushButton("执行重命名")
        self._rename_btn.setMinimumWidth(150)
        self._rename_btn.setStyleSheet("background: #3498db; color: white; padding: 8px 16px;")
        self._rename_btn.clicked.connect(self._on_rename)
        action_layout.addWidget(self._rename_btn)
        layout.addLayout(action_layout)

        layout.addStretch()

    def _on_preset_changed(self, index: int):
        if 0 <= index < len(self.PATTERNS):
            self._pattern_edit.setText(self.PATTERNS[index][1])

    def get_pattern(self) -> str:
        return self._pattern_edit.text()

    def get_start_index(self) -> int:
        return self._start_index.value()

    def is_keep_only(self) -> bool:
        return self._keep_only_check.isChecked()

    def _on_preview(self):
        pattern = self._pattern_edit.text()
        self.preview_requested.emit(pattern, [])

    def _on_rename(self):
        pattern = self._pattern_edit.text()
        if pattern:
            self.rename_requested.emit(pattern)

    def set_preview(self, names: list):
        self._preview_text.clear()
        text = "\n".join(names)
        if len(names) > 5:
            text += f"\n... 共 {len(names)} 个文件"
        self._preview_text.setPlainText(text)
