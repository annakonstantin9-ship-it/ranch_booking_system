from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import secrets

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    is_admin = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    
    # Customer specific fields
    first_name = db.Column(db.String(50))
    last_name = db.Column(db.String(50))
    phone = db.Column(db.String(20))
    date_of_birth = db.Column(db.Date)
    emergency_contact_name = db.Column(db.String(100))
    emergency_contact_phone = db.Column(db.String(20))
    medical_conditions = db.Column(db.Text)
    experience_level = db.Column(db.String(20), default='beginner')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    bookings = db.relationship('Booking', backref='customer', lazy=True, foreign_keys='Booking.user_id')
    activity_logs = db.relationship('ActivityLog', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def log_activity(self, action, details=None):
        log = ActivityLog(
            user_id=self.id,
            action=action,
            details=details,
            ip_address=None
        )
        db.session.add(log)
        db.session.commit()
    
    @property
    def full_name(self):
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.username
    
    def __repr__(self):
        return f'<User {self.username}>'

# Add to your Ride model in models.py
class Ride(db.Model):
    __tablename__ = 'rides'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)
    duration = db.Column(db.Float, nullable=False)
    max_participants = db.Column(db.Integer, nullable=False)
    current_bookings = db.Column(db.Integer, default=0)
    ride_type = db.Column(db.String(20), nullable=False)  # 'private' or 'public'
    price_per_rider = db.Column(db.Float, default=0.0)
    is_active = db.Column(db.Boolean, default=True)
    status = db.Column(db.String(20), default='scheduled')  # 'scheduled', 'confirmed', 'cancelled', 'completed'
    cancellation_reason = db.Column(db.Text)
    special_instructions = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Relationships
    bookings = db.relationship('Booking', backref='ride', lazy=True, cascade='all, delete-orphan')
    
    @property
    def available_spots(self):
        return self.max_participants - self.current_bookings
    
    @property
    def is_full(self):
        return self.current_bookings >= self.max_participants
    
    @property
    def datetime_combined(self):
        return datetime.combine(self.date, self.time)
    
    @property
    def end_time(self):
        from datetime import timedelta
        dt = datetime.combine(self.date, self.time)
        end_dt = dt + timedelta(hours=self.duration)
        return end_dt.time()
    
    def can_cancel(self, booking):
        """Check if a booking can be cancelled without fee"""
        from datetime import datetime, timedelta
        ride_datetime = datetime.combine(self.date, self.time)
        now = datetime.now()
        hours_until_ride = (ride_datetime - now).total_seconds() / 3600
        return hours_until_ride > 24  # More than 24 hours notice

# Add to your Booking model
class Booking(db.Model):
    __tablename__ = 'bookings'
    
    id = db.Column(db.Integer, primary_key=True)
    ride_id = db.Column(db.Integer, db.ForeignKey('rides.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    booking_reference = db.Column(db.String(20), unique=True, nullable=False)
    
    # Customer information
    customer_name = db.Column(db.String(100), nullable=False)
    customer_email = db.Column(db.String(120), nullable=False)
    customer_phone = db.Column(db.String(20))
    
    # Booking details
    total_riders = db.Column(db.Integer, nullable=False)
    special_requests = db.Column(db.Text)
    
    # Status tracking
    status = db.Column(db.String(20), default='pending')  # 'pending', 'confirmed', 'cancelled', 'completed', 'no-show'
    admin_notes = db.Column(db.Text)  # For admin to add notes
    waiver_status = db.Column(db.String(20), default='pending')  # pending, signed
    payment_status = db.Column(db.String(20), default='pending')  # pending, completed, refunded
    
    # Square/Payment details
    square_payment_id = db.Column(db.String(100))
    square_card_id = db.Column(db.String(100))
    
    # Manual card tracking (for admin to manually mark when customer sets up card)
    card_on_file_manual = db.Column(db.Boolean, default=False)
    card_on_file_notes = db.Column(db.Text)  # Optional notes about card setup
    card_setup_date = db.Column(db.DateTime)  # When admin marked card as set up
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime)
    cancelled_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    cancellation_fee_charged = db.Column(db.Boolean, default=False)
    
    # Relationships
    riders = db.relationship('Rider', backref='booking', lazy=True, cascade='all, delete-orphan')
    waivers = db.relationship('Waiver', backref='booking', lazy=True, cascade='all, delete-orphan')
    payments = db.relationship('Payment', backref='booking', lazy=True, cascade='all, delete-orphan')
    
    @staticmethod
    def generate_reference():
        """Generate a unique booking reference"""
        while True:
            ref = f"RB{datetime.now().strftime('%y%m%d')}{secrets.randbelow(10000):04d}"
            if not Booking.query.filter_by(booking_reference=ref).first():
                return ref
    
    @property
    def total_price(self):
        """Calculate total price based on riders and ride price"""
        return self.total_riders * (self.ride.price_per_rider if self.ride else 0)
    
    @property
    def all_waivers_signed(self):
        """Check if all riders have signed waivers"""
        return all(r.waiver_signed for r in self.riders)
    
    @property
    def card_ready(self):
        """Check if card is set up (either via Square or manually marked)"""
        return self.card_on_file_manual or self.payment_status == 'completed'
    
    @property
    def ready_for_confirmation(self):
        """Check if booking is ready for admin confirmation"""
        return self.all_waivers_signed and self.card_ready
    
    def can_modify(self):
        """Check if booking can be modified"""
        if self.status == 'cancelled':
            return False
        return self.ride.can_cancel(self) if self.ride else False
    
    def mark_card_setup(self, notes=None):
        """Manually mark that customer has set up card"""
        self.card_on_file_manual = True
        self.card_on_file_notes = notes
        self.card_setup_date = datetime.now()
        self.payment_status = 'completed'
    
    def __repr__(self):
        return f'<Booking {self.booking_reference}>'

class Rider(db.Model):
    __tablename__ = 'riders'
    
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=False)
    
    # Rider information
    name = db.Column(db.String(100), nullable=False)
    height_feet = db.Column(db.Integer)
    height_inches = db.Column(db.Integer)
    height_cm = db.Column(db.Integer)
    weight_lbs = db.Column(db.Integer)
    weight_kg = db.Column(db.Integer)
    age_group = db.Column(db.String(10), nullable=False)  # 'child' or 'adult'
    experience_level = db.Column(db.String(20), nullable=False)
    date_of_birth = db.Column(db.Date)
    emergency_contact_name = db.Column(db.String(100))
    emergency_contact_phone = db.Column(db.String(20))
    medical_conditions = db.Column(db.Text)
    
    # Track if waiver signed for this rider
    waiver_signed = db.Column(db.Boolean, default=False)
    waiver_signed_at = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<Rider {self.name}>'

class Waiver(db.Model):
    __tablename__ = 'waivers'
    
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=False)
    rider_id = db.Column(db.Integer, db.ForeignKey('riders.id'))
    
    # Waiver details
    waiver_type = db.Column(db.String(50), default='standard')
    signed_name = db.Column(db.String(100))
    signature_data = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    signed_at = db.Column(db.DateTime, default=datetime.utcnow)
    waiver_pdf_path = db.Column(db.String(200))
    
    # For minor riders (signed by parent/guardian)
    is_minor = db.Column(db.Boolean, default=False)
    guardian_name = db.Column(db.String(100))
    guardian_relationship = db.Column(db.String(50))
    
    rider = db.relationship('Rider', backref='waiver', uselist=False)

class Payment(db.Model):
    __tablename__ = 'payments'
    
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=False)
    
    # Payment details
    payment_type = db.Column(db.String(20))
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), default='USD')
    status = db.Column(db.String(20), default='pending')
    
    # Square details
    square_payment_id = db.Column(db.String(100))
    square_order_id = db.Column(db.String(100))
    square_location_id = db.Column(db.String(100))
    card_last_4 = db.Column(db.String(4))
    card_brand = db.Column(db.String(20))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    refunded_at = db.Column(db.DateTime)
    
    # Notes
    notes = db.Column(db.Text)

class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ActivityLog {self.action} at {self.timestamp}>'

class RanchSetting(db.Model):
    __tablename__ = 'ranch_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True, nullable=False)
    value = db.Column(db.Text)
    description = db.Column(db.String(200))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    @classmethod
    def get(cls, key, default=None):
        setting = cls.query.filter_by(key=key).first()
        return setting.value if setting else default
    
    @classmethod
    def set(cls, key, value, description=''):
        setting = cls.query.filter_by(key=key).first()
        if setting:
            setting.value = value
            setting.description = description or setting.description
        else:
            setting = cls(key=key, value=value, description=description)
            db.session.add(setting)
        db.session.commit()
        return setting