from flask import Flask, render_template, redirect, url_for, flash, request, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, User, Alarm, SleepNight, CalendarEvent, SoundEvent, AutoAlarms, ExcludedDates, GoogleUser
from forms import SignupForm, LoginForm, AlarmForm, DataPreferencesForm, CalendarEventForm
from google.auth.transport.requests import Request as AuthRequest, Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2 import id_token
from google.auth import exceptions

from config import Config
from datetime import datetime, timedelta, timezone, time, UTC
from sqlite3 import IntegrityError
from dateutil import parser
import os
import json
import requests


# Constants and Configuration

os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

# ThingsBoard configuration
THINGSBOARD_URL = "https://thingsboard.cs.cf.ac.uk"
JWT_TOKEN = "eyJhbGciOiJIUzUxMiJ9.eyJzdWIiOiJncm91cDIxQGNhcmRpZmYuYWMudWsiLCJzY29wZXMiOlsiVEVOQU5UX0FETUlOIl0sInVzZXJJZCI6IjkxOGE1MTUwLWQxOTgtMTFlZi05NjkzLWY3NWRhNjRlN2IzYSIsImVuYWJsZWQiOnRydWUsImlzUHVibGljIjpmYWxzZSwidGVuYW50SWQiOiI4Y2U0ZTUyMC1kMTk4LTExZWYtOTY5My1mNzVkYTY0ZTdiM2EiLCJjdXN0b21lcklkIjoiMTM4MTQwMDAtMWRkMi0xMWIyLTgwODAtODA4MDgwODA4MDgwIiwiaXNzIjoidGhpbmdzYm9hcmQuaW8iLCJpYXQiOjE3NDYzNzE0NTQsImV4cCI6MTc0NjM4MDQ1NH0.cvSRs8lhG7DG79BBWyKJUq-i2giwnA81Lc0lzFjUUjc9ocY4T56RFZJ6qVEkUPNfGNlW0es4JdeTko5t4Bs99w"
DEVICE_ACCESS_TOKEN = "W3lcQZ3QL6aH3uKD6dgo"

# Day abbreviations
DAY_ABBREVS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

# Flask app setup
app = Flask(__name__)
app.config.from_object('config.Config')

# Database initialization
db.init_app(app)
with app.app_context():
    db.create_all()

# Login manager setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Global variables
LOGGED_IN = False
USER = None

# Helper Functions

def get_google_calendar_service():
    """
    Initializes and returns Google Calendar API service with proper credentials.
    """
    if not current_user.is_authenticated or not current_user.google_account:
        flash('Please connect your Google account first.', 'info')
        return None, redirect(url_for('authorize'))

    google_user = current_user.google_account  
    
    if not google_user.refresh_token:  
        app.logger.warning(
            f"User {current_user.id} ({current_user.email}) is missing Google refresh token. Redirecting to authorize.")
        flash('Your connection to Google Calendar needs to be refreshed. Please re-authorize.', 'warning')
        return None, redirect(url_for('authorize'))

    try:
        credentials = Credentials(
            token=google_user.access_token,  # Changed from current_user.access_token
            refresh_token=google_user.refresh_token,  # Changed from current_user.refresh_token
            token_uri='https://oauth2.googleapis.com/token',
            client_id=Config.GOOGLE_CLIENT_ID,
            client_secret=Config.GOOGLE_CLIENT_SECRET
        )

        if credentials.expired:
            app.logger.info(
                f"Credentials expired for user {current_user.id} ({current_user.email}). Attempting refresh.")
            try:
                credentials.refresh(AuthRequest())
                app.logger.info(f"Refresh successful for user {current_user.id}. Updating tokens in DB.")
                google_user.access_token = credentials.token  # Update GoogleUser instead of User
                if credentials.refresh_token:
                    google_user.refresh_token = credentials.refresh_token
                db.session.commit()
                app.logger.info(f"Tokens updated in DB for user {current_user.id}.")
            except exceptions.RefreshError as e:
                app.logger.error(
                    f"Failed to refresh token for user {current_user.id} ({current_user.email}): {e}. Re-authorization required.")
                flash('Could not refresh connection to Google Calendar. Please re-authorize.', 'danger')
                return None, redirect(url_for('authorize'))

        service = build('calendar', 'v3', credentials=credentials)
        return service, None

    except exceptions.RefreshError as e:
        app.logger.error(
            f"Caught RefreshError during service build for user {current_user.id} ({current_user.email}): {e}. Re-authorization required.",
            exc_info=True)
        flash('Your Google session expired or was revoked. Please re-authorize.', 'danger')
        return None, redirect(url_for('authorize'))
    except Exception as e:
        app.logger.error(
            f"Unexpected error getting Google Calendar service for user {current_user.id} ({current_user.email}): {e}",
            exc_info=True)
        flash('An unexpected error occurred while accessing Google Calendar service.', 'error')
        return None, redirect(url_for('dashboard'))

def get_events_for_auto_alarms():
    """
    Fetches calendar events from Google Calendar for auto-alarm generation.
    """
    service, redirect_response = get_google_calendar_service()
    if redirect_response:
        return jsonify(
            {'success': False, 'error': 'Authorization required or failed.', 'redirect': url_for('authorize')}), 401

    if not service:
        return jsonify({'success': False, 'error': 'Failed to get Google Calendar service.'}), 500

    try:
        UTC = timezone.utc
        time_min = (datetime.now(UTC) - timedelta(days=30)).isoformat()
        time_max = (datetime.now(UTC) + timedelta(days=90)).isoformat()

        events_result = service.events().list(
            calendarId='primary',
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        

        events = events_result.get('items', [])
        formatted_events = []

        for event in events:
            start = event.get('start', {}).get('dateTime') or event.get('start', {}).get('date')
            end = event.get('end', {}).get('dateTime') or event.get('end', {}).get('date')
            if start and end: 
                formatted_events.append({
                    'id': event.get('id'),
                    'title': event.get('summary', 'No Title'),
                    'start-time': str(start.split('T')[1])[:-1],
                    'start-date': str(start.split('T')[0]),
                })
        return formatted_events  

    except exceptions.RefreshError as e:
        app.logger.error(
            f"Caught RefreshError during API call in /api/events for user {current_user.id} ({current_user.email}): {e}. Re-authorization required.",
            exc_info=True)
        flash('Your Google session expired or was revoked. Please re-authorize.', 'danger')
        return jsonify({'success': False, 'error': 'Refresh token failed.', 'redirect': url_for('authorize')}), 401

    except Exception as e:
        app.logger.error(f"Unexpected error in /api/events for user {current_user.id} ({current_user.email}): {e}",
                         exc_info=True)
        flash('An unexpected error occurred while fetching Google Calendar events.', 'error')
        return jsonify({'success': False, 'error': 'An unexpected server error occurred.'}), 500

def generate_alarms_for_next_week(events, auto_alarm_settings):
    """
    Generates alarm objects based on calendar events and auto-alarm settings.
    Filters events to only those in the next 7 days that match configured days.
    Calculates alarm times based on 'alert_before_event' setting.
    Returns list of alarm dictionaries ready for ThingsBoard.
    """
    alarms = []
    today = datetime.now().date()
    next_week_dates = [today + timedelta(days=i) for i in range(7)]
    alarm_days = [day.strip() for day in auto_alarm_settings.days_list]
    
    for event in events:
        event_date = parser.parse(event['start-date']).date()
        event_time = parser.parse(event['start-time']).time()
        event_datetime = datetime.combine(event_date, event_time)
        
        if event_date not in next_week_dates:
            continue
            
        event_day = event_datetime.strftime('%a')
        if event_day not in alarm_days:
            continue
            
        alert_before = auto_alarm_settings.alert_before_event
        alarm_time = (datetime.combine(datetime.min.date(), event_time) - 
                     timedelta(hours=alert_before.hour, 
                              minutes=alert_before.minute,
                              seconds=alert_before.second)).time()
        
        alarm = {
            "id": f"auto_{event['id']}",
            "time": alarm_time.strftime("%H:%M"),
            "days": event_day,
            "active": auto_alarm_settings.active
        }
        alarms.append(alarm)
    
    return alarms

# Authentication and User Management

@login_manager.user_loader
def load_user(user_id):
    """
    Flask-Login required user loader callback.
    Retrieves user from database by ID for session management.
    """
    return User.query.get(int(user_id))

@app.route('/')
def index():
    """
    Application root route.
    Redirects authenticated users to dashboard, shows index page for others.
    """
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """
    Handles new user registration.
    Validates form data, checks for existing email, hashes password.
    Creates new user record in database.
    """
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    form = SignupForm()

    if form.validate_on_submit():
        existing_user = User.query.filter_by(email=form.email.data).first()
        if existing_user:
            flash('Email already registered', 'danger')
            return render_template('signup.html', form=form)

        hashed_password = generate_password_hash(form.password.data, method='pbkdf2:sha256')
        new_user = User(
            username=form.username.data,
            email=form.email.data,
            password=hashed_password
        )

        db.session.add(new_user)
        db.session.commit()

        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('signup.html', form=form)

@app.route('/login', methods=['Get', 'POST'])
def login():
    """
    Handles user authentication.
    Validates credentials against database, manages login state.
    Updates global LOGGED_IN and USER variables for sleep data reception.
    """
    global LOGGED_IN, USER
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    form = LoginForm()

    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user, remember=form.remember.data)
            next_page = request.args.get('next')
            flash('login successful!', 'success')
            LOGGED_IN = True
            USER = user
            return redirect(next_page or url_for('dashboard'))
        else:
            flash('Login failed. Please check your email and password.', 'danger')

    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    """
    Handles user logout.
    Clears session and global user variables.
    """
    global LOGGED_IN, USER
    logout_user()
    LOGGED_IN = False
    USER = None
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

# Main Application Routes

@app.route('/dashboard')
@login_required
def dashboard():
    """
    Main authenticated user dashboard.
    Displays welcome message with username.
    """
    return render_template('dashboard.html', username=current_user.username)

@app.route('/connect')
@login_required
def connect():
    """
    Connection management page.
    Placeholder for future device connection management.
    """
    return render_template('connect.html')

# Alarm Management

@app.route('/alarms')
@login_required
def view_alarms():
    """
    Displays all alarms for current user.
    Shows list view of active/inactive alarms.
    """
    print(current_user)
    alarms = Alarm.query.filter_by(user_id=current_user.id).all()
    return render_template('alarms.html', alarms=alarms)

@app.route('/alarm/create', methods=['GET', 'POST'])
@login_required
def create_alarm():
    """
    Handles alarm creation form.
    Validates input, normalizes days, creates new alarm record.
    Provides time suggestions for UX.
    """
    form = AlarmForm()
    now = datetime.now()
    current_time = now.strftime("%H:%M")
    prev_time = (now - timedelta(minutes=1)).strftime("%H:%M")
    next_time = (now + timedelta(minutes=1)).strftime("%H:%M")

    if form.validate_on_submit():

        new_alarm = Alarm(
            time   = form.time.data,
            days   = ','.join(form.days.data),
            active = True,
            snooze = form.snooze.data,
            user_id= current_user.id
        )
        db.session.add(new_alarm)
        db.session.commit()
        return redirect(url_for('view_alarms'))

    return render_template(
        'alarm_create.html',
        form=form,
        prev_time=prev_time,
        current_time=current_time,
        next_time=next_time,
    )

@app.route('/alarm/edit/<int:alarm_id>', methods=['GET', 'POST'])
@login_required
def edit_alarm(alarm_id):
    """
    Handles alarm editing form.
    Validates user owns alarm, updates record with form data.
    Maintains time selection UX.
    """
    alarm = Alarm.query.get_or_404(alarm_id)

    if alarm.user_id != current_user.id:
        flash('You do not have permission to edit this alarm.', 'danger')
        return redirect(url_for('view_alarms'))

    alarm_time = datetime.combine(datetime.now(), alarm.time)
    current_time = alarm_time.strftime("%H:%M")
    prev_time = (alarm_time - timedelta(minutes=1)).strftime("%H:%M")
    next_time = (alarm_time + timedelta(minutes=1)).strftime("%H:%M")

    form = AlarmForm(obj=alarm)
    form.days.data = alarm.days.split(',') if alarm.days else []

    if form.validate_on_submit():

        alarm.time = form.time.data
        alarm.days = ','.join(form.days.data)
        alarm.snooze = form.snooze.data
        alarm.active = True    # keep enabled after edit
        db.session.commit()
        flash('Alarm updated successfully!', 'success')
        return redirect(url_for('view_alarms'))

    return render_template(
        'alarm_create.html',
        form=form,
        alarm=alarm,
        prev_time=prev_time,
        current_time=current_time,
        next_time=next_time,
    )

@app.route('/alarm/toggle/<int:alarm_id>')
@login_required
def toggle_alarm(alarm_id):
    """
    Toggles alarm active/inactive state.
    Validates user ownership before modifying.
    """
    alarm = Alarm.query.get_or_404(alarm_id)

    if alarm.user_id != current_user.id:
        flash('You do not have permission to modify this alarm.', 'danger')
        return redirect(url_for('view_alarms'))

    alarm.active = not alarm.active
    db.session.commit()

    status = 'activated' if alarm.active else 'deactivated'
    flash(f'Alarm {status} successfully!', 'success')
    return redirect(url_for('view_alarms'))

@app.route('/alarm/delete/<int:alarm_id>')
@login_required
def delete_alarm(alarm_id):
    """
    Deletes specified alarm.
    Validates user ownership before deletion.
    """
    alarm = Alarm.query.get_or_404(alarm_id)

    if alarm.user_id != current_user.id:
        flash('You do not have permission to delete this alarm.', 'danger')
        return redirect(url_for('view_alarms'))

    db.session.delete(alarm)
    db.session.commit()

    flash('Alarm deleted successfully!', 'success')
    return redirect(url_for('view_alarms'))

@app.route('/sync', methods=['GET'])
@login_required
def sync_alarms():
    """
    Synchronizes alarms with ThingsBoard.
    """
    try:
        # Get manual alarms
        manual = (Alarm.query
                        .filter_by(user_id=current_user.id, active=True)
                        .all())

        alarm_list = [{
            "id": str(al.id),
            "time": al.time.strftime("%H:%M"),
            "days": al.days,
            "active": True
        } for al in manual]

        # Check if we need to fetch calendar events
        settings = current_user.auto_alarm
        if settings and settings.active and current_user.google_account:  
            service, redirect_resp = get_google_calendar_service()
            if redirect_resp:                 # needs OAuth refresh
                return redirect_resp
            
         
            events = get_events_for_auto_alarms()
            if isinstance(events, tuple):
                return events

            alarm_list += generate_alarms_for_next_week(events, settings)
           
        # Verify ThingsBoard URL is reachable first
        try:
            # Test DNS resolution
            import socket
            socket.gethostbyname('thingsboard.cs.cf.ac.uk')
        except socket.gaierror:
            app.logger.error("Failed to resolve ThingsBoard hostname")
            return jsonify({
                "status": "failed",
                "error": "Could not resolve ThingsBoard server hostname"
            }), 500

        # Send alarms to ThingsBoard
        headers = {
            "Authorization": f"Bearer {JWT_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {"alarm_data": alarm_list}

        try:
            resp = requests.post(
                f"{THINGSBOARD_URL}/api/v1/{DEVICE_ACCESS_TOKEN}/attributes",
                headers=headers,
                json=payload,
                timeout=5
            )
            resp.raise_for_status()
            return jsonify({
                "status": "success",
                "alarms_sent": len(alarm_list)
            })
        except requests.exceptions.RequestException as e:
            app.logger.error(f"ThingsBoard sync failed: {str(e)}")
            return jsonify({
                "status": "failed", 
                "error": str(e)
            }), 500

    except Exception as e:
        app.logger.error(f"Unexpected error in sync_alarms: {str(e)}")
        return jsonify({
            "status": "failed",
            "error": "Internal server error"
        }), 500

# Sleep Data Management

@app.route('/receive', methods=['POST'])
def receive_sleep_data():
    """
    API endpoint for receiving sleep data from IoT devices.
    Handles JSON payload with sleep metrics and sound events.
    Validates required fields and stores in database.
    Uses global USER variable for association.
    """
    global LOGGED_IN, USER
    if not LOGGED_IN:
        return jsonify({"status": "error: not logged in"}), 400

    try:
        data = request.json
        print("Received sleep data:", data)

        if 'start_time' in data and 'end_time' in data:
            new_night = SleepNight(
                start_time=datetime.fromtimestamp(data['start_time']),
                end_time=datetime.fromtimestamp(data['end_time']),
                temperature=data.get('temperature'),
                humidity=data.get('humidity'),
                user_id=USER.id
            )
            db.session.add(new_night)
            db.session.flush()

            sound_events = data.get('sound_events', [])
            print(f"Processing {len(sound_events)} sound events")

            for event in sound_events:
                new_event = SoundEvent(
                    night_id=new_night.id,
                    duration=event['duration'],
                    max_level=event['max_level']
                )
                db.session.add(new_event)

            db.session.commit()
            print(f"Successfully stored night data with {len(sound_events)} events")

            return jsonify({"status": "success", "night_id": new_night.id}), 200
        else:
            return jsonify({"status": "error: missing required fields"}), 400

    except Exception as e:
        db.session.rollback()
        print(f"Error processing sleep data: {str(e)}")
        return jsonify({"status": f"error: {str(e)}"}), 500

# Settings and Preferences

@app.route('/settings/account')
@login_required
def account():
    """
    Displays basic account information page.
    Shows username and email address.
    """
    return render_template('account.html', username=current_user.username, email=current_user.email)

@app.route('/settings/preferences')
@login_required
def preferences():
    """
    Placeholder for future preferences management.
    Currently just renders template.
    """
    return render_template('preferences.html')

@app.route('/settings/data-preferences', methods=['GET', 'POST'])
@login_required
def data_preferences():
    """
    Displays and filters sleep data by date.
    Shows aggregated metrics for selected night.
    Handles date selection form.
    """
    form = DataPreferencesForm()
    target_date = datetime.now().date() - timedelta(days=1)

    if form.validate_on_submit():
        target_date = form.date.data

    start_datetime = datetime.combine(target_date, datetime.min.time())
    end_datetime = datetime.combine(target_date + timedelta(days=1), datetime.min.time())

    night_data = SleepNight.query.filter(
        SleepNight.user_id == current_user.id,
        SleepNight.end_time >= start_datetime,
        SleepNight.end_time < end_datetime
    ).first()

    avg_values = {
        'temperature': None,
        'humidity': None,
        'event_length': None,
        'max_event_level': None,
        'event_count': 0
    }

    if night_data:
        sound_events = SoundEvent.query.filter(
            SoundEvent.night_id == night_data.id
        ).all()

        if sound_events:
            total_duration = sum(event.duration for event in sound_events)
            avg_duration = total_duration / len(sound_events)
            avg_max_level = sum(event.max_level for event in sound_events) / len(sound_events)
        else:
            avg_duration = 0
            avg_max_level = 0

        avg_values = {
            'temperature': round(night_data.temperature, 1) if night_data.temperature else None,
            'humidity': round(night_data.humidity, 1) if night_data.humidity else None,
            'event_length': round(avg_duration, 2),
            'max_event_level': round(avg_max_level, 2),
            'event_count': len(sound_events)
        }

    form.date.data = target_date

    return render_template(
        'data-preferences.html',
        form=form,
        avg_values=avg_values,
        selected_date=target_date.strftime('%d/%m/%Y')
    )

# Google Calendar Integration

@app.route('/authorize')
def authorize():
    """
    Initiates Google OAuth2 flow.
    Generates authorization URL and stores state in session.
    """
    flow = Flow.from_client_secrets_file(
        'app\client_secret.json', 
        scopes=Config.GOOGLE_API_SCOPES,
        redirect_uri=url_for('oauth2callback', _external=True))
    authorization_url, state = flow.authorization_url(access_type='offline', prompt='consent')
    session['state'] = state
    
    return redirect(authorization_url)

@app.route('/oauth2callback')
def oauth2callback():
    """Google OAuth2 callback handler."""
    state = session['state']
    flow = Flow.from_client_secrets_file(
        'app/client_secret.json',
        scopes=Config.GOOGLE_API_SCOPES,
        redirect_uri=url_for('oauth2callback', _external=True))
    flow.fetch_token(authorization_response=request.url)

    if not flow.credentials:
        flash('Authorization failed.', 'danger')
        return redirect(url_for('login'))

    credentials = flow.credentials

    try:
        request_session = requests.Session()
        auth_request = AuthRequest(session=request_session)

        id_info = id_token.verify_oauth2_token(
            credentials.id_token, auth_request, Config.GOOGLE_CLIENT_ID
        )
        google_id = id_info['sub']
        email = id_info.get('email')

    except (ValueError, KeyError) as e:
        app.logger.error(f"Invalid ID token: {e}")
        flash('Invalid Google authentication token.', 'danger')
        return redirect(url_for('login'))

    # Check if we have a logged in user (linking to existing account)
    if current_user.is_authenticated:

        # Create or update GoogleUser record for current user
        google_user = current_user.google_account
        if not google_user:
            google_user = GoogleUser(
                user_id=current_user.id,
                google_id=google_id
            )
            db.session.add(google_user)
        
        google_user.access_token = credentials.token
        if credentials.refresh_token:
            google_user.refresh_token = credentials.refresh_token
        
        db.session.commit()
        flash('Successfully linked your Google account!', 'success')
        return redirect(url_for('calendar'))

    # Not logged in - normal login/signup flow
    google_user = GoogleUser.query.filter_by(google_id=google_id).first()
    
    if google_user:
        # Existing Google user - log them in
        user = google_user.user
    else:
        # New Google user - check if email exists
        if email:
            user = User.query.filter_by(email=email).first()
            if user:
                # Email exists - link accounts
                google_user = GoogleUser(
                    user_id=user.id,
                    google_id=google_id
                )
                db.session.add(google_user)
            else:
                # Completely new user
                username = id_info.get('name') or email.split('@')[0]
                user = User(
                    username=username,
                    email=email,
                    password="!"  # Placeholder for OAuth users
                )
                db.session.add(user)
                db.session.flush()  # Get user ID
                
                google_user = GoogleUser(
                    user_id=user.id,
                    google_id=google_id
                )
                db.session.add(google_user)
        
        db.session.commit()

    # Update tokens
    google_user.access_token = credentials.token
    if credentials.refresh_token:
        google_user.refresh_token = credentials.refresh_token
    db.session.commit()

    login_user(user)
    flash('Successfully connected to Google Calendar!', 'success')
    return redirect(url_for('calendar'))

@app.route('/calendar')
@login_required
def calendar():
    """
    Main calendar view page.
    Handles Google API authentication and token refresh.
    Displays upcoming calendar events.
    """
    if not current_user.google_account: 
        flash('Please connect your Google account first.', 'info')
        return redirect(url_for('authorize'))

    google_user = current_user.google_account
    
    if not google_user.refresh_token:
        app.logger.warning(
            f"User {current_user.id} ({current_user.email}) is missing Google refresh token. Redirecting to authorize.")
        flash('Your connection to Google Calendar needs to be refreshed. Please re-authorize.', 'warning')
        return redirect(url_for('authorize'))

    try:
        credentials = Credentials(
            token=google_user.access_token,  # Changed from current_user.access_token
            refresh_token=google_user.refresh_token,  # Changed from current_user.refresh_token
            token_uri='https://oauth2.googleapis.com/token',
            client_id=Config.GOOGLE_CLIENT_ID,
            client_secret=Config.GOOGLE_CLIENT_SECRET
        )

        if credentials.expired:
            app.logger.info(
                f"Credentials expired for user {current_user.id} ({current_user.email}). Attempting refresh.")
            try:
                credentials.refresh(AuthRequest())
                app.logger.info(f"Refresh successful for user {current_user.id}. Updating tokens in DB.")
                google_user.access_token = credentials.token  # Update GoogleUser instead of User
                if credentials.refresh_token:
                    google_user.refresh_token = credentials.refresh_token
                db.session.commit()
                app.logger.info(f"Tokens updated in DB for user {current_user.id}.")
            except exceptions.RefreshError as e:
                app.logger.error(
                    f"Failed to refresh token for user {current_user.id} ({current_user.email}): {e}. Re-authorization required.")
                flash('Could not refresh connection to Google Calendar. Please re-authorize.', 'danger')
                return redirect(url_for('authorize'))

        try:
            UTC = timezone.utc
            service = build('calendar', 'v3', credentials=credentials)
            now = datetime.now(UTC).isoformat()
            events_result = service.events().list(
                calendarId='primary',
                timeMin=now,
                maxResults=10,
                singleEvents=True,
                orderBy='startTime'
            ).execute()

            events = events_result.get('items', [])
            return render_template('calendar.html', events=events)

        except HttpError as e:
            app.logger.error(f"Google API HttpError for user {current_user.id} ({current_user.email}): {e}",
                             exc_info=True)
            error_reason = "Unknown error"
            try:
                error_details = json.loads(e.content.decode())
                if 'error' in error_details and 'message' in error_details['error']:
                    error_reason = error_details['error']['message']
                else:
                    error_reason = str(e.resp.reason) if hasattr(e.resp, 'reason') else str(e)
            except (json.JSONDecodeError, AttributeError, TypeError):
                error_reason = str(e.resp.reason) if hasattr(e.resp, 'reason') else str(e)

            flash(f'Error fetching calendar events: {error_reason}', 'danger')
            if e.resp.status in [401, 403]:
                flash('Authentication failed or permissions denied. Please try reconnecting your Google Account.',
                      'warning')
                return redirect(url_for('authorize'))
            return redirect(url_for('dashboard'))

        except exceptions.RefreshError as e:
            app.logger.error(
                f"Caught RefreshError during API call for user {current_user.id} ({current_user.email}): {e}. Re-authorization required.",
                exc_info=True)
            flash('Your Google session expired or was revoked. Please re-authorize.', 'danger')
            return redirect(url_for('authorize'))

        except Exception as e:
            app.logger.error(f"Unexpected error in /calendar for user {current_user.id} ({current_user.email}): {e}",
                             exc_info=True)
            flash('An unexpected error occurred while accessing Google Calendar.', 'error')
            return redirect(url_for('dashboard'))

    except exceptions.RefreshError as e:
        app.logger.error(
            f"Caught RefreshError during API call for user {current_user.id} ({current_user.email}): {e}. Re-authorization required.",
            exc_info=True)
        flash('Your Google session expired or was revoked. Please re-authorize.', 'danger')
        return redirect(url_for('authorize'))

    except Exception as e:
        app.logger.error(f"Unexpected error in /calendar for user {current_user.id} ({current_user.email}): {e}",
                         exc_info=True)
        flash('An unexpected error occurred while accessing Google Calendar.', 'error')
        return redirect(url_for('dashboard'))

# Calendar API Endpoints

@app.route('/api/events', methods=['GET'])
@login_required
def get_calendar_events():
    service, redirect_response = get_google_calendar_service()
    if redirect_response:
        return jsonify({
            'success': False,
            'error': 'Authorization required or failed.',
            'redirect': url_for('authorize')
        }), 401

    if not service:
        return jsonify({'success': False, 'error': 'Failed to get Google Calendar service.'}), 500

    def fetch_events(calendar_id):
        try:
            return service.events().list(
                calendarId=calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy='startTime'
            ).execute().get('items', [])
        except HttpError as e:
            app.logger.warning(f"Error fetching events from {calendar_id}: {e}")
            return []

    try:
        now = datetime.now(UTC)
        time_min = (now - timedelta(days=365)).isoformat()
        time_max = (now + timedelta(days=365)).isoformat()

        primary_events = fetch_events('primary')
        uk_holidays = fetch_events('en.uk#holiday@group.v.calendar.google.com')

        formatted_events = []
        for event in primary_events + uk_holidays:
            start_info = event.get('start', {})
            end_info = event.get('end', {})

            start = start_info.get('dateTime') or start_info.get('date')
            end = end_info.get('dateTime') or end_info.get('date')

            if not start or not end:
                continue

            organizer_email = (event.get('organizer') or {}).get('email', '')
            is_holiday = 'en.uk#holiday@group.v.calendar.google.com' in organizer_email

            event_data = {
                'id': event.get('id'),
                'title': event.get('summary', 'No Title'),
                'start': start,
                'end': end,
                'allDay': 'dateTime' not in start_info,
                'isHoliday': is_holiday,
                'color': '#FF9F89' if is_holiday else None
            }

            if 'recurringEventId' in event:
                event_data['recurringEventId'] = event['recurringEventId']

            formatted_events.append(event_data)

        return jsonify(formatted_events)



    except HttpError as e:
        app.logger.error(f"Google API HttpError in /api/events for user {current_user.id} ({current_user.email}): {e}",
                         exc_info=True)
        error_reason = "Unknown error"
        try:
            error_details = json.loads(e.content.decode())
            if 'error' in error_details and 'message' in error_details['error']:
                error_reason = error_details['error']['message']
            else:
                error_reason = str(e.resp.reason) if hasattr(e.resp, 'reason') else str(e)
        except:
            error_reason = str(e.resp.reason) if hasattr(e.resp, 'reason') else str(e)

        status_code = e.resp.status if hasattr(e, 'resp') else 500
        response_data = {'success': False, 'error': f'Error fetching calendar events: {error_reason}'}
        if status_code in [401, 403]:
            response_data['redirect'] = url_for('authorize')
            flash('Authentication failed or permissions denied. Please try reconnecting your Google Account.',
                  'warning')
        else:
            flash(f'Error fetching calendar events: {error_reason}', 'danger')
        return jsonify(response_data), status_code

    except exceptions.RefreshError as e:
        app.logger.error(
            f"Caught RefreshError during API call in /api/events for user {current_user.id} ({current_user.email}): {e}. Re-authorization required.",
            exc_info=True)
        flash('Your Google session expired or was revoked. Please re-authorize.', 'danger')
        return jsonify({'success': False, 'error': 'Refresh token failed.', 'redirect': url_for('authorize')}), 401

    except Exception as e:
        app.logger.error(f"Unexpected error in /api/events for user {current_user.id} ({current_user.email}): {e}",
                         exc_info=True)
        flash('An unexpected error occurred while fetching Google Calendar events.', 'error')
        return jsonify({'success': False, 'error': 'An unexpected server error occurred.'}), 500

@app.route('/api/event', methods=['POST'])
@login_required
def add_event():
    """
    API endpoint for creating new calendar events.
    Validates required fields, handles Google API communication.
    """
    service, redirect_response = get_google_calendar_service()
    if redirect_response:
        return jsonify(
            {'success': False, 'error': 'Authorization required or failed.', 'redirect': url_for('authorize')}), 401
    if not service:
        return jsonify({'success': False, 'error': 'Failed to get Google Calendar service.'}), 500

    data = request.get_json()
    if not data or 'title' not in data or 'start' not in data or 'end' not in data:
        return jsonify({'success': False, 'error': 'Missing required event data (title, start, end).'}), 400

    event_body = {
        'summary': data['title'],
        'start': {
            'dateTime': data['start'],
            'timeZone': data.get('timeZone', 'UTC'),
        },
        'end': {
            'dateTime': data['end'],
            'timeZone': data.get('timeZone', 'UTC'),
        },
    }

    try:
        created_event = service.events().insert(calendarId='primary', body=event_body).execute()
        app.logger.info(f"Event created successfully for user {current_user.id}. Event ID: {created_event.get('id')}")
        return jsonify({
            'success': True,
            'event': {
                'id': created_event.get('id'),
                'title': created_event.get('summary'),
                'start': created_event.get('start', {}).get('dateTime'),
                'end': created_event.get('end', {}).get('dateTime'),
                'allDay': False
            }
        }), 201
    except HttpError as e:
        app.logger.error(f"Google API HttpError on event insert for user {current_user.id}: {e}", exc_info=True)
        error_reason = "API Error"
        try:
            error_details = json.loads(e.content.decode())['error']['message']
            error_reason = error_details
        except:
            pass
        return jsonify(
            {'success': False, 'error': f'Failed to create event: {error_reason}'}), e.resp.status if hasattr(e,
                                                                                                              'resp') else 500
    except Exception as e:
        app.logger.error(f"Unexpected error creating event for user {current_user.id}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': 'An unexpected server error occurred.'}), 500

@app.route('/api/event/<event_id>', methods=['GET'])
@login_required
def get_event(event_id):
    """
    Retrieves specific event details from Google Calendar.
    Returns JSON with full event information.
    """
    service, redirect_response = get_google_calendar_service()
    if redirect_response:
        return jsonify(
            {'success': False, 'error': 'Authorization required or failed.', 'redirect': url_for('authorize')}), 401
    if not service:
        return jsonify({'success': False, 'error': 'Failed to get Google Calendar service.'}), 500

    try:
        event = service.events().get(calendarId='primary', eventId=event_id).execute()
        start = event.get('start', {}).get('dateTime') or event.get('start', {}).get('date')
        end = event.get('end', {}).get('dateTime') or event.get('end', {}).get('date')
        return jsonify({
            'success': True,
            'event': {
                'id': event.get('id'),
                'title': event.get('summary', 'No Title'),
                'start': start,
                'end': end,
                'description': event.get('description', ''),
                'location': event.get('location', ''),
            }
        })
    except HttpError as e:
        app.logger.error(f"Google API HttpError on event get for user {current_user.id}, event {event_id}: {e}",
                         exc_info=True)
        status_code = e.resp.status if hasattr(e, 'resp') else 500
        error_reason = "API Error"
        try:
            error_reason = json.loads(e.content.decode())['error']['message']
        except:
            pass
        if status_code == 404:
            error_reason = "Event not found."
        return jsonify({'success': False, 'error': error_reason}), status_code
    except Exception as e:
        app.logger.error(f"Unexpected error getting event {event_id} for user {current_user.id}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': 'An unexpected server error occurred.'}), 500

@app.route('/api/event/<event_id>', methods=['PUT'])
@login_required
def update_event(event_id):
    """
    Updates existing calendar event.
    Handles partial updates and field validation.
    """
    service, redirect_response = get_google_calendar_service()
    if redirect_response:
        return jsonify(
            {'success': False, 'error': 'Authorization required or failed.', 'redirect': url_for('authorize')}), 401
    if not service:
        return jsonify({'success': False, 'error': 'Failed to get Google Calendar service.'}), 500

    data = request.get_json()
    if not data or 'title' not in data or 'start' not in data or 'end' not in data:
        return jsonify({'success': False, 'error': 'Missing required event data (title, start, end).'}), 400

    event_body = {
        'summary': data['title'],
        'start': {
            'dateTime': data['start'],
            'timeZone': data.get('timeZone', 'timezone.utc'),
        },
        'end': {
            'dateTime': data['end'],
            'timeZone': data.get('timeZone', 'timezone.utc'),
        },
    }

    try:
        updated_event = service.events().update(calendarId='primary', eventId=event_id,
                                                body=event_body).execute()
        app.logger.info(f"Event updated successfully for user {current_user.id}. Event ID: {updated_event.get('id')}")
        return jsonify({
            'success': True,
            'event': {
                'id': updated_event.get('id'),
                'title': updated_event.get('summary'),
                'start': updated_event.get('start', {}).get('dateTime'),
                'end': updated_event.get('end', {}).get('dateTime'),
                'allDay': False
            }
        })
    except HttpError as e:
        app.logger.error(f"Google API HttpError on event update for user {current_user.id}, event {event_id}: {e}",
                         exc_info=True)
        status_code = e.resp.status if hasattr(e, 'resp') else 500
        error_reason = "API Error"
        try:
            error_reason = json.loads(e.content.decode())['error']['message']
        except:
            pass
        if status_code == 404:
            error_reason = "Event not found."
        return jsonify({'success': False, 'error': f'Failed to update event: {error_reason}'}), status_code
    except Exception as e:
        app.logger.error(f"Unexpected error updating event {event_id} for user {current_user.id}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': 'An unexpected server error occurred.'}), 500

@app.route('/api/event/<event_id>', methods=['DELETE'])
@login_required
def delete_event(event_id):
    """
    Deletes calendar event.
    Handles error cases including already-deleted events.
    """
    service, redirect_response = get_google_calendar_service()
    if redirect_response:
        return jsonify(
            {'success': False, 'error': 'Authorization required or failed.', 'redirect': url_for('authorize')}), 401
    if not service:
        return jsonify({'success': False, 'error': 'Failed to get Google Calendar service.'}), 500

    try:
        service.events().delete(calendarId='primary', eventId=event_id).execute()
        app.logger.info(f"Event deleted successfully for user {current_user.id}. Event ID: {event_id}")
        return jsonify({'success': True, 'message': 'Event deleted successfully.'})
    except HttpError as e:
        app.logger.error(f"Google API HttpError on event delete for user {current_user.id}, event {event_id}: {e}",
                         exc_info=True)
        status_code = e.resp.status if hasattr(e, 'resp') else 500
        error_reason = "API Error"
        try:
            error_reason = json.loads(e.content.decode())['error']['message']
        except:
            pass
        
        if status_code in [404, 410]:
            app.logger.warning(
                f"Event {event_id} not found for deletion (user {current_user.id}). Assuming already deleted.")
            error_reason = "Event not found."
        return jsonify({'success': False, 'error': f'Failed to delete event: {error_reason}'}), status_code
    except Exception as e:
        app.logger.error(f"Unexpected error deleting event {event_id} for user {current_user.id}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': 'An unexpected server error occurred.'}), 500

# Auto-Alarms API

@app.route('/api/auto-alarms', methods=['GET', 'POST'])
@login_required
def auto_alarm_settings():
    """
    CRUD endpoint for auto-alarm configuration.
    Handles both retrieval (GET) and updates (POST) of settings.
    Manages excluded date ranges and scheduling preferences.
    """
    setting = AutoAlarms.query.filter_by(user_id=current_user.id).first()
    
    if setting is None:
        try:
            setting = AutoAlarms(user_id=current_user.id)
            db.session.add(setting)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            setting = AutoAlarms.query.filter_by(user_id=current_user.id).first()

    if request.method == 'POST':
        from dateutil import parser
        data = request.get_json(force=True)
        default_days = setting.days if setting and hasattr(setting, 'days') else ''
        
        setting.active = bool(data.get('active', False))
        setting.alert_before_event = datetime.strptime(data.get('alert_before_event', '01:00'), '%H:%M').time()
        setting.snooze_length = datetime.strptime(data.get('snooze_length', '00:10'), '%H:%M').time()
        setting.buzzer_frequency = int(data.get('buzzer_frequency', 60))
        setting.days = ','.join(data.get('days', default_days.split(',') if default_days else []))

        setting.excluded_dates.clear()
        for rng in data.get('excluded_ranges', []):
            start = parser.isoparse(rng['start']).date()
            end = parser.isoparse(rng['end']).date()
            setting.excluded_dates.append(
                ExcludedDates(start_date=start, end_date=end)
            )

        db.session.commit()
        return jsonify({'success': True}), 200

    ranges_json = [{
        'start': dr.start_date.isoformat(),
        'end': dr.end_date.isoformat()
    } for dr in setting.excluded_dates] if setting else []

    alert_td = setting.alert_before_event if setting else time(hour=1)
    snooze_td = setting.snooze_length if setting else time(minute=10)
    days = setting.days if setting else ''

    return jsonify({
        'active': setting.active if setting else False,
        'alert_before_event': alert_td.strftime('%H:%M'),
        'snooze_length': snooze_td.strftime('%H:%M'),
        'buzzer_frequency': setting.buzzer_frequency if setting else 60,
        'days': days,
        'excluded_ranges': ranges_json
    }), 200

# Main Application Entry

if __name__ == '__main__':
    app.run(host='0.0.0.0', debug=True)