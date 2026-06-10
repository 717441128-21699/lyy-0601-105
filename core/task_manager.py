import os
import time
import threading
from datetime import datetime
from typing import List, Dict, Optional, Callable
from collections import deque

from .models import Task, TaskStatus, TaskType, Photo, PhotoStatus
from .photo_utils import PhotoUtils
from .duplicate_detector import DuplicateDetector


class TaskManager:
    def __init__(self):
        self._queue: deque = deque()
        self._completed: List[Task] = []
        self._current_task: Optional[Task] = None
        self._worker_thread: Optional[threading.Thread] = None
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

        self._photos_store: Dict[str, Photo] = {}
        self._on_task_started: Optional[Callable[[Task], None]] = None
        self._on_task_progress: Optional[Callable[[Task], None]] = None
        self._on_task_completed: Optional[Callable[[Task], None]] = None
        self._on_task_failed: Optional[Callable[[Task], None]] = None
        self._on_photo_updated: Optional[Callable[[Photo], None]] = None

    def set_photos_store(self, store: Dict[str, Photo]):
        self._photos_store = store

    def set_callbacks(self, on_started=None, on_progress=None, on_completed=None, on_failed=None, on_photo_updated=None):
        self._on_task_started = on_started
        self._on_task_progress = on_progress
        self._on_task_completed = on_completed
        self._on_task_failed = on_failed
        self._on_photo_updated = on_photo_updated

    def add_task(self, task: Task) -> str:
        with self._lock:
            self._queue.append(task)
        self._ensure_worker_running()
        return task.id

    def _ensure_worker_running(self):
        if self._worker_thread is None or not self._worker_thread.is_alive():
            self._stop_event.clear()
            self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
            self._worker_thread.start()

    def _worker_loop(self):
        while not self._stop_event.is_set():
            self._pause_event.wait()

            task = None
            with self._lock:
                if self._queue:
                    task = self._queue.popleft()

            if task is None:
                time.sleep(0.1)
                continue

            self._current_task = task
            self._execute_task(task)
            self._current_task = None

    def _execute_task(self, task: Task):
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()
        task.progress = 0

        if self._on_task_started:
            self._on_task_started(task)

        try:
            handlers = {
                TaskType.IMPORT: self._handle_import,
                TaskType.RENAME: self._handle_rename,
                TaskType.MOVE: self._handle_move,
                TaskType.COPY: self._handle_copy,
                TaskType.DELETE: self._handle_delete,
                TaskType.COMPRESS: self._handle_compress,
                TaskType.ADD_TAG: self._handle_add_tag,
                TaskType.REMOVE_TAG: self._handle_remove_tag,
                TaskType.GENERATE_MANIFEST: self._handle_generate_manifest,
                TaskType.DETECT_DUPLICATES: self._handle_detect_duplicates,
            }

            handler = handlers.get(task.task_type)
            if handler:
                result = handler(task)
                task.result = result
                task.status = TaskStatus.COMPLETED
            else:
                raise ValueError(f"Unknown task type: {task.task_type}")

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error_message = str(e)
            if self._on_task_failed:
                self._on_task_failed(task)

        task.completed_at = datetime.now()
        self._completed.append(task)

        if self._on_task_completed and task.status == TaskStatus.COMPLETED:
            self._on_task_completed(task)

    def _progress_update(self, task: Task, current: int, total: int):
        self._pause_event.wait()
        if self._stop_event.is_set():
            task.status = TaskStatus.CANCELLED
            raise RuntimeError("Task cancelled")

        task.progress = current
        task.total = total
        if self._on_task_progress:
            self._on_task_progress(task)

    def _handle_import(self, task: Task) -> dict:
        directory = task.params.get('directory', '')
        recursive = task.params.get('recursive', True)
        thumbnail_dir = task.params.get('thumbnail_dir')

        def scan_progress(current, total, path):
            self._progress_update(task, current, total * 2)

        image_files = PhotoUtils.scan_directory(directory, recursive, scan_progress)
        imported = []
        total = len(image_files)

        for i, file_path in enumerate(image_files):
            self._pause_event.wait()
            if self._stop_event.is_set():
                break

            photo = PhotoUtils.create_photo_from_file(file_path, thumbnail_dir)
            if photo:
                self._photos_store[photo.id] = photo
                imported.append(photo.id)
                if self._on_photo_updated:
                    self._on_photo_updated(photo)

            self._progress_update(task, total + i + 1, total * 2)

        return {'imported_count': len(imported), 'photo_ids': imported}

    def _handle_rename(self, task: Task) -> dict:
        pattern = task.params.get('pattern', '{name}{ext}')
        photo_ids = task.photo_ids
        results = []

        for i, pid in enumerate(photo_ids):
            self._pause_event.wait()
            photo = self._photos_store.get(pid)
            if not photo:
                continue

            new_name = PhotoUtils.apply_rename_pattern(photo, pattern, i)
            old_path = photo.file_path
            new_path = os.path.join(os.path.dirname(old_path), new_name)

            success, final_path = PhotoUtils.safe_move(old_path, new_path)
            if success:
                photo.file_path = final_path
                photo.file_name = os.path.basename(final_path)
                results.append({'id': pid, 'old': old_path, 'new': final_path, 'success': True})
                if self._on_photo_updated:
                    self._on_photo_updated(photo)
            else:
                results.append({'id': pid, 'path': old_path, 'success': False, 'error': final_path})

            self._progress_update(task, i + 1, len(photo_ids))

        return {'renamed_count': len([r for r in results if r.get('success')]), 'details': results}

    def _handle_move(self, task: Task) -> dict:
        target_dir = task.params.get('target_directory', '')
        keep_only = task.params.get('keep_only', False)
        photo_ids = task.photo_ids
        results = []

        if keep_only:
            photo_ids = [pid for pid in photo_ids
                         if self._photos_store.get(pid) and self._photos_store[pid].status == PhotoStatus.KEEP]

        for i, pid in enumerate(photo_ids):
            self._pause_event.wait()
            photo = self._photos_store.get(pid)
            if not photo:
                continue

            old_path = photo.file_path
            new_path = os.path.join(target_dir, photo.file_name)

            success, final_path = PhotoUtils.safe_move(old_path, new_path)
            if success:
                photo.file_path = final_path
                results.append({'id': pid, 'old': old_path, 'new': final_path, 'success': True})
                if self._on_photo_updated:
                    self._on_photo_updated(photo)
            else:
                results.append({'id': pid, 'path': old_path, 'success': False, 'error': final_path})

            self._progress_update(task, i + 1, len(photo_ids))

        return {'moved_count': len([r for r in results if r.get('success')]), 'details': results}

    def _handle_copy(self, task: Task) -> dict:
        target_dir = task.params.get('target_directory', '')
        photo_ids = task.photo_ids
        results = []

        for i, pid in enumerate(photo_ids):
            self._pause_event.wait()
            photo = self._photos_store.get(pid)
            if not photo:
                continue

            source_path = photo.file_path
            target_path = os.path.join(target_dir, photo.file_name)

            success, final_path = PhotoUtils.safe_copy(source_path, target_path)
            results.append({
                'id': pid, 'source': source_path,
                'target': final_path if success else target_path,
                'success': success,
                'error': '' if success else final_path
            })

            self._progress_update(task, i + 1, len(photo_ids))

        return {'copied_count': len([r for r in results if r.get('success')]), 'details': results}

    def _handle_delete(self, task: Task) -> dict:
        photo_ids = task.photo_ids
        results = []

        try:
            from send2trash import send2trash
            use_trash = True
        except ImportError:
            use_trash = False

        for i, pid in enumerate(photo_ids):
            self._pause_event.wait()
            photo = self._photos_store.get(pid)
            if not photo:
                continue

            path = photo.file_path
            success = False
            error = ''
            try:
                if use_trash:
                    send2trash(path)
                else:
                    os.remove(path)
                success = True
                if pid in self._photos_store:
                    del self._photos_store[pid]
            except Exception as e:
                error = str(e)

            results.append({'id': pid, 'path': path, 'success': success, 'error': error})
            self._progress_update(task, i + 1, len(photo_ids))

        return {'deleted_count': len([r for r in results if r.get('success')]), 'details': results}

    def _handle_compress(self, task: Task) -> dict:
        target_dir = task.params.get('target_directory', '')
        quality = task.params.get('quality', 85)
        max_width = task.params.get('max_width')
        photo_ids = task.photo_ids
        results = []

        for i, pid in enumerate(photo_ids):
            self._pause_event.wait()
            photo = self._photos_store.get(pid)
            if not photo:
                continue

            base, ext = os.path.splitext(photo.file_name)
            output_path = os.path.join(target_dir, f"{base}_compressed.jpg")

            success = PhotoUtils.compress_image(photo.file_path, output_path, quality, max_width)
            results.append({
                'id': pid, 'source': photo.file_path,
                'target': output_path, 'success': success
            })

            self._progress_update(task, i + 1, len(photo_ids))

        return {'compressed_count': len([r for r in results if r.get('success')]), 'details': results}

    def _handle_add_tag(self, task: Task) -> dict:
        tag = task.params.get('tag')
        photo_ids = task.photo_ids
        count = 0

        for i, pid in enumerate(photo_ids):
            self._pause_event.wait()
            photo = self._photos_store.get(pid)
            if photo and tag:
                photo.add_tag(tag)
                count += 1
                if self._on_photo_updated:
                    self._on_photo_updated(photo)
            self._progress_update(task, i + 1, len(photo_ids))

        return {'tagged_count': count}

    def _handle_remove_tag(self, task: Task) -> dict:
        tag = task.params.get('tag')
        photo_ids = task.photo_ids
        count = 0

        for i, pid in enumerate(photo_ids):
            self._pause_event.wait()
            photo = self._photos_store.get(pid)
            if photo and tag:
                photo.remove_tag(tag)
                count += 1
                if self._on_photo_updated:
                    self._on_photo_updated(photo)
            self._progress_update(task, i + 1, len(photo_ids))

        return {'untagged_count': count}

    def _handle_generate_manifest(self, task: Task) -> dict:
        output_path = task.params.get('output_path', '')
        photo_ids = task.photo_ids
        photos = [self._photos_store[pid] for pid in photo_ids if pid in self._photos_store]

        success = PhotoUtils.generate_manifest(photos, output_path)
        self._progress_update(task, 1, 1)

        return {'success': success, 'output_path': output_path, 'photo_count': len(photos)}

    def _handle_detect_duplicates(self, task: Task) -> dict:
        photo_ids = task.photo_ids
        photos = [self._photos_store[pid] for pid in photo_ids if pid in self._photos_store]

        def progress_cb(current, total):
            self._progress_update(task, current, total)

        duplicates = DuplicateDetector.detect_duplicates(photos, progress_cb)

        dup_photos = []
        for group in duplicates.values():
            dup_photos.extend([p.id for p in group])

        return {
            'duplicate_group_count': len(duplicates),
            'duplicate_photo_count': len(dup_photos),
            'duplicate_photo_ids': dup_photos
        }

    def pause(self):
        self._pause_event.clear()
        if self._current_task:
            self._current_task.is_paused = True

    def resume(self):
        self._pause_event.set()
        if self._current_task:
            self._current_task.is_paused = False

    def cancel_all(self):
        self._stop_event.set()
        with self._lock:
            self._queue.clear()

    def get_pending_tasks(self) -> List[Task]:
        with self._lock:
            return list(self._queue)

    def get_current_task(self) -> Optional[Task]:
        return self._current_task

    def get_completed_tasks(self) -> List[Task]:
        return list(self._completed)

    def get_all_tasks(self) -> List[Task]:
        tasks = []
        current = self.get_current_task()
        if current:
            tasks.append(current)
        tasks.extend(self.get_pending_tasks())
        tasks.extend(reversed(self.get_completed_tasks()))
        return tasks

    def is_paused(self) -> bool:
        return not self._pause_event.is_set()

    def is_running(self) -> bool:
        return self._current_task is not None or len(self._queue) > 0
