from typing import List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QGroupBox, QListWidget, QListWidgetItem, QColorDialog, QInputDialog,
    QMessageBox, QFrame
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from core.models import Tag, Photo


class TagPanel(QWidget):
    tags_updated = Signal()
    add_tag_requested = Signal(object, list)
    remove_tag_requested = Signal(object, list)

    TAG_COLORS = [
        '#3498db', '#e74c3c', '#27ae60', '#f39c12', '#9b59b6',
        '#1abc9c', '#e67e22', '#34495e', '#e91e63', '#00bcd4'
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tags: List[Tag] = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("标签管理")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        create_group = QGroupBox("创建新标签")
        create_layout = QVBoxLayout(create_group)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("标签名:"))
        self._tag_name_edit = QLineEdit()
        self._tag_name_edit.setPlaceholderText("输入标签名称...")
        name_layout.addWidget(self._tag_name_edit, 1)
        create_layout.addLayout(name_layout)

        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("颜色:"))
        self._color_label = QLabel()
        self._color_label.setFixedSize(30, 20)
        self._color_label.setStyleSheet(f"background: {self.TAG_COLORS[0]}; border: 1px solid #ccc;")
        self._current_color = self.TAG_COLORS[0]
        color_layout.addWidget(self._color_label)

        self._color_btn = QPushButton("选择颜色")
        self._color_btn.clicked.connect(self._choose_color)
        color_layout.addWidget(self._color_btn)
        color_layout.addStretch()
        create_layout.addLayout(color_layout)

        color_palette_layout = QHBoxLayout()
        for i, color in enumerate(self.TAG_COLORS[:10]):
            btn = QPushButton()
            btn.setFixedSize(24, 24)
            btn.setStyleSheet(f"background: {color}; border: none; border-radius: 12px;")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, c=color: self._set_color(c))
            color_palette_layout.addWidget(btn)
        color_palette_layout.addStretch()
        create_layout.addLayout(color_palette_layout)

        self._create_btn = QPushButton("创建标签")
        self._create_btn.setStyleSheet("background: #3498db; color: white; padding: 6px;")
        self._create_btn.clicked.connect(self._on_create_tag)
        create_layout.addWidget(self._create_btn)

        layout.addWidget(create_group)

        tags_group = QGroupBox("所有标签")
        tags_layout = QVBoxLayout(tags_group)
        self._tags_list = QListWidget()
        self._tags_list.itemClicked.connect(self._on_tag_clicked)
        tags_layout.addWidget(self._tags_list)

        tag_actions = QHBoxLayout()
        self._delete_tag_btn = QPushButton("删除选中标签")
        self._delete_tag_btn.clicked.connect(self._on_delete_tag)
        tag_actions.addWidget(self._delete_tag_btn)
        tags_layout.addLayout(tag_actions)

        layout.addWidget(tags_group)

        apply_group = QGroupBox("批量操作")
        apply_layout = QVBoxLayout(apply_group)

        self._add_btn = QPushButton("➕ 添加标签到选中照片")
        self._add_btn.setStyleSheet("background: #27ae60; color: white; padding: 8px;")
        self._add_btn.clicked.connect(self._on_add_tag)
        apply_layout.addWidget(self._add_btn)

        self._remove_btn = QPushButton("➖ 从选中照片移除标签")
        self._remove_btn.setStyleSheet("background: #e74c3c; color: white; padding: 8px;")
        self._remove_btn.clicked.connect(self._on_remove_tag)
        apply_layout.addWidget(self._remove_btn)

        layout.addWidget(apply_group)

        layout.addStretch()

    def _choose_color(self):
        color = QColorDialog.getColor(QColor(self._current_color), self, "选择标签颜色")
        if color.isValid():
            self._set_color(color.name())

    def _set_color(self, color: str):
        self._current_color = color
        self._color_label.setStyleSheet(f"background: {color}; border: 1px solid #ccc;")

    def _on_create_tag(self):
        name = self._tag_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入标签名称")
            return
        self._tag_name_edit.clear()
        self.tags_updated.emit()
        QMessageBox.information(self, "成功", f"标签 '{name}' 已创建")

    def get_new_tag_data(self) -> tuple:
        return self._tag_name_edit.text().strip(), self._current_color

    def _on_tag_clicked(self, item: QListWidgetItem):
        pass

    def _on_delete_tag(self):
        item = self._tags_list.currentItem()
        if not item:
            QMessageBox.warning(self, "提示", "请先选择一个标签")
            return
        tag_id = item.data(Qt.UserRole)
        if tag_id:
            reply = QMessageBox.question(self, "确认", "确定要删除此标签吗？",
                                         QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                self.tags_updated.emit()

    def _on_add_tag(self):
        item = self._tags_list.currentItem()
        if not item:
            QMessageBox.warning(self, "提示", "请先选择一个标签")
            return
        tag_id = item.data(Qt.UserRole)
        tag = self._find_tag(tag_id)
        if tag:
            self.add_tag_requested.emit(tag, [])

    def _on_remove_tag(self):
        item = self._tags_list.currentItem()
        if not item:
            QMessageBox.warning(self, "提示", "请先选择一个标签")
            return
        tag_id = item.data(Qt.UserRole)
        tag = self._find_tag(tag_id)
        if tag:
            self.remove_tag_requested.emit(tag, [])

    def _find_tag(self, tag_id: str):
        for t in self._tags:
            if t.id == tag_id:
                return t
        return None

    def set_tags(self, tags: List[Tag]):
        self._tags = tags
        self._tags_list.clear()
        for tag in tags:
            item = QListWidgetItem(f"  {tag.name}")
            item.setData(Qt.UserRole, tag.id)
            item.setForeground(QColor(tag.color))
            item.setFont(item.font())
            self._tags_list.addItem(item)

    def get_selected_tag(self):
        item = self._tags_list.currentItem()
        if item:
            tag_id = item.data(Qt.UserRole)
            return self._find_tag(tag_id)
        return None
