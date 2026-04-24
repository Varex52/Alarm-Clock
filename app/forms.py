from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, TimeField, SelectMultipleField, \
    ValidationError, DateTimeField, HiddenField, DateField
from wtforms.validators import DataRequired, Email, EqualTo, Length
from wtforms.fields import TextAreaField

class SignupForm(FlaskForm):
    username = StringField('What should we call you?', validators=[DataRequired(), Length(min=3, max=50)], render_kw={"placeholder": "Enter your profile name"})
    email = StringField('Email', validators=[DataRequired(), Email()], render_kw={"placeholder": "Enter your email address"})
    password = PasswordField('Your password', validators=[DataRequired(), Length(min=6)], render_kw={"placeholder": "Enter your password"})
    confirm_password = PasswordField('Confirm password', validators=[DataRequired(), EqualTo('password')], render_kw={"placeholder": "Confirm your password"})
    submit = SubmitField('Register')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Your password', description="Enter password", validators=[DataRequired()])
    remember = BooleanField('Remember me')
    submit = SubmitField('Login')

class AlarmForm(FlaskForm):
    name = HiddenField(default="Alarm")
    time = TimeField('Alarm Time', validators=[DataRequired()], format='%H:%M')
    days = SelectMultipleField('Days', choices=[
        ('Mon', 'Monday'),
        ('Tue', 'Tuesday'),
        ('Wed', 'Wednesday'),
        ('Thu', 'Thursday'),
        ('Fri', 'Friday'),
        ('Sat', 'Saturday'),
        ('Sun', 'Sunday')
    ])
    active = BooleanField('Active', default=True)
    snooze = BooleanField('Snooze', default=True)
    submit = SubmitField('Save Alarm')

class DataPreferencesForm(FlaskForm):
    date = DateField('Select Date', format='%Y-%m-%d', validators=[DataRequired()])
    submit = SubmitField('Load Data')


class CalendarEventForm(FlaskForm):
    title = StringField('Event Title', validators=[DataRequired(), Length(min=1, max=100)], render_kw={"placeholder": "Enter the event title"})
    start_time = DateTimeField('Start Time', format='%Y-%m-%d %H:%M', validators=[DataRequired()])
    end_time = DateTimeField('End Time', format='%Y-%m-%d %H:%M', validators=[DataRequired()])
    description = TextAreaField('Description', render_kw={"placeholder": "Enter event description"})
    submit = SubmitField('Save Event')

