import os
from flask import Flask, render_template
from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from werkzeug.middleware.proxy_fix import ProxyFix

from .extensions import db, login_manager, migrate, csrf

load_dotenv()


def create_app(config_object=None):
    app = Flask(__name__, instance_relative_config=True)

    if config_object:
        if isinstance(config_object, dict):
            app.config.from_mapping(config_object)
        else:
            app.config.from_object(config_object)
    else:
        app.config.from_pyfile('config.py', silent=True)
        app.config['SECRET_KEY'] = os.getenv('SECRET_KEY') or app.config.get('SECRET_KEY')

        database_url = (
            os.getenv('DATABASE_URL')
            or os.getenv('MYSQL_URL')
            or os.getenv('POSTGRES_URL')
        )
        if database_url:
            database_url = make_url(database_url)
            driver_names = {
                'mysql': 'mysql+pymysql',
                'postgres': 'postgresql+psycopg',
                'postgresql': 'postgresql+psycopg',
            }
            if database_url.drivername in driver_names:
                database_url = database_url.set(
                    drivername=driver_names[database_url.drivername]
                )
            app.config['SQLALCHEMY_DATABASE_URI'] = database_url.render_as_string(
                hide_password=False
            )
        else:
            db_host = os.getenv('DB_HOST', '127.0.0.1')
            db_port = os.getenv('DB_PORT', '3306')
            db_user = os.getenv('DB_USER', 'root')
            db_password = os.getenv('DB_PASSWORD', '')
            db_name = os.getenv('DB_NAME', 'chioma_birthday')
            app.config['SQLALCHEMY_DATABASE_URI'] = (
                f"mysql+pymysql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
            )
        app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
        app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_CONTENT_LENGTH', '52428800'))
        app.config['SESSION_COOKIE_HTTPONLY'] = True
        app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

    secure_cookie = os.getenv('SESSION_COOKIE_SECURE')
    if secure_cookie is not None:
        app.config['SESSION_COOKIE_SECURE'] = secure_cookie.strip().lower() in (
            '1', 'true', 'yes'
        )
    if os.getenv('TRUST_PROXY', '').strip().lower() in ('1', 'true', 'yes'):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.config['APP_ENCRYPTION_KEY'] = os.getenv('APP_ENCRYPTION_KEY', app.config.get('APP_ENCRYPTION_KEY', ''))
    if not app.config.get('SECRET_KEY') or app.config['SECRET_KEY'] == 'development-change-me':
        raise RuntimeError('Set a strong SECRET_KEY in the environment or instance config before starting the application.')

    os.makedirs(os.path.join(app.instance_path, 'uploads', 'photos'), exist_ok=True)
    os.makedirs(os.path.join(app.instance_path, 'uploads', 'music'), exist_ok=True)
    os.makedirs(os.path.join(app.instance_path, 'uploads', 'thumbnails'), exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    login_manager.login_view = 'admin.login'
    login_manager.login_message_category = 'warning'

    from . import models

    @login_manager.user_loader
    def load_user(user_id):
        return models.AdminUser.query.get(int(user_id))

    from .user_routes import user_bp
    from .admin_routes import admin_bp
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(403)
    def forbidden(error):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template('errors/500.html'), 500

    @app.cli.command('seed')
    def seed_command():
        seed_database()
        print('Database seed data is ready.')

    return app


def seed_database():
    from datetime import date
    from werkzeug.security import generate_password_hash
    from .models import (
        AdminUser, BirthdaySettings, MotherProfile, BirthdayContent,
        AppreciationCard, PhotoCategory, MusicCategory, PublicPageSettings,
        AppearanceSettings, WaitingMessage,
    )

    if not AdminUser.query.first():
        initial_password = os.getenv('ADMIN_INITIAL_PASSWORD')
        if not initial_password:
            raise RuntimeError('Set ADMIN_INITIAL_PASSWORD before initializing the first administrator account.')
        admin = AdminUser(username='admin')
        admin.set_password(initial_password)
        db.session.add(admin)

    if not BirthdaySettings.query.first():
        initial_access_code = os.getenv('INITIAL_BIRTHDAY_ACCESS_CODE')
        if not initial_access_code:
            raise RuntimeError('Set INITIAL_BIRTHDAY_ACCESS_CODE before initializing birthday settings.')
        db.session.add(BirthdaySettings(
            slug='chioma',
            birthday_date=date(2026, 12, 27),
            unlock_time='00:00',
            timezone='Africa/Lagos',
            access_code_hash=generate_password_hash(initial_access_code),
            birthday_title='Happy Birthday, Chioma Erica Alamu!',
        ))

    if not MotherProfile.query.first():
        db.session.add(MotherProfile(
            full_name='Chioma Erica Alamu',
            public_biography='Chioma Erica Alamu is a hardworking, caring and family-oriented woman whose warmth and dedication make the people around her feel supported.',
            private_biography='Chioma Erica Alamu is hardworking, caring, warm, disciplined, supportive, generous and deeply family-oriented. She gives advice, supports the people around her and ensures that family needs are attended to.',
            interests='Nigerian gospel music, international gospel music, Indian movies and television programmes, cooking and family activities.',
        ))

    initial_content = {
        'waiting_message': 'Something beautiful is coming…',
        'unlock_message': 'IT’S FINALLY YOUR DAY! ❤️',
        'welcome_message': 'Today is a celebration of the care, strength, warmth and dedication you bring to the people around you.',
        'meet_chioma_intro': 'Chioma Erica Alamu is hardworking, caring, warm, disciplined, supportive, generous and deeply family-oriented.',
        'family_tribute': 'With hard work, care and remarkable dedication, she gives her family strength and stability. She works, goes to the market, attends to household needs and ensures the people around her are cared for—even on tiring days.',
        'family_tribute_intro': 'Her care is seen in the ordinary responsibilities she faithfully carries and in the love behind every practical act.',
        'private_story': 'Mom, thank you for the love, guidance and support you have given me. You have been there through every stage of my life, encouraging me to keep learning, growing and believing in myself.\nYour sacrifices and the many ways you show up for me mean more than I can put into words. I carry your lessons with me, and I will always be grateful for the care and strength you have given me.\nThank you for being my mother, standing by me and always wanting the best for me. I love you, Mom. Happy birthday.',
        'birthday_letter': 'Dear Chioma,\n\nI am deeply grateful for your care, support and love throughout my education and upbringing. You have been a woman of strength, kindness and dedication, and I am thankful for the role you continue to play in my life.\n\nHappy birthday. May this new season bring peace, joy, good health and continued progress. Congratulations on your recent promotion.\n\nWith love and gratitude.',
        'birthday_blessings_intro': 'May this new year hold good health, peace, fulfilment and opportunities that honour the dedication you give to every responsibility.',
        'public_tribute': 'Chioma Erica Alamu is a warm, hardworking and dependable woman. Her care, generosity and commitment to family and the people around her make her truly special.',
        'closing_message': 'You are deeply loved, appreciated and celebrated. May every beautiful thing this day represents continue throughout your year.',
        'public_welcome': 'Today, we’re celebrating someone special.',
        'public_meet_intro': 'Chioma Erica Alamu is hardworking, caring, warm, disciplined, supportive, generous and deeply family-oriented.',
        'public_special_intro': 'Chioma’s special qualities are expressed through the way she cares, works and supports others.',
        'public_qualities_intro': 'Her positive influence begins with a hardworking spirit and continues through kindness, discipline and generosity.',
        'public_memories_intro': 'Every photograph holds a small piece of a much larger story.',
        'public_message_intro': 'Share a kind, personal birthday wish for Chioma with friends and loved ones.',
        'public_final_message': 'May this birthday be remembered for the love surrounding you and the appreciation expressed by everyone who knows your heart.',
    }
    content_stage_numbers = {
        'welcome_message': 1, 'meet_chioma_intro': 2, 'family_tribute': 3,
        'family_tribute_intro': 3, 'private_story': 4, 'birthday_letter': 8,
        'birthday_blessings_intro': 9, 'closing_message': 11,
        'public_tribute': 6, 'public_welcome': 1, 'public_meet_intro': 2,
        'public_special_intro': 3, 'public_qualities_intro': 4,
        'public_memories_intro': 5, 'public_message_intro': 7,
        'public_final_message': 9,
    }
    for key, body in initial_content.items():
        if not BirthdayContent.query.filter_by(content_key=key).first():
            db.session.add(BirthdayContent(content_key=key, stage_number=content_stage_numbers.get(key, 0), title=key.replace('_', ' ').title(), body=body))

    if WaitingMessage.query.count() == 0:
        waiting_messages = [
            'You are loved. ❤️',
            'Today is all about you.',
            'You deserve every beautiful thing life has to offer.',
            'Someone as special as you deserves to be celebrated.',
            'A beautiful soul deserves a beautiful celebration.',
            'Your kindness makes the world brighter.',
            'Get ready for a day filled with love and happiness.',
            'Today, we celebrate YOU!',
        ]
        for index, message in enumerate(waiting_messages):
            db.session.add(WaitingMessage(message=message, enabled=True, display_order=index))

    if AppreciationCard.query.count() == 0:
        private_cards = [
            ('Your kindness', 'Your kindness touches the people around you.', 'fa-heart'),
            ('Your strength', 'Your strength is steady and inspiring.', 'fa-dumbbell'),
            ('Your dedication', 'Your dedication to family and responsibility is remarkable.', 'fa-award'),
            ('Your generosity', 'Your generosity creates comfort and hope.', 'fa-hand-holding-heart'),
            ('Your discipline', 'Your discipline and sense of purpose are admirable.', 'fa-seedling'),
            ('Your support', 'Your support makes a meaningful difference.', 'fa-hands-holding-circle'),
        ]
        for index, (title, body, icon) in enumerate(private_cards):
            db.session.add(AppreciationCard(title=title, body=body, icon=icon, audience='private', display_order=index))

    for name, description in [
        ('Family Pictures', 'Capture the beautiful moments.'),
        ('Pictures With Children', 'A mother’s greatest treasures.'),
        ('Personal Pictures', 'Her beautiful moments.'),
        ('Award Portrait', 'A dedicated portrait for the Best Mum Award.'),
        ('Special Memories', 'Every picture tells a story.'),
        ('Birthday Pictures', 'Decorations and birthday memories.'),
        ('General Pictures', 'Other beautiful photographs.'),
    ]:
        if not PhotoCategory.query.filter_by(name=name).first():
            db.session.add(PhotoCategory(name=name, description=description))

    for name in [
        'International Christian Music', 'Nigerian Christian Music', 'Celebration Music'
    ]:
        if not MusicCategory.query.filter_by(name=name).first():
            db.session.add(MusicCategory(name=name))

    if not PublicPageSettings.query.first():
        db.session.add(PublicPageSettings())

    if not AppearanceSettings.query.first():
        db.session.add(AppearanceSettings())

    db.session.commit()

app = create_app()
