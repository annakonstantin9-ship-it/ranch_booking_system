from flask import Flask, render_template, redirect, url_for, flash, request, jsonify, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime, timedelta, date, time
from werkzeug.security import generate_password_hash
import os
import secrets
from sqlalchemy import or_, and_

from config import Config
from models import db, User, Ride, Booking, Rider, Waiver, Payment, ActivityLog, RanchSetting
from forms import (
    RideForm, BookingForm, RideCapacityForm, LoginForm, 
    ChangePasswordForm, SearchBookingsForm, RanchSettingsForm,
    RegistrationForm, CustomerLoginForm, CustomerProfileForm
)
from utils.email_service import mail, send_confirmation_email, send_waiver_email, send_reminder_email, send_cancellation_email
from utils.square_integration import SquareClient

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
mail.init_app(app)

@app.route('/public-test')
def public_test():
    return "This is a public page - no login required"

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'customer_login'  # Changed to customer login as default
login_manager.login_message = 'Please log in to book a ride.'
login_manager.login_message_category = 'warning'

# Initialize Square client
square_client = SquareClient()
with app.app_context():
    square_client.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Context processor to inject current year and config into templates
@app.context_processor
def inject_now():
    return {
        'now': datetime.now(),
        'config': app.config
    }

# Helper function for ride colors
def get_ride_color(ride):
    """Return color based on availability"""
    if ride.is_full:
        return '#dc3545'  # Red for full
    elif ride.available_spots <= 3:
        return '#ffc107'  # Yellow for limited spots
    else:
        return '#28a745'  # Green for available

# Error handlers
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
    """Customer registration"""
    if current_user.is_authenticated:
        return redirect(url_for('calendar'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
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
    """Customer login"""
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
    """Customer dashboard showing their bookings"""
    if current_user.is_admin:
        return redirect(url_for('admin_dashboard'))
    
    # Get user's bookings
    upcoming_bookings = Booking.query.filter_by(
        user_id=current_user.id
    ).join(Ride).filter(
        Ride.date >= date.today()
    ).order_by(Ride.date, Ride.time).all()
    
    past_bookings = Booking.query.filter_by(
        user_id=current_user.id
    ).join(Ride).filter(
        Ride.date < date.today()
    ).order_by(Ride.date.desc()).all()
    
    return render_template('customer_dashboard.html', 
                         upcoming_bookings=upcoming_bookings,
                         past_bookings=past_bookings)

@app.route('/customer/profile', methods=['GET', 'POST'])
@login_required
def customer_profile():
    """Edit customer profile"""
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

# ==================== ADMIN AUTHENTICATION ROUTES ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login"""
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
    """Logout user"""
    if hasattr(current_user, 'log_activity') and current_user.is_admin:
        current_user.log_activity('logout', 'User logged out')
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('calendar'))

@app.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    """Change password for both admin and customers"""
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

# ==================== PUBLIC ROUTES (NO LOGIN REQUIRED) ====================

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
    """API endpoint for calendar - PUBLIC - no login required"""
    # Get date range from query params (default: next 60 days)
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
    """View ride details - PUBLIC - no login required"""
    ride = Ride.query.get_or_404(ride_id)
    return render_template('ride_details.html', ride=ride)

# ==================== BOOKING ROUTES (LOGIN REQUIRED) ====================

@app.route('/book/<int:ride_id>', methods=['GET', 'POST'])
@login_required
def book_ride(ride_id):
    print(f"\n{'='*60}")
    print(f"BOOK RIDE ROUTE HIT - Method: {request.method}")
    print(f"Ride ID: {ride_id}")
    print(f"Current user: {current_user.username} (ID: {current_user.id})")
    
    if current_user.is_admin:
        flash('Admins cannot book rides. Please use the admin panel to manage rides.', 'warning')
        return redirect(url_for('admin_dashboard'))
    
    ride = Ride.query.get_or_404(ride_id)
    print(f"Ride: {ride.title}, Available spots: {ride.available_spots}")
    
    # Check if ride is available
    if ride.is_full:
        flash('Sorry, this ride is fully booked.', 'warning')
        return redirect(url_for('calendar'))
    
    # Check if ride is in the past
    if ride.date < date.today() or (ride.date == date.today() and ride.time < datetime.now().time()):
        flash('Cannot book rides in the past.', 'danger')
        return redirect(url_for('calendar'))
    
    form = BookingForm()
    
    # Pre-populate with user's info
    form.customer_name.data = current_user.full_name
    form.customer_email.data = current_user.email
    form.customer_phone.data = current_user.phone
    
    # Set max riders based on available spots
    max_riders = min(ride.available_spots, 
                     int(RanchSetting.get('max_riders_per_booking', '10')))
    
    if request.method == 'POST':
        print("\n--- POST Request Details ---")
        print(f"Form data keys: {list(request.form.keys())}")
        print(f"Form data values: {dict(request.form)}")
        
        # Check CSRF token
        csrf_token = request.form.get('csrf_token')
        print(f"CSRF Token present: {'Yes' if csrf_token else 'No'}")
        
        print("\n--- Form Validation ---")
        if form.validate_on_submit():
            print("✓ Form validation PASSED")
            print(f"Number of riders: {len(form.riders.data)}")
            
            # Check availability again
            if ride.current_bookings + len(form.riders.data) > ride.max_participants:
                flash('Sorry, some spots were taken while you were booking. Please try again.', 'danger')
                return redirect(url_for('book_ride', ride_id=ride_id))
            
            booking = None
            try:
                # Create booking
                booking = Booking(
                    ride_id=ride_id,
                    user_id=current_user.id,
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
                print(f"✓ Booking created with ID: {booking.id}")
                
                # Add riders
                for i, rider_data in enumerate(form.riders.data, 1):
                    print(f"  - Adding rider {i}: {rider_data.get('name')}")
                    
                    rider = Rider(
                        booking_id=booking.id,
                        name=rider_data.get('name'),
                        height_feet=rider_data.get('height_feet'),
                        height_inches=rider_data.get('height_inches'),
                        height_cm=rider_data.get('height_cm'),
                        weight_lbs=rider_data.get('weight_lbs'),
                        weight_kg=rider_data.get('weight_kg'),
                        age_group=rider_data.get('age_group'),
                        date_of_birth=rider_data.get('date_of_birth'),
                        experience_level=rider_data.get('experience_level'),
                        emergency_contact_name=rider_data.get('emergency_contact_name') or current_user.emergency_contact_name,
                        emergency_contact_phone=rider_data.get('emergency_contact_phone') or current_user.emergency_contact_phone,
                        medical_conditions=rider_data.get('medical_conditions') or current_user.medical_conditions
                    )
                    db.session.add(rider)
                
                # Update ride bookings count
                ride.current_bookings += len(form.riders.data)
                
                # Create Square payment link for card on file
                payment_link = None
                try:
                    payment_link = square_client.create_payment_link(
                        booking.booking_reference,
                        float(RanchSetting.get('cancellation_fee', '50.00')),
                        booking.customer_email
                    )
                    
                    # Create payment record
                    payment = Payment(
                        booking_id=booking.id,
                        payment_type='cancellation_fee',
                        amount=float(RanchSetting.get('cancellation_fee', '50.00')),
                        status='pending',
                        notes='Card on file for cancellation fees'
                    )
                    db.session.add(payment)
                    print("✓ Square payment link created")
                    
                except Exception as e:
                    app.logger.error(f"Square payment link creation failed: {e}")
                    print(f"⚠️ Square error (non-fatal): {e}")
                
                # Commit the transaction
                db.session.commit()
                print(f"✓ Database commit successful")
                print(f"✓ Booking reference: {booking.booking_reference}")
                
                # Send confirmation emails (after successful commit)
                email_error = None
                try:
                    send_confirmation_email(booking, payment_link)
                    send_waiver_email(booking)
                    print("✓ Confirmation emails sent")
                except Exception as e:
                    app.logger.error(f"Email sending failed: {e}")
                    print(f"⚠️ Email error (non-fatal): {e}")
                    email_error = str(e)
                
                # Clear any previous flash messages
                from flask import get_flashed_messages
                get_flashed_messages()
                
                # Success message
                flash(f'✅ Booking successful! Your reference number is: {booking.booking_reference}', 'success')
                
                return redirect(url_for('booking_success', reference=booking.booking_reference))
                
            except Exception as e:
                db.session.rollback()
                app.logger.error(f"Booking failed: {e}")
                print(f"✗ Fatal error during booking: {str(e)}")
                import traceback
                traceback.print_exc()
                
                # Show the actual error message to help debugging
                flash(f'An error occurred during booking: {str(e)}', 'danger')
                return redirect(url_for('book_ride', ride_id=ride_id))
        else:
            print("✗ Form validation FAILED")
            print(f"Form errors: {form.errors}")
            
            # Print detailed field errors
            for field, errors in form.errors.items():
                print(f"  - {field}: {errors}")
            
            # Show validation errors to user
            for field, errors in form.errors.items():
                for error in errors:
                    if field == 'terms_agreed':
                        flash('Please agree to the terms and conditions.', 'danger')
                    else:
                        flash(f'{field}: {error}', 'danger')
    
    print(f"\nRendering booking form with {len(form.riders)} rider forms")
    print(f"{'='*60}\n")
    
    return render_template('booking.html', form=form, ride=ride, max_riders=max_riders)

@app.route('/booking-success/<reference>')
@login_required
def booking_success(reference):
    """Show booking success page - requires login"""
    print(f"\n{'='*60}")
    print(f"BOOKING SUCCESS ROUTE HIT - Reference: {reference}")
    print(f"Current user: {current_user.username} (ID: {current_user.id})")
    print(f"Is admin: {current_user.is_admin}")
    
    try:
        # Step 1: Try to find the booking
        print(f"Step 1: Looking for booking with reference: {reference}")
        booking = Booking.query.filter_by(booking_reference=reference).first()
        
        if not booking:
            print(f"✗ Booking not found with reference: {reference}")
            # Try with 404 to see if that's the issue
            booking = Booking.query.filter_by(booking_reference=reference).first_or_404()
        
        print(f"✓ Booking found: ID={booking.id}, User ID={booking.user_id}")
        
        # Step 2: Check permissions
        print(f"Step 2: Checking permissions")
        if not current_user.is_admin and booking.user_id != current_user.id:
            print(f"✗ Permission denied - User {current_user.id} trying to access booking {booking.id}")
            print(f"  Booking belongs to user: {booking.user_id}")
            abort(403)
        print(f"✓ Permission granted")
        
        # Step 3: Check if ride exists
        print(f"Step 3: Checking ride relationship")
        if not booking.ride:
            print(f"✗ No ride associated with this booking!")
            flash('Booking has no associated ride.', 'danger')
            return redirect(url_for('customer_dashboard'))
        print(f"✓ Ride found: {booking.ride.title}")
        
        # Step 4: Check if riders exist
        print(f"Step 4: Checking riders")
        rider_count = len(booking.riders)
        print(f"✓ Found {rider_count} riders")
        
        print(f"\n{'='*60}\n")
        
        return render_template('booking_success.html', booking=booking)
        
    except Exception as e:
        print(f"✗ Error in booking_success: {str(e)}")
        import traceback
        traceback.print_exc()
        flash(f'An error occurred while loading your booking: {str(e)}', 'danger')
        return redirect(url_for('customer_dashboard'))
    
@app.route('/waiver/<reference>/<int:rider_id>', methods=['GET', 'POST'])
@login_required
def sign_waiver(reference, rider_id):
    """Sign waiver for a specific rider - requires login"""
    print(f"\n{'='*60}")
    print(f"SIGN WAIVER ROUTE HIT - Reference: {reference}, Rider ID: {rider_id}")
    print(f"Current user: {current_user.username} (ID: {current_user.id})")
    
    try:
        booking = Booking.query.filter_by(booking_reference=reference).first_or_404()
        
        # Check if booking belongs to current user or admin
        if not current_user.is_admin and booking.user_id != current_user.id:
            print(f"✗ Permission denied")
            abort(403)
        
        rider = Rider.query.filter_by(id=rider_id, booking_id=booking.id).first_or_404()
        print(f"✓ Found rider: {rider.name}")
        
        # Check if booking is cancelled
        if booking.status == 'cancelled':
            flash('Cannot sign waiver for a cancelled booking.', 'danger')
            return redirect(url_for('booking_success', reference=reference))
        
        # Check if waiver already signed
        if rider.waiver_signed:
            flash('Waiver already signed for this rider.', 'info')
            return redirect(url_for('booking_success', reference=reference))
        
        if request.method == 'POST':
            # Process waiver signing
            signature = request.form.get('signature')
            full_name = request.form.get('full_name', rider.name)
            
            if not signature:
                flash('Please provide your signature.', 'danger')
            else:
                # Create waiver record
                waiver = Waiver(
                    booking_id=booking.id,
                    rider_id=rider.id,
                    signed_name=full_name,
                    signature_data=signature,
                    ip_address=request.remote_addr,
                    is_minor=(rider.age_group == 'child'),
                    guardian_name=request.form.get('guardian_name') if rider.age_group == 'child' else None,
                    guardian_relationship=request.form.get('guardian_relationship') if rider.age_group == 'child' else None
                )
                db.session.add(waiver)
                
                # Update rider
                rider.waiver_signed = True
                rider.waiver_signed_at = datetime.now()
                
                # Update booking waiver status
                all_signed = all(r.waiver_signed for r in booking.riders)
                if all_signed:
                    booking.waiver_status = 'signed'
                    flash('All waivers have been signed! An admin will review and confirm your booking.', 'success')
                else:
                    remaining = booking.total_riders - sum(1 for r in booking.riders if r.waiver_signed)
                    flash(f'Waiver signed successfully! {remaining} more waiver(s) need to be signed.', 'success')
                
                db.session.commit()
                
                return redirect(url_for('booking_success', reference=reference))
        
        return render_template('sign_waiver.html', booking=booking, rider=rider)
        
    except Exception as e:
        print(f"✗ Error in sign_waiver: {str(e)}")
        import traceback
        traceback.print_exc()
        flash('An error occurred while processing the waiver.', 'danger')
        return redirect(url_for('booking_success', reference=reference))

# ==================== ADMIN ROUTES ====================

@app.route('/admin')
@login_required
def admin_dashboard():
    """Admin dashboard"""
    if not current_user.is_admin:
        abort(403)
    
    # Get statistics
    today = date.today()
    
    total_rides_today = Ride.query.filter_by(date=today).count()
    total_bookings_today = Booking.query.join(Ride).filter(Ride.date == today).count()
    upcoming_rides = Ride.query.filter(Ride.date >= today).order_by(Ride.date).limit(10).all()
    recent_bookings = Booking.query.order_by(Booking.created_at.desc()).limit(10).all()
    
    # Revenue stats
    total_revenue = db.session.query(db.func.sum(Payment.amount)).filter(Payment.status == 'completed').scalar() or 0
    
    # Recent activity
    recent_activity = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(20).all() if hasattr(ActivityLog, 'timestamp') else []
    
    return render_template('admin_dashboard.html',
                         total_rides_today=total_rides_today,
                         total_bookings_today=total_bookings_today,
                         upcoming_rides=upcoming_rides,
                         recent_bookings=recent_bookings,
                         total_revenue=total_revenue,
                         recent_activity=recent_activity)

@app.route('/admin/rides')
@login_required
def manage_rides():
    """Manage rides"""
    if not current_user.is_admin:
        abort(403)
    
    rides = Ride.query.order_by(Ride.date.desc()).all()
    return render_template('manage_rides.html', rides=rides)

@app.route('/admin/rides/add', methods=['GET', 'POST'])
@login_required
def add_ride():
    """Add new ride"""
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
        
        if hasattr(current_user, 'log_activity'):
            current_user.log_activity('add_ride', f'Added ride: {ride.title} on {ride.date}')
        flash('Ride added successfully!', 'success')
        return redirect(url_for('manage_rides'))
    
    return render_template('ride_form.html', form=form, mode='add')

@app.route('/admin/rides/edit/<int:ride_id>', methods=['GET', 'POST'])
@login_required
def edit_ride(ride_id):
    """Edit ride"""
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
        
        if hasattr(current_user, 'log_activity'):
            current_user.log_activity('edit_ride', f'Edited ride: {ride.title} on {ride.date}')
        flash('Ride updated successfully!', 'success')
        return redirect(url_for('manage_rides'))
    
    return render_template('ride_form.html', form=form, ride=ride, mode='edit')

@app.route('/admin/rides/delete/<int:ride_id>', methods=['POST'])
@login_required
def delete_ride(ride_id):
    """Delete ride"""
    if not current_user.is_admin:
        abort(403)
    
    ride = Ride.query.get_or_404(ride_id)
    
    # Check if there are bookings
    if ride.bookings:
        flash('Cannot delete ride with existing bookings. Cancel the ride instead.', 'danger')
        return redirect(url_for('manage_rides'))
    
    db.session.delete(ride)
    db.session.commit()
    
    if hasattr(current_user, 'log_activity'):
        current_user.log_activity('delete_ride', f'Deleted ride: {ride.title} on {ride.date}')
    flash('Ride deleted successfully!', 'success')
    return redirect(url_for('manage_rides'))

@app.route('/admin/rides/toggle/<int:ride_id>', methods=['POST'])
@login_required
def toggle_ride_status(ride_id):
    """Toggle ride active status"""
    if not current_user.is_admin:
        abort(403)
    
    ride = Ride.query.get_or_404(ride_id)
    ride.is_active = not ride.is_active
    db.session.commit()
    
    status = 'activated' if ride.is_active else 'deactivated'
    if hasattr(current_user, 'log_activity'):
        current_user.log_activity('toggle_ride', f'{status} ride: {ride.title}')
    flash(f'Ride {status} successfully!', 'success')
    return redirect(url_for('manage_rides'))

@app.route('/admin/rides/<int:ride_id>/status', methods=['GET', 'POST'])
@login_required
def update_ride_status(ride_id):
    """Update ride status (confirm/cancel/complete)"""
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
                # Notify all customers about cancellation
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
    """View all bookings"""
    if not current_user.is_admin:
        abort(403)
    
    form = SearchBookingsForm(request.args)
    query = Booking.query.join(Ride)
    
    # Apply filters
    if form.search_term.data:
        search = f"%{form.search_term.data}%"
        query = query.filter(
            or_(
                Booking.customer_name.ilike(search),
                Booking.customer_email.ilike(search),
                Booking.booking_reference.ilike(search)
            )
        )
    
    if form.date_from.data:
        query = query.filter(Ride.date >= form.date_from.data)
    
    if form.date_to.data:
        query = query.filter(Ride.date <= form.date_to.data)
    
    if form.status.data:
        query = query.filter(Booking.status == form.status.data)
    
    bookings = query.order_by(Booking.created_at.desc()).all()
    
    return render_template('view_bookings.html', bookings=bookings, form=form)

@app.route('/admin/booking/<int:booking_id>')
@login_required
def booking_detail(booking_id):
    """View booking details"""
    if not current_user.is_admin:
        abort(403)
    
    booking = Booking.query.get_or_404(booking_id)
    
    # Add debug prints
    print(f"Looking for template: booking_detail.html")
    import os
    template_path = os.path.join('templates', 'booking_detail.html')
    if os.path.exists(template_path):
        print(f"✓ Template found at: {template_path}")
    else:
        print(f"✗ Template NOT found at: {template_path}")
        print(f"Current directory: {os.getcwd()}")
        print(f"Files in templates: {os.listdir('templates') if os.path.exists('templates') else 'templates folder not found'}")
    
    return render_template('booking_detail.html', booking=booking)

@app.route('/admin/booking/<int:booking_id>/cancel', methods=['POST'])
@login_required
def cancel_booking(booking_id):
    """Cancel a booking"""
    if not current_user.is_admin:
        abort(403)
    
    booking = Booking.query.get_or_404(booking_id)
    
    if booking.status == 'cancelled':
        flash('Booking is already cancelled.', 'warning')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    
    # Update booking
    old_status = booking.status
    booking.status = 'cancelled'
    booking.cancelled_at = datetime.now()
    
    # Update ride count
    booking.ride.current_bookings -= booking.total_riders
    
    # Check if cancellation fee should be charged
    cancellation_hours = int(RanchSetting.get('cancellation_hours', '24'))
    ride_datetime = datetime.combine(booking.ride.date, booking.ride.time)
    hours_until_ride = (ride_datetime - datetime.now()).total_seconds() / 3600
    
    if hours_until_ride < cancellation_hours:
        booking.cancellation_fee_charged = True
        
        # Record the fee
        payment = Payment(
            booking_id=booking.id,
            payment_type='cancellation_fee',
            amount=float(RanchSetting.get('cancellation_fee', '50.00')),
            status='completed',
            notes='Cancellation fee charged (late cancellation)'
        )
        db.session.add(payment)
    
    db.session.commit()
    
    if hasattr(current_user, 'log_activity'):
        current_user.log_activity('cancel_booking', f'Cancelled booking: {booking.booking_reference}')
    
    # Send cancellation email
    try:
        send_cancellation_email(booking)
        flash(f'Booking cancelled successfully. Customer has been notified.', 'success')
    except Exception as e:
        app.logger.error(f"Cancellation email failed: {e}")
        flash(f'Booking cancelled successfully. However, email notification failed.', 'warning')
    
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/booking/<int:booking_id>/refund', methods=['POST'])
@login_required
def refund_booking(booking_id):
    """Process refund for a booking"""
    if not current_user.is_admin:
        abort(403)
    
    booking = Booking.query.get_or_404(booking_id)
    
    # Process refund through Square
    try:
        for payment in booking.payments:
            if payment.status == 'completed' and payment.square_payment_id:
                square_client.refund_payment(payment.square_payment_id)
                payment.status = 'refunded'
                payment.refunded_at = datetime.now()
        
        db.session.commit()
        if hasattr(current_user, 'log_activity'):
            current_user.log_activity('refund_booking', f'Refunded booking: {booking.booking_reference}')
        flash('Refund processed successfully.', 'success')
    except Exception as e:
        flash(f'Refund failed: {str(e)}', 'danger')
    
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/booking/<int:booking_id>/status', methods=['GET', 'POST'])
@login_required
def update_booking_status(booking_id):
    """Update individual booking status"""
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
                    # Create payment record for cancellation fee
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
                booking.status = 'no-show'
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
            flash(f'Booking status updated from {old_status} to {new_status}', 'success')
            return redirect(url_for('ride_detail', ride_id=booking.ride_id))
    
    return render_template('update_booking_status.html', booking=booking)

@app.route('/admin/booking/<int:booking_id>/update-card', methods=['POST'])
@login_required
def update_card_status(booking_id):
    """Manually update card on file status"""
    if not current_user.is_admin:
        abort(403)
    
    booking = Booking.query.get_or_404(booking_id)
    
    # Update card status
    was_checked = 'card_on_file' in request.form
    booking.card_on_file_manual = was_checked
    booking.card_on_file_notes = request.form.get('card_notes', '')
    
    if was_checked:
        booking.card_setup_date = datetime.now()
        booking.payment_status = 'completed'
        flash(f'Card marked as on file. Customer can now be confirmed.', 'success')
    else:
        booking.card_setup_date = None
        # Only set back to pending if no other payments
        if not booking.payments or all(p.status != 'completed' for p in booking.payments):
            booking.payment_status = 'pending'
        flash(f'Card status updated.', 'info')
    
    db.session.commit()
    
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/booking/<int:booking_id>/confirm', methods=['POST'])
@login_required
def confirm_booking(booking_id):
    """Confirm a pending booking after all requirements are met"""
    if not current_user.is_admin:
        abort(403)
    
    booking = Booking.query.get_or_404(booking_id)
    
    if booking.status != 'pending':
        flash(f'Booking is already {booking.status}.', 'warning')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    
    # Check if all requirements are met
    all_waivers_signed = all(r.waiver_signed for r in booking.riders)
    payment_completed = booking.payment_status == 'completed'
    
    if not all_waivers_signed:
        flash('Cannot confirm booking: Not all waivers are signed.', 'danger')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    
    if not payment_completed:
        flash('Cannot confirm booking: Card on file not set up.', 'danger')
        return redirect(url_for('booking_detail', booking_id=booking_id))
    
    # Update booking status
    old_status = booking.status
    booking.status = 'confirmed'
    booking.confirmed_at = datetime.now()
    
    db.session.commit()
    
    # Send confirmation email
    try:
        # You'll need to create this email function or reuse existing one
        send_confirmation_email(booking, None)
        flash(f'Booking confirmed successfully. Customer has been notified.', 'success')
    except Exception as e:
        app.logger.error(f"Confirmation email failed: {e}")
        flash(f'Booking confirmed successfully. However, email notification failed.', 'warning')
    
    if hasattr(current_user, 'log_activity'):
        current_user.log_activity('confirm_booking', f'Confirmed booking: {booking.booking_reference}')
    
    return redirect(url_for('booking_detail', booking_id=booking_id))

@app.route('/admin/settings', methods=['GET', 'POST'])
@login_required
def ranch_settings():
    """Manage ranch settings"""
    if not current_user.is_admin:
        abort(403)
    
    form = RanchSettingsForm()
    
    if form.validate_on_submit():
        # Save settings
        RanchSetting.set('ranch_name', form.ranch_name.data)
        RanchSetting.set('ranch_phone', form.ranch_phone.data)
        RanchSetting.set('ranch_email', form.ranch_email.data)
        RanchSetting.set('ranch_address', form.ranch_address.data)
        RanchSetting.set('cancellation_fee', str(form.cancellation_fee.data))
        RanchSetting.set('cancellation_hours', str(form.cancellation_hours.data))
        RanchSetting.set('max_riders_per_booking', str(form.max_riders_per_booking.data))
        
        if hasattr(current_user, 'log_activity'):
            current_user.log_activity('update_settings', 'Updated ranch settings')
        flash('Settings updated successfully!', 'success')
        return redirect(url_for('ranch_settings'))
    else:
        # Load current settings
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
    """View reports"""
    if not current_user.is_admin:
        abort(403)
    
    # Get date range from query params
    start_date = request.args.get('start', (date.today() - timedelta(days=30)).isoformat())
    end_date = request.args.get('end', date.today().isoformat())
    
    try:
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
    except:
        start = date.today() - timedelta(days=30)
        end = date.today()
    
    # Booking statistics
    total_bookings = Booking.query.join(Ride).filter(
        Ride.date >= start,
        Ride.date <= end
    ).count()
    
    completed_bookings = Booking.query.join(Ride).filter(
        Ride.date >= start,
        Ride.date <= end,
        Booking.status == 'completed'
    ).count()
    
    cancelled_bookings = Booking.query.join(Ride).filter(
        Ride.date >= start,
        Ride.date <= end,
        Booking.status == 'cancelled'
    ).count()
    
    # Revenue statistics
    total_revenue = db.session.query(db.func.sum(Payment.amount)).filter(
        Payment.status == 'completed',
        Payment.created_at >= datetime.combine(start, time.min),
        Payment.created_at <= datetime.combine(end, time.max)
    ).scalar() or 0
    
    # Daily breakdown
    daily_stats = db.session.query(
        Ride.date,
        db.func.count(Booking.id).label('bookings'),
        db.func.sum(Booking.total_riders).label('riders')
    ).join(Booking).filter(
        Ride.date >= start,
        Ride.date <= end
    ).group_by(Ride.date).order_by(Ride.date).all()
    
    return render_template('reports.html',
                         start=start,
                         end=end,
                         total_bookings=total_bookings,
                         completed_bookings=completed_bookings,
                         cancelled_bookings=cancelled_bookings,
                         total_revenue=total_revenue,
                         daily_stats=daily_stats)

@app.route('/admin/ride/<int:ride_id>')
@login_required
def ride_detail(ride_id):
    """View ride details with all bookings"""
    if not current_user.is_admin:
        abort(403)
    
    ride = Ride.query.get_or_404(ride_id)
    bookings = Booking.query.filter_by(ride_id=ride_id).order_by(Booking.created_at).all()
    
    # Group bookings by status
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
    """Test route to verify server is working"""
    return "Server is working!"

@app.route('/test-login')
def test_login():
    """Test route to check login status"""
    if current_user.is_authenticated:
        return f"Logged in as: {current_user.username}, Admin: {current_user.is_admin}, Name: {current_user.full_name}"
    return "Not logged in"

@app.route('/debug-session')
def debug_session():
    """Debug route to check session"""
    if current_user.is_authenticated:
        return f"Logged in as: {current_user.username}, Is admin: {current_user.is_admin}"
    return "Not logged in"

# ==================== DATABASE INITIALIZATION ====================

@app.cli.command("init-db")
def init_db_command():
    """Initialize the database."""
    with app.app_context():
        db.create_all()
        
        # Create admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@ranch.com',
                first_name='Admin',
                last_name='User',
                phone='(555) 123-4567',
                is_admin=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            # Create default settings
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

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("✅ Database tables created/verified.")
    app.run(debug=True)