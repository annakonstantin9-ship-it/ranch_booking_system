# add_hour_column.py
from app import app, db
from sqlalchemy import text

with app.app_context():
    print("🔧 Adding max_hours_per_day column to horses table...")
    
    # Add the new column
    db.session.execute(text('''
        ALTER TABLE horses ADD COLUMN max_hours_per_day FLOAT DEFAULT 4.0
    '''))
    
    db.session.commit()
    print("✅ Column added successfully!")
    
    # Verify it worked
    result = db.session.execute(text("PRAGMA table_info(horses)")).fetchall()
    print("\n📋 Updated columns in horses table:")
    for col in result:
        print(f"  {col[1]} - {col[2]}")