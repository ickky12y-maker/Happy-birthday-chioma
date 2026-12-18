import os
import tempfile
import unittest
from datetime import date
from unittest.mock import patch

from cryptography.fernet import Fernet
from sqlalchemy import event
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix

from pkg import create_app
from pkg.extensions import db
from pkg.models import AdminUser, BirthdaySettings, ExperienceShare, MusicCategory, MusicTrack, Photo, PhotoCategory, PrivateProgress, VisitorMessage
from pkg.utils.encryption import decrypt_secret, encrypt_secret
from pkg.utils.sharing import rotate_share_token, token_matches


class ExperienceSharingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test-only-secret-key',
            'SQLALCHEMY_DATABASE_URI': 'sqlite://',
            'SQLALCHEMY_TRACK_MODIFICATIONS': False,
            'WTF_CSRF_ENABLED': False,
            'APP_ENCRYPTION_KEY': Fernet.generate_key().decode('ascii'),
            'INSTANCE_PATH': self.temp_dir.name,
        })
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.settings = BirthdaySettings(
            slug='chioma',
            birthday_date=date(2099, 12, 27),
            unlock_time='00:00',
            timezone='UTC',
            access_code_hash=generate_password_hash('legacy-code'),
            birthday_title='Birthday',
        )
        self.family_share = ExperienceShare(kind='family', enabled=False)
        admin = AdminUser(username='admin')
        admin.set_password('test-password')
        db.session.add_all([
            admin,
            self.settings,
            self.family_share,
            ExperienceShare(kind='private', enabled=False),
            ExperienceShare(kind='public', enabled=True),
            ExperienceShare(kind='waiting', enabled=False),
        ])
        category = PhotoCategory(name='Family Pictures')
        db.session.add(category)
        db.session.flush()
        self.photo_path = os.path.join(self.temp_dir.name, 'family.jpg')
        with open(self.photo_path, 'wb') as photo_file:
            photo_file.write(b'test image')
        self.photo = Photo(
            category_id=category.id,
            filename='family.jpg',
            original_filename='family.jpg',
            storage_path=self.photo_path,
            caption='A family memory',
            visibility='PRIVATE',
            file_size=10,
        )
        db.session.add(self.photo)
        db.session.commit()
        self.client = self.app.test_client()

    def login_admin(self):
        return self.client.post('/admin/login', data={
            'username': 'admin',
            'password': 'test-password',
        })

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()
        self.temp_dir.cleanup()

    def test_encrypted_value_round_trip_and_legacy_hash_remains_valid(self):
        encrypted = encrypt_secret('new-code', 'birthday-access-code')

        self.assertEqual(decrypt_secret(encrypted, 'birthday-access-code'), 'new-code')
        self.assertTrue(check_password_hash(self.settings.access_code_hash, 'legacy-code'))

    def test_railway_database_urls_normalize_and_keep_local_mysql_fallback(self):
        test_urls = (
            (
                'mysql://app:secret@mysql.internal:3306/chioma',
                'mysql+pymysql://app:secret@mysql.internal:3306/chioma',
            ),
            (
                'postgres://app:secret@postgres.internal:5432/chioma',
                'postgresql+psycopg://app:secret@postgres.internal:5432/chioma',
            ),
        )
        for database_url, expected_url in test_urls:
            with self.subTest(database_url=database_url), patch.dict(os.environ, {
                'SECRET_KEY': 'deployment-test-secret',
                'DATABASE_URL': database_url,
            }):
                app = create_app()
                self.assertEqual(app.config['SQLALCHEMY_DATABASE_URI'], expected_url)

        with patch.dict(os.environ, {
            'SECRET_KEY': 'deployment-test-secret',
            'DATABASE_URL': '',
            'MYSQL_URL': '',
            'POSTGRES_URL': '',
            'DB_HOST': '127.0.0.1',
            'DB_PORT': '3306',
            'DB_USER': 'root',
            'DB_PASSWORD': '',
            'DB_NAME': 'chioma_birthday',
        }):
            app = create_app()
            self.assertEqual(
                app.config['SQLALCHEMY_DATABASE_URI'],
                'mysql+pymysql://root:@127.0.0.1:3306/chioma_birthday',
            )

    def test_proxy_and_secure_cookie_settings_are_opt_in(self):
        with patch.dict(os.environ, {
            'TRUST_PROXY': 'true',
            'SESSION_COOKIE_SECURE': 'true',
        }):
            app = create_app({
                'TESTING': True,
                'SECRET_KEY': 'deployment-test-secret',
                'SQLALCHEMY_DATABASE_URI': 'sqlite://',
            })

        self.assertIsInstance(app.wsgi_app, ProxyFix)
        self.assertTrue(app.config['SESSION_COOKIE_SECURE'])

    def test_family_link_shows_all_eligible_photos_without_private_progress(self):
        token = rotate_share_token(self.family_share)
        db.session.commit()

        response = self.client.get('/share/family/' + token)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Family Memories', response.data)
        self.assertEqual(PrivateProgress.query.count(), 0)

    def test_private_family_memories_template_renders_all_slides_in_preview(self):
        with self.client.session_transaction() as browser_session:
            browser_session['admin_private_preview'] = True

        response = self.client.get('/chioma/birthday/family-memories')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'family-memory-slideshow', response.data)
        self.assertIn(b'A family memory', response.data)
        self.assertEqual(PrivateProgress.query.count(), 0)

    def test_private_journey_pages_render_with_stage_specific_context(self):
        paths = (
            '/chioma/birthday/welcome',
            '/chioma/birthday/meet-chioma',
            '/chioma/birthday/woman-behind-the-family',
            '/chioma/birthday/a-heart-that-made-room',
            '/chioma/birthday/reasons-you-are-special',
            '/chioma/birthday/things-you-enjoy',
            '/chioma/birthday/family-memories',
            '/chioma/birthday/personal-letter',
            '/chioma/birthday/birthday-blessings',
            '/chioma/birthday/birthday-cake',
            '/chioma/birthday/final-tribute',
            '/chioma/birthday/worlds-best-mom-certificate',
            '/chioma/birthday/share-your-celebration',
        )
        with self.client.session_transaction() as browser_session:
            browser_session['admin_private_preview'] = True

        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_private_final_page_shows_approved_visitor_messages_only(self):
        db.session.add_all([
            VisitorMessage(name='A Friend', message='You are loved and celebrated.', approved=True),
            VisitorMessage(name='Hidden Guest', message='This message is awaiting approval.', approved=False),
        ])
        db.session.commit()
        with self.client.session_transaction() as browser_session:
            browser_session['admin_private_preview'] = True

        response = self.client.get('/chioma/birthday/share-your-celebration')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Birthday Wishes for You', response.data)
        self.assertIn(b'You are loved and celebrated.', response.data)
        self.assertNotIn(b'This message is awaiting approval.', response.data)

    def test_family_photo_access_is_revoked_for_both_page_and_media(self):
        token = rotate_share_token(self.family_share)
        db.session.commit()
        photo_url = '/share/family/{}/photo/{}'.format(token, self.photo.share_ref)
        response = self.client.get(photo_url)
        self.assertEqual(response.status_code, 200)
        response.close()

        self.family_share.enabled = False
        db.session.commit()

        self.assertEqual(self.client.get('/share/family/' + token).status_code, 404)
        self.assertEqual(self.client.get(photo_url).status_code, 404)

    def test_private_share_link_never_bypasses_birth_year_gate(self):
        private_share = ExperienceShare.query.filter_by(kind='private').first()
        token = rotate_share_token(private_share)
        db.session.commit()

        response = self.client.get('/share/private/' + token)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/chioma/unlock'))
        self.assertEqual(PrivateProgress.query.count(), 0)
        self.assertFalse(self.client.get_cookie('session'))

    def test_rotated_token_invalidates_the_previous_link(self):
        old_token = rotate_share_token(self.family_share)
        rotate_share_token(self.family_share)

        self.assertFalse(token_matches(self.family_share, old_token))

    def test_progress_api_requires_csrf_protection(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        with self.client.session_transaction() as browser_session:
            browser_session['birthday_private_access'] = True

        response = self.client.post('/chioma/progress', json={'stage': 2, 'completed': []})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(PrivateProgress.query.count(), 0)

    def test_unknown_photo_visibility_and_disabled_music_category_fail_closed(self):
        unknown_photo = Photo(
            category_id=self.photo.category_id,
            filename='unknown.jpg',
            original_filename='unknown.jpg',
            storage_path=self.photo_path,
            visibility='UNEXPECTED',
            file_size=10,
        )
        disabled_category = MusicCategory(name='Disabled soundtrack', enabled=False)
        db.session.add_all([unknown_photo, disabled_category])
        db.session.flush()
        disabled_track = MusicTrack(
            category_id=disabled_category.id,
            title='Disabled track',
            filename='disabled.mp3',
            storage_path=self.photo_path,
            enabled=True,
        )
        db.session.add(disabled_track)
        db.session.commit()
        with self.client.session_transaction() as browser_session:
            browser_session['admin_private_preview'] = True

        self.assertEqual(self.client.get('/chioma/photos/{}'.format(unknown_photo.id)).status_code, 404)
        self.assertEqual(self.client.get('/chioma/music/{}'.format(disabled_track.id)).status_code, 404)

    def test_music_playlist_loads_categories_with_tracks_and_skips_disabled_categories(self):
        enabled_category = MusicCategory(name='Enabled playlist category')
        disabled_category = MusicCategory(name='Disabled playlist category', enabled=False)
        db.session.add_all([enabled_category, disabled_category])
        db.session.flush()
        db.session.add_all([
            MusicTrack(
                category_id=enabled_category.id,
                title='Available song',
                filename='available.mp3',
                storage_path=self.photo_path,
                enabled=True,
            ),
            MusicTrack(
                category_id=disabled_category.id,
                title='Unavailable song',
                filename='unavailable.mp3',
                storage_path=self.photo_path,
                enabled=True,
            ),
        ])
        db.session.commit()

        track_queries = []

        def capture_track_query(connection, cursor, statement, parameters, context, executemany):
            if 'music_tracks' in statement.lower():
                track_queries.append(statement.lower())

        event.listen(db.engine, 'before_cursor_execute', capture_track_query)
        try:
            response = self.client.get('/chioma/api/music')
        finally:
            event.remove(db.engine, 'before_cursor_execute', capture_track_query)

        self.assertEqual(response.status_code, 200)
        self.assertEqual([track['title'] for track in response.get_json()['tracks']], ['Available song'])
        self.assertEqual(len(track_queries), 1)
        self.assertIn('join music_categories', track_queries[0])

    def test_admin_can_change_code_without_resetting_private_progress(self):
        db.session.add(PrivateProgress(visitor_token='visitor-1', current_stage=5))
        db.session.commit()
        self.login_admin()

        response = self.client.post('/admin/access-code', data={
            'new_access_code': 'new-code',
            'confirm_access_code': 'new-code',
        })

        self.assertEqual(response.status_code, 302)
        db.session.refresh(self.settings)
        self.assertTrue(check_password_hash(self.settings.access_code_hash, 'new-code'))
        self.assertEqual(decrypt_secret(self.settings.access_code_encrypted, 'birthday-access-code'), 'new-code')
        self.assertEqual(PrivateProgress.query.filter_by(visitor_token='visitor-1').count(), 1)

    def test_admin_can_generate_and_revoke_family_link(self):
        self.login_admin()

        response = self.client.post('/admin/sharing/family/rotate')

        self.assertEqual(response.status_code, 302)
        db.session.refresh(self.family_share)
        self.assertTrue(self.family_share.enabled)
        self.assertTrue(self.family_share.token_hash)
        self.assertTrue(self.family_share.token_encrypted)

        self.client.post('/admin/sharing/family/toggle')
        db.session.refresh(self.family_share)
        self.assertFalse(self.family_share.enabled)

    def test_waiting_room_offers_enter_button_after_private_unlock(self):
        self.settings.birthday_date = date(2020, 1, 1)
        db.session.commit()
        with self.client.session_transaction() as browser_session:
            browser_session['birthday_private_access'] = True

        response = self.client.get('/chioma')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Explore your birthday experience', response.data)
        self.assertNotIn(b'Enter your birth year', response.data)

    def test_public_memories_has_slideshow_and_photo_video_card(self):
        response = self.client.get('/chioma/celebrate/photo-memories')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-video-type="photo"', response.data)

    def test_public_welcome_has_lightweight_enter_landing(self):
        response = self.client.get('/chioma/celebrate/welcome')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="publicLanding"', response.data)
        self.assertIn(b'id="enterPublicCelebration"', response.data)

    def test_waiting_room_has_drop_in_intro_and_private_entry_state(self):
        self.settings.birthday_date = date(2020, 1, 1)
        db.session.commit()
        with self.client.session_transaction() as browser_session:
            browser_session['birthday_private_access'] = True

        response = self.client.get('/chioma')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'waiting-intro', response.data)
        self.assertIn(b'Explore your birthday experience', response.data)

    def test_public_and_private_tribute_include_cartoon_video_card(self):
        public_response = self.client.get('/chioma/celebrate/a-tribute-to-chioma')
        with self.client.session_transaction() as browser_session:
            browser_session['admin_private_preview'] = True
        private_response = self.client.get('/chioma/birthday/final-tribute')

        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(private_response.status_code, 200)
        self.assertIn(b'data-video-type="cartoon"', public_response.data)
        self.assertIn(b'data-video-type="cartoon"', private_response.data)


if __name__ == '__main__':
    unittest.main()
