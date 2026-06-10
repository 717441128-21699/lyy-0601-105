import os
import json
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path

from .models import HistoryRecord, RulePreset, Tag


class HistoryManager:
    def __init__(self, data_dir: str = None):
        if data_dir is None:
            data_dir = os.path.join(str(Path.home()), '.photo_organizer')
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)

        self._history_file = os.path.join(self.data_dir, 'history.json')
        self._presets_file = os.path.join(self.data_dir, 'presets.json')
        self._tags_file = os.path.join(self.data_dir, 'tags.json')

        self._records: List[HistoryRecord] = []
        self._presets: List[RulePreset] = []
        self._tags: Dict[str, Tag] = {}

        self._load()

    def _load(self):
        if os.path.exists(self._history_file):
            try:
                with open(self._history_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._records = []
                    for item in data:
                        record = HistoryRecord(
                            id=item.get('id', ''),
                            action=item.get('action', ''),
                            description=item.get('description', ''),
                            photo_count=item.get('photo_count', 0),
                            timestamp=datetime.fromisoformat(item.get('timestamp', datetime.now().isoformat())),
                            details=item.get('details', {}),
                            rule_preset_id=item.get('rule_preset_id'),
                            can_undo=item.get('can_undo', True)
                        )
                        self._records.append(record)
            except Exception:
                self._records = []

        if os.path.exists(self._presets_file):
            try:
                with open(self._presets_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._presets = []
                    for item in data:
                        preset = RulePreset(
                            id=item.get('id', ''),
                            name=item.get('name', ''),
                            description=item.get('description', ''),
                            rename_pattern=item.get('rename_pattern', ''),
                            target_directory=item.get('target_directory', ''),
                            tags=item.get('tags', []),
                            keep_only=item.get('keep_only', False),
                            compress_quality=item.get('compress_quality', 85),
                            created_at=datetime.fromisoformat(item.get('created_at', datetime.now().isoformat())),
                            used_count=item.get('used_count', 0)
                        )
                        self._presets.append(preset)
            except Exception:
                self._presets = []

        if os.path.exists(self._tags_file):
            try:
                with open(self._tags_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._tags = {}
                    for item in data:
                        tag = Tag(
                            id=item.get('id', ''),
                            name=item.get('name', ''),
                            color=item.get('color', '#3498db'),
                            created_at=datetime.fromisoformat(item.get('created_at', datetime.now().isoformat()))
                        )
                        self._tags[tag.id] = tag
            except Exception:
                self._tags = {}

    def _save_history(self):
        try:
            data = []
            for record in self._records:
                data.append({
                    'id': record.id,
                    'action': record.action,
                    'description': record.description,
                    'photo_count': record.photo_count,
                    'timestamp': record.timestamp.isoformat(),
                    'details': record.details,
                    'rule_preset_id': record.rule_preset_id,
                    'can_undo': record.can_undo
                })
            with open(self._history_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _save_presets(self):
        try:
            data = []
            for preset in self._presets:
                data.append({
                    'id': preset.id,
                    'name': preset.name,
                    'description': preset.description,
                    'rename_pattern': preset.rename_pattern,
                    'target_directory': preset.target_directory,
                    'tags': preset.tags,
                    'keep_only': preset.keep_only,
                    'compress_quality': preset.compress_quality,
                    'created_at': preset.created_at.isoformat(),
                    'used_count': preset.used_count
                })
            with open(self._presets_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _save_tags(self):
        try:
            data = []
            for tag in self._tags.values():
                data.append({
                    'id': tag.id,
                    'name': tag.name,
                    'color': tag.color,
                    'created_at': tag.created_at.isoformat()
                })
            with open(self._tags_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add_record(self, record: HistoryRecord):
        self._records.insert(0, record)
        if len(self._records) > 500:
            self._records = self._records[:500]
        self._save_history()

    def get_records(self, limit: int = 100, action_filter: Optional[str] = None) -> List[HistoryRecord]:
        records = self._records
        if action_filter:
            records = [r for r in records if r.action == action_filter]
        return records[:limit]

    def clear_history(self):
        self._records = []
        self._save_history()

    def create_preset(self, name: str, description: str = '', rename_pattern: str = '',
                      target_directory: str = '', tags: List[str] = None,
                      keep_only: bool = False, compress_quality: int = 85) -> RulePreset:
        preset = RulePreset(
            name=name,
            description=description,
            rename_pattern=rename_pattern,
            target_directory=target_directory,
            tags=tags or [],
            keep_only=keep_only,
            compress_quality=compress_quality
        )
        self._presets.append(preset)
        self._save_presets()
        return preset

    def update_preset(self, preset: RulePreset):
        for i, p in enumerate(self._presets):
            if p.id == preset.id:
                self._presets[i] = preset
                break
        self._save_presets()

    def delete_preset(self, preset_id: str):
        self._presets = [p for p in self._presets if p.id != preset_id]
        self._save_presets()

    def get_presets(self) -> List[RulePreset]:
        return sorted(self._presets, key=lambda p: p.used_count, reverse=True)

    def get_preset(self, preset_id: str) -> Optional[RulePreset]:
        for p in self._presets:
            if p.id == preset_id:
                return p
        return None

    def mark_preset_used(self, preset_id: str):
        preset = self.get_preset(preset_id)
        if preset:
            preset.used_count += 1
            self._save_presets()

    def get_or_create_tag(self, name: str, color: str = '#3498db') -> Tag:
        for tag in self._tags.values():
            if tag.name.lower() == name.lower():
                return tag
        tag = Tag(name=name, color=color)
        self._tags[tag.id] = tag
        self._save_tags()
        return tag

    def get_all_tags(self) -> List[Tag]:
        return sorted(self._tags.values(), key=lambda t: t.name)

    def delete_tag(self, tag_id: str):
        if tag_id in self._tags:
            del self._tags[tag_id]
            self._save_tags()

    def update_tag(self, tag: Tag):
        if tag.id in self._tags:
            self._tags[tag.id] = tag
            self._save_tags()
