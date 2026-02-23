from app import app, db
from sqlalchemy import text

with app.app_context():
    print("🔧 Adding max_riders_per_ride column to guides table...")
    
    # Check if column exists first
    result = db.session.execute(text("PRAGMA table_info(guides)")).fetchall()
    columns = [col[1] for col in result]
    
    if 'max_riders_per_ride' not in columns:
        # Add the new column
        db.session.execute(text('''
            ALTER TABLE guides ADD COLUMN max_riders_per_ride INTEGER DEFAULT 8
        '''))
        print("✅ Column added successfully!")
    else:
        print("✅ Column already exists!")
    
    # Show updated columns
    result = db.session.execute(text("PRAGMA table_info(guides)")).fetchall()
    print("\n📋 Current columns in guides table:")
    for col in result:
        print(f"  {col[1]} - {col[2]}")
    
    db.session.commit()