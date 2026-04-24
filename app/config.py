   
import os
import secrets

class Config:
    # Generate a random secret key if one doesn't exist
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(16)
    SESSION_COOKIE_SECURE = os.environ.get('FLASK_ENV') == 'production' 
    
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # SQLite database configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///smart_alarm.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Google API Configuration
    GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET')
    GOOGLE_API_SCOPES = [
        'openid',
        'https://www.googleapis.com/auth/userinfo.email',
        'https://www.googleapis.com/auth/userinfo.profile',
        'https://www.googleapis.com/auth/calendar.readonly',
        'https://www.googleapis.com/auth/calendar.events'
    ]
    GOOGLE_DISCOVERY_URL = "https://www.googleapis.com/discovery/v1/apis/calendar/v3/rest"
    BASE_URL = os.environ.get('BASE_URL', 'http://localhost:5000')  # Flask base URL
    GOOGLE_REDIRECT_URI = f"{BASE_URL}/google/callback"
    GOOGLE_AUTHORIZATION_BASE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"