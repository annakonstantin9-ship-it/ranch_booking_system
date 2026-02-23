# repair_corrupted_data.py
# create file: repair_corrupted_data.py
from app import app, db
from sqlalchemy import text
from datetime import datetime

with app.app_context():
    print("🔧 Repairing corrupted database records...")
    
    # Fix bookings with NULL or invalid dates
    tables = [
        ('bookings', ['created_at', 'updated_at', 'confirmed_at', 'cancelled_at', 'completed_at', 'card_setup_date']),
        ('users', ['created_at', 'last_login', 'date_of_birth']),
        ('rides', ['created_at', 'updated_at']),
        ('riders', ['date_of_birth', 'waiver_signed_at']),
    ]
    
    for table, columns in tables:
        print(f"\nChecking {table}...")
        for column in columns:
            # Set empty strings to NULL
            result = db.session.execute(
                text(f"UPDATE {table} SET {column} = NULL WHERE {column} = ''")
            )
            if result.rowcount > 0:
                print(f"  Fixed {result.rowcount} empty {column} values")
    
    db.session.commit()
    print("\n✅ Database repair complete!")

# create file: repair_corrupted_dates.py
from app import app, db
from sqlalchemy import text
from datetime import datetime

with app.app_context():
    print("🔧 Repairing corrupted date fields...")
    
    # Get all bookings
    bookings = db.session.execute(
        text("SELECT id, created_at, updated_at FROM bookings")
    ).fetchall()
    
    fixed_count = 0
    for booking in bookings:
        booking_id, created_at, updated_at = booking
        
        # Check if dates are corrupted
        needs_fix = False
        
        # Try to parse created_at
        if created_at:
            try:
                if isinstance(created_at, str):
                    datetime.fromisoformat(created_at.replace('Z', '+00:00'))
            except:
                needs_fix = True
                print(f"Booking {booking_id} has corrupted created_at: {created_at}")
        
        # Try to parse updated_at
        if updated_at:
            try:
                if isinstance(updated_at, str):
                    datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
            except:
                needs_fix = True
                print(f"Booking {booking_id} has corrupted updated_at: {updated_at}")
        
        if needs_fix:
            # Set dates to current time
            db.session.execute(
                text("""
                    UPDATE bookings 
                    SET created_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                """),
                {"id": booking_id}
            )
            fixed_count += 1
            print(f"✅ Fixed booking {booking_id}")
    
    db.session.commit()
    print(f"\n🎉 Fixed {fixed_count} corrupted bookings!")