# update_database.py
from app import app, db
from sqlalchemy import text

with app.app_context():
    print("📦 Updating database schema to match new models...")
    
    # Check if the waivers table exists
    result = db.session.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='waivers'")).fetchone()
    
    if result:
        print("✅ waivers table exists, checking columns...")
        
        # Check if new columns exist
        columns = db.session.execute(text("PRAGMA table_info(waivers)")).fetchall()
        column_names = [col[1] for col in columns]
        
        # Add missing columns from the new Waiver model
        new_columns = [
            'has_conditions', 'conditions_description', 'rider_name', 'rider_age', 
            'rider_dob', 'rider_height', 'rider_weight', 'rider_phone', 'rider_email',
            'marketing_emails', 'helmet_acknowledged', 'additional_minors',
            'parent_signature', 'parent_signature_date'
        ]
        
        for col in new_columns:
            if col not in column_names:
                print(f"  Adding column: {col}")
                if col in ['rider_dob', 'parent_signature_date']:
                    db.session.execute(text(f"ALTER TABLE waivers ADD COLUMN {col} DATE"))
                elif col in ['rider_age']:
                    db.session.execute(text(f"ALTER TABLE waivers ADD COLUMN {col} INTEGER"))
                elif col in ['helmet_acknowledged']:
                    db.session.execute(text(f"ALTER TABLE waivers ADD COLUMN {col} BOOLEAN DEFAULT 0"))
                elif col in ['additional_minors']:
                    db.session.execute(text(f"ALTER TABLE waivers ADD COLUMN {col} JSON"))
                else:
                    db.session.execute(text(f"ALTER TABLE waivers ADD COLUMN {col} TEXT"))
        
        db.session.commit()
        print("✅ Schema update complete!")
    else:
        print("⚠️ waivers table doesn't exist, will be created when app runs")
    
    print("\n📋 Current waivers table columns:")
    columns = db.session.execute(text("PRAGMA table_info(waivers)")).fetchall()
    for col in columns:
        print(f"  {col[1]} - {col[2]}")

