import os
import uuid
import hashlib
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


class PhotoStatus(Enum):
    UNDECIDED = "undecided"
    KEEP = "keep"
    REJECT = "reject"


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskType(Enum):
    IMPORT = "import"
    RENAME = "rename"
    MOVE = "move"
    COPY = "copy"
    DELETE = "delete"
    COMPRESS = "compress"
    ADD_TAG = "add_tag"
    REMOVE_TAG = "remove_tag"
    GENERATE_MANIFEST = "generate_manifest"
    DETECT_DUPLICATES = "detect_duplicates"


@dataclass
class Tag:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    color: str = "#3498db"
    created_at: datetime = field(default_factory=datetime.now)

    def __hash__(self):
        return hash(self.id)

    def __eq__(self, other):
        if isinstance(other, Tag):
            return self.id == other.id
        return False


@dataclass
class Photo:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    file_path: str = ""
    file_name: str = ""
    file_size: int = 0
    width: int = 0
    height: int = 0
    taken_at: Optional[datetime] = None
    imported_at: datetime = field(default_factory=datetime.now)
    status: PhotoStatus = PhotoStatus.UNDECIDED
    tags: List[Tag] = field(default_factory=list)
    thumbnail_path: Optional[str] = None
    file_hash: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    duplicate_group_id: Optional[str] = None

    @property
    def extension(self) -> str:
        return os.path.splitext(self.file_name)[1].lower()

    @property
    def resolution(self) -> str:
        return f"{self.width}x{self.height}"

    @property
    def aspect_ratio(self) -> float:
        if self.height > 0:
            return self.width / self.height
        return 0.0

    @property
    def is_landscape(self) -> bool:
        return self.width >= self.height

    def compute_hash(self) -> str:
        if self.file_hash:
            return self.file_hash
        hash_md5 = hashlib.md5()
        try:
            with open(self.file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            self.file_hash = hash_md5.hexdigest()
        except Exception:
            self.file_hash = ""
        return self.file_hash

    def add_tag(self, tag: Tag):
        if tag not in self.tags:
            self.tags.append(tag)

    def remove_tag(self, tag: Tag):
        if tag in self.tags:
            self.tags.remove(tag)


@dataclass
class Task:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_type: TaskType = TaskType.IMPORT
    name: str = ""
    description: str = ""
    status: TaskStatus = TaskStatus.PENDING
    progress: int = 0
    total: int = 0
    photo_ids: List[str] = field(default_factory=list)
    params: Dict[str, Any] = field(default_factory=dict)
    result: Dict[str, Any] = field(default_factory=dict)
    error_message: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    is_paused: bool = False

    @property
    def is_finished(self) -> bool:
        return self.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]


@dataclass
class RulePreset:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    rename_pattern: str = ""
    target_directory: str = ""
    tags: List[str] = field(default_factory=list)
    keep_only: bool = False
    compress_quality: int = 85
    created_at: datetime = field(default_factory=datetime.now)
    used_count: int = 0


@dataclass
class HistoryRecord:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    action: str = ""
    description: str = ""
    photo_count: int = 0
    timestamp: datetime = field(default_factory=datetime.now)
    details: Dict[str, Any] = field(default_factory=dict)
    rule_preset_id: Optional[str] = None
    can_undo: bool = True


@dataclass
class UndoAction:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    action_type: str = ""
    description: str = ""
    forward_data: Dict[str, Any] = field(default_factory=dict)
    backward_data: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
