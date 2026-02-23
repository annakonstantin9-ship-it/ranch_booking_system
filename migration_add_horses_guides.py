# migration_add_horses_guides.py
"""
migration_add_horses_guides.py
----------------------------------
Run this ONCE to add the new tables to your existing database.

Usage:
    python migration_add_horses_guides.py
"""

from app import app, db
from models import TimeSlot, Horse, HorseSchedule, HorseAssignment, Guide, GuideSchedule, GuideAssignment
from datetime import time

with app.app_context():
    # Create all new tables (won't touch existing ones)
    db.create_all()
    print("✅ New tables created.")

    # Seed default time slots if none exist
    if TimeSlot.query.count() == 0:
        default_slots = [
            TimeSlot(label="Morning Ride",   start_time=time(9, 0),  duration=1.5, sort_order=1, is_active=True),
            TimeSlot(label="Mid-Morning",    start_time=time(11, 0), duration=1.5, sort_order=2, is_active=True),
            TimeSlot(label="Afternoon Ride", start_time=time(14, 0), duration=1.5, sort_order=3, is_active=True),
            TimeSlot(label="Late Afternoon", start_time=time(16, 0), duration=1.0, sort_order=4, is_active=True),
        ]
        db.session.add_all(default_slots)
        db.session.commit()
        print("✅ Default time slots seeded.")
    else:
        print("ℹ️  Time slots already exist, skipping seed.")

    print("\nAll done! New tables:")
    print("  • time_slots")
    print("  • horses")
    print("  • horse_schedules")
    print("  • horse_assignments")
    print("  • guides")
    print("  • guide_schedules")
    print("  • guide_assignments")