import os
import tempfile
from typing import List, Dict, Optional

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QSplitter,
    QLabel, QStatusBar, QToolBar, QAction, QMessageBox, QMenu, QDialog,
    QListWidget, QPushButton, QFileDialog, QApplication
)
from PySide6.QtCore import Qt, Signal, QSize, QTimer, QPoint
from PySide6.QtGui import QIcon, QKeySequence, QPixmap

from core.models import (
    Photo, PhotoStatus, Task, TaskStatus, TaskType, Tag, RulePreset,
    HistoryRecord, UndoAction
)
from core.photo_utils import PhotoUtils
from core.duplicate_detector import DuplicateDetector
from core.task_manager import TaskManager
from core.history_manager import HistoryManager
from core.undo_manager import UndoManager

from .photo_grid import PhotoGridWidget
from .import_panel import ImportPanel
from .filter_panel import FilterPanel
from .rename_panel import RenamePanel
from .tag_panel import TagPanel
from .batch_panel import BatchPanel
from .task_queue_panel import TaskQueuePanel
from .history_panel import HistoryPanel


class PhotoPreviewDialog(QDialog):
    def __init__(self, photo: Photo, parent=None):
        super().__init__(parent)
        self.setWindowTitle(photo.file_name)
        self.setMinimumSize(800, 600)
        layout = QVBoxLayout(self)

        self._label = QLabel()
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setStyleSheet("background: #1a1a1a;")
        layout.addWidget(self._label, 1)

        info_parts = [
            f"{photo.file_name}",
            f"{photo.resolution}  {PhotoUtils.format_file_size(photo.file_size)}",
        ]
        if photo.taken_at:
            info_parts.append(f"拍摄时间: {photo.taken_at.strftime('%Y-%m-%d %H:%M:%S')}")
        if photo.tags:
            tag_names = ', '.join([t.name for t in photo.tags])
            info_parts.append(f"标签: {tag_names}")

        info = QLabel("  |  ".join(info_parts))
        info.setStyleSheet("padding: 8px; background: #f0f0f0;")
        layout.addWidget(info)

        self._load_image(photo.file_path)

    def _load_image(self, path: str):
        pixmap = QPixmap(path)
        if not pixmap.isNull():
            scaled = pixmap.scaled(
                self._label.width(), self._label.height(),
                Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self._label.setPixmap(scaled)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PhotoForge - 个人照片整理工具")
        self.setMinimumSize(1280, 800)
        self.resize(1440, 900)

        self._photos: Dict[str, Photo] = {}
        self._selected_ids: List[str] = []
        self._thumbnail_dir = os.path.join(tempfile.gettempdir(), 'photoforge_thumbs')
        os.makedirs(self._thumbnail_dir, exist_ok=True)

        self._init_managers()
        self._init_ui()
        self._init_connections()
        self._update_status()

    def _init_managers(self):
        self.task_manager = TaskManager()
        self.history_manager = HistoryManager()
        self.undo_manager = UndoManager()

        self.task_manager.set_photos_store(self._photos)
        self.undo_manager.set_photos_store(self._photos)
        self.task_manager.set_callbacks(
            on_started=self._on_task_started,
            on_progress=self._on_task_progress,
            on_completed=self._on_task_completed,
            on_failed=self._on_task_failed,
            on_photo_updated=self._on_photo_updated
        )
        self.undo_manager.set_callback(self._on_photo_updated)

    def _init_ui(self):
        self._create_toolbar()
        self._create_central_widget()
        self._create_statusbar()
        self.setAcceptDrops(True)

    def _create_toolbar(self):
        toolbar = QToolBar("主工具栏")
        toolbar.setIconSize(QSize(20, 20))
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self._undo_action = QAction("↶ 撤销", self)
        self._undo_action.setShortcut(QKeySequence.Undo)
        self._undo_action.triggered.connect(self._on_undo)
        self._undo_action.setEnabled(False)
        toolbar.addAction(self._undo_action)

        self._redo_action = QAction("↷ 重做", self)
        self._redo_action.setShortcut(QKeySequence.Redo)
        self._redo_action.triggered.connect(self._on_redo)
        self._redo_action.setEnabled(False)
        toolbar.addAction(self._redo_action)

        toolbar.addSeparator()

        select_all_action = QAction("全选", self)
        select_all_action.setShortcut(QKeySequence.SelectAll)
        select_all_action.triggered.connect(self._photo_grid.select_all)
        toolbar.addAction(select_all_action)

        select_none_action = QAction("取消选择", self)
        select_none_action.triggered.connect(self._photo_grid.select_none)
        toolbar.addAction(select_none_action)

        toolbar.addSeparator()

        keep_action = QAction("✓ 保留", self)
        keep_action.setShortcut("1")
        keep_action.triggered.connect(lambda: self._mark_selection_status(PhotoStatus.KEEP))
        toolbar.addAction(keep_action)

        reject_action = QAction("✗ 淘汰", self)
        reject_action.setShortcut("2")
        reject_action.triggered.connect(lambda: self._mark_selection_status(PhotoStatus.REJECT))
        toolbar.addAction(reject_action)

        undecided_action = QAction("? 待定", self)
        undecided_action.setShortcut("3")
        undecided_action.triggered.connect(lambda: self._mark_selection_status(PhotoStatus.UNDECIDED))
        toolbar.addAction(undecided_action)

        toolbar.addSeparator()

        preview_action = QAction("👁 预览", self)
        preview_action.setShortcut(QKeySequence("Space"))
        preview_action.triggered.connect(self._preview_selected)
        toolbar.addAction(preview_action)

    def _create_central_widget(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        self._left_tabs = QTabWidget()
        self._import_panel = ImportPanel()
        self._filter_panel = FilterPanel()
        self._rename_panel = RenamePanel()
        self._tag_panel = TagPanel()
        self._batch_panel = BatchPanel()
        self._task_panel = TaskQueuePanel()
        self._history_panel = HistoryPanel()

        self._left_tabs.addTab(self._import_panel, "📥 导入")
        self._left_tabs.addTab(self._filter_panel, "🔍 筛选")
        self._left_tabs.addTab(self._rename_panel, "✏️ 命名")
        self._left_tabs.addTab(self._tag_panel, "🏷️ 标签")
        self._left_tabs.addTab(self._batch_panel, "⚡ 批处理")
        self._left_tabs.addTab(self._task_panel, "📋 任务")
        self._left_tabs.addTab(self._history_panel, "🕐 历史")

        left_layout.addWidget(self._left_tabs)

        splitter.addWidget(left_panel)

        self._photo_grid = PhotoGridWidget()
        splitter.addWidget(self._photo_grid)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([380, 1000])

        main_layout.addWidget(splitter)

        self._tag_panel.set_tags(self.history_manager.get_all_tags())
        self._history_panel.set_presets(self.history_manager.get_presets())
        self._history_panel.set_records(self.history_manager.get_records())

    def _create_statusbar(self):
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)

        self._status_total = QLabel("0 张照片")
        self._status_selected = QLabel("选中: 0")
        self._status_keep = QLabel("保留: 0")
        self._status_reject = QLabel("淘汰: 0")

        for w in [self._status_total, self._status_selected, self._status_keep, self._status_reject]:
            w.setStyleSheet("padding: 0 16px;")
            self._status_bar.addWidget(w)

    def _init_connections(self):
        self._import_panel.import_requested.connect(self._on_import_requested)
        self._import_panel.directory_selected.connect(self._on_directory_selected)

        self._filter_panel.filter_changed.connect(self._photo_grid.filter_photos)
        self._filter_panel.group_changed.connect(self._on_group_changed)
        self._filter_panel.mark_status.connect(self._on_filter_mark_status)
        self._filter_panel.detect_duplicates_requested.connect(self._on_detect_duplicates)

        self._rename_panel.rename_requested.connect(self._on_rename_requested)
        self._rename_panel.preview_requested.connect(self._on_rename_preview)

        self._tag_panel.tags_updated.connect(self._on_tags_updated)
        self._tag_panel.add_tag_requested.connect(self._on_add_tag)
        self._tag_panel.remove_tag_requested.connect(self._on_remove_tag)

        self._batch_panel.batch_requested.connect(self._on_batch_requested)

        self._task_panel.pause_resume_requested.connect(self._on_pause_resume)
        self._task_panel.cancel_requested.connect(self._on_cancel_tasks)
        self._task_panel.retry_requested.connect(self._on_retry_task)

        self._history_panel.preset_applied.connect(self._on_preset_applied)
        self._history_panel.preset_saved.connect(self._on_preset_saved)

        self._photo_grid.photo_selected.connect(self._on_photo_selected)
        self._photo_grid.photos_selection_changed.connect(self._on_selection_changed)
        self._photo_grid.photo_double_clicked.connect(self._on_photo_double_clicked)
        self._photo_grid.photo_status_changed.connect(self._on_photo_status_changed)
        self._photo_grid.photo_context_menu.connect(self._on_photo_context_menu)

    def _update_status(self):
        total = len(self._photos)
        keep = sum(1 for p in self._photos.values() if p.status == PhotoStatus.KEEP)
        reject = sum(1 for p in self._photos.values() if p.status == PhotoStatus.REJECT)

        self._status_total.setText(f"{total} 张照片")
        self._status_selected.setText(f"选中: {len(self._selected_ids)}")
        self._status_keep.setText(f"保留: {keep}")
        self._status_reject.setText(f"淘汰: {reject}")

        self._undo_action.setEnabled(self.undo_manager.can_undo())
        self._redo_action.setEnabled(self.undo_manager.can_redo())

        self._filter_panel.set_photos(self._photos)
        self._batch_panel.set_photos(self._photos)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path:
                paths.append(path)
        if paths:
            if os.path.isdir(paths[0]):
                self._import_from_directory(paths[0])
            else:
                for p in paths:
                    if os.path.isdir(p):
                        self._import_from_directory(p)
                        break

    def _import_from_directory(self, directory: str):
        params = {
            'directory': directory,
            'recursive': True,
            'generate_thumbnails': True
        }
        self._on_import_requested(params)

    def _on_import_requested(self, params: dict):
        task = Task(
            task_type=TaskType.IMPORT,
            name=f"导入: {os.path.basename(params.get('directory', ''))}",
            params=params
        )
        task.params['thumbnail_dir'] = self._thumbnail_dir
        self.task_manager.add_task(task)
        self._task_panel.add_task(task)
        self._left_tabs.setCurrentWidget(self._task_panel)

    def _on_directory_selected(self, directory: str):
        pass

    def _on_group_changed(self, group_type: str):
        if group_type == "不分组":
            self._photo_grid.set_photos(self._photos)
        elif group_type == "按拍摄时间":
            groups = PhotoUtils.group_by_date(list(self._photos.values()))
        elif group_type == "按尺寸":
            groups = PhotoUtils.group_by_resolution(list(self._photos.values()))
        elif group_type == "按状态":
            groups = PhotoUtils.group_by_status(list(self._photos.values()))

    def _on_filter_mark_status(self, photo_ids: list, status: PhotoStatus):
        target_ids = photo_ids if photo_ids else self._selected_ids
        if not target_ids:
            target_ids = list(self._photos.keys())
        changes = self._photo_grid.set_photo_status(target_ids, status)
        if changes:
            action = UndoManager.create_status_action(changes, f"标记为{status.value}")
            self.undo_manager.push_action(action)
            self._update_status()
            self._add_history_record('标记状态', f'标记{len(changes)}张照片为{status.value}', len(changes))

    def _mark_selection_status(self, status: PhotoStatus):
        if not self._selected_ids:
            return
        self._on_filter_mark_status(self._selected_ids, status)

    def _on_detect_duplicates(self):
        if not self._photos:
            QMessageBox.information(self, "提示", "请先导入照片")
            return
        task = Task(
            task_type=TaskType.DETECT_DUPLICATES,
            name="检测重复文件",
            photo_ids=list(self._photos.keys())
        )
        self.task_manager.add_task(task)
        self._task_panel.add_task(task)
        self._left_tabs.setCurrentWidget(self._task_panel)

    def _on_rename_requested(self, pattern: str):
        photo_ids = self._selected_ids if self._selected_ids else list(self._photos.keys())
        if self._rename_panel.is_keep_only():
            photo_ids = [pid for pid in photo_ids
                         if self._photos.get(pid) and self._photos[pid].status == PhotoStatus.KEEP]
        if not photo_ids:
            QMessageBox.warning(self, "提示", "没有可重命名的照片")
            return

        task = Task(
            task_type=TaskType.RENAME,
            name=f"重命名 ({len(photo_ids)}张)",
            description=f"模式: {pattern}",
            photo_ids=photo_ids,
            params={'pattern': pattern}
        )
        self.task_manager.add_task(task)
        self._task_panel.add_task(task)
        self._left_tabs.setCurrentWidget(self._task_panel)

    def _on_rename_preview(self, pattern: str, photo_ids: list):
        target_ids = self._selected_ids if self._selected_ids else list(self._photos.keys())[:5]
        previews = []
        for i, pid in enumerate(target_ids):
            photo = self._photos.get(pid)
            if photo:
                new_name = PhotoUtils.apply_rename_pattern(photo, pattern, i + 1)
                previews.append(f"{photo.file_name}  →  {new_name}")
        self._rename_panel.set_preview(previews)

    def _on_tags_updated(self):
        name, color = self._tag_panel.get_new_tag_data()
        if name:
            tag = self.history_manager.get_or_create_tag(name, color)
            self._tag_panel.set_tags(self.history_manager.get_all_tags())

    def _on_add_tag(self, tag: Tag, photo_ids: list):
        target_ids = photo_ids if photo_ids else self._selected_ids
        if not target_ids:
            QMessageBox.warning(self, "提示", "请先选择照片")
            return
        changes = []
        for pid in target_ids:
            photo = self._photos.get(pid)
            if photo:
                old_tag_ids = [t.id for t in photo.tags]
                old_tags_data = [{'id': t.id, 'name': t.name, 'color': t.color} for t in photo.tags if tag not in photo.tags]
                was_added = tag not in photo.tags
                photo.add_tag(tag)
                new_tag_ids = [t.id for t in photo.tags]
                if was_added:
                    changes.append({
                        'id': pid,
                        'added': [tag.id],
                        'added_tags': [{'id': tag.id, 'name': tag.name, 'color': tag.color}],
                        'removed': [],
                        'removed_tags': old_tags_data
                    })
                self._photo_grid.update_photo(photo)
        if changes:
            action = UndoManager.create_tag_action(changes, f"添加标签 '{tag.name}'")
            self.undo_manager.push_action(action)
            self._update_status()
            self._add_history_record('添加标签', f"为{len(changes)}张照片添加标签 '{tag.name}'", len(changes))

    def _on_remove_tag(self, tag: Tag, photo_ids: list):
        target_ids = photo_ids if photo_ids else self._selected_ids
        if not target_ids:
            QMessageBox.warning(self, "提示", "请先选择照片")
            return
        changes = []
        for pid in target_ids:
            photo = self._photos.get(pid)
            if photo and tag in photo.tags:
                removed_tag_data = {'id': tag.id, 'name': tag.name, 'color': tag.color}
                photo.remove_tag(tag)
                changes.append({
                    'id': pid,
                    'added': [],
                    'added_tags': [],
                    'removed': [tag.id],
                    'removed_tags': [removed_tag_data]
                })
                self._photo_grid.update_photo(photo)
        if changes:
            action = UndoManager.create_tag_action(changes, f"移除标签 '{tag.name}'")
            self.undo_manager.push_action(action)
            self._update_status()
            self._add_history_record('移除标签', f"从{len(changes)}张照片移除标签 '{tag.name}'", len(changes))

    def _on_batch_requested(self, action_type: str, params: dict):
        task_map = {
            'move': (TaskType.MOVE, "移动文件"),
            'copy': (TaskType.COPY, "复制文件"),
            'compress': (TaskType.COMPRESS, "压缩副本"),
            'manifest': (TaskType.GENERATE_MANIFEST, "生成交付清单"),
            'delete': (TaskType.DELETE, "删除淘汰照片"),
        }

        if action_type not in task_map:
            return

        task_type, default_name = task_map[action_type]

        if action_type == 'delete':
            photo_ids = [pid for pid, p in self._photos.items() if p.status == PhotoStatus.REJECT]
            if not photo_ids:
                QMessageBox.warning(self, "提示", "没有标记为'淘汰'的照片")
                return
        elif action_type == 'manifest':
            keep_only = params.get('keep_only', True)
            if keep_only:
                photo_ids = [pid for pid, p in self._photos.items() if p.status == PhotoStatus.KEEP]
            else:
                photo_ids = list(self._photos.keys())
            if not photo_ids:
                QMessageBox.warning(self, "提示", "没有符合条件的照片")
                return
        else:
            if self._selected_ids:
                photo_ids = self._selected_ids
            else:
                photo_ids = list(self._photos.keys())
            if params.get('keep_only'):
                photo_ids = [pid for pid in photo_ids
                             if self._photos.get(pid) and self._photos[pid].status == PhotoStatus.KEEP]
            if not photo_ids:
                QMessageBox.warning(self, "提示", "没有符合条件的照片")
                return

        task = Task(
            task_type=task_type,
            name=f"{default_name} ({len(photo_ids)}张)",
            photo_ids=photo_ids,
            params=params
        )
        self.task_manager.add_task(task)
        self._task_panel.add_task(task)
        self._left_tabs.setCurrentWidget(self._task_panel)

    def _on_pause_resume(self):
        if self.task_manager.is_paused():
            self.task_manager.resume()
        else:
            self.task_manager.pause()
        self._task_panel.set_tasks(self.task_manager.get_all_tasks())

    def _on_cancel_tasks(self):
        reply = QMessageBox.question(self, "确认", "确定取消所有待处理任务？", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.task_manager.cancel_all()

    def _on_retry_task(self, task_id: str):
        tasks = self.task_manager.get_completed_tasks()
        task = next((t for t in tasks if t.id == task_id), None)
        if task:
            task.status = TaskStatus.PENDING
            task.progress = 0
            task.error_message = ""
            self.task_manager.add_task(task)

    def _on_preset_applied(self, preset: RulePreset):
        self.history_manager.mark_preset_used(preset.id)
        QMessageBox.information(self, "应用规则", f"已应用规则: {preset.name}")

    def _on_preset_saved(self, preset: RulePreset):
        name = self._history_panel.get_new_preset_name()
        if name:
            saved = self.history_manager.create_preset(name=name)
            self._history_panel.set_presets(self.history_manager.get_presets())
            QMessageBox.information(self, "保存成功", f"规则已保存: {name}")

    def _on_task_started(self, task: Task):
        self._task_panel.update_task(task)

    def _on_task_progress(self, task: Task):
        self._task_panel.update_task(task)

    def _on_task_completed(self, task: Task):
        self._task_panel.update_task(task)
        self._photo_grid.set_photos(self._photos)
        self._update_status()

        if task.task_type == TaskType.IMPORT:
            count = task.result.get('imported_count', 0)
            self._add_history_record('导入', f"从文件夹导入{count}张照片", count)
        elif task.task_type == TaskType.RENAME:
            count = task.result.get('renamed_count', 0)
            self._add_history_record('重命名', f"重命名{count}张照片", count)
        elif task.task_type == TaskType.MOVE:
            count = task.result.get('moved_count', 0)
            self._add_history_record('移动', f"移动{count}张照片", count)
        elif task.task_type == TaskType.COPY:
            count = task.result.get('copied_count', 0)
            self._add_history_record('复制', f"复制{count}张照片", count)
        elif task.task_type == TaskType.DELETE:
            count = task.result.get('deleted_count', 0)
            self._add_history_record('删除', f"删除{count}张照片", count)
        elif task.task_type == TaskType.COMPRESS:
            count = task.result.get('compressed_count', 0)
            self._add_history_record('压缩', f"压缩{count}张照片", count)
        elif task.task_type == TaskType.DETECT_DUPLICATES:
            dup_count = task.result.get('duplicate_group_count', 0)
            photo_count = task.result.get('duplicate_photo_count', 0)
            self._add_history_record(
                '检测重复',
                f"发现{dup_count}组重复文件，共{photo_count}张",
                photo_count
            )
            self._photo_grid.set_photos(self._photos)

    def _on_task_failed(self, task: Task):
        self._task_panel.update_task(task)

    def _on_photo_updated(self, photo: Photo):
        self._photo_grid.update_photo(photo)
        self._update_status()

    def _on_photo_selected(self, photo_id: str):
        pass

    def _on_selection_changed(self, selected_ids: list):
        self._selected_ids = selected_ids
        self._update_status()

    def _on_photo_double_clicked(self, photo_id: str):
        photo = self._photos.get(photo_id)
        if photo:
            dialog = PhotoPreviewDialog(photo, self)
            dialog.exec()

    def _on_photo_status_changed(self, photo_id: str, status: PhotoStatus):
        self._update_status()

    def _on_photo_context_menu(self, photo_id: str, pos: QPoint):
        photo = self._photos.get(photo_id)
        if not photo:
            return

        menu = QMenu(self)

        preview_action = menu.addAction("预览")
        menu.addSeparator()

        keep_action = menu.addAction("✓ 标记保留")
        reject_action = menu.addAction("✗ 标记淘汰")
        undecided_action = menu.addAction("? 标记待定")

        menu.addSeparator()

        open_action = menu.addAction("打开文件所在位置")
        if photo.duplicate_group_id:
            dup_action = menu.addAction("查看同组重复文件")

        action = menu.exec(pos)

        if action == preview_action:
            self._on_photo_double_clicked(photo_id)
        elif action == keep_action:
            self._photo_grid.set_photo_status([photo_id], PhotoStatus.KEEP)
        elif action == reject_action:
            self._photo_grid.set_photo_status([photo_id], PhotoStatus.REJECT)
        elif action == undecided_action:
            self._photo_grid.set_photo_status([photo_id], PhotoStatus.UNDECIDED)
        elif action == open_action:
            self._open_in_explorer(photo.file_path)

    def _open_in_explorer(self, path: str):
        try:
            if os.name == 'nt':
                os.startfile(os.path.dirname(path))
            elif os.name == 'posix':
                import subprocess
                subprocess.Popen(['xdg-open', os.path.dirname(path)])
        except Exception:
            pass

    def _preview_selected(self):
        if self._selected_ids:
            self._on_photo_double_clicked(self._selected_ids[0])

    def _on_undo(self):
        action = self.undo_manager.undo()
        if action:
            self._photo_grid.set_photos(self._photos)
            self._update_status()
            self.statusBar().showMessage(f"已撤销: {action.description}", 3000)

    def _on_redo(self):
        action = self.undo_manager.redo()
        if action:
            self._photo_grid.set_photos(self._photos)
            self._update_status()
            self.statusBar().showMessage(f"已重做: {action.description}", 3000)

    def _add_history_record(self, action: str, description: str, photo_count: int):
        record = HistoryRecord(
            action=action,
            description=description,
            photo_count=photo_count
        )
        self.history_manager.add_record(record)
        self._history_panel.add_record(record)
