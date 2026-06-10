import os
import shutil
from typing import List, Optional, Dict, Callable

from .models import UndoAction, Photo, PhotoStatus
from .photo_utils import PhotoUtils


class UndoManager:
    def __init__(self, max_history: int = 50):
        self._undo_stack: List[UndoAction] = []
        self._redo_stack: List[UndoAction] = []
        self._max_history = max_history
        self._photos_store: Dict[str, Photo] = {}
        self._on_photo_updated: Optional[Callable[[Photo], None]] = None

    def set_photos_store(self, store: Dict[str, Photo]):
        self._photos_store = store

    def set_callback(self, on_photo_updated: Callable[[Photo], None]):
        self._on_photo_updated = on_photo_updated

    def push_action(self, action: UndoAction):
        self._undo_stack.append(action)
        self._redo_stack.clear()
        if len(self._undo_stack) > self._max_history:
            self._undo_stack.pop(0)

    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    def undo(self) -> Optional[UndoAction]:
        if not self.can_undo():
            return None

        action = self._undo_stack.pop()
        self._execute_undo(action)
        self._redo_stack.append(action)
        return action

    def redo(self) -> Optional[UndoAction]:
        if not self.can_redo():
            return None

        action = self._redo_stack.pop()
        self._execute_redo(action)
        self._undo_stack.append(action)
        return action

    def _execute_undo(self, action: UndoAction):
        action_type = action.action_type
        data = action.backward_data

        if action_type == 'rename':
            self._undo_rename(data)
        elif action_type == 'move':
            self._undo_move(data)
        elif action_type == 'status_change':
            self._undo_status_change(data)
        elif action_type == 'tag_change':
            self._undo_tag_change(data)
        elif action_type == 'delete':
            self._undo_delete(data)

    def _execute_redo(self, action: UndoAction):
        action_type = action.action_type
        data = action.forward_data

        if action_type == 'rename':
            self._redo_rename(data)
        elif action_type == 'move':
            self._redo_move(data)
        elif action_type == 'status_change':
            self._redo_status_change(data)
        elif action_type == 'tag_change':
            self._redo_tag_change(data)
        elif action_type == 'delete':
            self._redo_delete(data)

    def _undo_rename(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            old_name = change.get('old')
            new_name = change.get('new')
            photo = self._photos_store.get(pid)
            if photo and os.path.exists(new_name):
                try:
                    os.rename(new_name, old_name)
                    photo.file_path = old_name
                    photo.file_name = os.path.basename(old_name)
                    if self._on_photo_updated:
                        self._on_photo_updated(photo)
                except Exception:
                    pass

    def _redo_rename(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            old_name = change.get('old')
            new_name = change.get('new')
            photo = self._photos_store.get(pid)
            if photo and os.path.exists(old_name):
                try:
                    os.rename(old_name, new_name)
                    photo.file_path = new_name
                    photo.file_name = os.path.basename(new_name)
                    if self._on_photo_updated:
                        self._on_photo_updated(photo)
                except Exception:
                    pass

    def _undo_move(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            source = change.get('source')
            target = change.get('target')
            photo = self._photos_store.get(pid)
            if photo and os.path.exists(target):
                try:
                    os.makedirs(os.path.dirname(source), exist_ok=True)
                    shutil.move(target, source)
                    photo.file_path = source
                    photo.file_name = os.path.basename(source)
                    if self._on_photo_updated:
                        self._on_photo_updated(photo)
                except Exception:
                    pass

    def _redo_move(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            source = change.get('source')
            target = change.get('target')
            photo = self._photos_store.get(pid)
            if photo and os.path.exists(source):
                try:
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    shutil.move(source, target)
                    photo.file_path = target
                    photo.file_name = os.path.basename(target)
                    if self._on_photo_updated:
                        self._on_photo_updated(photo)
                except Exception:
                    pass

    def _undo_status_change(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            old_status = change.get('old_status')
            photo = self._photos_store.get(pid)
            if photo:
                photo.status = PhotoStatus(old_status)
                if self._on_photo_updated:
                    self._on_photo_updated(photo)

    def _redo_status_change(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            new_status = change.get('new_status')
            photo = self._photos_store.get(pid)
            if photo:
                photo.status = PhotoStatus(new_status)
                if self._on_photo_updated:
                    self._on_photo_updated(photo)

    def _undo_tag_change(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            photo = self._photos_store.get(pid)
            if not photo:
                continue
            added_tag_ids = change.get('added', [])
            removed_tags = change.get('removed_tags', [])
            from .models import Tag
            photo.tags = [t for t in photo.tags if t.id not in added_tag_ids]
            for tag_data in removed_tags:
                tag = Tag(id=tag_data.get('id', ''), name=tag_data.get('name', ''), color=tag_data.get('color', ''))
                photo.tags.append(tag)
            if self._on_photo_updated:
                self._on_photo_updated(photo)

    def _redo_tag_change(self, data: dict):
        changes = data.get('changes', [])
        for change in changes:
            pid = change.get('id')
            photo = self._photos_store.get(pid)
            if not photo:
                continue
            added_tags_data = change.get('added_tags', [])
            removed_tag_ids = change.get('removed', [])
            from .models import Tag
            for tag_data in added_tags_data:
                tag = Tag(id=tag_data.get('id', ''), name=tag_data.get('name', ''), color=tag_data.get('color', ''))
                photo.add_tag(tag)
            photo.tags = [t for t in photo.tags if t.id not in removed_tag_ids]
            if self._on_photo_updated:
                self._on_photo_updated(photo)

    def _undo_delete(self, data: dict):
        changes = data.get('changes', [])
        restored = []
        try:
            from send2trash import send2trash
        except ImportError:
            send2trash = None

        for change in changes:
            pid = change.get('id')
            backup_path = change.get('backup_path')
            original_path = change.get('original_path')
            if backup_path and os.path.exists(backup_path):
                try:
                    os.makedirs(os.path.dirname(original_path), exist_ok=True)
                    shutil.move(backup_path, original_path)
                    photo_data = change.get('photo_data', {})
                    photo = Photo(
                        id=pid,
                        file_path=original_path,
                        file_name=os.path.basename(original_path),
                        file_size=photo_data.get('file_size', 0),
                        width=photo_data.get('width', 0),
                        height=photo_data.get('height', 0),
                        status=PhotoStatus(photo_data.get('status', 'undecided'))
                    )
                    self._photos_store[pid] = photo
                    restored.append(pid)
                    if self._on_photo_updated:
                        self._on_photo_updated(photo)
                except Exception:
                    pass

    def _redo_delete(self, data: dict):
        changes = data.get('changes', [])
        try:
            from send2trash import send2trash
            use_trash = True
        except ImportError:
            use_trash = False

        for change in changes:
            pid = change.get('id')
            original_path = change.get('original_path')
            backup_path = change.get('backup_path')
            photo = self._photos_store.get(pid)
            if photo and os.path.exists(original_path):
                try:
                    os.makedirs(os.path.dirname(backup_path), exist_ok=True)
                    shutil.move(original_path, backup_path)
                    if pid in self._photos_store:
                        del self._photos_store[pid]
                except Exception:
                    pass

    def clear(self):
        self._undo_stack.clear()
        self._redo_stack.clear()

    @staticmethod
    def create_rename_action(changes: List[dict], description: str = "重命名文件") -> UndoAction:
        return UndoAction(
            action_type='rename',
            description=description,
            forward_data={'changes': changes},
            backward_data={'changes': changes}
        )

    @staticmethod
    def create_move_action(changes: List[dict], description: str = "移动文件") -> UndoAction:
        return UndoAction(
            action_type='move',
            description=description,
            forward_data={'changes': changes},
            backward_data={'changes': changes}
        )

    @staticmethod
    def create_status_action(changes: List[dict], description: str = "修改状态") -> UndoAction:
        return UndoAction(
            action_type='status_change',
            description=description,
            forward_data={'changes': changes},
            backward_data={'changes': changes}
        )

    @staticmethod
    def create_tag_action(changes: List[dict], description: str = "修改标签") -> UndoAction:
        return UndoAction(
            action_type='tag_change',
            description=description,
            forward_data={'changes': changes},
            backward_data={'changes': changes}
        )
