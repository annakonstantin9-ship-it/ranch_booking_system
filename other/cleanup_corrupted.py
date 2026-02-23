# cleanup_corrupted.py
from app import app, db
from sqlalchemy import text

with app.app_context():
    print("🧹 Cleaning up corrupted bookings...")
    
    # Delete riders first (due to foreign key)
    result = db.session.execute(text("DELETE FROM riders WHERE booking_id IN (1,2,3,4)"))
    print(f"Deleted {result.rowcount} riders")
    
    # Delete the corrupted bookings
    result = db.session.execute(text("DELETE FROM bookings WHERE id IN (1,2,3,4)"))
    print(f"Deleted {result.rowcount} bookings")
    
    db.session.commit()
    print("✅ Cleanup complete!")
