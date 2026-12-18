import os
from flask import Blueprint, render_template, redirect, url_for, request, flash, send_file, current_app, session, abort
from datetime import time
from sqlalchemy import or_
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash
from cryptography.fernet import InvalidToken

from .extensions import db
from .models import AdminUser, BirthdaySettings, MotherProfile, BirthdayContent, AppreciationCard, WaitingMessage, PhotoCategory, Photo, MusicCategory, MusicTrack, VisitorMessage, PublicPageSettings, AppearanceSettings, PrivateProgress, ExperienceShare
from .forms import LoginForm, BirthdaySettingsForm, AccessCodeForm, ProfileForm, ContentForm, CardForm, WaitingMessageForm, PhotoUploadForm, MusicUploadForm, PublicSettingsForm, AppearanceForm
from .utils.files import save_photo, save_audio
from .utils.encryption import EncryptionKeyUnavailable, decrypt_secret, encrypt_secret
from .utils.sharing import EXPERIENCE_KINDS, rotate_share_token

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def clear_preview_session(restore_unlock_state=False, clear_access=False):
    preview_state = session.pop('admin_unlock_preview_saved_state', None)
    if restore_unlock_state and preview_state is not None:
        keys = (
            'admin_private_preview',
            'admin_waiting_preview',
            'admin_public_preview',
            'admin_unlock_preview',
            'birthday_private_access',
            'unlock_attempts',
        )
        for key in keys:
            session.pop(key, None)
        for key, value in preview_state.items():
            if value is not None:
                session[key] = value
        return

    for key in ('admin_private_preview', 'admin_waiting_preview', 'admin_public_preview', 'admin_unlock_preview'):
        session.pop(key, None)
    if clear_access:
        session.pop('birthday_private_access', None)
        session.pop('unlock_attempts', None)


@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin.overview'))
    form = LoginForm()
    if form.validate_on_submit():
        user = AdminUser.query.filter_by(username=form.username.data.strip()).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=False)
            flash('Welcome back.', 'success')
            return redirect(url_for('admin.overview'))
        flash('Invalid username or password.', 'danger')
    return render_template('admin/login.html', form=form)


@admin_bp.route('/logout')
@login_required
def logout():
    clear_preview_session(clear_access=True)
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('admin.login'))


@admin_bp.route('/')
@admin_bp.route('/overview')
@login_required
def overview():
    photos = Photo.query.count()
    tracks = MusicTrack.query.count()
    messages = VisitorMessage.query.count()
    progress = PrivateProgress.query.first()
    settings = BirthdaySettings.query.first()
    profile = MotherProfile.query.first()
    public_settings = PublicPageSettings.query.first()
    appearance = AppearanceSettings.query.first()

    storage_bytes = sum(p.file_size for p in Photo.query.all()) + sum(t.file_size for t in MusicTrack.query.all())
    public_photos = Photo.query.filter_by(visibility='PUBLIC_APPROVED', enabled=True).all()
    private_photos = Photo.query.filter_by(visibility='PRIVATE', enabled=True).all()
    family_photos = Photo.query.join(PhotoCategory).filter(
        PhotoCategory.name.in_(('Family Pictures', 'Pictures With Children')),
        Photo.enabled.is_(True),
        Photo.visibility.in_(('PRIVATE', 'PUBLIC_APPROVED')),
    ).count()
    enabled_tracks = MusicTrack.query.filter_by(enabled=True).all()
    available_tracks = [track for track in enabled_tracks if track.storage_path and os.path.isfile(track.storage_path)]

    stats = {
        'photos': photos,
        'private_photos': len(private_photos),
        'public_photos': len(public_photos),
        'disabled_photos': Photo.query.filter_by(visibility='DISABLED').count(),
        'tracks': tracks,
        'messages': messages,
        'storage_mb': round(storage_bytes / 1024 / 1024, 2),
        'completed': bool(progress and progress.completed),
    }

    public_url = url_for('user.celebrate', slug=settings.slug if settings else 'chioma', _external=True)
    waiting_url = url_for('user.waiting_room', slug=settings.slug if settings else 'chioma', _external=True)
    is_local = '127.0.0.1' in public_url or 'localhost' in public_url

    readiness = [
        ('Birthday date configured', bool(settings and settings.birthday_date), url_for('admin.settings')),
        ('Unlock time configured', bool(settings and settings.unlock_time), url_for('admin.settings')),
        ('Personalised URL configured', bool(settings and settings.slug), url_for('admin.settings')),
        ('Profile information available', bool(profile and profile.full_name and profile.public_biography), url_for('admin.profile')),
        ('Waiting room photographs available', bool(public_photos or private_photos), url_for('admin.photos')),
        ('Public-approved photographs available', bool(public_photos), url_for('admin.photos')),
        ('Private photographs properly protected', bool(private_photos), url_for('admin.photos')),
        ('Family photographs categorized', family_photos > 0, url_for('admin.photos')),
        ('Music tracks uploaded', bool(enabled_tracks), url_for('admin.music')),
        ('Music files available', bool(available_tracks), url_for('admin.music')),
        ('Playback durations configured', bool(available_tracks and all(track.playback_seconds in (30, 60, 120, 180, 300) for track in available_tracks)), url_for('admin.music')),
        ('Public celebration content available', bool(public_settings and public_settings.welcome_message), url_for('admin.public_settings')),
        ('Public message submission ready', True, url_for('admin.messages')),
        ('Social sharing metadata configured', bool(public_settings and public_settings.sharing_title and public_settings.sharing_description), url_for('admin.public_settings')),
        ('Crossfade setting configured', bool(appearance and appearance.crossfade_seconds in (0, 3, 5, 8)), url_for('admin.appearance')),
        ('Persistent media storage ready', os.path.isdir(os.path.join(current_app.instance_path, 'uploads')), url_for('admin.backup')),
    ]

    status = {
        'locked': bool(settings and not __import__('pkg.utils.timezone', fromlist=['is_birthday_unlocked']).is_birthday_unlocked(settings)),
        'public_ready': bool(public_photos and public_settings),
        'waiting_ready': bool(public_photos or private_photos),
        'music_ready': bool(available_tracks),
    }

    return render_template('admin/overview.html', stats=stats, settings=settings,
                           readiness=readiness, public_url=public_url,
                           waiting_url=waiting_url, is_local=is_local, status=status)


@admin_bp.route('/preview/waiting')
@login_required
def preview_waiting():
    settings = BirthdaySettings.query.first()
    session['admin_waiting_preview'] = True
    return redirect(url_for('user.waiting_room', slug=settings.slug if settings else 'chioma'))


@admin_bp.route('/preview/public')
@login_required
def preview_public():
    settings = BirthdaySettings.query.first()
    session['admin_public_preview'] = True
    return redirect(url_for('user.public_welcome', slug=settings.slug if settings else 'chioma'))


@admin_bp.route('/preview/public/<int:stage>')
@login_required
def preview_public_stage(stage):
    settings = BirthdaySettings.query.first()
    session['admin_public_preview'] = True
    routes = {
        1: 'user.public_welcome',
        2: 'user.public_meet',
        3: 'user.public_special',
        4: 'user.public_qualities',
        5: 'user.public_memories',
        6: 'user.public_tribute',
        7: 'user.public_message_form',
        8: 'user.public_message_wall',
        9: 'user.public_final',
    }
    if stage not in routes:
        abort(404)
    return redirect(url_for(routes[stage], slug=settings.slug if settings else 'chioma'))


@admin_bp.route('/preview/birthday')
@login_required
def preview_birthday():
    settings = BirthdaySettings.query.first()
    if not session.get('admin_unlock_preview_saved_state'):
        session['admin_unlock_preview_saved_state'] = {
            key: session.get(key) for key in (
                'admin_private_preview',
                'admin_waiting_preview',
                'admin_public_preview',
                'birthday_private_access',
                'unlock_attempts',
            )
        }
    for key in ('admin_private_preview', 'admin_waiting_preview', 'admin_public_preview', 'birthday_private_access'):
        session.pop(key, None)
    session['admin_unlock_preview'] = True
    session['unlock_attempts'] = 0
    return redirect(url_for('user.unlock', slug=settings.slug if settings else 'chioma'))


@admin_bp.route('/preview/birthday/<int:stage>')
@login_required
def preview_birthday_stage(stage):
    settings = BirthdaySettings.query.first()
    session['admin_private_preview'] = True
    stage_routes = {
        1: 'user.birthday_welcome',
        2: 'user.birthday_meet',
        3: 'user.birthday_family',
        4: 'user.birthday_story',
        5: 'user.birthday_reasons',
        6: 'user.birthday_interests',
        7: 'user.birthday_memories',
        8: 'user.birthday_letter',
        9: 'user.birthday_blessings',
        10: 'user.birthday_cake',
        11: 'user.birthday_tribute',
        12: 'user.birthday_certificate',
        13: 'user.birthday_share',
    }
    route_name = stage_routes.get(stage)
    if not route_name:
        abort(404)
    return redirect(url_for(route_name, slug=settings.slug if settings else 'chioma'))


@admin_bp.route('/preview/exit')
@login_required
def preview_exit():
    clear_preview_session(restore_unlock_state=True)
    return redirect(url_for('admin.overview'))


@admin_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    settings = BirthdaySettings.query.first()
    form = BirthdaySettingsForm(obj=settings)
    if request.method == 'GET' and settings:
        try:
            hour, minute = map(int, settings.unlock_time.split(':')[:2])
            form.unlock_time.data = time(hour, minute)
        except (AttributeError, ValueError):
            form.unlock_time.data = time(0, 0)
    if form.validate_on_submit():
        settings.slug = form.slug.data.strip().lower().replace(' ', '-')
        settings.birthday_date = form.birthday_date.data
        settings.unlock_time = form.unlock_time.data.strftime('%H:%M')
        settings.timezone = form.timezone.data.strip()
        settings.birthday_title = form.birthday_title.data.strip()
        db.session.commit()
        flash('Birthday settings saved.', 'success')
        return redirect(url_for('admin.settings'))
    return render_template('admin/settings.html', form=form, settings=settings)


@admin_bp.route('/access-code', methods=['GET', 'POST'])
@login_required
def access_code():
    settings = BirthdaySettings.query.first()
    if not settings:
        abort(404)
    form = AccessCodeForm()
    code = None
    code_status = 'not_set'
    if settings.access_code_encrypted:
        try:
            code = decrypt_secret(settings.access_code_encrypted, 'birthday-access-code')
            code_status = 'available'
        except EncryptionKeyUnavailable:
            code_status = 'key_missing'
        except (InvalidToken, UnicodeDecodeError, ValueError):
            current_app.logger.exception('Could not decrypt the configured birthday access code.')
            code_status = 'key_invalid'

    if form.validate_on_submit():
        try:
            encrypted_code = encrypt_secret(form.new_access_code.data, 'birthday-access-code')
        except EncryptionKeyUnavailable as error:
            current_app.logger.error('Birthday access code was not changed: %s', error)
            flash('Configure a valid APP_ENCRYPTION_KEY before saving a new access code.', 'danger')
        else:
            settings.access_code_hash = generate_password_hash(form.new_access_code.data)
            settings.access_code_encrypted = encrypted_code
            db.session.commit()
            flash('Birthday access code updated. Existing private progress was preserved.', 'success')
            return redirect(url_for('admin.access_code'))
    return render_template(
        'admin/access_code.html',
        form=form,
        code=code,
        code_status=code_status,
    )


@admin_bp.route('/sharing')
@login_required
def sharing():
    settings = BirthdaySettings.query.first()
    if not settings:
        abort(404)
    share_rows = {share.kind: share for share in ExperienceShare.query.all()}
    items = []
    for kind in EXPERIENCE_KINDS:
        share = share_rows.get(kind)
        link = None
        link_error = None
        if kind == 'public':
            link = url_for('user.celebrate', slug=settings.slug, _external=True)
        elif share and share.token_encrypted:
            try:
                token = decrypt_secret(share.token_encrypted, 'experience-share-token')
                link = url_for('user.shared_experience', kind=kind, token=token, _external=True)
            except EncryptionKeyUnavailable:
                link_error = 'Encryption key missing; configure APP_ENCRYPTION_KEY.'
            except (InvalidToken, UnicodeDecodeError, ValueError):
                current_app.logger.exception('Could not decrypt the %s experience share link.', kind)
                link_error = 'This link cannot be decrypted; rotate it to create a replacement.'
        items.append({
            'kind': kind,
            'share': share,
            'enabled': bool(share and share.enabled),
            'link': link,
            'link_error': link_error,
            'needs_token': kind != 'public' and not (share and share.token_hash),
        })
    return render_template('admin/sharing.html', items=items)


@admin_bp.route('/sharing/<kind>/rotate', methods=['POST'])
@login_required
def rotate_share(kind):
    if kind not in EXPERIENCE_KINDS:
        abort(404)
    share = ExperienceShare.query.filter_by(kind=kind).first()
    if not share:
        abort(404)
    if kind == 'public':
        share.enabled = True
        db.session.commit()
        flash('The public celebration link is enabled.', 'success')
    else:
        try:
            rotate_share_token(share)
        except EncryptionKeyUnavailable as error:
            current_app.logger.error('Could not generate the %s share link: %s', kind, error)
            flash('Configure a valid APP_ENCRYPTION_KEY before generating share links.', 'danger')
        else:
            db.session.commit()
            flash('A new share link was generated. Any previous link is now revoked.', 'success')
    return redirect(url_for('admin.sharing'))


@admin_bp.route('/sharing/<kind>/toggle', methods=['POST'])
@login_required
def toggle_share(kind):
    if kind not in EXPERIENCE_KINDS:
        abort(404)
    share = ExperienceShare.query.filter_by(kind=kind).first()
    if not share:
        abort(404)
    if kind != 'public' and (not share.token_hash or not share.token_encrypted):
        flash('Generate a share link before enabling this experience.', 'warning')
    else:
        share.enabled = not share.enabled
        db.session.commit()
        flash('Share link enabled.' if share.enabled else 'Share link revoked.', 'success')
    return redirect(url_for('admin.sharing'))


@admin_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    profile = MotherProfile.query.first()
    form = ProfileForm(obj=profile)
    if form.validate_on_submit():
        profile.full_name = form.full_name.data.strip()
        profile.public_biography = form.public_biography.data.strip()
        profile.private_biography = form.private_biography.data.strip()
        profile.interests = form.interests.data.strip()
        db.session.commit()
        flash('Profile updated.', 'success')
        return redirect(url_for('admin.profile'))
    return render_template('admin/profile.html', form=form)


@admin_bp.route('/content')
@login_required
def content():
    contents = BirthdayContent.query.order_by(BirthdayContent.display_order, BirthdayContent.id).all()
    cards = AppreciationCard.query.order_by(AppreciationCard.display_order).all()
    waiting_messages = WaitingMessage.query.order_by(WaitingMessage.display_order, WaitingMessage.id).all()
    return render_template('admin/content.html', contents=contents, cards=cards, waiting_messages=waiting_messages)


@admin_bp.route('/content/<int:content_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_content(content_id):
    item = db.session.get(BirthdayContent, content_id)
    if not item:
        flash('Content not found.', 'danger')
        return redirect(url_for('admin.content'))
    form = ContentForm(obj=item)
    if form.validate_on_submit():
        item.title = form.title.data.strip()
        item.body = form.body.data.strip()
        item.enabled = form.enabled.data
        item.display_order = form.display_order.data or 0
        db.session.commit()
        flash('Content saved.', 'success')
        return redirect(url_for('admin.content'))
    return render_template('admin/edit_content.html', form=form, item=item)


@admin_bp.route('/cards/add', methods=['GET', 'POST'])
@admin_bp.route('/cards/<int:card_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_card(card_id=None):
    card = db.session.get(AppreciationCard, card_id) if card_id else None
    form = CardForm(obj=card)
    if form.validate_on_submit():
        if card is None:
            card = AppreciationCard(display_order=AppreciationCard.query.count())
            db.session.add(card)
        card.title = form.title.data.strip()
        card.body = form.body.data.strip()
        card.icon = form.icon.data.strip()
        card.audience = form.audience.data
        card.enabled = form.enabled.data
        db.session.commit()
        flash('Appreciation card saved.', 'success')
        return redirect(url_for('admin.content'))
    return render_template('admin/edit_card.html', form=form, card=card)


@admin_bp.route('/cards/<int:card_id>/delete', methods=['POST'])
@login_required
def delete_card(card_id):
    card = db.session.get(AppreciationCard, card_id)
    if card:
        db.session.delete(card)
        db.session.commit()
        flash('Card deleted.', 'success')
    return redirect(url_for('admin.content'))


@admin_bp.route('/photos', methods=['GET', 'POST'])
@login_required
def photos():
    form = PhotoUploadForm()
    form.category_id.choices = [(c.id, c.name) for c in PhotoCategory.query.order_by(PhotoCategory.name).all()]
    if form.validate_on_submit():
        uploaded = request.files.getlist('photos')
        for photo in uploaded:
            if not photo or not photo.filename:
                continue
            try:
                filename, storage_path, thumbnail_path, file_size = save_photo(photo, current_app.instance_path)
                record = Photo(category_id=form.category_id.data, filename=filename,
                               original_filename=photo.filename, storage_path=storage_path,
                               thumbnail_path=thumbnail_path, caption=form.caption.data or '',
                               visibility=form.visibility.data, file_size=file_size)
                db.session.add(record)
            except ValueError as error:
                flash(str(error), 'danger')
        db.session.commit()
        flash('Photograph library updated.', 'success')
        return redirect(url_for('admin.photos'))

    category = request.args.get('category', '')
    visibility = request.args.get('visibility', '')
    search = request.args.get('search', '').strip()
    query = Photo.query
    if category:
        try:
            category_id = int(category)
        except ValueError:
            flash('Choose a valid photo category filter.', 'warning')
            return redirect(url_for('admin.photos'))
        query = query.filter_by(category_id=category_id)
    if visibility:
        if visibility not in ('PRIVATE', 'PUBLIC_APPROVED', 'DISABLED'):
            flash('Choose a valid photo visibility filter.', 'warning')
            return redirect(url_for('admin.photos'))
        query = query.filter_by(visibility=visibility)
    if search:
        query = query.filter(Photo.caption.ilike(f'%{search}%'))
    items = query.order_by(Photo.created_at.desc()).all()
    categories = PhotoCategory.query.order_by(PhotoCategory.name).all()
    item_data = [
        {
            'id': photo.id,
            'caption': photo.caption,
            'visibility': photo.visibility,
        } for photo in items
    ]
    category_data = [{'id': category.id, 'name': category.name} for category in categories]
    return render_template('admin/photos.html', form=form, photos=item_data, categories=category_data,
                           category=category, visibility=visibility, search=search)


@admin_bp.route('/photos/<int:photo_id>/visibility', methods=['POST'])
@login_required
def photo_visibility(photo_id):
    photo = db.session.get(Photo, photo_id)
    if photo:
        photo.visibility = request.form.get('visibility', 'PRIVATE')
        photo.caption = request.form.get('caption', photo.caption)
        db.session.commit()
        flash('Photo updated.', 'success')
    return redirect(url_for('admin.photos'))


@admin_bp.route('/photos/<int:photo_id>/delete', methods=['POST'])
@login_required
def delete_photo(photo_id):
    photo = db.session.get(Photo, photo_id)
    if photo:
        for path in (photo.storage_path, photo.thumbnail_path):
            if path and os.path.isfile(path):
                os.remove(path)
        db.session.delete(photo)
        db.session.commit()
        flash('Photo deleted.', 'success')
    return redirect(url_for('admin.photos'))


@admin_bp.route('/media/<int:photo_id>/thumbnail')
@login_required
def photo_thumbnail(photo_id):
    photo = db.session.get(Photo, photo_id)
    if not photo:
        return '', 404
    path = photo.thumbnail_path or photo.storage_path
    if path and os.path.isfile(path):
        return send_file(path)
    return '', 404


@admin_bp.route('/music', methods=['GET', 'POST'])
@login_required
def music():
    form = MusicUploadForm()
    form.category_id.choices = [(c.id, c.name) for c in MusicCategory.query.order_by(MusicCategory.name).all()]
    if form.validate_on_submit():
        audio = request.files.get('audio')
        if audio and audio.filename:
            try:
                filename, storage_path, file_size = save_audio(audio, current_app.instance_path)
                track = MusicTrack(category_id=form.category_id.data, title=form.title.data.strip(),
                                   artist=form.artist.data.strip(), filename=filename, storage_path=storage_path,
                                   file_size=file_size, playback_seconds=form.playback_seconds.data,
                                   random_start=form.random_start.data)
                db.session.add(track)
                db.session.commit()
                flash('Song uploaded.', 'success')
            except ValueError as error:
                flash(str(error), 'danger')
        else:
            flash('Choose an audio file.', 'warning')
        return redirect(url_for('admin.music'))

    search = request.args.get('search', '').strip()
    query = MusicTrack.query
    if search:
        query = query.filter(or_(MusicTrack.title.ilike(f'%{search}%'), MusicTrack.artist.ilike(f'%{search}%')))
    tracks = query.order_by(MusicTrack.created_at.desc()).all()
    categories = MusicCategory.query.order_by(MusicCategory.name).all()
    return render_template('admin/music.html', form=form, tracks=tracks, categories=categories, search=search)


@admin_bp.route('/music/<int:track_id>/toggle', methods=['POST'])
@login_required
def toggle_music(track_id):
    track = db.session.get(MusicTrack, track_id)
    if track:
        track.enabled = not track.enabled
        db.session.commit()
    return redirect(url_for('admin.music'))


@admin_bp.route('/music/<int:track_id>/delete', methods=['POST'])
@login_required
def delete_music(track_id):
    track = db.session.get(MusicTrack, track_id)
    if track:
        if track.storage_path and os.path.isfile(track.storage_path):
            os.remove(track.storage_path)
        db.session.delete(track)
        db.session.commit()
        flash('Track deleted.', 'success')
    return redirect(url_for('admin.music'))


@admin_bp.route('/messages')
@login_required
def messages():
    search = request.args.get('search', '').strip()
    query = VisitorMessage.query
    if search:
        query = query.filter(or_(VisitorMessage.name.ilike(f'%{search}%'), VisitorMessage.message.ilike(f'%{search}%')))
    items = query.order_by(VisitorMessage.created_at.desc()).all()
    item_data = [
        {
            'id': message.id,
            'name': message.name,
            'message': message.message,
            'photo_path': message.photo_path,
            'created_at': message.created_at,
        } for message in items
    ]
    return render_template('admin/messages.html', birthday_messages=item_data, search=search)


@admin_bp.route('/messages/<int:message_id>/delete', methods=['POST'])
@login_required
def delete_message(message_id):
    message = db.session.get(VisitorMessage, message_id)
    if message:
        if message.photo_path and os.path.isfile(message.photo_path):
            os.remove(message.photo_path)
        db.session.delete(message)
        db.session.commit()
        flash('Message deleted.', 'success')
    return redirect(url_for('admin.messages'))


@admin_bp.route('/public', methods=['GET', 'POST'])
@login_required
def public_settings():
    settings = PublicPageSettings.query.first()
    form = PublicSettingsForm(obj=settings)
    if form.validate_on_submit():
        settings.sharing_title = form.sharing_title.data.strip()
        settings.sharing_description = form.sharing_description.data.strip()
        settings.welcome_message = form.welcome_message.data.strip()
        db.session.commit()
        flash('Public page settings saved.', 'success')
        return redirect(url_for('admin.public_settings'))
    return render_template('admin/public_settings.html', form=form)


@admin_bp.route('/appearance', methods=['GET', 'POST'])
@login_required
def appearance():
    settings = AppearanceSettings.query.first()
    form = AppearanceForm(obj=settings)
    if form.validate_on_submit():
        settings.primary_color = form.primary_color.data.strip()
        settings.accent_color = form.accent_color.data.strip()
        settings.animation_enabled = form.animation_enabled.data
        settings.crossfade_seconds = form.crossfade_seconds.data
        settings.now_playing_seconds = form.now_playing_seconds.data
        db.session.commit()
        flash('Appearance saved.', 'success')
        return redirect(url_for('admin.appearance'))
    return render_template('admin/appearance.html', form=form)


@admin_bp.route('/backup')
@login_required
def backup():
    return render_template('admin/backup.html')


@admin_bp.route('/account', methods=['GET', 'POST'])
@login_required
def account():
    if request.method == 'POST':
        password = request.form.get('password', '')
        username = request.form.get('username', '').strip()
        if username:
            current_user.username = username
        if len(password) >= 8:
            current_user.set_password(password)
        elif password:
            flash('Password must contain at least 8 characters.', 'danger')
            return redirect(url_for('admin.account'))
        db.session.commit()
        flash('Admin account updated.', 'success')
        return redirect(url_for('admin.account'))
    return render_template('admin/account.html')


@admin_bp.route('/waiting-messages/add', methods=['GET', 'POST'])
@admin_bp.route('/waiting-messages/<int:message_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_waiting_message(message_id=None):
    item = db.session.get(WaitingMessage, message_id) if message_id else None
    form = WaitingMessageForm(obj=item)
    if form.validate_on_submit():
        if item is None:
            item = WaitingMessage(display_order=WaitingMessage.query.count())
            db.session.add(item)
        item.message = form.message.data.strip()
        item.enabled = form.enabled.data
        item.display_order = form.display_order.data or 0
        db.session.commit()
        flash('Waiting-room message saved.', 'success')
        return redirect(url_for('admin.content'))
    return render_template('admin/edit_waiting_message.html', form=form, item=item)


@admin_bp.route('/waiting-messages/<int:message_id>/delete', methods=['POST'])
@login_required
def delete_waiting_message(message_id):
    item = db.session.get(WaitingMessage, message_id)
    if item:
        db.session.delete(item)
        db.session.commit()
        flash('Waiting-room message deleted.', 'success')
    return redirect(url_for('admin.content'))
