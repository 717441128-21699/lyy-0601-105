import os
import hashlib
from typing import List, Dict, Callable, Optional
from collections import defaultdict

from .models import Photo


class DuplicateDetector:
    @staticmethod
    def fast_hash(file_path: str, chunk_size: int = 8192) -> str:
        hash_md5 = hashlib.md5()
        try:
            file_size = os.path.getsize(file_path)
            with open(file_path, "rb") as f:
                if file_size > chunk_size * 4:
                    f.seek(0)
                    hash_md5.update(f.read(chunk_size))
                    f.seek(file_size // 2)
                    hash_md5.update(f.read(chunk_size))
                    f.seek(-chunk_size, 2)
                    hash_md5.update(f.read(chunk_size))
                else:
                    for chunk in iter(lambda: f.read(chunk_size), b""):
                        hash_md5.update(chunk)
        except Exception:
            return ""
        return hash_md5.hexdigest()

    @staticmethod
    def full_hash(file_path: str, chunk_size: int = 65536) -> str:
        hash_md5 = hashlib.md5()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(chunk_size), b""):
                    hash_md5.update(chunk)
        except Exception:
            return ""
        return hash_md5.hexdigest()

    @staticmethod
    def detect_duplicates(photos: List[Photo],
                          progress_callback: Optional[Callable[[int, int], None]] = None,
                          use_fast_hash: bool = True) -> Dict[str, List[Photo]]:
        size_groups: Dict[int, List[Photo]] = defaultdict(list)
        for photo in photos:
            if photo.file_size > 0:
                size_groups[photo.file_size].append(photo)

        potential_duplicates = []
        for size, group in size_groups.items():
            if len(group) > 1:
                potential_duplicates.extend(group)

        total = len(potential_duplicates)
        processed = 0
        hash_groups: Dict[str, List[Photo]] = defaultdict(list)

        for photo in potential_duplicates:
            if use_fast_hash:
                file_hash = DuplicateDetector.fast_hash(photo.file_path)
            else:
                file_hash = photo.compute_hash()

            if file_hash:
                photo.file_hash = file_hash
                hash_groups[file_hash].append(photo)

            processed += 1
            if progress_callback:
                progress_callback(processed, total)

        duplicates = {}
        group_id = 0
        for file_hash, group in hash_groups.items():
            if len(group) > 1:
                group_key = f"dup_{group_id}"
                for photo in group:
                    photo.duplicate_group_id = group_key
                duplicates[group_key] = group
                group_id += 1

        return duplicates

    @staticmethod
    def find_best_keep_candidate(photos: List[Photo]) -> Optional[Photo]:
        if not photos:
            return None

        def score(photo: Photo) -> tuple:
            pixel_count = photo.width * photo.height
            resolution_score = pixel_count
            size_score = photo.file_size
            newer = photo.taken_at.timestamp() if photo.taken_at else 0
            return (resolution_score, size_score, newer)

        return max(photos, key=score)

    @staticmethod
    def mark_duplicates_for_deletion(duplicate_groups: Dict[str, List[Photo]]) -> List[Photo]:
        to_delete = []
        for group_id, photos in duplicate_groups.items():
            keep = DuplicateDetector.find_best_keep_candidate(photos)
            for photo in photos:
                if photo != keep:
                    from .models import PhotoStatus
                    photo.status = PhotoStatus.REJECT
                    to_delete.append(photo)
                elif keep:
                    from .models import PhotoStatus
                    keep.status = PhotoStatus.KEEP
        return to_delete
