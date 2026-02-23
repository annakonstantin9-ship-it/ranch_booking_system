# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Flask settings
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # Database settings
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///ranch_booking.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 299,
        'pool_timeout': 20,
        'pool_pre_ping': True
    }
    
    # Mail settings
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'true').lower() == 'true'
    MAIL_USE_SSL = os.getenv('MAIL_USE_SSL', 'false').lower() == 'true'
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', 'noreply@ranch.com')
    MAIL_MAX_EMAILS = None
    MAIL_ASCII_ATTACHMENTS = False
    
    # Square settings
    SQUARE_ACCESS_TOKEN = os.getenv('SQUARE_ACCESS_TOKEN')
    SQUARE_LOCATION_ID = os.getenv('SQUARE_LOCATION_ID')
    SQUARE_ENVIRONMENT = os.getenv('SQUARE_ENVIRONMENT', 'sandbox')
    SQUARE_CANCELLATION_FEE = float(os.getenv('SQUARE_CANCELLATION_FEE', '50.00'))
    
    # Application settings
    RIDES_PER_PAGE = 20
    MAX_RIDERS_PER_BOOKING = 10
    CANCELLATION_HOURS = 24
    BOOKING_LEAD_TIME_HOURS = 2
    WAIVER_URL = os.getenv('WAIVER_URL', 'https://yourranch.com/waiver')
    
    # Ranch specific settings
    RANCH_NAME = os.getenv('RANCH_NAME', 'Your Ranch Name')
    RANCH_PHONE = os.getenv('RANCH_PHONE', '(555) 123-4567')
    RANCH_EMAIL = os.getenv('RANCH_EMAIL', 'info@yourranch.com')
    RANCH_ADDRESS = os.getenv('RANCH_ADDRESS', '123 Ranch Road, City, State 12345')