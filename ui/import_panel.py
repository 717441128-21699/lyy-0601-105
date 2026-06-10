import os
from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QFileDialog, QCheckBox, QProgressBar, QFrame, QGroupBox, QTextEdit
)
from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QPixmap

from core.models import Task, TaskType
from core.photo_utils import PhotoUtils


class ImportPanel(QWidget):
    import_requested = Signal(dict)
    directory_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("导入照片")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        drop_group = QGroupBox("拖放文件夹到此处")
        drop_layout = QVBoxLayout(drop_group)
        self._drop_area = DropArea()
        self._drop_area.files_dropped.connect(self._on_files_dropped)
        drop_layout.addWidget(self._drop_area)
        layout.addWidget(drop_group)

        options_group = QGroupBox("导入选项")
        options_layout = QVBoxLayout(options_group)

        self._recursive_check = QCheckBox("包含子文件夹")
        self._recursive_check.setChecked(True)
        options_layout.addWidget(self._recursive_check)

        path_layout = QHBoxLayout()
        path_label = QLabel("选择文件夹:")
        self._path_edit = QLineEdit()
        self._path_edit.setPlaceholderText("或点击右侧按钮选择文件夹...")
        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(self._browse_directory)
        path_layout.addWidget(path_label)
        path_layout.addWidget(self._path_edit, 1)
        path_layout.addWidget(browse_btn)
        options_layout.addLayout(path_layout)

        self._generate_thumbs_check = QCheckBox("生成缩略图缓存 (推荐)")
        self._generate_thumbs_check.setChecked(True)
        options_layout.addWidget(self._generate_thumbs_check)

        layout.addWidget(options_group)

        action_layout = QHBoxLayout()
        action_layout.addStretch()
        self._import_btn = QPushButton("开始导入")
        self._import_btn.setMinimumWidth(150)
        self._import_btn.setStyleSheet("background: #3498db; color: white; padding: 8px 16px;")
        self._import_btn.clicked.connect(self._on_import_clicked)
        action_layout.addWidget(self._import_btn)
        layout.addLayout(action_layout)

        layout.addStretch()

    def _browse_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "选择照片文件夹", "")
        if directory:
            self._path_edit.setText(directory)
            self.directory_selected.emit(directory)

    def _on_files_dropped(self, paths: list):
        if paths:
            self._path_edit.setText(paths[0])
            self.directory_selected.emit(paths[0])

    def _on_import_clicked(self):
        directory = self._path_edit.text().strip()
        if not directory or not os.path.isdir(directory):
            return

        params = {
            'directory': directory,
            'recursive': self._recursive_check.isChecked(),
            'generate_thumbnails': self._generate_thumbs_check.isChecked()
        }
        self.import_requested.emit(params)


class DropArea(QFrame):
    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumHeight(150)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet("""
            QFrame {
                border: 2px dashed #bbb;
                border-radius: 8px;
                background: #fafafa;
            }
            QFrame:hover {
                border-color: #3498db;
                background: #f0f8ff;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        icon_label = QLabel("📁")
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setStyleSheet("font-size: 48px;")
        layout.addWidget(icon_label)

        text = QLabel("拖放文件夹到此处\n或点击上方浏览按钮选择")
        text.setAlignment(Qt.AlignCenter)
        text.setStyleSheet("color: #666; font-size: 14px;")
        layout.addWidget(text)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet("""
                QFrame {
                    border: 2px dashed #3498db;
                    border-radius: 8px;
                    background: #e8f4fc;
                }
            """)

    def dragLeaveEvent(self, event):
        self.setStyleSheet("""
            QFrame {
                border: 2px dashed #bbb;
                border-radius: 8px;
                background: #fafafa;
            }
            QFrame:hover {
                border-color: #3498db;
                background: #f0f8ff;
            }
        """)

    def dropEvent(self, event: QDropEvent):
        paths = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path:
                paths.append(path)
        if paths:
            self.files_dropped.emit(paths)
        self.dragLeaveEvent(event)
