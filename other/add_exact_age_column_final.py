# add_exact_age_column_final.py
from app import app, db
from sqlalchemy import text

with app.app_context():
    print("🔧 Checking riders table schema...")
    
    # Check current columns
    result = db.session.execute(text("PRAGMA table_info(riders)")).fetchall()
    print("\n📋 Current columns in riders table:")
    has_exact_age = False
    for col in result:
        print(f"  {col[1]} - {col[2]}")
        if col[1] == 'exact_age':
            has_exact_age = True
    
    if not has_exact_age:
        print("\n➕ Adding exact_age column to riders table...")
        
        # Add the exact_age column (can be NULL for existing records)
        db.session.execute(text('''
            ALTER TABLE riders ADD COLUMN exact_age INTEGER
        '''))
        
        db.session.commit()
        print("✅ exact_age column added successfully!")
    else:
        print("✅ exact_age column already exists!")
    
    # Verify the fix
    result = db.session.execute(text("PRAGMA table_info(riders)")).fetchall()
    print("\n📋 Updated columns in riders table:")
    for col in result:
        print(f"  {col[1]} - {col[2]}")