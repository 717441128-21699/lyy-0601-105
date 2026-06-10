import os
from typing import List, Set, Optional, Dict

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel, QFrame,
    QGridLayout, QSizePolicy, QMenu, QToolTip
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QBrush, QFont, QIcon, QAction

from core.models import Photo, PhotoStatus, Tag
from core.photo_utils import PhotoUtils


class PhotoThumbnail(QFrame):
    clicked = Signal(str)
    double_clicked = Signal(str)
    status_changed = Signal(str, object)
    right_clicked = Signal(str, QPoint)

    THUMB_SIZE = 140

    def __init__(self, photo: Photo, parent=None):
        super().__init__(parent)
        self.photo_id = photo.id
        self._photo = photo
        self._selected = False
        self.setFixedSize(self.THUMB_SIZE + 16, self.THUMB_SIZE + 48)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(self._get_style())
        self.setCursor(Qt.PointingHandCursor)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_right_click)

    def _get_style(self):
        if self._selected:
            border = "2px solid #3498db"
            bg = "#e8f4fc"
        else:
            border = "1px solid #ddd"
            bg = "#fff"
        return f"QFrame {{ border: {border}; border-radius: 6px; background: {bg}; }}"

    def set_photo(self, photo: Photo):
        self._photo = photo
        self.update()

    def set_selected(self, selected: bool):
        self._selected = selected
        self.setStyleSheet(self._get_style())
        self.update()

    def is_selected(self) -> bool:
        return self._selected

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.photo_id)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit(self.photo_id)

    def _on_right_click(self, pos: QPoint):
        self.right_clicked.emit(self.photo_id, self.mapToGlobal(pos))

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        x = 8
        y = 8
        size = self.THUMB_SIZE

        thumb_path = self._photo.thumbnail_path
        if thumb_path and os.path.exists(thumb_path):
            pixmap = QPixmap(thumb_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                px = x + (size - scaled.width()) // 2
                py = y + (size - scaled.height()) // 2
                painter.drawPixmap(px, py, scaled)
            else:
                self._draw_placeholder(painter, x, y, size)
        else:
            self._draw_placeholder(painter, x, y, size)

        status = self._photo.status
        if status != PhotoStatus.UNDECIDED:
            badge_x = x + size - 26
            badge_y = y + 4
            painter.setPen(Qt.NoPen)
            if status == PhotoStatus.KEEP:
                painter.setBrush(QBrush(QColor("#27ae60")))
                painter.drawEllipse(badge_x, badge_y, 22, 22)
                painter.setPen(QPen(QColor("white"), 2))
                painter.drawLine(badge_x + 6, badge_y + 12, badge_x + 10, badge_y + 16)
                painter.drawLine(badge_x + 10, badge_y + 16, badge_x + 17, badge_y + 7)
            elif status == PhotoStatus.REJECT:
                painter.setBrush(QBrush(QColor("#e74c3c")))
                painter.drawEllipse(badge_x, badge_y, 22, 22)
                painter.setPen(QPen(QColor("white"), 2))
                painter.drawLine(badge_x + 6, badge_y + 6, badge_x + 16, badge_y + 16)
                painter.drawLine(badge_x + 16, badge_y + 6, badge_x + 6, badge_y + 16)

        if self._photo.tags:
            tag_colors = [t.color for t in self._photo.tags[:4]]
            for i, color in enumerate(tag_colors):
                tx = x + 4 + i * 8
                ty = y + size - 10
                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(QColor(color)))
                painter.drawEllipse(tx, ty, 6, 6)

        painter.setPen(QPen(QColor("#333")))
        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)
        name = self._photo.file_name
        metrics = painter.fontMetrics()
        if metrics.horizontalAdvance(name) > size:
            name = metrics.elidedText(name, Qt.ElideMiddle, size)
        painter.drawText(x, y + size + 8, size, 18, Qt.AlignCenter, name)

        info = f"{self._photo.resolution}  {PhotoUtils.format_file_size(self._photo.file_size)}"
        font.setPointSize(7)
        painter.setFont(font)
        painter.setPen(QPen(QColor("#888")))
        painter.drawText(x, y + size + 24, size, 14, Qt.AlignCenter, info)

        if self._photo.duplicate_group_id:
            painter.setPen(QPen(QColor("#f39c12")))
            painter.drawText(x, y, size, 14, Qt.AlignRight | Qt.AlignTop, " 重复 ")

    def _draw_placeholder(self, painter, x, y, size):
        painter.setBrush(QBrush(QColor("#f0f0f0")))
        painter.setPen(QPen(QColor("#ccc")))
        painter.drawRect(x, y, size, size)
        painter.setPen(QPen(QColor("#999")))
        font = QFont()
        font.setPointSize(10)
        painter.setFont(font)
        painter.drawText(x, y, size, size, Qt.AlignCenter, "无预览")


class PhotoGridWidget(QWidget):
    photo_selected = Signal(str)
    photos_selection_changed = Signal(list)
    photo_double_clicked = Signal(str)
    photo_status_changed = Signal(str, object)
    photo_context_menu = Signal(str, QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thumbnails: Dict[str, PhotoThumbnail] = {}
        self._selected_ids: Set[str] = set()
        self._photos: Dict[str, Photo] = {}
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self._container = QWidget()
        self._grid = QGridLayout(self._container)
        self._grid.setSpacing(8)
        self._grid.setContentsMargins(12, 12, 12, 12)
        self._grid.setAlignment(Qt.AlignLeft | Qt.AlignTop)

        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll)

    def clear(self):
        self._photos.clear()
        self._selected_ids.clear()
        for thumb in self._thumbnails.values():
            self._grid.removeWidget(thumb)
            thumb.deleteLater()
        self._thumbnails.clear()

    def set_photos(self, photos: Dict[str, Photo]):
        self.clear()
        self._photos = dict(photos)
        self._rebuild_grid(list(self._photos.values()))

    def update_photo(self, photo: Photo):
        self._photos[photo.id] = photo
        thumb = self._thumbnails.get(photo.id)
        if thumb:
            thumb.set_photo(photo)

    def filter_photos(self, photo_ids: List[str]):
        for pid, thumb in self._thumbnails.items():
            self._grid.removeWidget(thumb)
            thumb.deleteLater()
        self._thumbnails.clear()
        photos = [self._photos[pid] for pid in photo_ids if pid in self._photos]
        self._rebuild_grid(photos)

    def show_grouped(self, groups: dict):
        pass

    def _rebuild_grid(self, photos: List[Photo]):
        cols = max(1, (self.width() - 24) // 160)
        for i, photo in enumerate(photos):
            row = i // cols
            col = i % cols
            thumb = PhotoThumbnail(photo)
            thumb.clicked.connect(self._on_thumb_clicked)
            thumb.double_clicked.connect(self._on_thumb_double_clicked)
            thumb.right_clicked.connect(self._on_thumb_right_clicked)
            if photo.id in self._selected_ids:
                thumb.set_selected(True)
            self._thumbnails[photo.id] = thumb
            self._grid.addWidget(thumb, row, col, Qt.AlignLeft | Qt.AlignTop)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._photos:
            self._rebuild_grid(list(self._photos.values()))

    def _on_thumb_clicked(self, photo_id: str):
        modifiers = self._get_modifiers()
        if modifiers & Qt.ControlModifier:
            if photo_id in self._selected_ids:
                self._selected_ids.remove(photo_id)
                self._thumbnails[photo_id].set_selected(False)
            else:
                self._selected_ids.add(photo_id)
                self._thumbnails[photo_id].set_selected(True)
        elif modifiers & Qt.ShiftModifier and self._last_selected:
            all_ids = list(self._thumbnails.keys())
            try:
                last_idx = all_ids.index(self._last_selected)
                curr_idx = all_ids.index(photo_id)
                start, end = sorted([last_idx, curr_idx])
                for pid in all_ids[start:end + 1]:
                    self._selected_ids.add(pid)
                    self._thumbnails[pid].set_selected(True)
            except ValueError:
                pass
        else:
            self._clear_selection()
            self._selected_ids.add(photo_id)
            self._thumbnails[photo_id].set_selected(True)
            self._last_selected = photo_id

        self.photo_selected.emit(photo_id)
        self.photos_selection_changed.emit(list(self._selected_ids))

    def _get_modifiers(self):
        from PySide6.QtWidgets import QApplication
        return QApplication.keyboardModifiers()

    def _clear_selection(self):
        for pid in self._selected_ids:
            if pid in self._thumbnails:
                self._thumbnails[pid].set_selected(False)
        self._selected_ids.clear()

    def _on_thumb_double_clicked(self, photo_id: str):
        self.photo_double_clicked.emit(photo_id)

    def _on_thumb_right_clicked(self, photo_id: str, pos: QPoint):
        self.photo_context_menu.emit(photo_id, pos)

    def get_selected_ids(self) -> List[str]:
        return list(self._selected_ids)

    def select_all(self):
        for pid, thumb in self._thumbnails.items():
            self._selected_ids.add(pid)
            thumb.set_selected(True)
        self.photos_selection_changed.emit(list(self._selected_ids))

    def select_none(self):
        self._clear_selection()
        self.photos_selection_changed.emit([])

    def set_photo_status(self, photo_ids: List[str], status: PhotoStatus):
        changes = []
        for pid in photo_ids:
            if pid in self._photos:
                old_status = self._photos[pid].status
                if old_status != status:
                    self._photos[pid].status = status
                    changes.append({'id': pid, 'old_status': old_status.value, 'new_status': status.value})
                    if pid in self._thumbnails:
                        self._thumbnails[pid].set_photo(self._photos[pid])
                    self.photo_status_changed.emit(pid, status)
        return changes

    def get_all_photos(self) -> Dict[str, Photo]:
        return self._photos
