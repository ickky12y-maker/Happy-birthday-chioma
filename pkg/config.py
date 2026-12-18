import os


class GeneralConfig:
    SECRET_KEY = os.getenv('SECRET_KEY')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'


class LiveConfig(GeneralConfig):
    SECRET_KEY = os.getenv('SECRET_KEY')


class TestConfig(GeneralConfig):
    TESTING = True
