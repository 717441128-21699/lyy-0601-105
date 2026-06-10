from typing import List, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QListWidget,
    QListWidgetItem, QGroupBox, QLineEdit, QTextEdit, QMessageBox, QComboBox,
    QCheckBox, QSpinBox, QInputDialog, QSplitter, QFrame
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from core.models import HistoryRecord, RulePreset, Tag


class HistoryPanel(QWidget):
    preset_applied = Signal(object)
    preset_saved = Signal(object)
    record_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._records: List[HistoryRecord] = []
        self._presets: List[RulePreset] = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("历史记录与规则")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        splitter = QSplitter(Qt.Vertical)

        preset_group = QGroupBox("📋 整理规则预设 (可复用)")
        preset_layout = QVBoxLayout(preset_group)

        self._presets_list = QListWidget()
        self._presets_list.itemClicked.connect(self._on_preset_clicked)
        preset_layout.addWidget(self._presets_list)

        apply_layout = QHBoxLayout()
        self._apply_preset_btn = QPushButton("应用选中规则")
        self._apply_preset_btn.setStyleSheet("background: #3498db; color: white; padding: 6px;")
        self._apply_preset_btn.clicked.connect(self._on_apply_preset)
        apply_layout.addWidget(self._apply_preset_btn)

        self._delete_preset_btn = QPushButton("删除")
        self._delete_preset_btn.clicked.connect(self._on_delete_preset)
        apply_layout.addWidget(self._delete_preset_btn)
        preset_layout.addLayout(apply_layout)

        save_layout = QHBoxLayout()
        save_layout.addWidget(QLabel("保存当前设置为规则:"))
        self._preset_name_edit = QLineEdit()
        self._preset_name_edit.setPlaceholderText("规则名称...")
        save_layout.addWidget(self._preset_name_edit, 1)
        preset_layout.addLayout(save_layout)

        self._save_preset_btn = QPushButton("💾 保存规则")
        self._save_preset_btn.setStyleSheet("background: #27ae60; color: white; padding: 6px;")
        self._save_preset_btn.clicked.connect(self._on_save_preset)
        preset_layout.addWidget(self._save_preset_btn)

        splitter.addWidget(preset_group)

        history_group = QGroupBox("🕐 操作历史")
        history_layout = QVBoxLayout(history_group)

        self._history_list = QListWidget()
        self._history_list.itemClicked.connect(self._on_record_clicked)
        history_layout.addWidget(self._history_list)

        detail_layout = QVBoxLayout()
        detail_layout.addWidget(QLabel("详情:"))
        self._detail_text = QTextEdit()
        self._detail_text.setReadOnly(True)
        self._detail_text.setMaximumHeight(100)
        detail_layout.addWidget(self._detail_text)
        history_layout.addLayout(detail_layout)

        clear_layout = QHBoxLayout()
        clear_layout.addStretch()
        self._clear_btn = QPushButton("清除历史")
        self._clear_btn.clicked.connect(self._on_clear_history)
        clear_layout.addWidget(self._clear_btn)
        history_layout.addLayout(clear_layout)

        splitter.addWidget(history_group)
        splitter.setSizes([250, 300])

        layout.addWidget(splitter, 1)

    def set_records(self, records: List[HistoryRecord]):
        self._records = records
        self._rebuild_history()

    def set_presets(self, presets: List[RulePreset]):
        self._presets = presets
        self._rebuild_presets()

    def add_record(self, record: HistoryRecord):
        self._records.insert(0, record)
        self._rebuild_history()

    def _rebuild_history(self):
        self._history_list.clear()
        for record in self._records:
            item = QListWidgetItem()
            time_str = record.timestamp.strftime('%H:%M:%S')
            item.setText(f"[{time_str}] {record.action} - {record.description} ({record.photo_count}张)")
            item.setData(Qt.UserRole, record.id)
            if not record.can_undo:
                item.setForeground(QColor('#999'))
            self._history_list.addItem(item)

    def _rebuild_presets(self):
        self._presets_list.clear()
        for preset in self._presets:
            item = QListWidgetItem()
            used = f" (已用{preset.used_count}次)" if preset.used_count > 0 else ""
            text = f"📌 {preset.name}{used}"
            if preset.description:
                text += f"\n   {preset.description}"
            item.setText(text)
            item.setData(Qt.UserRole, preset.id)
            self._presets_list.addItem(item)

    def _on_preset_clicked(self, item: QListWidgetItem):
        pass

    def _on_record_clicked(self, item: QListWidgetItem):
        record_id = item.data(Qt.UserRole)
        record = next((r for r in self._records if r.id == record_id), None)
        if record:
            self._show_record_detail(record)
            self.record_clicked.emit(record)

    def _show_record_detail(self, record: HistoryRecord):
        lines = [
            f"操作: {record.action}",
            f"描述: {record.description}",
            f"照片数: {record.photo_count}",
            f"时间: {record.timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
            f"可撤销: {'是' if record.can_undo else '否'}"
        ]
        if record.details:
            lines.append("")
            lines.append("详细信息:")
            for k, v in record.details.items():
                lines.append(f"  {k}: {v}")
        self._detail_text.setPlainText("\n".join(lines))

    def _on_apply_preset(self):
        item = self._presets_list.currentItem()
        if not item:
            QMessageBox.warning(self, "提示", "请先选择一个规则")
            return
        preset_id = item.data(Qt.UserRole)
        preset = self._find_preset(preset_id)
        if preset:
            self.preset_applied.emit(preset)

    def _on_save_preset(self):
        name = self._preset_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入规则名称")
            return
        self._preset_name_edit.clear()
        preset = RulePreset(name=name)
        self.preset_saved.emit(preset)

    def _on_delete_preset(self):
        item = self._presets_list.currentItem()
        if not item:
            QMessageBox.warning(self, "提示", "请先选择一个规则")
            return
        reply = QMessageBox.question(self, "确认", "确定删除此规则？", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            preset_id = item.data(Qt.UserRole)
            self._presets = [p for p in self._presets if p.id != preset_id]
            self._rebuild_presets()

    def _on_clear_history(self):
        reply = QMessageBox.question(self, "确认", "确定清除所有历史记录？", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self._records = []
            self._rebuild_history()

    def _find_preset(self, preset_id: str) -> Optional[RulePreset]:
        for p in self._presets:
            if p.id == preset_id:
                return p
        return None

    def get_new_preset_name(self) -> str:
        return self._preset_name_edit.text().strip()
