# models.py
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
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    booking_reference = db.Column(db.String(20), unique=True, nullable=False)
    
    # Customer information
    customer_name = db.Column(db.String(100), nullable=False)
    customer_email = db.Column(db.String(120), nullable=False)
    customer_phone = db.Column(db.String(20))
    
    # Booking details
    total_riders = db.Column(db.Integer, nullable=False)
    special_requests = db.Column(db.Text)
    
    # Status tracking
    status = db.Column(db.String(20), default='pending')
    admin_notes = db.Column(db.Text)
    waiver_status = db.Column(db.String(20), default='pending')
    payment_status = db.Column(db.String(20), default='pending')
    
    # Square/Payment details
    square_payment_id = db.Column(db.String(100))
    square_card_id = db.Column(db.String(100))
    
    # Manual card tracking
    card_on_file_manual = db.Column(db.Boolean, default=False)
    card_on_file_notes = db.Column(db.Text)
    card_setup_date = db.Column(db.DateTime)
    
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
    
    # NEW METHODS - Make sure these are indented at the same level as the methods above
    def is_valid(self):
        """Check if this booking has valid data"""
        try:
            # Test accessing all date fields
            _ = self.created_at
            _ = self.updated_at
            if self.confirmed_at:
                _ = self.confirmed_at
            if self.cancelled_at:
                _ = self.cancelled_at
            if self.completed_at:
                _ = self.completed_at
            if self.card_setup_date:
                _ = self.card_setup_date
            return True
        except:
            return False
    
    def safe_get_date(self, date_field, default=None):
        """Safely get a date field, return default if corrupted"""
        try:
            if date_field is not None:
                return date_field
            return default
        except:
            return default
    
    @property
    def safe_created_at(self):
        return self.safe_get_date(self.created_at, datetime.now())
    
    @property
    def safe_updated_at(self):
        return self.safe_get_date(self.updated_at, datetime.now())
    
    @property
    def safe_confirmed_at(self):
        return self.safe_get_date(self.confirmed_at)
    
    @property
    def safe_cancelled_at(self):
        return self.safe_get_date(self.cancelled_at)
    
    @property
    def safe_completed_at(self):
        return self.safe_get_date(self.completed_at)
    
    @property
    def safe_card_setup_date(self):
        return self.safe_get_date(self.card_setup_date)
    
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
    exact_age = db.Column(db.Integer)
    
    # Track if waiver signed for this rider
    waiver_signed = db.Column(db.Boolean, default=False)
    waiver_signed_at = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<Rider {self.name}>'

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
    
# Add this to your Waiver model in models.py (update the existing Waiver class)

class Waiver(db.Model):
    __tablename__ = 'waivers'
    
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=False)
    rider_id = db.Column(db.Integer, db.ForeignKey('riders.id'))
    
    # Waiver details from SPR form
    waiver_type = db.Column(db.String(50), default='standard')
    signed_name = db.Column(db.String(100))
    signature_data = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    signed_at = db.Column(db.DateTime, default=datetime.utcnow)
    waiver_pdf_path = db.Column(db.String(200))
    
    # New fields from SPR Waiver
    has_conditions = db.Column(db.String(10))  # 'yes' or 'no'
    conditions_description = db.Column(db.Text)
    
    # Rider info (already in Rider model, but storing here for historical record)
    rider_name = db.Column(db.String(100))
    rider_age = db.Column(db.Integer)
    rider_dob = db.Column(db.Date)
    rider_height = db.Column(db.String(20))
    rider_weight = db.Column(db.String(20))
    rider_phone = db.Column(db.String(20))
    rider_email = db.Column(db.String(120))
    
    # Marketing preference
    marketing_emails = db.Column(db.String(10))  # 'yes' or 'no'
    
    # Helmet acknowledgment
    helmet_acknowledged = db.Column(db.Boolean, default=False)
    
    # For minor riders (signed by parent/guardian)
    is_minor = db.Column(db.Boolean, default=False)
    guardian_name = db.Column(db.String(100))
    guardian_relationship = db.Column(db.String(50))
    
    # Additional minors on back page (stored as JSON)
    additional_minors = db.Column(db.JSON)  # Will store list of {name, age, weight}
    
    # Parent signature for minors (if this waiver is for a minor or includes minors)
    parent_signature = db.Column(db.Text)
    parent_signature_date = db.Column(db.Date)
    
    rider = db.relationship('Rider', backref='waiver', uselist=False)


class HorseAssignment(db.Model):
    """Which horse is assigned to which booking/rider"""
    __tablename__ = 'horse_assignments'

    id         = db.Column(db.Integer, primary_key=True)
    horse_id   = db.Column(db.Integer, db.ForeignKey('horses.id'), nullable=False)
    ride_id    = db.Column(db.Integer, db.ForeignKey('rides.id'),  nullable=False)
    rider_id   = db.Column(db.Integer, db.ForeignKey('riders.id'), nullable=True)  # None = unassigned slot
    assigned_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)
    notes       = db.Column(db.String(200))

    __table_args__ = (
        db.UniqueConstraint('horse_id', 'ride_id', name='uq_horse_ride'),
    )

    def __repr__(self):
        return f'<HorseAssignment horse={self.horse_id} ride={self.ride_id}>'

class Guide(db.Model):
    __tablename__ = 'guides'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)

    max_hours_per_day = db.Column(db.Integer, default=6)
    is_available = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f'<Guide {self.name}>'

class Horse(db.Model):
    __tablename__ = 'horses'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    max_rides_per_day = db.Column(db.Integer, default=3)
    is_active = db.Column(db.Boolean, default=True)

# class Guide(db.Model):
#     __tablename__ = 'guides'
    
#     id = db.Column(db.Integer, primary_key=True)
#     name = db.Column(db.String(100), nullable=False)
#     max_riders_per_ride = db.Column(db.Integer, default=8)  # How many riders this guide can handle per ride
#     is_active = db.Column(db.Boolean, default=True)
#     notes = db.Column(db.Text, nullable=True)  # Optional notes about availability preferences
    
#     # Relationships
#     schedules = db.relationship('GuideSchedule', backref='guide', lazy=True, cascade='all, delete-orphan')
#     assignments = db.relationship('GuideAssignment', backref='guide', lazy=True, cascade='all, delete-orphan')
    
#     def is_available_on(self, date):
#         """Check if guide is available on a specific date"""
#         # Check for schedule override
#         schedule = GuideSchedule.query.filter_by(guide_id=self.id, date=date).first()
#         if schedule:
#             return schedule.is_available
        
#         # Default to active status
#         return self.is_active
    
#     def __repr__(self):
#         return f'<Guide {self.name}>'


class GuideSchedule(db.Model):
    """Per-day override for guide availability"""
    __tablename__ = 'guide_schedules'

    id           = db.Column(db.Integer, primary_key=True)
    guide_id     = db.Column(db.Integer, db.ForeignKey('guides.id'), nullable=False)
    date         = db.Column(db.Date, nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    reason       = db.Column(db.String(200))
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    updated_by   = db.Column(db.Integer, db.ForeignKey('users.id'))

    __table_args__ = (db.UniqueConstraint('guide_id', 'date', name='uq_guide_date'),)

class RideSlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    duration_minutes = db.Column(db.Integer, default=60)

    max_riders = db.Column(db.Integer)
    current_riders = db.Column(db.Integer, default=0)

    is_active = db.Column(db.Boolean, default=True)

class HorseSchedule(db.Model):
    __tablename__ = 'horse_schedules'

    id = db.Column(db.Integer, primary_key=True)
    horse_id = db.Column(db.Integer, db.ForeignKey('horses.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    rides_assigned = db.Column(db.Integer, default=0)

    horse = db.relationship('Horse', backref='schedules')

class GuideAssignment(db.Model):
    """Which guide leads which ride"""
    __tablename__ = 'guide_assignments'

    id          = db.Column(db.Integer, primary_key=True)
    guide_id    = db.Column(db.Integer, db.ForeignKey('guides.id'), nullable=False)
    ride_id     = db.Column(db.Integer, db.ForeignKey('rides.id'),  nullable=False)
    is_lead     = db.Column(db.Boolean, default=True)   # lead vs assistant guide
    assigned_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)
    notes       = db.Column(db.String(200))

    __table_args__ = (
        db.UniqueConstraint('guide_id', 'ride_id', name='uq_guide_ride'),
    )