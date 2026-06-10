import os
from typing import List, Dict
from datetime import datetime

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QComboBox,
    QCheckBox, QGroupBox, QListWidget, QListWidgetItem, QSlider, QSpinBox,
    QDateEdit, QFrame
)
from PySide6.QtCore import Qt, Signal, QDate

from core.models import Photo, PhotoStatus
from core.photo_utils import PhotoUtils


class FilterPanel(QWidget):
    filter_changed = Signal(list)
    group_changed = Signal(str)
    mark_status = Signal(list, object)
    detect_duplicates_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._photos: Dict[str, Photo] = {}
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("筛选与分组")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        status_group = QGroupBox("按状态筛选")
        status_layout = QVBoxLayout(status_group)

        self._status_all = QCheckBox("显示全部")
        self._status_all.setChecked(True)
        self._status_all.stateChanged.connect(self._on_filter_changed)
        status_layout.addWidget(self._status_all)

        self._status_keep = QCheckBox("保留 (绿色)")
        self._status_keep.stateChanged.connect(self._on_filter_changed)
        status_layout.addWidget(self._status_keep)

        self._status_reject = QCheckBox("淘汰 (红色)")
        self._status_reject.stateChanged.connect(self._on_filter_changed)
        status_layout.addWidget(self._status_reject)

        self._status_undecided = QCheckBox("未决定")
        self._status_undecided.setChecked(True)
        self._status_undecided.stateChanged.connect(self._on_filter_changed)
        status_layout.addWidget(self._status_undecided)

        layout.addWidget(status_group)

        group_box = QGroupBox("分组方式")
        group_layout = QVBoxLayout(group_box)

        self._group_combo = QComboBox()
        self._group_combo.addItems(["不分组", "按拍摄时间", "按尺寸", "按状态"])
        self._group_combo.currentTextChanged.connect(self._on_group_changed)
        group_layout.addWidget(self._group_combo)

        layout.addWidget(group_box)

        size_group = QGroupBox("按尺寸筛选")
        size_layout = QVBoxLayout(size_group)

        size_filter_layout = QHBoxLayout()
        size_filter_layout.addWidget(QLabel("最小宽度:"))
        self._min_width = QSpinBox()
        self._min_width.setRange(0, 10000)
        self._min_width.setValue(0)
        self._min_width.setSuffix(" px")
        size_filter_layout.addWidget(self._min_width)
        size_layout.addLayout(size_filter_layout)

        size_filter_layout2 = QHBoxLayout()
        size_filter_layout2.addWidget(QLabel("最小高度:"))
        self._min_height = QSpinBox()
        self._min_height.setRange(0, 10000)
        self._min_height.setValue(0)
        self._min_height.setSuffix(" px")
        size_filter_layout2.addWidget(self._min_height)
        size_layout.addLayout(size_filter_layout2)

        self._apply_size_btn = QPushButton("应用尺寸筛选")
        self._apply_size_btn.clicked.connect(self._on_filter_changed)
        size_layout.addWidget(self._apply_size_btn)

        layout.addWidget(size_group)

        date_group = QGroupBox("按日期筛选")
        date_layout = QVBoxLayout(date_group)

        date_from_layout = QHBoxLayout()
        date_from_layout.addWidget(QLabel("从:"))
        self._date_from = QDateEdit()
        self._date_from.setCalendarPopup(True)
        self._date_from.setDate(QDate(2000, 1, 1))
        date_from_layout.addWidget(self._date_from)
        date_layout.addLayout(date_from_layout)

        date_to_layout = QHBoxLayout()
        date_to_layout.addWidget(QLabel("到:"))
        self._date_to = QDateEdit()
        self._date_to.setCalendarPopup(True)
        self._date_to.setDate(QDate.currentDate())
        date_to_layout.addWidget(self._date_to)
        date_layout.addLayout(date_to_layout)

        self._apply_date_btn = QPushButton("应用日期筛选")
        self._apply_date_btn.clicked.connect(self._on_filter_changed)
        date_layout.addWidget(self._apply_date_btn)

        layout.addWidget(date_group)

        quick_group = QGroupBox("快速操作")
        quick_layout = QVBoxLayout(quick_group)

        mark_layout = QHBoxLayout()
        self._mark_keep_btn = QPushButton("✓ 标记保留")
        self._mark_keep_btn.setStyleSheet("background: #27ae60; color: white; padding: 6px;")
        self._mark_keep_btn.clicked.connect(lambda: self._on_mark_status(PhotoStatus.KEEP))
        mark_layout.addWidget(self._mark_keep_btn)

        self._mark_reject_btn = QPushButton("✗ 标记淘汰")
        self._mark_reject_btn.setStyleSheet("background: #e74c3c; color: white; padding: 6px;")
        self._mark_reject_btn.clicked.connect(lambda: self._on_mark_status(PhotoStatus.REJECT))
        mark_layout.addWidget(self._mark_reject_btn)
        quick_layout.addLayout(mark_layout)

        self._detect_dup_btn = QPushButton("🔍 检测重复文件")
        self._detect_dup_btn.setStyleSheet("background: #f39c12; color: white; padding: 6px;")
        self._detect_dup_btn.clicked.connect(self.detect_duplicates_requested.emit)
        quick_layout.addWidget(self._detect_dup_btn)

        self._clear_filter_btn = QPushButton("重置筛选")
        self._clear_filter_btn.clicked.connect(self._clear_filters)
        quick_layout.addWidget(self._clear_filter_btn)

        layout.addWidget(quick_group)

        layout.addStretch()

    def set_photos(self, photos: Dict[str, Photo]):
        self._photos = photos

    def _on_filter_changed(self):
        filtered_ids = list(self._photos.keys())
        result = self._apply_filters(filtered_ids)
        self.filter_changed.emit(result)

    def _apply_filters(self, photo_ids: List[str]) -> List[str]:
        result = []
        for pid in photo_ids:
            photo = self._photos.get(pid)
            if not photo:
                continue

            if not self._status_all.isChecked():
                status_visible = False
                if photo.status == PhotoStatus.KEEP and self._status_keep.isChecked():
                    status_visible = True
                elif photo.status == PhotoStatus.REJECT and self._status_reject.isChecked():
                    status_visible = True
                elif photo.status == PhotoStatus.UNDECIDED and self._status_undecided.isChecked():
                    status_visible = True
                if not status_visible:
                    continue

            min_w = self._min_width.value()
            min_h = self._min_height.value()
            if min_w > 0 and photo.width < min_w:
                continue
            if min_h > 0 and photo.height < min_h:
                continue

            if photo.taken_at:
                date_from = self._date_from.date().toPython()
                date_to = self._date_to.date().toPython()
                taken_date = photo.taken_at.date()
                if taken_date < date_from or taken_date > date_to:
                    continue

            result.append(pid)
        return result

    def _on_group_changed(self, group_type: str):
        self.group_changed.emit(group_type)

    def _on_mark_status(self, status: PhotoStatus):
        self.mark_status.emit([], status)

    def _clear_filters(self):
        self._status_all.setChecked(True)
        self._status_keep.setChecked(False)
        self._status_reject.setChecked(False)
        self._status_undecided.setChecked(True)
        self._min_width.setValue(0)
        self._min_height.setValue(0)
        self._date_from.setDate(QDate(2000, 1, 1))
        self._date_to.setDate(QDate.currentDate())
        self._group_combo.setCurrentIndex(0)
        self._on_filter_changed()
