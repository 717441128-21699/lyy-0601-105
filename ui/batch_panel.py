import os
from typing import List, Dict

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QGroupBox, QCheckBox, QComboBox, QSpinBox, QFileDialog, QMessageBox,
    QSlider, QProgressBar
)
from PySide6.QtCore import Qt, Signal

from core.models import Photo, PhotoStatus, Task, TaskType


class BatchPanel(QWidget):
    batch_requested = Signal(str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._photos: Dict[str, Photo] = {}
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("批量处理")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        move_group = QGroupBox("移动/复制文件")
        move_layout = QVBoxLayout(move_group)

        target_layout = QHBoxLayout()
        target_layout.addWidget(QLabel("目标目录:"))
        self._target_dir = QLineEdit()
        self._target_dir.setPlaceholderText("选择目标文件夹...")
        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(self._browse_target)
        target_layout.addWidget(self._target_dir, 1)
        target_layout.addWidget(browse_btn)
        move_layout.addLayout(target_layout)

        self._keep_only_move = QCheckBox("仅处理标记为'保留'的照片")
        self._keep_only_move.setChecked(True)
        move_layout.addWidget(self._keep_only_move)

        move_btn_layout = QHBoxLayout()
        self._move_btn = QPushButton("📦 移动到目标目录")
        self._move_btn.setStyleSheet("background: #3498db; color: white; padding: 8px;")
        self._move_btn.clicked.connect(self._on_move)
        move_btn_layout.addWidget(self._move_btn)

        self._copy_btn = QPushButton("📋 复制到目标目录")
        self._copy_btn.setStyleSheet("background: #2ecc71; color: white; padding: 8px;")
        self._copy_btn.clicked.connect(self._on_copy)
        move_btn_layout.addWidget(self._copy_btn)
        move_layout.addLayout(move_btn_layout)

        layout.addWidget(move_group)

        compress_group = QGroupBox("压缩副本")
        compress_layout = QVBoxLayout(compress_group)

        out_layout = QHBoxLayout()
        out_layout.addWidget(QLabel("输出目录:"))
        self._compress_dir = QLineEdit()
        self._compress_dir.setPlaceholderText("选择压缩输出文件夹...")
        compress_browse = QPushButton("浏览...")
        compress_browse.clicked.connect(self._browse_compress)
        out_layout.addWidget(self._compress_dir, 1)
        out_layout.addWidget(compress_browse)
        compress_layout.addLayout(out_layout)

        quality_layout = QHBoxLayout()
        quality_layout.addWidget(QLabel("质量:"))
        self._quality_slider = QSlider(Qt.Horizontal)
        self._quality_slider.setRange(10, 100)
        self._quality_slider.setValue(85)
        self._quality_label = QLabel("85%")
        self._quality_slider.valueChanged.connect(lambda v: self._quality_label.setText(f"{v}%"))
        quality_layout.addWidget(self._quality_slider, 1)
        quality_layout.addWidget(self._quality_label)
        compress_layout.addLayout(quality_layout)

        size_layout = QHBoxLayout()
        size_layout.addWidget(QLabel("最大宽度 (0=原始):"))
        self._max_width = QSpinBox()
        self._max_width.setRange(0, 10000)
        self._max_width.setValue(0)
        self._max_width.setSuffix(" px")
        size_layout.addWidget(self._max_width)
        size_layout.addStretch()
        compress_layout.addLayout(size_layout)

        self._compress_btn = QPushButton("🗜️ 生成压缩副本")
        self._compress_btn.setStyleSheet("background: #9b59b6; color: white; padding: 8px;")
        self._compress_btn.clicked.connect(self._on_compress)
        compress_layout.addWidget(self._compress_btn)

        layout.addWidget(compress_group)

        manifest_group = QGroupBox("交付清单")
        manifest_layout = QVBoxLayout(manifest_group)

        manifest_path_layout = QHBoxLayout()
        manifest_path_layout.addWidget(QLabel("保存位置:"))
        self._manifest_path = QLineEdit()
        self._manifest_path.setPlaceholderText("选择清单保存位置...")
        manifest_browse = QPushButton("浏览...")
        manifest_browse.clicked.connect(self._browse_manifest)
        manifest_path_layout.addWidget(self._manifest_path, 1)
        manifest_path_layout.addWidget(manifest_browse)
        manifest_layout.addLayout(manifest_path_layout)

        self._keep_only_manifest = QCheckBox("仅包含'保留'的照片")
        self._keep_only_manifest.setChecked(True)
        manifest_layout.addWidget(self._keep_only_manifest)

        self._manifest_btn = QPushButton("📄 生成交付清单")
        self._manifest_btn.setStyleSheet("background: #f39c12; color: white; padding: 8px;")
        self._manifest_btn.clicked.connect(self._on_manifest)
        manifest_layout.addWidget(self._manifest_btn)

        layout.addWidget(manifest_group)

        delete_group = QGroupBox("清理")
        delete_layout = QVBoxLayout(delete_group)

        self._delete_btn = QPushButton("🗑️ 删除标记为'淘汰'的照片")
        self._delete_btn.setStyleSheet("background: #e74c3c; color: white; padding: 8px;")
        self._delete_btn.clicked.connect(self._on_delete)
        delete_layout.addWidget(self._delete_btn)

        layout.addWidget(delete_group)

        layout.addStretch()

    def set_photos(self, photos: Dict[str, Photo]):
        self._photos = photos

    def _browse_target(self):
        d = QFileDialog.getExistingDirectory(self, "选择目标目录", "")
        if d:
            self._target_dir.setText(d)

    def _browse_compress(self):
        d = QFileDialog.getExistingDirectory(self, "选择压缩输出目录", "")
        if d:
            self._compress_dir.setText(d)

    def _browse_manifest(self):
        path, _ = QFileDialog.getSaveFileName(self, "保存交付清单", "deliver_manifest.txt", "文本文件 (*.txt)")
        if path:
            self._manifest_path.setText(path)

    def _on_move(self):
        target = self._target_dir.text().strip()
        if not target:
            QMessageBox.warning(self, "提示", "请先选择目标目录")
            return
        params = {
            'target_directory': target,
            'keep_only': self._keep_only_move.isChecked()
        }
        self.batch_requested.emit('move', params)

    def _on_copy(self):
        target = self._target_dir.text().strip()
        if not target:
            QMessageBox.warning(self, "提示", "请先选择目标目录")
            return
        params = {
            'target_directory': target,
            'keep_only': self._keep_only_move.isChecked()
        }
        self.batch_requested.emit('copy', params)

    def _on_compress(self):
        target = self._compress_dir.text().strip()
        if not target:
            QMessageBox.warning(self, "提示", "请先选择压缩输出目录")
            return
        params = {
            'target_directory': target,
            'quality': self._quality_slider.value(),
            'max_width': self._max_width.value() if self._max_width.value() > 0 else None
        }
        self.batch_requested.emit('compress', params)

    def _on_manifest(self):
        path = self._manifest_path.text().strip()
        if not path:
            QMessageBox.warning(self, "提示", "请先选择清单保存位置")
            return
        params = {
            'output_path': path,
            'keep_only': self._keep_only_manifest.isChecked()
        }
        self.batch_requested.emit('manifest', params)

    def _on_delete(self):
        reply = QMessageBox.question(
            self, "确认删除",
            "确定要删除所有标记为'淘汰'的照片吗？\n（文件将移动到回收站）",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.batch_requested.emit('delete', {})
