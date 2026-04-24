from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, time
from sqlalchemy.orm import validates

db = SQLAlchemy()


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    alarms = db.relationship('Alarm', backref='user', lazy=True)
    calendar_events = db.relationship('CalendarEvent', backref='user', lazy=True)
    auto_alarm = db.relationship('AutoAlarms', back_populates='user', uselist=False)
    google_account = db.relationship("GoogleUser", back_populates="user", uselist=False, cascade="all, delete-orphan")

    def __repr__(self):
        return f'<User {self.username}>'


class Alarm(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    time = db.Column(db.Time, nullable=False)
    days = db.Column(db.String(50), default="Mon,Tue,Wed,Thu,Fri,Sat,Sun")
    active = db.Column(db.Boolean, default=True)
    snooze = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def __repr__(self):
        return f'<Alarm {self.time}>'

    @property
    def formatted_time(self):
        return self.time.strftime('%H:%M')

    @property
    def days_list(self):
        return self.days.split(',') if self.days else []


class AutoAlarms(db.Model):
    __tablename__ = 'auto_alarms'

    id = db.Column(db.Integer, primary_key=True)
    active = db.Column(db.Boolean, default=False)
    alert_before_event = db.Column(db.Time, default=lambda: time(hour=1))
    snooze_length = db.Column(db.Time, default=lambda: time(minute=10))
    buzzer_frequency = db.Column(db.Integer, default=60)
    days = db.Column(db.String(50), default="Mon,Tue,Wed,Thu,Fri,Sat,Sun")

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    user = db.relationship('User', back_populates='auto_alarm')
    excluded_dates = db.relationship(
        'ExcludedDates',
        backref='auto_alarm',
        cascade='all, delete-orphan',
        lazy=True
    )

    @property
    def days_list(self):
        return self.days.split(',') if self.days else []

    def __repr__(self):
        return f'<AutoAlarms {self.id} user={self.user_id}>'


class ExcludedDates(db.Model):
    __tablename__ = 'excluded_dates'

    id = db.Column(db.Integer, primary_key=True)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    auto_alarm_id = db.Column(db.Integer, db.ForeignKey('auto_alarms.id'), nullable=False)

    @validates('end_date')
    def validate_end(self, key, value):
        if self.start_date and value < self.start_date:
            raise ValueError('end_date must be ≥ start_date')
        return value

    def __repr__(self):
        return f'<Excluded {self.start_date}-{self.end_date}>'


class SleepNight(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    temperature = db.Column(db.Float)
    humidity = db.Column(db.Float)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


class SoundEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    night_id = db.Column(db.Integer, db.ForeignKey('sleep_night.id'), nullable=False)
    duration = db.Column(db.Float)
    max_level = db.Column(db.Float)


class CalendarEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    start_time = db.Column(db.String(255), nullable=False)
    end_time = db.Column(db.String(255), nullable=False)
    google_event_id = db.Column(db.String(255), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def __repr__(self):
        return f'<Event {self.title}>'
    
class GoogleUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    google_id = db.Column(db.String(120), nullable=False)
    access_token = db.Column(db.String(300))
    refresh_token = db.Column(db.String(300))
    user = db.relationship("User", back_populates="google_account")