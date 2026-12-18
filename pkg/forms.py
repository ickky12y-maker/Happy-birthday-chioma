from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, DateField, TimeField, SelectField, BooleanField, IntegerField, FileField, SubmitField
from wtforms.validators import DataRequired, EqualTo, Length, Optional


class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(max=80)])
    password = PasswordField('Password', validators=[DataRequired()])


class BirthdaySettingsForm(FlaskForm):
    slug = StringField('URL slug', validators=[DataRequired(), Length(max=80)])
    birthday_date = DateField('Birthday date', validators=[DataRequired()])
    unlock_time = TimeField('Unlock time', validators=[DataRequired()])
    timezone = StringField('Timezone', validators=[DataRequired(), Length(max=50)])
    birthday_title = StringField('Birthday title', validators=[DataRequired(), Length(max=200)])


class AccessCodeForm(FlaskForm):
    new_access_code = PasswordField('New birthday access code', validators=[DataRequired(), Length(min=4, max=20)])
    confirm_access_code = PasswordField(
        'Confirm new birthday access code',
        validators=[DataRequired(), EqualTo('new_access_code', message='The access codes do not match.')],
    )


class ProfileForm(FlaskForm):
    full_name = StringField('Full name', validators=[DataRequired(), Length(max=160)])
    public_biography = TextAreaField('Public biography', validators=[DataRequired()])
    private_biography = TextAreaField('Private biography', validators=[DataRequired()])
    interests = TextAreaField('Known interests', validators=[DataRequired()])


class ContentForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired(), Length(max=200)])
    body = TextAreaField('Content', validators=[DataRequired()])
    enabled = BooleanField('Enabled')
    display_order = IntegerField('Display order', validators=[Optional()])


class CardForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired(), Length(max=120)])
    body = TextAreaField('Description', validators=[DataRequired()])
    icon = StringField('Font Awesome icon class', validators=[DataRequired(), Length(max=80)])
    audience = SelectField('Audience', choices=[('private', 'Private'), ('public', 'Public')])
    enabled = BooleanField('Enabled')


class PhotoUploadForm(FlaskForm):
    category_id = SelectField('Category', coerce=int, validators=[DataRequired()])
    caption = StringField('Caption', validators=[Optional(), Length(max=500)])
    visibility = SelectField('Visibility', choices=[('PRIVATE', 'PRIVATE'), ('PUBLIC_APPROVED', 'PUBLIC APPROVED'), ('DISABLED', 'DISABLED')])
    photos = FileField('Photographs', validators=[Optional()])


class MusicUploadForm(FlaskForm):
    category_id = SelectField('Category', coerce=int, validators=[DataRequired()])
    title = StringField('Song title', validators=[DataRequired(), Length(max=160)])
    artist = StringField('Artist', validators=[Optional(), Length(max=160)])
    playback_seconds = SelectField('Playback duration', coerce=int, choices=[(30, '30 seconds'), (60, '1 minute'), (120, '2 minutes'), (180, '3 minutes'), (300, '5 minutes')])
    random_start = BooleanField('Random start position')
    audio = FileField('Audio file', validators=[Optional()])


class VisitorMessageForm(FlaskForm):
    name = StringField('Your name', validators=[DataRequired(), Length(min=2, max=100)])
    message = TextAreaField('Birthday message', validators=[DataRequired(), Length(min=3, max=2000)])
    photo = FileField('Optional photograph', validators=[Optional()])


class PublicSettingsForm(FlaskForm):
    sharing_title = StringField('Social sharing title', validators=[DataRequired(), Length(max=200)])
    sharing_description = TextAreaField('Social sharing description', validators=[DataRequired(), Length(max=500)])
    welcome_message = TextAreaField('Public welcome message', validators=[DataRequired(), Length(max=500)])


class AppearanceForm(FlaskForm):
    primary_color = StringField('Primary colour', validators=[DataRequired(), Length(max=20)])
    accent_color = StringField('Accent colour', validators=[DataRequired(), Length(max=20)])
    animation_enabled = BooleanField('Enable animations')
    crossfade_seconds = SelectField('Crossfade', coerce=int, choices=[(0, 'OFF'), (3, '3 seconds'), (5, '5 seconds'), (8, '8 seconds')])
    now_playing_seconds = SelectField('Now Playing notification', coerce=int, choices=[(5, '5 seconds'), (6, '6 seconds'), (7, '7 seconds')])


class WaitingMessageForm(FlaskForm):
    message = StringField('Birthday message', validators=[DataRequired(), Length(min=3, max=300)])
    enabled = BooleanField('Enabled')
    display_order = IntegerField('Display order', validators=[Optional()])
