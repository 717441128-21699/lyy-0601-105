from typing import List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
    QListWidget, QListWidgetItem, QGroupBox, QTextEdit, QSplitter, QFrame
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor, QFont

from core.models import Task, TaskStatus, TaskType


class TaskQueuePanel(QWidget):
    pause_resume_requested = Signal()
    cancel_requested = Signal()
    retry_requested = Signal(str)

    STATUS_COLORS = {
        TaskStatus.PENDING: '#95a5a6',
        TaskStatus.RUNNING: '#3498db',
        TaskStatus.PAUSED: '#f39c12',
        TaskStatus.COMPLETED: '#27ae60',
        TaskStatus.FAILED: '#e74c3c',
        TaskStatus.CANCELLED: '#7f8c8d'
    }

    STATUS_NAMES = {
        TaskStatus.PENDING: '等待中',
        TaskStatus.RUNNING: '运行中',
        TaskStatus.PAUSED: '已暂停',
        TaskStatus.COMPLETED: '已完成',
        TaskStatus.FAILED: '失败',
        TaskStatus.CANCELLED: '已取消'
    }

    TYPE_NAMES = {
        TaskType.IMPORT: '导入',
        TaskType.RENAME: '重命名',
        TaskType.MOVE: '移动',
        TaskType.COPY: '复制',
        TaskType.DELETE: '删除',
        TaskType.COMPRESS: '压缩',
        TaskType.ADD_TAG: '添加标签',
        TaskType.REMOVE_TAG: '移除标签',
        TaskType.GENERATE_MANIFEST: '生成清单',
        TaskType.DETECT_DUPLICATES: '检测重复'
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tasks: List[Task] = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title_layout = QHBoxLayout()
        title = QLabel("任务队列")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        title_layout.addWidget(title)
        title_layout.addStretch()
        layout.addLayout(title_layout)

        control_group = QGroupBox("控制")
        control_layout = QHBoxLayout(control_group)

        self._pause_btn = QPushButton("⏸ 暂停")
        self._pause_btn.setStyleSheet("background: #f39c12; color: white; padding: 6px 16px;")
        self._pause_btn.clicked.connect(self._on_pause_resume)
        control_layout.addWidget(self._pause_btn)

        self._cancel_btn = QPushButton("⏹ 取消所有")
        self._cancel_btn.setStyleSheet("background: #e74c3c; color: white; padding: 6px 16px;")
        self._cancel_btn.clicked.connect(self.cancel_requested.emit)
        control_layout.addWidget(self._cancel_btn)

        self._retry_btn = QPushButton("↻ 重试失败")
        self._retry_btn.setStyleSheet("background: #3498db; color: white; padding: 6px 16px;")
        self._retry_btn.clicked.connect(self._on_retry)
        control_layout.addWidget(self._retry_btn)

        control_layout.addStretch()

        self._status_label = QLabel("空闲")
        self._status_label.setStyleSheet("color: #666; font-weight: bold;")
        control_layout.addWidget(self._status_label)

        layout.addWidget(control_group)

        splitter = QSplitter(Qt.Vertical)

        list_group = QGroupBox("任务列表")
        list_layout = QVBoxLayout(list_group)

        self._tasks_list = QListWidget()
        self._tasks_list.itemClicked.connect(self._on_task_clicked)
        list_layout.addWidget(self._tasks_list)

        splitter.addWidget(list_group)

        detail_group = QGroupBox("任务详情")
        detail_layout = QVBoxLayout(detail_group)

        self._task_name = QLabel("-")
        self._task_name.setStyleSheet("font-weight: bold; font-size: 14px;")
        detail_layout.addWidget(self._task_name)

        self._task_status = QLabel()
        detail_layout.addWidget(self._task_status)

        self._task_progress = QProgressBar()
        self._task_progress.setValue(0)
        detail_layout.addWidget(self._task_progress)

        self._task_info = QLabel()
        self._task_info.setStyleSheet("color: #666; font-size: 12px;")
        detail_layout.addWidget(self._task_info)

        detail_layout.addWidget(QLabel("错误信息:"))
        self._task_error = QTextEdit()
        self._task_error.setReadOnly(True)
        self._task_error.setMaximumHeight(100)
        self._task_error.setStyleSheet("color: #e74c3c;")
        detail_layout.addWidget(self._task_error)

        splitter.addWidget(detail_group)
        splitter.setSizes([300, 200])

        layout.addWidget(splitter, 1)

    def set_tasks(self, tasks: List[Task]):
        self._tasks = tasks
        self._rebuild_list()
        self._update_status()

    def add_task(self, task: Task):
        self._tasks.insert(0, task)
        self._rebuild_list()
        self._update_status()

    def update_task(self, task: Task):
        for i, t in enumerate(self._tasks):
            if t.id == task.id:
                self._tasks[i] = task
                break
        self._rebuild_list()
        self._update_status()

        current_item = self._tasks_list.currentItem()
        if current_item and current_item.data(Qt.UserRole) == task.id:
            self._show_task_detail(task)

    def _rebuild_list(self):
        self._tasks_list.clear()
        for task in self._tasks:
            item = QListWidgetItem()
            type_name = self.TYPE_NAMES.get(task.task_type, str(task.task_type))
            status_name = self.STATUS_NAMES.get(task.status, str(task.status))
            color = self.STATUS_COLORS.get(task.status, '#333')

            if task.total > 0:
                progress_text = f" ({task.progress}/{task.total})"
            else:
                progress_text = ""

            item.setText(f"[{status_name}] {type_name}: {task.name or task.description}{progress_text}")
            item.setForeground(QColor(color))
            item.setData(Qt.UserRole, task.id)

            if task.status == TaskStatus.RUNNING:
                font = item.font()
                font.setBold(True)
                item.setFont(font)

            self._tasks_list.addItem(item)

    def _update_status(self):
        running = any(t.status == TaskStatus.RUNNING for t in self._tasks)
        pending = sum(1 for t in self._tasks if t.status == TaskStatus.PENDING)
        failed = sum(1 for t in self._tasks if t.status == TaskStatus.FAILED)
        completed = sum(1 for t in self._tasks if t.status == TaskStatus.COMPLETED)

        if running:
            self._status_label.setText(f"运行中... 待处理: {pending}")
            self._status_label.setStyleSheet("color: #3498db; font-weight: bold;")
            self._pause_btn.setText("⏸ 暂停")
        elif any(t.status == TaskStatus.PAUSED for t in self._tasks):
            self._status_label.setText("已暂停")
            self._status_label.setStyleSheet("color: #f39c12; font-weight: bold;")
            self._pause_btn.setText("▶ 继续")
        else:
            self._status_label.setText(f"完成: {completed}  失败: {failed}  等待: {pending}")
            self._status_label.setStyleSheet("color: #666; font-weight: bold;")
            self._pause_btn.setText("⏸ 暂停")

    def _on_pause_resume(self):
        self.pause_resume_requested.emit()

    def _on_retry(self):
        for task in self._tasks:
            if task.status == TaskStatus.FAILED:
                self.retry_requested.emit(task.id)
                break

    def _on_task_clicked(self, item: QListWidgetItem):
        task_id = item.data(Qt.UserRole)
        task = next((t for t in self._tasks if t.id == task_id), None)
        if task:
            self._show_task_detail(task)

    def _show_task_detail(self, task: Task):
        type_name = self.TYPE_NAMES.get(task.task_type, str(task.task_type))
        status_name = self.STATUS_NAMES.get(task.status, str(task.status))
        color = self.STATUS_COLORS.get(task.status, '#333')

        self._task_name.setText(f"{type_name}: {task.name or '未命名任务'}")
        self._task_status.setText(f"状态: <span style='color:{color}; font-weight:bold;'>{status_name}</span>")
        self._task_status.setTextFormat(Qt.RichText)

        if task.total > 0:
            pct = int(task.progress / task.total * 100) if task.total > 0 else 0
            self._task_progress.setValue(pct)
            self._task_progress.setFormat(f"%p% ({task.progress}/{task.total})")
        else:
            self._task_progress.setValue(100 if task.status == TaskStatus.COMPLETED else 0)

        info_parts = []
        if task.created_at:
            info_parts.append(f"创建: {task.created_at.strftime('%H:%M:%S')}")
        if task.started_at:
            info_parts.append(f"开始: {task.started_at.strftime('%H:%M:%S')}")
        if task.completed_at:
            info_parts.append(f"完成: {task.completed_at.strftime('%H:%M:%S')}")
        if task.description:
            info_parts.append(f"描述: {task.description}")
        self._task_info.setText("  |  ".join(info_parts))

        if task.error_message:
            self._task_error.setPlainText(task.error_message)
        else:
            self._task_error.clear()
