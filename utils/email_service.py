# email_service
from flask_mail import Mail, Message
from flask import current_app, render_template
from threading import Thread
import os

mail = Mail()

def send_async_email(app, msg):
    """Send email asynchronously"""
    with app.app_context():
        try:
            mail.send(msg)
        except Exception as e:
            app.logger.error(f"Failed to send email: {e}")

def send_email(subject, recipients, text_body, html_body=None, sender=None):
    """Send email synchronously or asynchronously"""
    msg = Message(
        subject=subject,
        recipients=recipients if isinstance(recipients, list) else [recipients],
        sender=sender or current_app.config['MAIL_DEFAULT_SENDER'],
        body=text_body,
        html=html_body
    )
    
    if current_app.debug:
        # Send synchronously in debug mode
        mail.send(msg)
    else:
        # Send asynchronously in production
        Thread(target=send_async_email, args=(current_app._get_current_object(), msg)).start()

def send_confirmation_email(booking, payment_link):
    """Send booking confirmation email"""
    subject = f"Booking Confirmation - {booking.booking_reference} - {current_app.config['RANCH_NAME']}"
    
    # Create text body
    text_body = f"""
    Dear {booking.customer_name},
    
    Thank you for booking with {current_app.config['RANCH_NAME']}!
    
    BOOKING DETAILS:
    Reference Number: {booking.booking_reference}
    Date: {booking.ride.date.strftime('%A, %B %d, %Y')}
    Time: {booking.ride.time.strftime('%I:%M %p')}
    Duration: {booking.ride.duration} hours
    Ride: {booking.ride.title}
    Number of Riders: {booking.total_riders}
    
    RIDER INFORMATION:
    """
    
    for i, rider in enumerate(booking.riders, 1):
        text_body += f"""
    Rider {i}: {rider.name}
        - Age: {'Adult (18+)' if rider.age_group == 'adult' else 'Child (Under 18)'}
        - Experience: {rider.experience_level.replace('_', ' ').title()}
        """
    
    text_body += f"""
    
    CANCELLATION POLICY:
    • Cancellations within {current_app.config['CANCELLATION_HOURS']} hours: ${current_app.config['SQUARE_CANCELLATION_FEE']} cancellation fee
    • No-shows: Full ride charge
    • To cancel, please call {current_app.config['RANCH_PHONE']}
    
    NEXT STEPS:
    1. Please click the link below to put a card on file for cancellation fees:
       {payment_link if payment_link else 'Payment link will be sent separately'}
    
    2. Complete the waiver for each rider using the links in the next email.
    
    3. Arrive 15 minutes before your scheduled ride time.
    
    WHAT TO BRING:
    • Closed-toe shoes (boots preferred)
    • Long pants
    • Weather-appropriate clothing
    • Water bottle
    • Signed waiver (electronic copy is fine)
    
    LOCATION:
    {current_app.config['RANCH_ADDRESS']}
    
    CONTACT US:
    Phone: {current_app.config['RANCH_PHONE']}
    Email: {current_app.config['RANCH_EMAIL']}
    
    We look forward to seeing you at the ranch!
    
    Happy Trails,
    The {current_app.config['RANCH_NAME']} Team
    """
    
    # Create HTML body (you can create an HTML template later)
    html_body = None
    
    send_email(subject, booking.customer_email, text_body, html_body)

def send_waiver_email(booking):
    """Send waiver links email"""
    subject = f"Waiver Required for Booking {booking.booking_reference} - {current_app.config['RANCH_NAME']}"
    
    text_body = f"""
    Dear {booking.customer_name},
    
    Please complete the following waivers for your upcoming ride on {booking.ride.date.strftime('%B %d, %Y')}.
    
    WAIVER LINKS:
    """
    
    for rider in booking.riders:
        waiver_url = f"{current_app.config['WAIVER_URL']}/{booking.booking_reference}/{rider.id}"
        text_body += f"""
    {rider.name}: {waiver_url}
        """
    
    text_body += f"""
    
    IMPORTANT:
    • All waivers must be completed before the ride
    • For riders under 18, a parent or guardian must sign
    • You can save and return to the waivers using the links above
    
    If you have any questions, please contact us at {current_app.config['RANCH_PHONE']} or {current_app.config['RANCH_EMAIL']}.
    
    Thank you for choosing {current_app.config['RANCH_NAME']}!
    """
    
    send_email(subject, booking.customer_email, text_body)

def send_reminder_email(booking):
    """Send reminder email 24 hours before ride"""
    subject = f"Reminder: Your Ride Tomorrow - {booking.booking_reference}"
    
    text_body = f"""
    Dear {booking.customer_name},
    
    This is a reminder that your ride is tomorrow!
    
    RIDE DETAILS:
    Date: {booking.ride.date.strftime('%A, %B %d, %Y')}
    Time: {booking.ride.time.strftime('%I:%M %p')}
    Ride: {booking.ride.title}
    
    CHECKLIST:
    ✓ Waivers signed? {'Yes' if booking.waiver_status == 'signed' else 'No - Please sign immediately!'}
    ✓ Card on file? Please ensure this is completed
    
    Please arrive 15 minutes early. We'll see you at the ranch!
    
    {current_app.config['RANCH_NAME']}
    {current_app.config['RANCH_PHONE']}
    """
    
    send_email(subject, booking.customer_email, text_body)

def send_cancellation_email(booking):
    """Send cancellation confirmation"""
    subject = f"Booking Cancelled - {booking.booking_reference}"
    
    text_body = f"""
    Dear {booking.customer_name},
    
    Your booking has been cancelled as requested.
    
    CANCELLED RIDE:
    Date: {booking.ride.date.strftime('%A, %B %d, %Y')}
    Time: {booking.ride.time.strftime('%I:%M %p')}
    Ride: {booking.ride.title}
    
    CANCELLATION FEE: {'$50.00 will be charged' if booking.cancellation_fee_charged else 'No fee charged'}
    
    If you have any questions, please contact us.
    
    We hope to see you at the ranch another time!
    
    {current_app.config['RANCH_NAME']}
    {current_app.config['RANCH_PHONE']}
    """
    
    send_email(subject, booking.customer_email, text_body)

def send_ride_confirmation_email(booking, ride):
    """Send ride confirmation email to customer"""
    subject = f"✅ Ride Confirmed: {ride.title} on {ride.date.strftime('%B %d, %Y')}"
    
    text_body = f"""
    Dear {booking.customer_name},
    
    Good news! Your ride has been confirmed by the ranch.
    
    RIDE DETAILS:
    • Ride: {ride.title}
    • Date: {ride.date.strftime('%A, %B %d, %Y')}
    • Time: {ride.time.strftime('%I:%M %p')}
    • Duration: {ride.duration} hours
    • Number of Riders: {booking.total_riders}
    
    WHAT'S NEXT:
    1. Please complete any pending waivers if you haven't already
    2. Ensure your card is on file for cancellation fees
    3. Arrive 15 minutes before your scheduled time
    
    CONTACT US:
    Phone: {current_app.config.get('RANCH_PHONE', '(555) 123-4567')}
    Email: {current_app.config.get('RANCH_EMAIL', 'info@ranch.com')}
    
    We look forward to seeing you at the ranch!
    
    Happy Trails,
    The Ranch Team
    """
    
    send_email(subject, booking.customer_email, text_body)

def send_ride_cancellation_email(booking, ride):
    """Send ride cancellation email to customer"""
    subject = f"❌ Ride Cancelled: {ride.title} on {ride.date.strftime('%B %d, %Y')}"
    
    text_body = f"""
    Dear {booking.customer_name},
    
    We regret to inform you that the following ride has been cancelled:
    
    CANCELLED RIDE:
    • Ride: {ride.title}
    • Date: {ride.date.strftime('%A, %B %d, %Y')}
    • Time: {ride.time.strftime('%I:%M %p')}
    
    REASON FOR CANCELLATION:
    {ride.cancellation_reason or 'No specific reason provided.'}
    
    WHAT HAPPENS NEXT:
    • No charges will be made for this ride
    • Any holds on your card will be released
    • You can book another ride using our calendar
    
    We apologize for any inconvenience this may cause.
    Please contact us if you have any questions.
    
    CONTACT US:
    Phone: {current_app.config.get('RANCH_PHONE', '(555) 123-4567')}
    Email: {current_app.config.get('RANCH_EMAIL', 'info@ranch.com')}
    
    Thank you for your understanding.
    
    Sincerely,
    The Ranch Team
    """
    
    send_email(subject, booking.customer_email, text_body)

def send_booking_confirmation_email(booking):
    """Send individual booking confirmation"""
    subject = f"✅ Booking Confirmed: {booking.booking_reference}"
    
    text_body = f"""
    Dear {booking.customer_name},
    
    Your booking has been confirmed by the ranch!
    
    BOOKING REFERENCE: {booking.booking_reference}
    
    RIDE DETAILS:
    • Ride: {booking.ride.title}
    • Date: {booking.ride.date.strftime('%A, %B %d, %Y')}
    • Time: {booking.ride.time.strftime('%I:%M %p')}
    • Duration: {booking.ride.duration} hours
    • Number of Riders: {booking.total_riders}
    
    RIDER LIST:
    """
    
    for i, rider in enumerate(booking.riders, 1):
        text_body += f"\n    {i}. {rider.name} ({rider.age_group})"
    
    text_body += f"""
    
    IMPORTANT:
    • All waivers must be signed before the ride
    • Arrive 15 minutes before your scheduled time
    • Wear closed-toe shoes and long pants
    
    We look forward to seeing you!
    
    The Ranch Team
    """
    
    send_email(subject, booking.customer_email, text_body)

def send_booking_cancellation_email(booking):
    """Send individual booking cancellation"""
    subject = f"❌ Booking Cancelled: {booking.booking_reference}"
    
    text_body = f"""
    Dear {booking.customer_name},
    
    Your booking has been cancelled.
    
    BOOKING REFERENCE: {booking.booking_reference}
    RIDE: {booking.ride.title} on {booking.ride.date.strftime('%B %d, %Y')}
    
    CANCELLATION FEE CHARGED: {'Yes' if booking.cancellation_fee_charged else 'No'}
    
    If you have any questions, please contact us.
    
    The Ranch Team
    """
    
    send_email(subject, booking.customer_email, text_body)