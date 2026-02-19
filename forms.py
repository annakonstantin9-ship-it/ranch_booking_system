from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, FloatField, DateField, TimeField, SelectField, TextAreaField, FieldList, FormField, BooleanField, PasswordField
from wtforms.validators import DataRequired, Email, Length, NumberRange, ValidationError, Optional, EqualTo
from datetime import date, datetime, time
import re
from models import User

class RiderForm(FlaskForm):
    class Meta:
        # This prevents CSRF from being added to nested forms
        csrf = False
    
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
    
    date_of_birth = DateField('Date of Birth (Optional)', validators=[Optional()])
    
    experience_level = SelectField('Experience Level', choices=[
        ('beginner', 'Beginner - Never ridden before'),
        ('beginner_some', 'Beginner - Ridden a few times'),
        ('intermediate', 'Intermediate - Can walk/trot/canter'),
        ('advanced', 'Advanced - Experienced rider')
    ], validators=[DataRequired()])
    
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
        
        return True

class BookingForm(FlaskForm):
    customer_name = StringField('Your Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    customer_email = StringField('Email Address', validators=[DataRequired(), Email()])
    customer_phone = StringField('Phone Number', validators=[DataRequired(), Length(min=9, max=20)])
    
    riders = FieldList(FormField(RiderForm), min_entries=1, max_entries=10)
    
    special_requests = TextAreaField('Special Requests or Notes', validators=[Optional(), Length(max=500)])
    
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
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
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
    
    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('Username already taken. Please choose another.')
    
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
# Add these to your forms.py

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