import os
import io
import re
import shutil
import tempfile
from datetime import datetime
from typing import List, Optional, Tuple, Callable
from pathlib import Path

from PIL import Image, ExifTags, ImageOps

try:
    import piexif
    HAS_PIEXIF = True
except ImportError:
    HAS_PIEXIF = False

from .models import Photo, PhotoStatus


SUPPORTED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.tif', '.webp', '.heic', '.raw'}


class PhotoUtils:
    THUMBNAIL_SIZE = (256, 256)
    PREVIEW_SIZE = (800, 800)

    @staticmethod
    def is_supported_image(file_path: str) -> bool:
        ext = os.path.splitext(file_path)[1].lower()
        return ext in SUPPORTED_EXTENSIONS

    @staticmethod
    def scan_directory(directory: str, recursive: bool = True,
                       progress_callback: Optional[Callable[[int, int, str], None]] = None) -> List[str]:
        image_files = []
        all_files = []

        if recursive:
            for root, dirs, files in os.walk(directory):
                for f in files:
                    fp = os.path.join(root, f)
                    if PhotoUtils.is_supported_image(fp):
                        all_files.append(fp)
        else:
            for f in os.listdir(directory):
                fp = os.path.join(directory, f)
                if os.path.isfile(fp) and PhotoUtils.is_supported_image(fp):
                    all_files.append(fp)

        total = len(all_files)
        for i, fp in enumerate(all_files):
            image_files.append(fp)
            if progress_callback:
                progress_callback(i + 1, total, fp)

        return image_files

    @staticmethod
    def read_exif(file_path: str) -> dict:
        exif_data = {}
        try:
            with Image.open(file_path) as img:
                exif = img._getexif()
                if exif:
                    for tag_id, value in exif.items():
                        tag = ExifTags.TAGS.get(tag_id, tag_id)
                        exif_data[tag] = value
        except Exception:
            pass
        return exif_data

    @staticmethod
    def get_datetime_taken(file_path: str) -> Optional[datetime]:
        exif = PhotoUtils.read_exif(file_path)
        date_tags = ['DateTimeOriginal', 'DateTimeDigitized', 'DateTime']
        for tag in date_tags:
            if tag in exif:
                try:
                    return datetime.strptime(str(exif[tag]), '%Y:%m:%d %H:%M:%S')
                except (ValueError, TypeError):
                    continue
        try:
            mtime = os.path.getmtime(file_path)
            return datetime.fromtimestamp(mtime)
        except Exception:
            return None

    @staticmethod
    def get_image_dimensions(file_path: str) -> Tuple[int, int]:
        try:
            with Image.open(file_path) as img:
                return img.width, img.height
        except Exception:
            return 0, 0

    @staticmethod
    def generate_thumbnail(file_path: str, output_dir: Optional[str] = None,
                           size: Tuple[int, int] = THUMBNAIL_SIZE) -> Optional[str]:
        try:
            with Image.open(file_path) as img:
                img = ImageOps.exif_transpose(img)
                img.thumbnail(size, Image.LANCZOS)

                if output_dir is None:
                    output_dir = tempfile.gettempdir()
                os.makedirs(output_dir, exist_ok=True)

                base_name = os.path.splitext(os.path.basename(file_path))[0]
                thumb_path = os.path.join(output_dir, f"{base_name}_thumb.jpg")

                if img.mode in ('RGBA', 'P'):
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')

                img.save(thumb_path, 'JPEG', quality=85)
                return thumb_path
        except Exception:
            return None

    @staticmethod
    def create_photo_from_file(file_path: str, thumbnail_dir: Optional[str] = None) -> Optional[Photo]:
        if not os.path.isfile(file_path) or not PhotoUtils.is_supported_image(file_path):
            return None

        photo = Photo()
        photo.file_path = os.path.abspath(file_path)
        photo.file_name = os.path.basename(file_path)
        photo.file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0

        width, height = PhotoUtils.get_image_dimensions(file_path)
        photo.width = width
        photo.height = height

        photo.taken_at = PhotoUtils.get_datetime_taken(file_path)
        photo.thumbnail_path = PhotoUtils.generate_thumbnail(file_path, thumbnail_dir)

        return photo

    @staticmethod
    def compress_image(file_path: str, output_path: str, quality: int = 85,
                       max_width: Optional[int] = None) -> bool:
        try:
            with Image.open(file_path) as img:
                img = ImageOps.exif_transpose(img)

                if max_width and img.width > max_width:
                    ratio = max_width / img.width
                    new_height = int(img.height * ratio)
                    img = img.resize((max_width, new_height), Image.LANCZOS)

                if img.mode in ('RGBA', 'P'):
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')

                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                img.save(output_path, 'JPEG', quality=quality)
                return True
        except Exception:
            return False

    @staticmethod
    def safe_move(source: str, target: str, overwrite: bool = False) -> Tuple[bool, str]:
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.exists(target):
                if overwrite:
                    os.remove(target)
                else:
                    base, ext = os.path.splitext(target)
                    counter = 1
                    while os.path.exists(f"{base}_{counter}{ext}"):
                        counter += 1
                    target = f"{base}_{counter}{ext}"
            shutil.move(source, target)
            return True, target
        except Exception as e:
            return False, str(e)

    @staticmethod
    def safe_copy(source: str, target: str, overwrite: bool = False) -> Tuple[bool, str]:
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.exists(target):
                if overwrite:
                    os.remove(target)
                else:
                    base, ext = os.path.splitext(target)
                    counter = 1
                    while os.path.exists(f"{base}_{counter}{ext}"):
                        counter += 1
                    target = f"{base}_{counter}{ext}"
            shutil.copy2(source, target)
            return True, target
        except Exception as e:
            return False, str(e)

    @staticmethod
    def apply_rename_pattern(photo: Photo, pattern: str, index: int = 0) -> str:
        base, ext = os.path.splitext(photo.file_name)
        date_str = photo.taken_at.strftime('%Y%m%d') if photo.taken_at else 'unknown'
        time_str = photo.taken_at.strftime('%H%M%S') if photo.taken_at else '000000'

        replacements = {
            '{name}': base,
            '{ext}': ext,
            '{date}': date_str,
            '{time}': time_str,
            '{datetime}': f"{date_str}_{time_str}",
            '{index}': f"{index:04d}",
            '{index2}': f"{index:02d}",
            '{width}': str(photo.width),
            '{height}': str(photo.height),
            '{resolution}': photo.resolution,
        }

        result = pattern
        for key, value in replacements.items():
            result = result.replace(key, value)

        if not os.path.splitext(result)[1]:
            result += ext

        return result

    @staticmethod
    def format_file_size(size_bytes: int) -> str:
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"

    @staticmethod
    def generate_manifest(photos: List[Photo], output_path: str) -> bool:
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("照片交付清单\n")
                f.write("=" * 60 + "\n")
                f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"照片总数: {len(photos)}\n\n")
                f.write("-" * 60 + "\n\n")

                for i, photo in enumerate(photos, 1):
                    f.write(f"{i}. {photo.file_name}\n")
                    f.write(f"   尺寸: {photo.resolution}\n")
                    f.write(f"   大小: {PhotoUtils.format_file_size(photo.file_size)}\n")
                    if photo.taken_at:
                        f.write(f"   拍摄时间: {photo.taken_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    if photo.tags:
                        tag_names = ', '.join([t.name for t in photo.tags])
                        f.write(f"   标签: {tag_names}\n")
                    f.write("\n")

                total_size = sum(p.file_size for p in photos)
                f.write("-" * 60 + "\n")
                f.write(f"总大小: {PhotoUtils.format_file_size(total_size)}\n")
            return True
        except Exception:
            return False

    @staticmethod
    def group_by_date(photos: List[Photo]) -> dict:
        groups = {}
        for photo in photos:
            if photo.taken_at:
                key = photo.taken_at.strftime('%Y-%m-%d')
            else:
                key = '未知日期'
            if key not in groups:
                groups[key] = []
            groups[key].append(photo)
        return dict(sorted(groups.items(), reverse=True))

    @staticmethod
    def group_by_resolution(photos: List[Photo]) -> dict:
        groups = {}
        for photo in photos:
            key = photo.resolution if photo.width > 0 else '未知尺寸'
            if key not in groups:
                groups[key] = []
            groups[key].append(photo)
        return groups

    @staticmethod
    def group_by_status(photos: List[Photo]) -> dict:
        groups = {}
        for photo in photos:
            key = photo.status.value
            if key not in groups:
                groups[key] = []
            groups[key].append(photo)
        return groups
