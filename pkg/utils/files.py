import os
import uuid
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

PHOTO_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp'}
AUDIO_EXTENSIONS = {'mp3', 'm4a', 'wav', 'aac'}


def extension_allowed(filename, allowed):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed


def save_photo(file_storage, instance_path):
    if not extension_allowed(file_storage.filename, PHOTO_EXTENSIONS):
        raise ValueError('Only JPG, PNG and WebP photographs are allowed.')

    original = secure_filename(file_storage.filename)
    filename = f"{uuid.uuid4().hex}_{original}"
    photo_dir = os.path.join(instance_path, 'uploads', 'photos')
    thumb_dir = os.path.join(instance_path, 'uploads', 'thumbnails')
    os.makedirs(photo_dir, exist_ok=True)
    os.makedirs(thumb_dir, exist_ok=True)

    storage_path = os.path.join(photo_dir, filename)
    file_storage.save(storage_path)

    thumbnail_path = None
    try:
        with Image.open(storage_path) as image:
            image = image.convert('RGB')
            image.thumbnail((900, 900), Image.Resampling.LANCZOS)
            thumb_path = os.path.join(thumb_dir, filename.rsplit('.', 1)[0] + '.jpg')
            image.save(thumb_path, 'JPEG', quality=82, optimize=True)
            thumbnail_path = thumb_path
    except (OSError, UnidentifiedImageError, ValueError, Image.DecompressionBombError) as error:
        if os.path.exists(storage_path):
            os.remove(storage_path)
        if 'thumb_path' in locals() and os.path.exists(thumb_path):
            os.remove(thumb_path)
        raise ValueError('The selected photograph could not be decoded as a valid image.') from error

    return filename, storage_path, thumbnail_path, os.path.getsize(storage_path)


def save_audio(file_storage, instance_path):
    if not extension_allowed(file_storage.filename, AUDIO_EXTENSIONS):
        raise ValueError('Only MP3, M4A, WAV and AAC audio files are allowed.')

    original = secure_filename(file_storage.filename)
    filename = f"{uuid.uuid4().hex}_{original}"
    audio_dir = os.path.join(instance_path, 'uploads', 'music')
    os.makedirs(audio_dir, exist_ok=True)
    storage_path = os.path.join(audio_dir, filename)
    file_storage.save(storage_path)
    return filename, storage_path, os.path.getsize(storage_path)
