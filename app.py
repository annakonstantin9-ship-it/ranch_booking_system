# app.py
from flask import Flask, render_template, redirect, url_for, flash, request, jsonify, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime, timedelta, date, time
from werkzeug.security import generate_password_hash
import os
import re
import secrets
from sqlalchemy import or_, and_

from config import Config
from models import db, User, Ride, Booking, Rider, Waiver, Payment, ActivityLog, RanchSetting, \
    Horse, HorseSchedule, HorseAssignment, Guide, GuideSchedule, GuideAssignment

from forms import (
    RideForm, BookingForm, RideCapacityForm, LoginForm,
    ChangePasswordForm, SearchBookingsForm, RanchSettingsForm,
    RegistrationForm, CustomerLoginForm, CustomerProfileForm, WaiverForm,
    HorseForm, HorseScheduleForm, GuideForm, GuideScheduleForm,
)
from utils.email_service import mail, send_confirmation_email, send_waiver_email, send_reminder_email, send_cancellation_email
from utils.square_integration import SquareClient

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
mail.init_app(app)

@app.template_filter('safe_len')
def safe_len(iterable):
    try:
        return len(iterable)
    except:
        return 0

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'customer_login'
login_manager.login_message = 'Please log in to book a ride.'
login_manager.login_message_category = 'warning'

# Initialize Square client
square_client = SquareClient()
with app.app_context():
    square_client.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/debug-info')
def debug_info():
    """Temporary debug route"""
    info = []
    info.append(f"Database URI: {app.config.get('SQLALCHEMY_DATABASE_URI')}")
    
    # Check if database file exists
    import os
    db_path = app.config.get('SQLALCHEMY_DATABASE_URI', '').replace('sqlite:///', '')
    info.append(f"Database path: {db_path}")
    info.append(f"Database exists: {os.path.exists(db_path)}")
    
    # Try to query
    try:
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        info.append(f"Tables in database: {tables}")
        
        if 'guides' in tables:
            columns = [col['name'] for col in inspector.get_columns('guides')]
            info.append(f"Guides columns: {columns}")
    except Exception as e:
        info.append(f"Error inspecting database: {e}")
    
    return "<br>".join(info)

@app.context_processor
def inject_now():
    return {
        'now': datetime.now(),
        'config': app.config
    }

def get_ride_color(ride):
    if ride.is_full:
        return '#dc3545'
    elif ride.available_spots <= 3:
        return '#ffc107'
    else:
        return '#28a745'

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found_error(error):
    flash('The page you were looking for could not be found.', 'warning')
    return redirect(url_for('calendar'))

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    flash('An internal server error occurred. Our team has been notified.', 'danger')
    return redirect(url_for('calendar'))

@app.errorhandler(403)
def forbidden_error(error):
    flash('You do not have permission to access this page.', 'warning')
    return redirect(url_for('calendar'))

@app.errorhandler(401)
def unauthorized_error(error):
    flash('Please log in to access this page.', 'info')
    return redirect(url_for('customer_login'))

@app.errorhandler(405)
def method_not_allowed_error(error):
    flash('Invalid request method.', 'warning')
    return redirect(url_for('calendar'))

# ==================== CUSTOMER AUTHENTICATION ROUTES ====================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('calendar'))
    form = RegistrationForm()
    if form.validate_on_submit():
        username = form.email.data.split('@')[0]
        user = User(
            username=username,
            email=form.email.data,
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            phone=form.phone.data,
            date_of_birth=form.date_of_birth.data,
            emergency_contact_name=form.emergency_contact_name.data,
            emergency_contact_phone=form.emergency_contact_phone.data,
            medical_conditions=form.medical_conditions.data,
            experience_level=form.experience_level.data,
            is_admin=False
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('customer_login'))
    return render_template('register.html', form=form)

@app.route('/customer/login', methods=['GET', 'POST'])
def customer_login():
    if current_user.is_authenticated:
        return redirect(url_for('calendar'))
    form = CustomerLoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            user.last_login = datetime.now()
            db.session.commit()
            next_page = request.args.get('next')
            flash(f'Welcome back, {user.first_name or user.username}!', 'success')
            return redirect(next_page) if next_page else redirect(url_for('calendar'))
        else:
            flash('Invalid email or password', 'danger')
    return render_template('customer_login.html', form=form)

@app.route('/customer/dashboard')
@login_required
def customer_dashboard():
    if current_user.is_admin:
        return redirect(url_for('admin_dashboard'))
    try:
        from sqlalchemy import text
        booking_ids = db.session.execute(
            text("SELECT id FROM bookings WHERE user_id = :user_id"),
            {"user_id": current_user.id}
        ).fetchall()
        upcoming_bookings = []
        past_bookings = []
        today = date.today()
        for (booking_id,) in booking_ids:
            try:
                booking = db.session.get(Booking, booking_id)
                if not booking or not booking.is_valid() or not booking.ride:
                    continue
                if booking.ride.date >= today:
                    upcoming_bookings.append(booking)
                else:
                    past_bookings.append(booking)
            except Exception as e:
                continue
        upcoming_bookings.sort(key=lambda b: (b.ride.date, b.ride.time))
        past_bookings.sort(key=lambda b: b.ride.date, reverse=True)
        return render_template('customer_dashboard.html',
                               upcoming_bookings=upcoming_bookings,
                               past_bookings=past_bookings)
    except Exception as e:
        flash('Unable to load your bookings. Please contact support.', 'danger')
        return redirect(url_for('calendar'))

@app.route('/customer/profile', methods=['GET', 'POST'])
@login_required
def customer_profile():
    if current_user.is_admin:
        return redirect(url_for('admin_dashboard'))
    form = CustomerProfileForm(obj=current_user)
    if form.validate_on_submit():
        current_user.first_name = form.first_name.data
        current_user.last_name = form.last_name.data
        current_user.phone = form.phone.data
        current_user.date_of_birth = form.date_of_birth.data
        current_user.emergency_contact_name = form.emergency_contact_name.data
        current_user.emergency_contact_phone = form.emergency_contact_phone.data
        current_user.medical_conditions = form.medical_conditions.data
        current_user.experience_level = form.experience_level.data
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('customer_profile'))
    return render_template('customer_profile.html', form=form)

@app.route('/find-booking', methods=['GET', 'POST'])
def find_booking():
    if request.method == 'POST':
        phone = request.form.get('phone')
        ref = request.form.get('reference')
        clean_phone = re.sub(r'[\s\(\)\-\.]', '', phone)
        booking = Booking.query.filter_by(
            customer_phone=clean_phone,
            booking_reference=ref
        ).first()
        if booking:
            return redirect(url_for('booking_success', reference=ref))
        flash('Booking not found. Check phone and reference.', 'danger')
    return render_template('find_booking.html')

@app.route('/book/<int:ride_id>', methods=['GET', 'POST'])
def book_ride(ride_id):
    ride = Ride.query.get_or_404(ride_id)
    form = BookingForm()
    if ride.is_full:
        flash('Sorry, this ride is fully booked.', 'warning')
        return redirect(url_for('calendar'))
    if ride.date < date.today() or (ride.date == date.today() and ride.time < datetime.now().time()):
        flash('Cannot book rides in the past.', 'danger')
        return redirect(url_for('calendar'))
    max_riders = min(ride.available_spots,
                     int(RanchSetting.get('max_riders_per_booking', '10')))
    if request.method == 'POST':
        if form.validate_on_submit():
            if ride.current_bookings + len(form.riders.data) > ride.max_participants:
                flash('Sorry, some spots were taken while you were booking. Please try again.', 'danger')
                return redirect(url_for('book_ride', ride_id=ride_id))
            try:
                booking = Booking(
                    ride_id=ride_id,
                    user_id=current_user.id if current_user.is_authenticated else None,
                    booking_reference=Booking.generate_reference(),
                    customer_name=form.customer_name.data,
                    customer_email=form.customer_email.data,
                    customer_phone=form.customer_phone.data,
                    total_riders=len(form.riders.data),
                    special_requests=form.special_requests.data,
                    status='pending',
                    waiver_status='pending',
                    payment_status='pending'
                )
                db.session.add(booking)
                db.session.flush()
                for rider_data in form.riders.data:
                    rider = Rider(
                        booking_id=booking.id,
                        name=rider_data.get('name'),
                        height_feet=rider_data.get('height_feet'),
                        height_inches=rider_data.get('height_inches'),
                        height_cm=rider_data.get('height_cm'),
                        weight_lbs=rider_data.get('weight_lbs'),
                        weight_kg=rider_data.get('weight_kg'),
                        age_group=rider_data.get('age_group'),
                        exact_age=rider_data.get('exact_age'),
                        date_of_birth=rider_data.get('date_of_birth'),
                        experience_level=rider_data.get('experience_level'),
                        emergency_contact_name=rider_data.get('emergency_contact_name'),
                        emergency_contact_phone=rider_data.get('emergency_contact_phone'),
                        medical_conditions=rider_data.get('medical_conditions')
                    )
                    db.session.add(rider)
                ride.current_bookings += len(form.riders.data)
                payment = Payment(
                    booking_id=booking.id,
                    payment_type='cancellation_fee',
                    amount=float(RanchSetting.get('cancellation_fee', '50.00')),
                    status='pending',
                    notes='Card on file for cancellation fees'
                )
                db.session.add(payment)
                db.session.commit()
                flash(f'✅ Booking created! Your reference: {booking.booking_reference}', 'success')
                flash(f'📱 We will text you at {booking.customer_phone} with payment link shortly', 'info')
                return redirect(url_for('booking_success', reference=booking.booking_reference))
            except Exception as e:
                db.session.rollback()
                app.logger.error(f"Booking failed: {e}")
                flash(f'An error occurred during booking: {str(e)}', 'danger')
                return redirect(url_for('book_ride', ride_id=ride_id))
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    flash(f'{field}: {error}', 'danger')
    return render_template('booking.html', form=form, ride=ride, max_riders=max_riders)

# ==================== ADMIN AUTHENTICATION ROUTES ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('calendar'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data) and user.is_admin:
            login_user(user, remember=form.remember_me.data)
            user.last_login = datetime.now()
            if hasattr(user, 'log_activity'):
                user.log_activity('login', f'Logged in from IP: {request.remote_addr}')
            db.session.commit()
            next_page = request.args.get('next')
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(next_page) if next_page else redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid username or password or insufficient permissions', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    if hasattr(current_user, 'log_activity') and current_user.is_admin:
        current_user.log_activity('logout', 'User logged out')
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('calendar'))

@app.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if current_user.check_password(form.current_password.data):
            current_user.set_password(form.new_password.data)
            db.session.commit()
            if current_user.is_admin and hasattr(current_user, 'log_activity'):
                current_user.log_activity('password_change', 'Password changed')
            flash('Your password has been updated.', 'success')
            if current_user.is_admin:
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('customer_dashboard'))
        else:
            flash('Current password is incorrect.', 'danger')
    return render_template('change_password.html', form=form)

# ==================== PUBLIC ROUTES ====================

@app.route('/public-test')
def public_test():
    return "This is a public page - no login required"

@app.route('/')
def calendar():
    """Main calendar view - PUBLIC - no login required"""
    # Get upcoming rides (next 60 days)
    upcoming_rides = Ride.query.filter(
        Ride.date >= date.today(),
        Ride.is_active == True
    ).order_by(Ride.date, Ride.time).limit(60).all()
    
    return render_template('calendar.html', rides=upcoming_rides)

@app.route('/api/rides')
def get_rides_api():
    start_date = request.args.get('start', date.today().isoformat())
    end_date = request.args.get('end', (date.today() + timedelta(days=60)).isoformat())
    try:
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
    except:
        start = date.today()
        end = date.today() + timedelta(days=60)
    rides = Ride.query.filter(
        Ride.date >= start,
        Ride.date <= end,
        Ride.is_active == True
    ).all()
    ride_list = []
    for ride in rides:
        ride_list.append({
            'id': ride.id,
            'title': f"{ride.title} ({ride.duration}h)",
            'start': f"{ride.date.isoformat()}T{ride.time.isoformat()[:5]}",
            'end': f"{ride.date.isoformat()}T{ride.end_time.isoformat()[:5]}",
            'max_participants': ride.max_participants,
            'current_bookings': ride.current_bookings,
            'available': ride.available_spots,
            'ride_type': ride.ride_type,
            'price': ride.price_per_rider,
            'url': url_for('book_ride', ride_id=ride.id),
            'backgroundColor': get_ride_color(ride),
            'borderColor': get_ride_color(ride),
            'textColor': '#ffffff'
        })
    return jsonify(ride_list)

@app.route('/ride/<int:ride_id>')
def ride_details(ride_id):
    ride = Ride.query.get_or_404(ride_id)
    return render_template('ride_details.html', ride=ride)

@app.route('/booking-success/<reference>')
def booking_success(reference):
    try:
        booking = Booking.query.filter_by(booking_reference=reference).first()
        if not booking:
            flash('Booking not found.', 'danger')
            return redirect(url_for('calendar'))
        return render_template('booking_success.html', booking=booking)
    except Exception as e:
        flash('Error loading booking.', 'danger')
        return redirect(url_for('calendar'))

@app.route('/waiver/<reference>/<int:rider_id>', methods=['GET', 'POST'])
@login_required
def sign_waiver(reference, rider_id):
    try:
        booking = Booking.query.filter_by(booking_reference=reference).first_or_404()
        if not current_user.is_admin and booking.user_id != current_user.id:
            abort(403)
        rider = Rider.query.filter_by(id=rider_id, booking_id=booking.id).first_or_404()
        if booking.status == 'cancelled':
            flash('Cannot sign waiver for a cancelled booking.', 'danger')
            return redirect(url_for('booking_success', reference=reference))
        if rider.waiver_signed:
            flash('Waiver already signed for this rider.', 'info')
            return redirect(url_for('booking_success', reference=reference))
        form = WaiverForm()
        if request.method == 'POST':
            if form.validate_on_submit():
                additional_minors = []
                if form.has_minors.data:
                    for i in range(1, 6):
                        name = getattr(form, f'minor_{i}_name').data
                        age = getattr(form, f'minor_{i}_age').data
                        weight = getattr(form, f'minor_{i}_weight').data
                        if name:
                            additional_minors.append({'name': name, 'age': age, 'weight': weight})
                waiver = Waiver(
                    booking_id=booking.id,
                    rider_id=rider.id,
                    signed_name=form.name.data,
                    signature_data=form.signature.data,
                    ip_address=request.remote_addr,
                    is_minor=(rider.age_group == 'child'),
                    has_conditions=form.has_conditions.data,
                    conditions_description=form.conditions_description.data if form.has_conditions.data == 'yes' else None,
                    rider_name=form.name.data,
                    rider_age=form.age.data,
                    rider_dob=form.dob.data,
                    rider_height=form.height.data,
                    rider_weight=form.weight.data,
                    rider_phone=form.phone.data,
                    rider_email=form.email.data,
                    marketing_emails=form.marketing_emails.data,
                    helmet_acknowledged=form.helmet_acknowledgment.data,
                    additional_minors=additional_minors if additional_minors else None,
                    guardian_name=form.parent_signature.data if form.has_minors.data else None,
                    guardian_relationship='Parent/Guardian' if form.has_minors.data else None,
                    parent_signature=form.parent_signature.data if form.has_minors.data else None,
                    parent_signature_date=form.parent_signature_date.data if form.has_minors.data else None
                )
                db.session.add(waiver)
                rider.waiver_signed = True
                rider.waiver_signed_at = datetime.now()
                all_signed = all(r.waiver_signed for r in booking.riders)
                if all_signed:
                    booking.waiver_status = 'signed'
                    flash('All waivers have been signed!', 'success')
                else:
                    remaining = booking.total_riders - sum(1 for r in booking.riders if r.waiver_signed)
                    flash(f'Waiver signed! {remaining} more waiver(s) needed.', 'success')
                db.session.commit()
                return redirect(url_for('booking_success', reference=reference))
            else:
                for field, errors in form.errors.items():
                    for error in errors:
                        flash(f'{field}: {error}', 'danger')
        return render_template('sign_waiver.html', form=form, booking=booking, rider=rider)
    except Exception as e:
        import traceback
        traceback.print_exc()
        flash('An error occurred while processing the waiver.', 'danger')
        return redirect(url_for('booking_success', reference=reference))

# ==================== ADMIN ROUTES ====================

@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        abort(403)
    try:
        today = date.today()
        total_rides_today = Ride.query.filter_by(date=today).count()
        total_bookings_today = Booking.query.join(Ride).filter(Ride.date == today).count()
        upcoming_rides = Ride.query.filter(Ride.date >= today).order_by(Ride.date).limit(10).all()
        recent_bookings = []
        booking_ids = db.session.query(Booking.id).order_by(Booking.created_at.desc()).limit(10).all()
        for (booking_id,) in booking_ids:
            try:
                booking = db.session.get(Booking, booking_id)
                if booking:
                    _ = booking.created_at
                    recent_bookings.append(booking)
            except:
                continue
        total_revenue = db.session.query(db.func.sum(Payment.amount)).filter(Payment.status == 'completed').scalar() or 0
        recent_activity = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(20).all()
        return render_template('admin_dashboard.html',
                               total_rides_today=total_rides_today,
                               total_bookings_today=total_bookings_today,
                               upcoming_rides=upcoming_rides,
                               recent_bookings=recent_bookings,
                               total_revenue=total_revenue,
                               recent_activity=recent_activity)
    except Exception as e:
        import traceback
        traceback.print_exc()
        flash('Error loading dashboard.', 'danger')
        return redirect(url_for('calendar'))

@app.route('/admin/rides')
@login_required
def manage_rides():
    if not current_user.is_admin:
        abort(403)
    try:
        rides = Ride.query.order_by(Ride.date.desc()).all()
        return render_template('manage_rides.html', rides=rides)
    except Exception as e:
        flash('Error loading rides.', 'danger')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/rides/add', methods=['GET', 'POST'])
@login_required
def add_ride():
    if not current_user.is_admin:
        abort(403)
    form = RideForm()
    if form.validate_on_submit():
        ride = Ride(
            title=form.title.data,
            description=form.description.data,
            date=form.date.data,
            time=form.time.data,
            duration=form.duration.data,
            max_participants=form.max_participants.data,
            ride_type=form.ride_type.data,
            price_per_rider=form.price_per_rider.data or 0,
            special_instructions=form.special_instructions.data,
            created_by=current_user.id
        )
        db.session.add(ride)
        db.session.commit()
        flash('Ride added successfully!', 'success')
        return redirect(url_for('manage_rides'))
    return render_template('ride_form.html', form=form, mode='add')

@app.route('/admin/rides/edit/<int:ride_id>', methods=['GET', 'POST'])
@login_required
def edit_ride(ride_id):
    if not current_user.is_admin:
        abort(403)
    ride = Ride.query.get_or_404(ride_id)
    form = RideForm(obj=ride)
    if form.validate_on_submit():
        ride.title = form.title.data
        ride.description = form.description.data
        ride.date = form.date.data
        ride.time = form.time.data
        ride.duration = form.duration.data
        ride.max_participants = form.max_participants.data
        ride.ride_type = form.ride_type.data
        ride.price_per_rider = form.price_per_rider.data
        ride.special_instructions = form.special_instructions.data
        db.session.commit()
        flash('Ride updated successfully!', 'success')
        return redirect(url_for('manage_rides'))
    return render_template('ride_form.html', form=form, ride=ride, mode='edit')

@app.route('/admin/rides/delete/<int:ride_id>', methods=['POST'])
@login_required
def delete_ride(ride_id):
    if not current_user.is_admin:
        abort(403)
    ride = Ride.query.get_or_404(ride_id)
    if ride.bookings:
        flash('Cannot delete ride with existing bookings. Cancel the ride instead.', 'danger')
        return redirect(url_for('manage_rides'))
    db.session.delete(ride)
    db.session.commit()
    flash('Ride deleted successfully!', 'success')
    return redirect(url_for('manage_rides'))

@app.route('/admin/rides/toggle/<int:ride_id>', methods=['POST'])
@login_required
def toggle_ride_status(ride_id):
    if not current_user.is_admin:
        abort(403)
    ride = Ride.query.get_or_404(ride_id)
    ride.is_active = not ride.is_active
    db.session.commit()
    status = 'activated' if ride.is_active else 'deactivated'
    flash(f'Ride {status} successfully!', 'success')
    return redirect(url_for('manage_rides'))

@app.route('/admin/rides/<int:ride_id>/status', methods=['GET', 'POST'])
@login_required
def update_ride_status(ride_id):
    if not current_user.is_admin:
        abort(403)
    ride = Ride.query.get_or_404(ride_id)
    if request.method == 'POST':
        new_status = request.form.get('status')
        if new_status in ['scheduled', 'confirmed', 'cancelled', 'completed']:
            old_status = ride.status
            ride.status = new_status
            if new_status == 'cancelled':
                ride.cancellation_reason = request.form.get('cancellation_reason')
                for booking in ride.bookings:
                    if booking.status not in ['cancelled', 'completed']:
                        booking.status = 'cancelled'
                        booking.cancelled_at = datetime.now()
            db.session.commit()
            flash(f'Ride status updated from {old_status} to {new_status}', 'success')
            return redirect(url_for('manage_rides'))
    return render_template('update_ride_status.html', ride=ride)

@app.route('/admin/bookings')
@login_required
def view_bookings():
    if not current_user.is_admin:
        abort(403)
    try:
        form = SearchBookingsForm(request.args)
        query = Booking.query.join(Ride)
        if form.search_term.data:
            search = f"%{form.search_term.data}%"
            query = query.filter(or_(
                Booking.customer_name.ilike(search),
                Booking.customer_email.ilike(search),
                Booking.booking_reference.ilike(search)
            ))
        if form.date_from.data:
            query = query.filter(Ride.date >= form.date_from.data)
        if form.date_to.data:
            query = query.filter(Ride.date <= form.date_to.data)
        if form.status.data:
            query = query.filter(Booking.status == form.status.data)
        all_bookings = query.order_by(Booking.created_at.desc()).all()
        valid_bookings = []
        for booking in all_bookings:
            try:
                _ = booking.created_at
                _ = booking.updated_at
                if booking.ride:
                    _ = booking.ride.date
                valid_bookings.append(booking)
            except:
                continue
        return render_template('view_bookings.html', bookings=valid_bookings, form=form)
    except Exception as e:
        flash('Error loading bookings.', 'danger')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/booking/<int:booking_id>')
@login_required
def booking_detail(booking_id):
    if not current_user.is_admin:
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    return render_template('booking_detail.html', booking=booking)

@app.route('/admin/booking/<int:booking_id>/cancel', methods=['POST'])
@login_required
def cancel_booking(booking_id):
    if not current_user.is_admin:
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    if booking.status == 'cancelled':
        flash('Booking is already cancelled.', 'warning')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    booking.status = 'cancelled'
    booking.cancelled_at = datetime.now()
    booking.ride.current_bookings -= booking.total_riders
    cancellation_hours = int(RanchSetting.get('cancellation_hours', '24'))
    ride_datetime = datetime.combine(booking.ride.date, booking.ride.time)
    hours_until_ride = (ride_datetime - datetime.now()).total_seconds() / 3600
    if hours_until_ride < cancellation_hours:
        booking.cancellation_fee_charged = True
        payment = Payment(
            booking_id=booking.id,
            payment_type='cancellation_fee',
            amount=float(RanchSetting.get('cancellation_fee', '50.00')),
            status='completed',
            notes='Cancellation fee charged (late cancellation)'
        )
        db.session.add(payment)
    db.session.commit()
    try:
        send_cancellation_email(booking)
        flash('Booking cancelled. Customer notified.', 'success')
    except Exception as e:
        flash('Booking cancelled. Email notification failed.', 'warning')
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/booking/<int:booking_id>/refund', methods=['POST'])
@login_required
def refund_booking(booking_id):
    if not current_user.is_admin:
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    try:
        for payment in booking.payments:
            if payment.status == 'completed' and payment.square_payment_id:
                square_client.refund_payment(payment.square_payment_id)
                payment.status = 'refunded'
                payment.refunded_at = datetime.now()
        db.session.commit()
        flash('Refund processed successfully.', 'success')
    except Exception as e:
        flash(f'Refund failed: {str(e)}', 'danger')
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/booking/<int:booking_id>/status', methods=['GET', 'POST'])
@login_required
def update_booking_status(booking_id):
    if not current_user.is_admin:
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    if request.method == 'POST':
        new_status = request.form.get('status')
        if new_status in ['pending', 'confirmed', 'cancelled', 'completed', 'no-show']:
            old_status = booking.status
            booking.status = new_status
            booking.admin_notes = request.form.get('admin_notes', booking.admin_notes)
            if new_status == 'confirmed' and old_status == 'pending':
                booking.confirmed_at = datetime.now()
            elif new_status == 'cancelled':
                booking.cancelled_at = datetime.now()
                if request.form.get('charge_fee') == 'on':
                    booking.cancellation_fee_charged = True
                    payment = Payment(
                        booking_id=booking.id,
                        payment_type='cancellation_fee',
                        amount=float(RanchSetting.get('cancellation_fee', '50.00')),
                        status='completed',
                        notes='Cancellation fee charged by admin'
                    )
                    db.session.add(payment)
            elif new_status == 'completed':
                booking.completed_at = datetime.now()
            elif new_status == 'no-show':
                if not booking.cancellation_fee_charged:
                    booking.cancellation_fee_charged = True
                    payment = Payment(
                        booking_id=booking.id,
                        payment_type='no_show_fee',
                        amount=float(RanchSetting.get('cancellation_fee', '50.00')),
                        status='completed',
                        notes='No-show fee charged'
                    )
                    db.session.add(payment)
            db.session.commit()
            flash(f'Booking status updated to {new_status}', 'success')
            return redirect(url_for('ride_detail', ride_id=booking.ride_id))
    return render_template('update_booking_status.html', booking=booking)

@app.route('/admin/booking/<int:booking_id>/update-card', methods=['POST'])
@login_required
def update_card_status(booking_id):
    if not current_user.is_admin:
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    was_checked = 'card_on_file' in request.form
    booking.card_on_file_manual = was_checked
    booking.card_on_file_notes = request.form.get('card_notes', '')
    if was_checked:
        booking.card_setup_date = datetime.now()
        booking.payment_status = 'completed'
        flash('Card marked as on file.', 'success')
    else:
        booking.card_setup_date = None
        if not booking.payments or all(p.status != 'completed' for p in booking.payments):
            booking.payment_status = 'pending'
        flash('Card status updated.', 'info')
    db.session.commit()
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/booking/<int:booking_id>/confirm', methods=['POST'])
@login_required
def confirm_booking(booking_id):
    if not current_user.is_admin:
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    if booking.status != 'pending':
        flash(f'Booking is already {booking.status}.', 'warning')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    all_waivers_signed = all(r.waiver_signed for r in booking.riders)
    payment_completed = booking.payment_status == 'completed'
    if not all_waivers_signed:
        flash('Cannot confirm: Not all waivers are signed.', 'danger')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    if not payment_completed:
        flash('Cannot confirm: Card on file not set up.', 'danger')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    booking.status = 'confirmed'
    booking.confirmed_at = datetime.now()
    db.session.commit()
    try:
        send_confirmation_email(booking, None)
        flash('Booking confirmed. Customer notified.', 'success')
    except Exception as e:
        flash('Booking confirmed. Email notification failed.', 'warning')
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/settings', methods=['GET', 'POST'])
@login_required
def ranch_settings():
    if not current_user.is_admin:
        abort(403)
    form = RanchSettingsForm()
    if form.validate_on_submit():
        RanchSetting.set('ranch_name', form.ranch_name.data)
        RanchSetting.set('ranch_phone', form.ranch_phone.data)
        RanchSetting.set('ranch_email', form.ranch_email.data)
        RanchSetting.set('ranch_address', form.ranch_address.data)
        RanchSetting.set('cancellation_fee', str(form.cancellation_fee.data))
        RanchSetting.set('cancellation_hours', str(form.cancellation_hours.data))
        RanchSetting.set('max_riders_per_booking', str(form.max_riders_per_booking.data))
        flash('Settings updated successfully!', 'success')
        return redirect(url_for('ranch_settings'))
    else:
        form.ranch_name.data = RanchSetting.get('ranch_name', 'Your Ranch Name')
        form.ranch_phone.data = RanchSetting.get('ranch_phone', '(555) 123-4567')
        form.ranch_email.data = RanchSetting.get('ranch_email', 'info@yourranch.com')
        form.ranch_address.data = RanchSetting.get('ranch_address', '123 Ranch Road')
        form.cancellation_fee.data = float(RanchSetting.get('cancellation_fee', '50.00'))
        form.cancellation_hours.data = int(RanchSetting.get('cancellation_hours', '24'))
        form.max_riders_per_booking.data = int(RanchSetting.get('max_riders_per_booking', '10'))
    return render_template('ranch_settings.html', form=form)

@app.route('/admin/reports')
@login_required
def reports():
    if not current_user.is_admin:
        abort(403)
    start_date = request.args.get('start', (date.today() - timedelta(days=30)).isoformat())
    end_date = request.args.get('end', date.today().isoformat())
    try:
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
    except:
        start = date.today() - timedelta(days=30)
        end = date.today()
    total_bookings = Booking.query.join(Ride).filter(Ride.date >= start, Ride.date <= end).count()
    completed_bookings = Booking.query.join(Ride).filter(Ride.date >= start, Ride.date <= end, Booking.status == 'completed').count()
    cancelled_bookings = Booking.query.join(Ride).filter(Ride.date >= start, Ride.date <= end, Booking.status == 'cancelled').count()
    total_revenue = db.session.query(db.func.sum(Payment.amount)).filter(
        Payment.status == 'completed',
        Payment.created_at >= datetime.combine(start, time.min),
        Payment.created_at <= datetime.combine(end, time.max)
    ).scalar() or 0
    daily_stats = db.session.query(
        Ride.date,
        db.func.count(Booking.id).label('bookings'),
        db.func.sum(Booking.total_riders).label('riders')
    ).join(Booking).filter(Ride.date >= start, Ride.date <= end).group_by(Ride.date).order_by(Ride.date).all()
    return render_template('reports.html',
                           start=start, end=end,
                           total_bookings=total_bookings,
                           completed_bookings=completed_bookings,
                           cancelled_bookings=cancelled_bookings,
                           total_revenue=total_revenue,
                           daily_stats=daily_stats)

@app.route('/admin/ride/<int:ride_id>')
@login_required
def ride_detail(ride_id):
    if not current_user.is_admin:
        abort(403)
    ride = Ride.query.get_or_404(ride_id)
    bookings = Booking.query.filter_by(ride_id=ride_id).order_by(Booking.created_at).all()
    pending_bookings = [b for b in bookings if b.status == 'pending']
    confirmed_bookings = [b for b in bookings if b.status == 'confirmed']
    completed_bookings = [b for b in bookings if b.status in ['completed', 'no-show']]
    cancelled_bookings = [b for b in bookings if b.status == 'cancelled']
    return render_template('ride_detail.html',
                           ride=ride,
                           pending_bookings=pending_bookings,
                           confirmed_bookings=confirmed_bookings,
                           completed_bookings=completed_bookings,
                           cancelled_bookings=cancelled_bookings)

# ==================== TEST ROUTES ====================

@app.route('/test')
def test():
    return "Server is working!"

@app.route('/test-login')
def test_login():
    if current_user.is_authenticated:
        return f"Logged in as: {current_user.username}, Admin: {current_user.is_admin}"
    return "Not logged in"

# ==================== HORSE ROUTES ====================

@app.route('/admin/horses')
@login_required
def manage_horses():
    if not current_user.is_admin:
        abort(403)
    horses = Horse.query.order_by(Horse.name).all()
    today = date.today()
    for h in horses:
        h._today_available = h.is_available_on(today)
    return render_template('admin/horses.html', horses=horses, today=today)

@app.route('/admin/horses/add', methods=['GET', 'POST'])
@login_required
def add_horse():
    if not current_user.is_admin:
        abort(403)

    form = HorseForm()

    if form.validate_on_submit():
        horse = Horse(
            name=form.name.data,
            max_rides_per_day=form.max_rides_per_day.data or 3
        )
        db.session.add(horse)
        db.session.commit()

        flash(f'{horse.name} added to the roster.', 'success')
        return redirect(url_for('manage_horses'))

    return render_template('admin/horse_form.html', form=form, mode='add')

@app.route('/admin/horses/edit/<int:horse_id>', methods=['GET', 'POST'])
@login_required
def edit_horse(horse_id):
    if not current_user.is_admin:
        abort(403)

    horse = Horse.query.get_or_404(horse_id)
    form = HorseForm(obj=horse)

    if form.validate_on_submit():
        horse.name = form.name.data
        horse.max_rides_per_day = form.max_rides_per_day.data or 3

        db.session.commit()

        flash(f'{horse.name} updated.', 'success')
        return redirect(url_for('manage_horses'))

    return render_template('admin/horse_form.html', form=form, horse=horse, mode='edit')

@app.route('/admin/horses/<int:horse_id>/schedule', methods=['GET', 'POST'])
@login_required
def horse_schedule(horse_id):
    if not current_user.is_admin:
        abort(403)
    horse = Horse.query.get_or_404(horse_id)
    form = HorseScheduleForm()
    if form.validate_on_submit():
        existing = HorseSchedule.query.filter_by(horse_id=horse_id, date=form.date.data).first()
        if existing:
            existing.is_available = form.is_available.data
            existing.reason = form.reason.data
            existing.updated_by = current_user.id
        else:
            sched = HorseSchedule(
                horse_id=horse_id,
                date=form.date.data,
                is_available=form.is_available.data,
                reason=form.reason.data,
                updated_by=current_user.id
            )
            db.session.add(sched)
        db.session.commit()
        if not form.is_available.data:
            _replan_rides_for_date(form.date.data)
        status = 'available' if form.is_available.data else 'unavailable'
        flash(f'{horse.name} marked {status} on {form.date.data}.', 'success')
        return redirect(url_for('horse_schedule', horse_id=horse_id))
    upcoming = HorseSchedule.query.filter(
        HorseSchedule.horse_id == horse_id,
        HorseSchedule.date >= date.today()
    ).order_by(HorseSchedule.date).all()
    return render_template('admin/horse_schedule.html', horse=horse, form=form, upcoming=upcoming)

@app.route('/admin/horses/<int:horse_id>/toggle', methods=['POST'])
@login_required
def toggle_horse(horse_id):
    if not current_user.is_admin:
        abort(403)
    horse = Horse.query.get_or_404(horse_id)
    horse.is_active = not horse.is_active
    db.session.commit()
    flash(f'{horse.name} {"activated" if horse.is_active else "deactivated"}.', 'success')
    return redirect(url_for('manage_horses'))

# ==================== GUIDE ROUTES ====================

@app.route('/admin/guides')
@login_required
def manage_guides():
    if not current_user.is_admin:
        abort(403)
    guides = Guide.query.order_by(Guide.name).all()
    today = date.today()
    for g in guides:
        g._today_available = g.is_available_on(today)
    return render_template('admin/guides.html', guides=guides, today=today)

@app.route('/admin/guides/add', methods=['GET', 'POST'])
@login_required
def add_guide():
    if not current_user.is_admin:
        abort(403)
    form = GuideForm()
    if form.validate_on_submit():
        guide = Guide(
            name=form.name.data,
            max_riders_per_ride=form.max_riders_per_ride.data or 8,
            notes=form.notes.data
        )
        db.session.add(guide)
        db.session.commit()
        flash(f'{guide.name} added.', 'success')
        return redirect(url_for('manage_guides'))
    return render_template('admin/guide_form.html', form=form, mode='add')

@app.route('/admin/guides/edit/<int:guide_id>', methods=['GET', 'POST'])
@login_required
def edit_guide(guide_id):
    if not current_user.is_admin:
        abort(403)
    guide = Guide.query.get_or_404(guide_id)
    form = GuideForm(obj=guide)
    if form.validate_on_submit():
        guide.name = form.name.data
        guide.max_riders_per_ride = form.max_riders_per_ride.data or 8
        guide.notes = form.notes.data
        db.session.commit()
        flash(f'{guide.name} updated.', 'success')
        return redirect(url_for('manage_guides'))
    return render_template('admin/guide_form.html', form=form, guide=guide, mode='edit')

@app.route('/admin/guides/<int:guide_id>/schedule', methods=['GET', 'POST'])
@login_required
def guide_schedule(guide_id):
    if not current_user.is_admin:
        abort(403)
    guide = Guide.query.get_or_404(guide_id)
    form = GuideScheduleForm()
    if form.validate_on_submit():
        existing = GuideSchedule.query.filter_by(guide_id=guide_id, date=form.date.data).first()
        if existing:
            existing.is_available = form.is_available.data
            existing.reason = form.reason.data
            existing.updated_by = current_user.id
        else:
            sched = GuideSchedule(
                guide_id=guide_id,
                date=form.date.data,
                is_available=form.is_available.data,
                reason=form.reason.data,
                updated_by=current_user.id
            )
            db.session.add(sched)
        db.session.commit()
        status = 'available' if form.is_available.data else 'unavailable'
        flash(f'{guide.name} marked {status} on {form.date.data}.', 'success')
        return redirect(url_for('guide_schedule', guide_id=guide_id))
    upcoming = GuideSchedule.query.filter(
        GuideSchedule.guide_id == guide_id,
        GuideSchedule.date >= date.today()
    ).order_by(GuideSchedule.date).all()
    return render_template('admin/guide_schedule.html', guide=guide, form=form, upcoming=upcoming)

@app.route('/admin/guides/<int:guide_id>/toggle', methods=['POST'])
@login_required
def toggle_guide(guide_id):
    if not current_user.is_admin:
        abort(403)
    guide = Guide.query.get_or_404(guide_id)
    guide.is_active = not guide.is_active
    db.session.commit()
    flash(f'{guide.name} {"activated" if guide.is_active else "deactivated"}.', 'success')
    return redirect(url_for('manage_guides'))

# ==================== RIDE ASSIGNMENT ROUTES ====================

@app.route('/admin/ride/<int:ride_id>/assign', methods=['GET', 'POST'])
@login_required
def assign_ride_resources(ride_id):
    if not current_user.is_admin:
        abort(403)
    ride = Ride.query.get_or_404(ride_id)
    all_horses = Horse.query.filter_by(is_active=True).order_by(Horse.name).all()
    avail_horses = [h for h in all_horses if h.is_available_on(ride.date)]
    unavail_horses = [h for h in all_horses if not h.is_available_on(ride.date)]
    all_guides = Guide.query.filter_by(is_active=True).order_by(Guide.name).all()
    avail_guides = [g for g in all_guides if g.is_available_on(ride.date)]
    unavail_guides = [g for g in all_guides if not g.is_available_on(ride.date)]
    horse_assignments = HorseAssignment.query.filter_by(ride_id=ride_id).all()
    guide_assignments = GuideAssignment.query.filter_by(ride_id=ride_id).all()
    riders = Rider.query.join(Booking).filter(
        Booking.ride_id == ride_id,
        Booking.status.in_(['pending', 'confirmed'])
    ).all()
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'assign_horse':
            horse_id = int(request.form.get('horse_id'))
            rider_id = request.form.get('rider_id')
            rider_id = int(rider_id) if rider_id else None
            HorseAssignment.query.filter_by(horse_id=horse_id, ride_id=ride_id).delete()
            assignment = HorseAssignment(
                horse_id=horse_id, ride_id=ride_id, rider_id=rider_id,
                assigned_by=current_user.id, notes=request.form.get('notes', '')
            )
            db.session.add(assignment)
            db.session.commit()
            flash('Horse assigned.', 'success')
        elif action == 'remove_horse':
            HorseAssignment.query.filter_by(id=int(request.form.get('assignment_id'))).delete()
            db.session.commit()
            flash('Horse assignment removed.', 'info')
        elif action == 'assign_guide':
            guide_id = int(request.form.get('guide_id'))
            is_lead = request.form.get('is_lead') == '1'
            existing = GuideAssignment.query.filter_by(guide_id=guide_id, ride_id=ride_id).first()
            if existing:
                existing.is_lead = is_lead
            else:
                assignment = GuideAssignment(
                    guide_id=guide_id, ride_id=ride_id, is_lead=is_lead,
                    assigned_by=current_user.id, notes=request.form.get('notes', '')
                )
                db.session.add(assignment)
            db.session.commit()
            flash('Guide assigned.', 'success')
        elif action == 'remove_guide':
            GuideAssignment.query.filter_by(id=int(request.form.get('assignment_id'))).delete()
            db.session.commit()
            flash('Guide assignment removed.', 'info')
        elif action == 'auto_plan':
            _auto_assign_horses(ride, avail_horses, riders)
            flash('Auto-plan complete.', 'success')
        return redirect(url_for('assign_ride_resources', ride_id=ride_id))
    assigned_horse_ids = {a.horse_id for a in horse_assignments}
    return render_template('admin/assign_ride_resources.html',
                           ride=ride,
                           avail_horses=avail_horses,
                           unavail_horses=unavail_horses,
                           avail_guides=avail_guides,
                           unavail_guides=unavail_guides,
                           horse_assignments=horse_assignments,
                           guide_assignments=guide_assignments,
                           assigned_horse_ids=assigned_horse_ids,
                           riders=riders)

# ==================== API ROUTES ====================

@app.route('/api/horses/available')
@login_required
def api_horses_available():
    if not current_user.is_admin:
        abort(403)
    date_str = request.args.get('date', date.today().isoformat())
    try:
        check_date = datetime.fromisoformat(date_str).date()
    except ValueError:
        check_date = date.today()
    horses = Horse.query.filter_by(is_active=True).order_by(Horse.name).all()
    result = []
    for h in horses:
        available = h.is_available_on(check_date)
        sched = HorseSchedule.query.filter_by(horse_id=h.id, date=check_date).first()
        result.append({
            'id': h.id, 'name': h.name, 'available': available,
            'reason': sched.reason if sched and not available else None,
            'weight_limit': h.weight_limit_lbs, 'experience_level': h.experience_level
        })
    return jsonify(result)

@app.route('/api/guides/available')
@login_required
def api_guides_available():
    if not current_user.is_admin:
        abort(403)
    date_str = request.args.get('date', date.today().isoformat())
    try:
        check_date = datetime.fromisoformat(date_str).date()
    except ValueError:
        check_date = date.today()
    guides = Guide.query.filter_by(is_active=True).order_by(Guide.name).all()
    result = []
    for g in guides:
        available = g.is_available_on(check_date)
        sched = GuideSchedule.query.filter_by(guide_id=g.id, date=check_date).first()
        result.append({
            'id': g.id, 'name': g.name, 'available': available,
            'reason': sched.reason if sched and not available else None,
            'max_riders': g.max_riders, 'cert_level': g.cert_level
        })
    return jsonify(result)

# ==================== HELPER FUNCTIONS ====================

def _auto_assign_horses(ride, available_horses, riders):
    already_assigned = {a.horse_id for a in HorseAssignment.query.filter_by(ride_id=ride.id).all()}
    pool = [h for h in available_horses if h.id not in already_assigned]
    EXPERIENCE_RANK = {'beginner': 1, 'beginner_some': 2, 'intermediate': 3, 'advanced': 4}
    for rider in riders:
        if HorseAssignment.query.filter_by(ride_id=ride.id, rider_id=rider.id).first():
            continue
        rider_weight = rider.weight_lbs or (rider.weight_kg * 2.205 if rider.weight_kg else 0)
        rider_exp_rank = EXPERIENCE_RANK.get(rider.experience_level, 1)
        best = None
        for h in pool:
            if rider_weight and h.weight_limit_lbs and rider_weight > h.weight_limit_lbs:
                continue
            horse_exp_rank = EXPERIENCE_RANK.get(h.experience_level, 1)
            if horse_exp_rank > rider_exp_rank + 1:
                continue
            best = h
            break
        if best:
            assignment = HorseAssignment(
                horse_id=best.id, ride_id=ride.id, rider_id=rider.id,
                assigned_by=None, notes='Auto-assigned'
            )
            db.session.add(assignment)
            pool.remove(best)
    db.session.commit()

def _replan_rides_for_date(check_date):
    rides_on_date = Ride.query.filter_by(date=check_date).all()
    for ride in rides_on_date:
        unavailable_horse_ids = [
            h.id for h in Horse.query.filter_by(is_active=True).all()
            if not h.is_available_on(check_date)
        ]
        removed = HorseAssignment.query.filter(
            HorseAssignment.ride_id == ride.id,
            HorseAssignment.horse_id.in_(unavailable_horse_ids)
        ).delete(synchronize_session=False)
        if removed:
            ride.admin_notes = (ride.admin_notes or '') + \
                f'\n⚠️ {removed} horse(s) removed due to unavailability on {check_date}. Re-assignment needed.'
    db.session.commit()

# ==================== DATABASE INITIALIZATION ====================

@app.cli.command("init-db")
def init_db_command():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin', email='admin@ranch.com',
                first_name='Admin', last_name='User',
                phone='(555) 123-4567', is_admin=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            RanchSetting.set('ranch_name', 'Your Ranch Name')
            RanchSetting.set('ranch_phone', '(555) 123-4567')
            RanchSetting.set('ranch_email', 'info@yourranch.com')
            RanchSetting.set('ranch_address', '123 Ranch Road, City, State 12345')
            RanchSetting.set('cancellation_fee', '50.00')
            RanchSetting.set('cancellation_hours', '24')
            RanchSetting.set('max_riders_per_booking', '10')
            db.session.commit()
            print("✅ Database initialized with admin user and default settings.")
            print("   Admin login: admin / admin123")
        else:
            print("✅ Database already initialized.")

# ==================== ENTRY POINT ====================
# NOTE: ALL routes must be defined ABOVE this block

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("✅ Database tables created/verified.")
    app.run(debug=True)