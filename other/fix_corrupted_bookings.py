# fix_corrupted_bookings.py
from app import app, db
from sqlalchemy import text
from datetime import datetime

with app.app_context():
    print("🔧 Fixing corrupted bookings...")
    
    # List of problematic booking IDs from your log
    problem_bookings = [1, 2, 3, 4]
    
    for booking_id in problem_bookings:
        print(f"\nFixing booking {booking_id}...")
        
        # Set all date fields to NULL for these bookings
        db.session.execute(
            text("""
                UPDATE bookings 
                SET created_at = NULL,
                    updated_at = NULL,
                    confirmed_at = NULL,
                    cancelled_at = NULL,
                    completed_at = NULL,
                    card_setup_date = NULL
                WHERE id = :id
            """),
            {"id": booking_id}
        )
        
        # Set created_at to current time (since it's required)
        db.session.execute(
            text("""
                UPDATE bookings 
                SET created_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :id AND created_at IS NULL
            """),
            {"id": booking_id}
        )
        
        print(f"  ✅ Fixed booking {booking_id}")
    
    db.session.commit()
    
    # Verify the fix
    print("\n📋 Verifying fixes:")
    result = db.session.execute(
        text("SELECT id, booking_reference, created_at FROM bookings WHERE id IN (1,2,3,4)")
    ).fetchall()
    
    for row in result:
        print(f"  Booking {row[0]}: {row[1]} - created_at: {row[2]}")
    
    print("\n✅ All corrupted bookings fixed!")