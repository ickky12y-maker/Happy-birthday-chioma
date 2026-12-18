import os
import uuid
import io
import random
from datetime import date
from types import SimpleNamespace
from flask import Blueprint, render_template, redirect, url_for, session, request, abort, send_file, jsonify, flash, current_app
from sqlalchemy.orm import contains_eager, joinedload
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.pdfgen import canvas as pdf_canvas
from PIL import Image as PillowImage, ImageDraw as PillowDraw, ImageFont as PillowFont, ImageOps
from werkzeug.security import check_password_hash

from .extensions import db
from .models import BirthdaySettings, MotherProfile, BirthdayContent, AppreciationCard, Photo, MusicCategory, MusicTrack, VisitorMessage, PrivateProgress, PublicPageSettings, AppearanceSettings, WaitingMessage, ExperienceShare
from .forms import VisitorMessageForm
from .utils.timezone import is_birthday_unlocked, birthday_unlock_datetime
from .utils.files import save_photo
from .utils.sharing import token_matches

user_bp = Blueprint('user', __name__)


def get_settings():
    return BirthdaySettings.query.first()


def get_slug():
    settings = get_settings()
    return settings.slug if settings else 'chioma'


def content(key, default=''):
    row = BirthdayContent.query.filter_by(content_key=key, enabled=True).first()
    return row.body if row else default


def family_memory_photos():
    photos = Photo.query.filter(
        Photo.enabled.is_(True),
        Photo.visibility.in_(('PRIVATE', 'PUBLIC_APPROVED')),
    ).order_by(Photo.created_at.desc(), Photo.id.desc()).all()
    unique_photos = []
    seen_paths = set()
    for photo in photos:
        if not photo.storage_path or not os.path.isfile(photo.storage_path):
            current_app.logger.warning('Skipping missing family-memory photo file for photo record %s.', photo.id)
            continue
        storage_key = os.path.normcase(os.path.abspath(photo.storage_path))
        if storage_key not in seen_paths:
            seen_paths.add(storage_key)
            unique_photos.append(photo)
    random.SystemRandom().shuffle(unique_photos)
    return unique_photos


def sharing_is_enabled(kind):
    share = ExperienceShare.query.filter_by(kind=kind).first()
    return bool(share and share.enabled)


def require_experience_share(kind, token=None):
    share = ExperienceShare.query.filter_by(kind=kind).first()
    if token is not None:
        if not token_matches(share, token):
            abort(404)
        return share
    if not (session.get('admin_public_preview') and kind == 'public') and not (share and share.enabled):
        abort(404)
    return share


def progress_token():
    token = session.get('private_token')
    if not token:
        token = uuid.uuid4().hex
        session['private_token'] = token
    progress = PrivateProgress.query.filter_by(visitor_token=token).first()
    if not progress:
        progress = PrivateProgress(visitor_token=token)
        db.session.add(progress)
        db.session.commit()
    return progress


def private_page_context(stage, public_preview=False):
    settings = get_settings()
    if not settings:
        abort(404)
    admin_preview = session.get('admin_private_preview') or session.get('admin_unlock_preview')
    progress = SimpleNamespace(current_stage=stage, completed_stages='', completed=False) if admin_preview else progress_token()
    context = {
        'progress': progress,
        'stage': stage,
    }

    if stage in (1, 2, 3, 4, 5, 8, 11, 12):
        private_photos = Photo.query.options(
            joinedload(Photo.category)
        ).filter(
            Photo.visibility.in_(('PRIVATE', 'PUBLIC_APPROVED')),
            Photo.enabled.is_(True),
        ).order_by(Photo.created_at.desc()).all()
        private_photos = [
            photo for photo in private_photos
            if photo.storage_path and os.path.isfile(photo.storage_path)
        ]
        random.shuffle(private_photos)

        if stage == 3:
            context['family_photos'] = [
                photo for photo in private_photos
                if photo.category and photo.category.name in ('Family Pictures', 'Pictures With Children')
            ]
        else:
            context['private_photos'] = private_photos
            context['personal_photos'] = [
                photo for photo in private_photos
                if photo.category and photo.category.name == 'Personal Pictures'
            ]
            if stage == 12:
                context['award_photos'] = [
                    photo for photo in private_photos
                    if photo.category and photo.category.name == 'Award Portrait'
                ]

    if stage == 5:
        context['cards'] = AppreciationCard.query.filter_by(
            audience='private', enabled=True
        ).order_by(AppreciationCard.display_order).all()

    if stage == 7:
        context['memory_photos'] = family_memory_photos()
        context['family_memories_intro'] = content(
            'family_memories_intro',
            'A collection of memories, laughter, love and moments that will always remain special. Every photograph tells a story, and every story is a reminder of the beautiful moments we have shared.',
        )

    return context


def require_private_page(slug, stage):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    admin_preview = session.get('admin_private_preview') or session.get('admin_unlock_preview')
    if not is_birthday_unlocked(settings) and not admin_preview:
        return redirect(url_for('user.waiting_room', slug=slug))
    if not session.get('birthday_private_access') and not session.get('admin_private_preview'):
        return redirect(url_for('user.unlock', slug=slug))
    return private_page_context(stage)


@user_bp.app_context_processor
def shared_template_context():
    settings = get_settings()
    return {
        'settings': settings,
        'profile': MotherProfile.query.first(),
        'appearance': AppearanceSettings.query.first(),
        'public_settings': PublicPageSettings.query.first(),
        'slug': settings.slug if settings else 'chioma',
        'content': content,
        'admin_preview': bool(session.get('admin_waiting_preview') or session.get('admin_private_preview') or session.get('admin_unlock_preview') or session.get('admin_public_preview')),
        'admin_unlock_preview': bool(session.get('admin_unlock_preview')),
        'PUBLIC_STAGE_ROUTES': PUBLIC_STAGE_ROUTES,
    }


@user_bp.route('/favicon.ico')
def favicon():
    return '', 204


@user_bp.route('/')
def index():
    return redirect(url_for('user.waiting_room', slug=get_slug()))


@user_bp.route('/<slug>')
def waiting_room(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    if is_birthday_unlocked(settings) and session.get('birthday_private_access') and not session.get('admin_waiting_preview'):
        return render_waiting_room(slug, shared_mode=False)
    if is_birthday_unlocked(settings) and not session.get('admin_waiting_preview'):
        return redirect(url_for('user.unlock', slug=slug))

    return render_waiting_room(slug)


def render_waiting_room(slug, shared_mode=False):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    photos = Photo.query.filter_by(visibility='PUBLIC_APPROVED', enabled=True).order_by(Photo.created_at.desc()).limit(12).all()
    unlock = birthday_unlock_datetime(settings)
    waiting_messages = WaitingMessage.query.filter_by(enabled=True).order_by(WaitingMessage.display_order, WaitingMessage.id).all()
    return render_template('user/waiting.html', photos=photos,
                           waiting_messages=waiting_messages,
                           unlock_timestamp=int(unlock.timestamp()),
                           shared_mode=shared_mode,
                           birthday_access_ready=bool(
                               session.get('birthday_private_access')
                               and is_birthday_unlocked(settings)
                           ))


@user_bp.route('/<slug>/unlock', methods=['GET', 'POST'])
def unlock(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    unlock_preview = session.get('admin_unlock_preview')
    if session.get('birthday_private_access') and is_birthday_unlocked(settings) and not unlock_preview:
        return redirect(url_for('user.private_experience', slug=slug))
    if not is_birthday_unlocked(settings) and not unlock_preview:
        return redirect(url_for('user.waiting_room', slug=slug))

    attempts = session.setdefault('unlock_attempts', 0)
    if attempts >= 5:
        flash('Too many incorrect attempts. Please wait a few minutes and try again.', 'danger')
        return render_template('user/unlock.html', locked=True, unlock_preview=unlock_preview)

    if request.method == 'POST':
        code = request.form.get('code', '')
        if check_password_hash(settings.access_code_hash, code):
            session['birthday_private_access'] = True
            session['unlock_attempts'] = 0
            if not unlock_preview:
                progress_token()
            return redirect(url_for('user.private_experience', slug=slug))
        session['unlock_attempts'] = attempts + 1
        flash('That code is not correct. Please try again.', 'danger')
    return render_template('user/unlock.html', locked=False, unlock_preview=unlock_preview)


@user_bp.route('/<slug>/birthday')
def private_experience(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    admin_preview = session.get('admin_private_preview')
    unlock_preview = session.get('admin_unlock_preview')
    preview_mode = bool(admin_preview or unlock_preview)
    if not is_birthday_unlocked(settings) and not preview_mode:
        return redirect(url_for('user.waiting_room', slug=slug))
    if not session.get('birthday_private_access') and not admin_preview:
        return redirect(url_for('user.unlock', slug=slug))
    return redirect(url_for('user.birthday_welcome', slug=slug))


def render_private_page(slug, stage, template):
    context = require_private_page(slug, stage)
    if not isinstance(context, dict):
        return context
    return render_template(template, **context)


@user_bp.route('/<slug>/birthday/welcome')
def birthday_welcome(slug):
    return render_private_page(slug, 1, 'user/birthday_welcome.html')


@user_bp.route('/<slug>/birthday/meet-chioma')
def birthday_meet(slug):
    return render_private_page(slug, 2, 'user/birthday_meet.html')


@user_bp.route('/<slug>/birthday/woman-behind-the-family')
def birthday_family(slug):
    return render_private_page(slug, 3, 'user/birthday_family.html')


@user_bp.route('/<slug>/birthday/a-heart-that-made-room')
def birthday_story(slug):
    return render_private_page(slug, 4, 'user/birthday_story.html')


@user_bp.route('/<slug>/birthday/reasons-you-are-special')
def birthday_reasons(slug):
    return render_private_page(slug, 5, 'user/birthday_reasons.html')


@user_bp.route('/<slug>/birthday/things-you-enjoy')
def birthday_interests(slug):
    return render_private_page(slug, 6, 'user/birthday_interests.html')


@user_bp.route('/<slug>/birthday/family-memories')
def birthday_memories(slug):
    return render_private_page(slug, 7, 'user/birthday_memories.html')


@user_bp.route('/<slug>/birthday/personal-letter')
def birthday_letter(slug):
    return render_private_page(slug, 8, 'user/birthday_letter.html')


@user_bp.route('/<slug>/birthday/birthday-blessings')
def birthday_blessings(slug):
    return render_private_page(slug, 9, 'user/birthday_blessings.html')


@user_bp.route('/<slug>/birthday/birthday-cake')
def birthday_cake(slug):
    return render_private_page(slug, 10, 'user/birthday_cake.html')


@user_bp.route('/<slug>/birthday/final-tribute')
def birthday_tribute(slug):
    return render_private_page(slug, 11, 'user/birthday_tribute.html')


@user_bp.route('/<slug>/birthday/worlds-best-mom-certificate')
def birthday_certificate(slug):
    return render_private_page(slug, 12, 'user/birthday_certificate.html')


def build_award_image(profile, settings, certificate_photo):
    width, height = 1600, 900
    cream = (255, 250, 240)
    wine = (122, 24, 53)
    gold = (195, 154, 56)
    plum = (74, 49, 92)
    image = PillowImage.new('RGB', (width, height), cream)
    draw = PillowDraw.Draw(image)

    font_paths = {
        'bold': r'C:\Windows\Fonts\segoeui.ttf',
        'bold_large': r'C:\Windows\Fonts\segoeuib.ttf',
        'serif': r'C:\Windows\Fonts\times.ttf',
        'serif_bold': r'C:\Windows\Fonts\timesbd.ttf',
    }

    def font(name, size):
        try:
            return PillowFont.truetype(font_paths[name], size)
        except OSError:
            return PillowFont.load_default()

    # Matching cream, wine, gold and plum certificate treatment.
    draw.rectangle((18, 18, width - 19, height - 19), outline=gold, width=16)
    draw.rectangle((42, 42, width - 43, height - 43), outline=wine, width=5)
    draw.rectangle((60, 60, width - 61, height - 61), outline=gold, width=3)

    for x, y, sx, sy in (
        (78, 78, 1, 1),
        (width - 78, 78, -1, 1),
        (78, height - 78, 1, -1),
        (width - 78, height - 78, -1, -1),
    ):
        draw.line((x, y, x + sx * 65, y), fill=gold, width=8)
        draw.line((x, y, x, y + sy * 65), fill=gold, width=8)

    kicker = '★  OFFICIAL BIRTHDAY AWARD  ★'
    draw.text((width / 2, 90), kicker, font=font('bold_large', 24), fill=gold, anchor='ma')

    title = 'WORLD’S BEST MOM AWARD'
    title_font = font('serif_bold', 94)
    title_box = draw.textbbox((0, 0), title, font=title_font)
    title_width = title_box[2] - title_box[0]
    if title_width > 1320:
        title_font = font('serif_bold', 78)
    draw.text((width / 2, 155), title, font=title_font, fill=wine, anchor='ma')

    draw.text((width / 2, 278), 'Presented with love and gratitude to', font=font('bold', 28), fill=plum, anchor='ma')
    name = profile.full_name if profile and profile.full_name else 'Chioma Erica Alamu'
    draw.text((width / 2, 330), name, font=font('bold_large', 58), fill=(153, 116, 24), anchor='ma')

    photo_size = 260
    photo_x = int(width / 2 - photo_size / 2)
    photo_y = 402
    if certificate_photo and certificate_photo.storage_path and os.path.isfile(certificate_photo.storage_path):
        try:
            with PillowImage.open(certificate_photo.storage_path) as source:
                source = source.convert('RGB')
                source = ImageOps.fit(source, (photo_size, photo_size), method=PillowImage.Resampling.LANCZOS)
                mask = PillowImage.new('L', (photo_size, photo_size), 0)
                PillowDraw.Draw(mask).ellipse((0, 0, photo_size, photo_size), fill=255)
                framed = PillowImage.new('RGB', (photo_size, photo_size), cream)
                framed.paste(source, (0, 0), mask)
                image.paste(framed, (photo_x, photo_y), mask)
        except (OSError, ValueError):
            pass
    else:
        PillowDraw.Draw(image).ellipse(
            (photo_x, photo_y, photo_x + photo_size, photo_y + photo_size),
            fill=(235, 221, 189),
            outline=gold,
            width=14,
        )
    draw = PillowDraw.Draw(image)
    draw.ellipse(
        (photo_x - 18, photo_y - 18, photo_x + photo_size + 18, photo_y + photo_size + 18),
        outline=gold,
        width=12,
    )

    seal_x, seal_y = width - 190, height - 175
    draw.ellipse((seal_x - 78, seal_y - 78, seal_x + 78, seal_y + 78), fill=wine, outline=gold, width=12)
    draw.text((seal_x, seal_y - 12), '♥', font=font('bold_large', 38), fill='white', anchor='mm')
    draw.text((seal_x, seal_y + 34), 'LOVE', font=font('bold_large', 22), fill='white', anchor='mm')

    description = (
        'This certificate honours her kindness, strength, dedication and generosity. '
        'It recognises her discipline, her care and support for family, and the positive '
        'impact she continues to make in the lives of people around her.'
    )
    draw.line((250, 728, width - 250, 728), fill=gold, width=3)
    wrapped = []
    words = description.split()
    line = ''
    description_font = font('bold', 25)
    for word in words:
        candidate = f'{line} {word}'.strip()
        if draw.textbbox((0, 0), candidate, font=description_font)[2] > 1120:
            wrapped.append(line)
            line = word
        else:
            line = candidate
    if line:
        wrapped.append(line)
    for index, text_line in enumerate(wrapped[:2]):
        draw.text((width / 2, 744 + index * 38), text_line, font=description_font, fill=plum, anchor='ma')

    draw.line((250, 825, width - 250, 825), fill=gold, width=3)
    draw.text((width / 2, 846), 'Presented on', font=font('bold', 22), fill=plum, anchor='ma')
    date_text = settings.birthday_date.strftime('%d %B %Y') if settings and settings.birthday_date else 'This special day'
    draw.text((width / 2, 875), date_text, font=font('bold_large', 24), fill=wine, anchor='ma')
    return image


@user_bp.route('/<slug>/birthday/worlds-best-mom-certificate/image')
def birthday_certificate_image(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    if not session.get('birthday_private_access') and not session.get('admin_private_preview'):
        abort(403)
    if not is_birthday_unlocked(settings) and not (
        session.get('admin_private_preview') or session.get('admin_unlock_preview')
    ):
        abort(403)
    profile = MotherProfile.query.first()
    photos = Photo.query.filter(
        Photo.visibility.in_(['PRIVATE', 'PUBLIC_APPROVED']),
        Photo.enabled.is_(True),
    ).all()
    award_photos = [photo for photo in photos if photo.category and photo.category.name == 'Award Portrait']
    personal_photos = [photo for photo in photos if photo.category and photo.category.name == 'Personal Pictures']
    certificate_photo = random.choice(award_photos or personal_photos or photos) if photos else None
    image = build_award_image(profile, settings, certificate_photo)
    output = io.BytesIO()
    image.save(output, format='PNG', optimize=True)
    output.seek(0)
    return send_file(output, mimetype='image/png', as_attachment=True, download_name='chioma-worlds-best-mom-award.png')


@user_bp.route('/<slug>/birthday/worlds-best-mom-certificate.pdf')
def birthday_certificate_pdf(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    admin_preview = session.get('admin_private_preview')
    unlock_preview = session.get('admin_unlock_preview')
    if not session.get('birthday_private_access') and not admin_preview:
        abort(403)
    if not is_birthday_unlocked(settings) and not (admin_preview or unlock_preview):
        abort(403)

    profile = MotherProfile.query.first()
    photos = Photo.query.filter(Photo.visibility.in_(['PRIVATE', 'PUBLIC_APPROVED']), Photo.enabled == True).order_by(Photo.created_at.desc()).all()
    award_photos = [photo for photo in photos if photo.category and photo.category.name == 'Award Portrait']
    personal_photos = [photo for photo in photos if photo.category and photo.category.name == 'Personal Pictures']
    certificate_photo = random.choice(award_photos or personal_photos or photos) if photos else None
    award_image = build_award_image(profile, settings, certificate_photo)
    image_output = io.BytesIO()
    award_image.save(image_output, format='PNG', optimize=True)
    image_output.seek(0)

    output = io.BytesIO()
    page_size = landscape(A4)
    pdf = pdf_canvas.Canvas(output, pagesize=page_size)
    pdf.drawImage(
        ImageReader(io.BytesIO(image_output.getvalue())),
        0,
        0,
        width=page_size[0],
        height=page_size[1],
        preserveAspectRatio=True,
        anchor='c',
        mask='auto',
    )
    pdf.showPage()
    pdf.save()
    output.seek(0)
    return send_file(output, mimetype='application/pdf', as_attachment=True, download_name='chioma-worlds-best-mom-certificate.pdf')


@user_bp.route('/<slug>/birthday/share-your-celebration')
def birthday_share(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    admin_preview = session.get('admin_private_preview')
    unlock_preview = session.get('admin_unlock_preview')
    preview_mode = bool(admin_preview or unlock_preview)
    if not is_birthday_unlocked(settings) and not preview_mode:
        return redirect(url_for('user.waiting_room', slug=slug))
    if not session.get('birthday_private_access') and not admin_preview:
        return redirect(url_for('user.unlock', slug=slug))

    if not preview_mode:
        progress = progress_token()
        completed = {int(v) for v in progress.completed_stages.split(',') if v.strip().isdigit()}
        if not set(range(1, 13)).issubset(completed):
            abort(403)
        completed.add(13)
        progress.completed_stages = ','.join(str(v) for v in sorted(completed))
        progress.current_stage = 13
        progress.completed = True
        db.session.commit()
    public_url = url_for('user.celebrate', slug=slug, _external=True)
    context = require_private_page(slug, 13)
    if not isinstance(context, dict):
        return context
    context['public_url'] = public_url
    context['messages'] = (
        VisitorMessage.query
        .filter_by(approved=True)
        .order_by(VisitorMessage.created_at.desc())
        .limit(100)
        .all()
    )
    return render_template('user/birthday_share.html', **context)


@user_bp.route('/<slug>/progress', methods=['POST'])
def save_progress(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    if session.get('admin_private_preview') or session.get('admin_unlock_preview'):
        return jsonify({'ok': True, 'completed': False, 'preview': True})
    if not session.get('birthday_private_access'):
        abort(403)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400)
    try:
        stage = int(data.get('stage', 1))
    except (TypeError, ValueError):
        abort(400)
    if not 1 <= stage <= 13:
        abort(400)
    completed = data.get('completed', [])
    if not isinstance(completed, list):
        abort(400)

    progress = progress_token()
    progress.current_stage = stage
    valid_completed = []
    for value in completed:
        try:
            number = int(value)
            if 1 <= number <= 13:
                valid_completed.append(number)
        except (TypeError, ValueError):
            pass
    progress.completed_stages = ','.join(str(value) for value in valid_completed)
    required_stages = set(range(1, 14))
    if required_stages.issubset(set(valid_completed)):
        progress.completed = True
    db.session.commit()
    return jsonify({'ok': True, 'completed': progress.completed, 'stage': progress.current_stage})


@user_bp.route('/<slug>/celebrate')
def celebrate(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    require_experience_share('public')
    return redirect(url_for('user.public_welcome', slug=slug))


@user_bp.route('/share/<kind>/<token>')
def shared_experience(kind, token):
    settings = get_settings()
    if not settings:
        abort(404)
    if kind not in ('private', 'public', 'waiting', 'family'):
        abort(404)
    require_experience_share(kind, token)
    if kind == 'private':
        return redirect(url_for('user.unlock', slug=settings.slug))
    if kind == 'public':
        return redirect(url_for('user.public_welcome', slug=settings.slug))
    if kind == 'waiting':
        return render_waiting_room(settings.slug, shared_mode=True)
    photos = family_memory_photos()
    return render_template(
        'user/shared_family_memories.html',
        photos=photos,
        slides=[{
            'src': url_for('user.shared_family_photo', token=token, share_ref=photo.share_ref),
            'caption': photo.caption or 'A treasured family moment',
        } for photo in photos],
    )


@user_bp.route('/share/family/<token>/photo/<share_ref>')
def shared_family_photo(token, share_ref):
    require_experience_share('family', token)
    photo = Photo.query.filter_by(share_ref=share_ref, enabled=True).first()
    if (
        not photo
        or photo.visibility not in ('PRIVATE', 'PUBLIC_APPROVED')
        or not photo.storage_path
        or not os.path.isfile(photo.storage_path)
    ):
        abort(404)
    return send_file(photo.storage_path)


PUBLIC_STAGE_ROUTES = (
    'user.public_welcome',
    'user.public_meet',
    'user.public_special',
    'user.public_qualities',
    'user.public_memories',
    'user.public_tribute',
    'user.public_message_form',
    'user.public_message_wall',
    'user.public_final',
)


def public_page_context(stage):
    context = {
        'stage': stage,
        'public_progress': stage,
    }
    if stage in (1, 2, 4, 5, 6, 9):
        photos = Photo.query.filter_by(
            visibility='PUBLIC_APPROVED', enabled=True
        ).order_by(Photo.created_at.desc()).all()
        random.shuffle(photos)
        context['photos'] = photos
    elif stage == 3:
        context['cards'] = AppreciationCard.query.filter_by(
            audience='public', enabled=True
        ).order_by(AppreciationCard.display_order).all()
    elif stage == 8:
        context['messages'] = VisitorMessage.query.filter_by(
            approved=True
        ).order_by(VisitorMessage.created_at.desc()).limit(100).all()
    return context


def render_public_page(slug, stage, template):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    require_experience_share('public')
    session['public_progress'] = max(session.get('public_progress', 1), stage)
    if stage > 1:
        completed = set(session.setdefault('public_completed_stages', []))
        completed.add(stage - 1)
        session['public_completed_stages'] = sorted(completed)
    return render_template(template, **public_page_context(stage))


@user_bp.route('/<slug>/celebrate/welcome')
def public_welcome(slug):
    return render_public_page(slug, 1, 'user/public_welcome.html')


@user_bp.route('/<slug>/celebrate/meet-chioma')
def public_meet(slug):
    return render_public_page(slug, 2, 'user/public_meet.html')


@user_bp.route('/<slug>/celebrate/what-makes-her-special')
def public_special(slug):
    return render_public_page(slug, 3, 'user/public_special.html')


@user_bp.route('/<slug>/celebrate/her-beautiful-qualities')
def public_qualities(slug):
    return render_public_page(slug, 4, 'user/public_qualities.html')


@user_bp.route('/<slug>/celebrate/photo-memories')
def public_memories(slug):
    return render_public_page(slug, 5, 'user/public_memories.html')


@user_bp.route('/<slug>/celebrate/a-tribute-to-chioma')
def public_tribute(slug):
    return render_public_page(slug, 6, 'user/public_tribute.html')


@user_bp.route('/<slug>/celebrate/birthday-messages')
def public_message_form(slug):
    require_experience_share('public')
    context = public_page_context(7)
    context['form'] = VisitorMessageForm()
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    session['public_progress'] = max(session.get('public_progress', 1), 7)
    completed = set(session.setdefault('public_completed_stages', []))
    completed.add(6)
    session['public_completed_stages'] = sorted(completed)
    return render_template('user/public_messages.html', **context)


@user_bp.route('/<slug>/celebrate/message-wall')
def public_message_wall(slug):
    return render_public_page(slug, 8, 'user/public_message_wall.html')


@user_bp.route('/<slug>/celebrate/final-celebration')
def public_final(slug):
    require_experience_share('public')
    context = public_page_context(9)
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    session['public_progress'] = 9
    session.setdefault('public_completed_stages', [])
    if 8 not in session['public_completed_stages']:
        session['public_completed_stages'].append(8)
    context['celebration_menu_unlocked'] = bool(session.get('admin_public_preview')) or set(session['public_completed_stages']) >= set(range(1, 9))
    if context['celebration_menu_unlocked']:
        session['public_completed_stages'] = list(range(1, 10))
    return render_template('user/public_final.html', **context)


@user_bp.route('/<slug>/celebrate/message', methods=['POST'])
def submit_message(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    require_experience_share('public')

    form = VisitorMessageForm()
    if not form.validate_on_submit():
        flash('Please enter a valid name and birthday message.', 'danger')
        return redirect(url_for('user.public_message_form', slug=slug))

    photo_path = None
    photo = request.files.get('photo')
    if photo and photo.filename:
        try:
            filename, storage_path, thumbnail_path, file_size = save_photo(photo, current_app.instance_path)
            photo_path = storage_path
        except ValueError as error:
            flash(str(error), 'danger')
            return redirect(url_for('user.public_message_form', slug=slug))

    rate_key = f"message_{request.remote_addr}"
    if session.get(rate_key):
        flash('Please wait before submitting another message.', 'warning')
        return redirect(url_for('user.public_message_form', slug=slug))

    message = VisitorMessage(name=form.name.data.strip(), message=form.message.data.strip(), photo_path=photo_path)
    db.session.add(message)
    db.session.commit()
    session[rate_key] = True
    flash('Your birthday message has been added!', 'success')
    session.setdefault('public_completed_stages', [])
    if 7 not in session['public_completed_stages']:
        session['public_completed_stages'].append(7)
    return redirect(url_for('user.public_message_wall', slug=slug))


@user_bp.route('/<slug>/api/photos')
def public_photos(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    require_experience_share('public')
    photos = Photo.query.filter_by(visibility='PUBLIC_APPROVED', enabled=True).all()
    return jsonify([{'id': photo.id, 'caption': photo.caption,
                     'url': url_for('user.photo', photo_id=photo.id, slug=slug)} for photo in photos])


@user_bp.route('/<slug>/photos/<int:photo_id>')
def photo(slug, photo_id):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    photo = db.session.get(Photo, photo_id)
    if not photo or not photo.enabled:
        abort(404)

    private_allowed = bool(
        session.get('admin_private_preview')
        or (
            session.get('birthday_private_access')
            and (is_birthday_unlocked(settings) or session.get('admin_unlock_preview'))
        )
    )
    if photo.visibility not in ('PRIVATE', 'PUBLIC_APPROVED'):
        abort(404)
    if photo.visibility == 'PRIVATE' and not private_allowed:
        abort(403)
    if photo.visibility == 'PUBLIC_APPROVED' and not private_allowed:
        require_experience_share('public')
    if not photo.storage_path or not os.path.isfile(photo.storage_path):
        abort(404)
    return send_file(photo.storage_path)


@user_bp.route('/<slug>/music/<int:track_id>')
def music(slug, track_id):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    track = MusicTrack.query.join(MusicTrack.category).options(
        contains_eager(MusicTrack.category)
    ).filter(
        MusicTrack.id == track_id,
        MusicTrack.enabled.is_(True),
        MusicCategory.enabled.is_(True),
    ).first()
    if not track:
        abort(404)
    if not track.storage_path or not os.path.isfile(track.storage_path):
        abort(404)
    return send_file(track.storage_path)


@user_bp.route('/<slug>/api/music')
def music_playlist(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)

    tracks = []
    query = MusicTrack.query.join(MusicTrack.category).options(
        contains_eager(MusicTrack.category)
    ).filter(
        MusicTrack.enabled.is_(True),
        MusicCategory.enabled.is_(True),
    ).order_by(MusicTrack.id.asc()).all()

    for track in query:
        if not track.storage_path or not os.path.isfile(track.storage_path):
            continue
        tracks.append({
            'id': track.id,
            'title': track.title,
            'artist': track.artist,
            'category': track.category.name,
            'url': url_for('user.music', slug=slug, track_id=track.id),
            'duration': max(30, int(track.playback_seconds or 180)),
            'random_start': bool(track.random_start),
        })

    appearance = AppearanceSettings.query.first()
    return jsonify({
        'tracks': tracks,
        'crossfade': appearance.crossfade_seconds if appearance else 0,
        'nowPlayingSeconds': appearance.now_playing_seconds if appearance else 6,
    })


@user_bp.route('/<slug>/api/completion')
def completion(slug):
    settings = get_settings()
    if not settings or slug != settings.slug:
        abort(404)
    if session.get('admin_private_preview') or session.get('admin_unlock_preview'):
        return jsonify({'completed': False, 'preview': True})
    progress = progress_token()
    values = [int(v) for v in progress.completed_stages.split(',') if v.strip().isdigit()]
    return jsonify({'completed': progress.completed and 13 in values})
