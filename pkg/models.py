from datetime import datetime, timezone
import uuid
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class AdminUser(UserMixin, TimestampMixin, db.Model):
    __tablename__ = 'admin_users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class BirthdaySettings(TimestampMixin, db.Model):
    __tablename__ = 'birthday_settings'
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False, default='chioma')
    birthday_date = db.Column(db.Date, nullable=False)
    unlock_time = db.Column(db.String(10), nullable=False, default='00:00')
    timezone = db.Column(db.String(50), nullable=False, default='Africa/Lagos')
    access_code_hash = db.Column(db.String(255), nullable=False)
    access_code_encrypted = db.Column(db.Text, nullable=True)
    birthday_title = db.Column(db.String(200), nullable=False, default='Happy Birthday, Chioma Erica Alamu!')


class MotherProfile(TimestampMixin, db.Model):
    __tablename__ = 'mother_profiles'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(160), nullable=False, default='Chioma Erica Alamu')
    public_biography = db.Column(db.Text, nullable=False, default='')
    private_biography = db.Column(db.Text, nullable=False, default='')
    interests = db.Column(db.Text, nullable=False, default='')
    profile_photo_id = db.Column(db.Integer, db.ForeignKey('photos.id'), nullable=True)


class BirthdayContent(TimestampMixin, db.Model):
    __tablename__ = 'birthday_contents'
    id = db.Column(db.Integer, primary_key=True)
    content_key = db.Column(db.String(80), unique=True, nullable=False)
    stage_number = db.Column(db.Integer, nullable=False, default=0)
    title = db.Column(db.String(200), nullable=False, default='')
    body = db.Column(db.Text, nullable=False, default='')
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    display_order = db.Column(db.Integer, nullable=False, default=0)


class AppreciationCard(TimestampMixin, db.Model):
    __tablename__ = 'appreciation_cards'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    body = db.Column(db.Text, nullable=False)
    icon = db.Column(db.String(80), nullable=False, default='fa-heart')
    audience = db.Column(db.String(20), nullable=False, default='private')
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    display_order = db.Column(db.Integer, nullable=False, default=0)


class PhotoCategory(TimestampMixin, db.Model):
    __tablename__ = 'photo_categories'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=False, default='')


class Photo(TimestampMixin, db.Model):
    __tablename__ = 'photos'
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('photo_categories.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    storage_path = db.Column(db.String(500), nullable=False)
    thumbnail_path = db.Column(db.String(500), nullable=True)
    caption = db.Column(db.String(500), nullable=False, default='')
    visibility = db.Column(db.String(20), nullable=False, default='PRIVATE')
    file_size = db.Column(db.Integer, nullable=False, default=0)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    share_ref = db.Column(db.String(32), nullable=False, unique=True, default=lambda: uuid.uuid4().hex)
    category = db.relationship('PhotoCategory')


class ExperienceShare(TimestampMixin, db.Model):
    __tablename__ = 'experience_shares'
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(20), nullable=False, unique=True)
    enabled = db.Column(db.Boolean, nullable=False, default=False)
    token_hash = db.Column(db.String(64), nullable=True, unique=True)
    token_encrypted = db.Column(db.Text, nullable=True)


class MusicCategory(TimestampMixin, db.Model):
    __tablename__ = 'music_categories'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)


class MusicTrack(TimestampMixin, db.Model):
    __tablename__ = 'music_tracks'
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('music_categories.id'), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    artist = db.Column(db.String(160), nullable=False, default='')
    filename = db.Column(db.String(255), nullable=False)
    storage_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer, nullable=False, default=0)
    playback_seconds = db.Column(db.Integer, nullable=False, default=180)
    random_start = db.Column(db.Boolean, nullable=False, default=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    category = db.relationship('MusicCategory')


class VisitorMessage(TimestampMixin, db.Model):
    __tablename__ = 'visitor_messages'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    photo_path = db.Column(db.String(500), nullable=True)
    approved = db.Column(db.Boolean, nullable=False, default=True)


class PrivateProgress(TimestampMixin, db.Model):
    __tablename__ = 'private_progress'
    id = db.Column(db.Integer, primary_key=True)
    visitor_token = db.Column(db.String(128), unique=True, nullable=False)
    current_stage = db.Column(db.Integer, nullable=False, default=1)
    completed_stages = db.Column(db.Text, nullable=False, default='')
    completed = db.Column(db.Boolean, nullable=False, default=False)


class PublicPageSettings(TimestampMixin, db.Model):
    __tablename__ = 'public_page_settings'
    id = db.Column(db.Integer, primary_key=True)
    sharing_title = db.Column(db.String(200), nullable=False, default='Celebrate Chioma Erica Alamu ❤️')
    sharing_description = db.Column(db.String(500), nullable=False, default='A beautiful woman. A beautiful story. A birthday worth celebrating.')
    preview_photo_id = db.Column(db.Integer, db.ForeignKey('photos.id'), nullable=True)
    welcome_message = db.Column(db.Text, nullable=False, default='Today, we’re celebrating someone special.')


class AppearanceSettings(TimestampMixin, db.Model):
    __tablename__ = 'appearance_settings'
    id = db.Column(db.Integer, primary_key=True)
    primary_color = db.Column(db.String(20), nullable=False, default='#7a1835')
    accent_color = db.Column(db.String(20), nullable=False, default='#d4af37')
    animation_enabled = db.Column(db.Boolean, nullable=False, default=True)
    reduced_motion = db.Column(db.Boolean, nullable=False, default=False)
    crossfade_seconds = db.Column(db.Integer, nullable=False, default=0)
    now_playing_seconds = db.Column(db.Integer, nullable=False, default=6)


class WaitingMessage(TimestampMixin, db.Model):
    __tablename__ = 'waiting_messages'
    id = db.Column(db.Integer, primary_key=True)
    message = db.Column(db.String(300), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    display_order = db.Column(db.Integer, nullable=False, default=0)
