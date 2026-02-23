# forms.py
from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, FloatField, DateField, TimeField, SelectField, TextAreaField, FieldList, FormField, BooleanField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Email, Length, NumberRange, ValidationError, Optional, EqualTo
from datetime import date, datetime, time
import re
from models import User

class RiderForm(FlaskForm):
    class Meta:
        csrf = False
    
    # Changed from 'rider_name' to 'name' to match template
    name = StringField('Rider Name', validators=[DataRequired(), Length(min=2, max=100)])
    
    # Height fields (support both imperial and metric)
    height_feet = IntegerField('Height (feet)', validators=[Optional(), NumberRange(min=2, max=7)])
    height_inches = IntegerField('Height (inches)', validators=[Optional(), NumberRange(min=0, max=11)])
    height_cm = IntegerField('Height (cm)', validators=[Optional(), NumberRange(min=50, max=250)])
    
    # Weight fields
    weight_lbs = IntegerField('Weight (lbs)', validators=[Optional(), NumberRange(min=20, max=500)])
    weight_kg = IntegerField('Weight (kg)', validators=[Optional(), NumberRange(min=10, max=250)])
    
    age_group = SelectField('Age Group', choices=[
        ('child', 'Under 18'),
        ('adult', '18 and over')
    ], validators=[DataRequired()])
    
    exact_age = IntegerField('Exact Age', validators=[Optional(), NumberRange(min=2, max=17)])
    
    date_of_birth = DateField('Date of Birth (Optional)', validators=[Optional()])
    
    experience_level = SelectField('Experience Level', choices=[
        ('beginner', 'Beginner - Never ridden before'),
        ('beginner_some', 'Beginner - Ridden a few times'),
        ('intermediate', 'Intermediate - Can walk/trot/canter'),
        ('advanced', 'Advanced - Experienced rider')
    ], validators=[DataRequired()])
    
    # Make these fields optional
    emergency_contact_name = StringField('Emergency Contact Name', validators=[Optional(), Length(max=100)])
    emergency_contact_phone = StringField('Emergency Contact Phone', validators=[Optional(), Length(max=20)])
    medical_conditions = TextAreaField('Medical Conditions or Allergies', validators=[Optional(), Length(max=500)])
    
    def validate(self, extra_validators=None):
        if not super().validate(extra_validators):
            return False
        
        # Validate that at least one height measurement is provided
        if not self.height_feet.data and not self.height_cm.data:
            self.height_feet.errors.append('Please provide height in either feet/inches or cm')
            return False
        
        # Validate that at least one weight measurement is provided
        if not self.weight_lbs.data and not self.weight_kg.data:
            self.weight_lbs.errors.append('Please provide weight in either lbs or kg')
            return False
        
        # Validate exact age for children
        if self.age_group.data == 'child' and not self.exact_age.data:
            self.exact_age.errors.append('Please provide the exact age for riders under 18')
            return False
        
        return True

class BookingForm(FlaskForm):
    customer_name = StringField('Your Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    customer_email = StringField('Email Address', validators=[DataRequired(), Email()])
    customer_phone = StringField('Phone Number', validators=[DataRequired(), Length(min=9, max=20)])
    
    riders = FieldList(FormField(RiderForm), min_entries=1, max_entries=10)
    
    # Make this field optional
    special_requests = TextAreaField('Special Requests or Notes (Optional)', validators=[Optional(), Length(max=500)])
    
    terms_agreed = BooleanField('I agree to the cancellation policy and terms of service', validators=[DataRequired()])
    
    def validate_customer_phone(self, field):
        # Remove common phone number formatting
        phone = re.sub(r'[\s\(\)\-\.]', '', field.data)
        if not phone.isdigit():
            raise ValidationError('Please enter a valid phone number')
        if len(phone) < 10 or len(phone) > 15:
            raise ValidationError('Phone number must be between 10 and 15 digits')

class RideForm(FlaskForm):
    title = StringField('Ride Title', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=1000)])
    
    date = DateField('Date', validators=[DataRequired()])
    time = TimeField('Time', validators=[DataRequired()])
    
    duration = FloatField('Duration (hours)', validators=[DataRequired(), NumberRange(min=0.5, max=4)])
    
    max_participants = IntegerField('Maximum Participants', validators=[DataRequired(), NumberRange(min=1, max=20)])
    
    ride_type = SelectField('Ride Type', choices=[
        ('public', 'Public Ride - Open to all'),
        ('private', 'Private Ride - By reservation only')
    ], validators=[DataRequired()])
    
    price_per_rider = FloatField('Price per Rider ($)', validators=[Optional(), NumberRange(min=0, max=1000)])
    
    special_instructions = TextAreaField('Special Instructions for Riders', validators=[Optional(), Length(max=500)])
    
    def validate_date(self, field):
        if field.data < date.today():
            raise ValidationError('Date cannot be in the past')
    
    def validate_time(self, field):
        if self.date.data == date.today() and field.data < datetime.now().time():
            raise ValidationError('Time cannot be in the past')

class RideCapacityForm(FlaskForm):
    max_participants = IntegerField('Maximum Participants', validators=[DataRequired(), NumberRange(min=1, max=20)])

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')

class ChangePasswordForm(FlaskForm):
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField('Confirm New Password', validators=[DataRequired(), EqualTo('new_password')])

class SearchBookingsForm(FlaskForm):
    search_term = StringField('Search by Name, Email, or Reference', validators=[Optional()])
    date_from = DateField('From Date', validators=[Optional()])
    date_to = DateField('To Date', validators=[Optional()])
    status = SelectField('Status', choices=[
        ('', 'All'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
        ('no-show', 'No Show')
    ], validators=[Optional()])

class RanchSettingsForm(FlaskForm):
    ranch_name = StringField('Ranch Name', validators=[DataRequired(), Length(max=100)])
    ranch_phone = StringField('Phone Number', validators=[DataRequired(), Length(max=20)])
    ranch_email = StringField('Email', validators=[DataRequired(), Email()])
    ranch_address = TextAreaField('Address', validators=[DataRequired(), Length(max=200)])
    cancellation_fee = FloatField('Cancellation Fee ($)', validators=[DataRequired(), NumberRange(min=0)])
    cancellation_hours = IntegerField('Cancellation Notice Required (hours)', validators=[DataRequired(), NumberRange(min=1, max=168)])
    max_riders_per_booking = IntegerField('Max Riders per Booking', validators=[DataRequired(), NumberRange(min=1, max=20)])

class RegistrationForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', 
                                     validators=[DataRequired(), EqualTo('password')])
    first_name = StringField('First Name', validators=[DataRequired(), Length(max=50)])
    last_name = StringField('Last Name', validators=[DataRequired(), Length(max=50)])
    phone = StringField('Phone Number', validators=[DataRequired(), Length(max=20)])
    date_of_birth = DateField('Date of Birth', validators=[Optional()])
    emergency_contact_name = StringField('Emergency Contact Name', validators=[Optional(), Length(max=100)])
    emergency_contact_phone = StringField('Emergency Contact Phone', validators=[Optional(), Length(max=20)])
    medical_conditions = TextAreaField('Medical Conditions or Allergies', validators=[Optional()])
    experience_level = SelectField('Experience Level', choices=[
        ('beginner', 'Beginner - Never ridden before'),
        ('beginner_some', 'Beginner - Ridden a few times'),
        ('intermediate', 'Intermediate - Can walk/trot/canter'),
        ('advanced', 'Advanced - Experienced rider')
    ], validators=[Optional()])
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email already registered. Please login instead.')

class CustomerLoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')

class CustomerProfileForm(FlaskForm):
    first_name = StringField('First Name', validators=[DataRequired()])
    last_name = StringField('Last Name', validators=[DataRequired()])
    phone = StringField('Phone Number', validators=[DataRequired()])
    date_of_birth = DateField('Date of Birth', validators=[Optional()])
    emergency_contact_name = StringField('Emergency Contact Name', validators=[Optional()])
    emergency_contact_phone = StringField('Emergency Contact Phone', validators=[Optional()])
    medical_conditions = TextAreaField('Medical Conditions', validators=[Optional()])
    experience_level = SelectField('Experience Level', choices=[
        ('beginner', 'Beginner'),
        ('beginner_some', 'Beginner (Some Experience)'),
        ('intermediate', 'Intermediate'),
        ('advanced', 'Advanced')
    ])

class RideStatusForm(FlaskForm):
    status = SelectField('Ride Status', choices=[
        ('scheduled', 'Scheduled'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed')
    ], validators=[DataRequired()])
    cancellation_reason = TextAreaField('Cancellation Reason', validators=[Optional(), Length(max=500)])

class BookingStatusForm(FlaskForm):
    status = SelectField('Booking Status', choices=[
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
        ('no-show', 'No Show')
    ], validators=[DataRequired()])
    admin_notes = TextAreaField('Admin Notes', validators=[Optional(), Length(max=500)])
    charge_cancellation_fee = BooleanField('Charge Cancellation Fee')

# Add this to your forms.py

class WaiverForm(FlaskForm):
    # Section A-C: Acknowledgment (implied by signing)
    
    # Section D-G: Rider Responsibility & Liability Release
    has_conditions = SelectField('Do you have any physical or mental conditions that may affect your ability to ride?', 
                                choices=[('no', 'No'), ('yes', 'Yes')], 
                                validators=[DataRequired()])
    conditions_description = TextAreaField('If Yes, please describe:', validators=[Optional()])
    
    # Rider personal information
    name = StringField('Full Name', validators=[DataRequired(), Length(max=100)])
    age = IntegerField('Age', validators=[DataRequired(), NumberRange(min=18, max=120, 
                      message='You must be 18 or older to sign this waiver.')])
    dob = DateField('Date of Birth', validators=[DataRequired()], format='%Y-%m-%d')
    height = StringField('Height', validators=[DataRequired(), Length(max=20)])
    weight = StringField('Weight', validators=[DataRequired(), Length(max=20)])
    phone = StringField('Phone', validators=[DataRequired(), Length(max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    
    # Marketing preference
    marketing_emails = SelectField('Do you wish to receive marketing emails?', 
                                  choices=[('yes', 'Yes'), ('no', 'No')], 
                                  validators=[DataRequired()])
    
    # Section I: Protective Headgear acknowledgment
    helmet_acknowledgment = BooleanField('I understand that all riders are required to wear an equestrian helmet and refusal will result in dismissal with no refund', 
                                        validators=[DataRequired()])
    
    # Signature
    signature = TextAreaField('Signature', validators=[DataRequired()])
    signature_date = DateField('Today\'s Date', validators=[DataRequired()], default=date.today)
    
    # Section for minors on back page
    has_minors = BooleanField('Are there minors (under 18) riding with you?')
    
    # Fields for up to 5 minors
    minor_1_name = StringField('Minor 1 Name', validators=[Optional(), Length(max=100)])
    minor_1_age = IntegerField('Minor 1 Age', validators=[Optional(), NumberRange(min=1, max=17)])
    minor_1_weight = StringField('Minor 1 Weight', validators=[Optional(), Length(max=20)])
    
    minor_2_name = StringField('Minor 2 Name', validators=[Optional(), Length(max=100)])
    minor_2_age = IntegerField('Minor 2 Age', validators=[Optional(), NumberRange(min=1, max=17)])
    minor_2_weight = StringField('Minor 2 Weight', validators=[Optional(), Length(max=20)])
    
    minor_3_name = StringField('Minor 3 Name', validators=[Optional(), Length(max=100)])
    minor_3_age = IntegerField('Minor 3 Age', validators=[Optional(), NumberRange(min=1, max=17)])
    minor_3_weight = StringField('Minor 3 Weight', validators=[Optional(), Length(max=20)])
    
    minor_4_name = StringField('Minor 4 Name', validators=[Optional(), Length(max=100)])
    minor_4_age = IntegerField('Minor 4 Age', validators=[Optional(), NumberRange(min=1, max=17)])
    minor_4_weight = StringField('Minor 4 Weight', validators=[Optional(), Length(max=20)])
    
    minor_5_name = StringField('Minor 5 Name', validators=[Optional(), Length(max=100)])
    minor_5_age = IntegerField('Minor 5 Age', validators=[Optional(), NumberRange(min=1, max=17)])
    minor_5_weight = StringField('Minor 5 Weight', validators=[Optional(), Length(max=20)])
    
    # Parent/Guardian signature for minors
    parent_signature = TextAreaField('Parent/Guardian Signature (required if any minors are listed)', 
                                    validators=[Optional()])
    parent_signature_date = DateField('Date', validators=[Optional()])
    
    def validate(self, extra_validators=None):
        if not super().validate(extra_validators):
            return False
        
        # Age validation - must be 18 or older
        if self.age.data and self.age.data < 18:
            self.age.errors.append('You must be 18 or older to sign this waiver.')
            return False
        
        # Date of birth validation - calculate age from DOB
        if self.dob.data:
            today = date.today()
            age = today.year - self.dob.data.year - ((today.month, today.day) < (self.dob.data.month, self.dob.data.day))
            if age < 18:
                self.dob.errors.append(f'You must be at least 18 years old. Your age based on DOB is {age}.')
                return False
        
        # Validate that if has_minors is checked, parent signature is provided
        if self.has_minors.data:
            if not self.parent_signature.data:
                self.parent_signature.errors.append('Parent/Guardian signature is required when minors are riding')
                return False
            
            # Validate that at least one minor has name
            minors_filled = False
            for i in range(1, 6):
                name_field = getattr(self, f'minor_{i}_name')
                if name_field.data:
                    minors_filled = True
                    # If name is filled, age and weight should be filled too
                    age_field = getattr(self, f'minor_{i}_age')
                    weight_field = getattr(self, f'minor_{i}_weight')
                    
                    if not age_field.data:
                        age_field.errors.append(f'Age is required for {name_field.data}')
                        return False
                    if not weight_field.data:
                        weight_field.errors.append(f'Weight is required for {name_field.data}')
                        return False
            
            if not minors_filled:
                self.minor_1_name.errors.append('Please fill in at least one minor or uncheck "Are there minors riding with you?"')
                return False
        
        return True
    
# ============================================================
# ADD THESE FORM CLASSES TO forms.py
# ============================================================

class TimeSlotForm(FlaskForm):
    label      = StringField('Label (e.g. "Morning Ride")', validators=[DataRequired(), Length(max=50)])
    start_time = TimeField('Start Time', validators=[DataRequired()])
    duration   = FloatField('Duration (hours)', validators=[DataRequired(), NumberRange(min=0.5, max=8)])
    sort_order = IntegerField('Sort Order', validators=[Optional(), NumberRange(min=0)])


class HorseForm(FlaskForm):
    name = StringField(
        'Horse Name',
        validators=[DataRequired()]
    )

    max_hours_per_day = FloatField(
        'Maximum Hours Per Day',
        validators=[
            DataRequired(),
            NumberRange(min=1.0, max=12.0)
        ],
        default=4.0
    )

    notes = TextAreaField(
        'Notes',
        validators=[Optional()]
    )

    submit = SubmitField('Save')

class HorseScheduleForm(FlaskForm):
    date = DateField('Date', validators=[DataRequired()])
    is_available = BooleanField('Available', default=True)
    reason = StringField('Reason (if unavailable)', validators=[Optional(), Length(max=200)])


class GuideForm(FlaskForm):
    name = StringField('Guide Name', validators=[DataRequired(), Length(max=100)])
    max_riders_per_ride = IntegerField('Max Riders Per Ride', 
                                       validators=[Optional(), NumberRange(min=1, max=20)], 
                                       default=8)
    notes = TextAreaField('Availability Notes (Optional)', 
                         validators=[Optional(), Length(max=500)],
                         description="e.g., Available mornings only, prefers weekend rides, etc.")
    
    # Removed: phone, email, cert_level


class GuideScheduleForm(FlaskForm):
    date         = DateField('Date', validators=[DataRequired()])
    is_available = BooleanField('Available on this date?', default=True)
    reason       = StringField('Reason if unavailable', validators=[Optional(), Length(max=200)])

    def validate_date(self, field):
        if field.data < date.today():
            raise ValidationError('Date cannot be in the past.')