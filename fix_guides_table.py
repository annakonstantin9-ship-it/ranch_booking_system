from app import app, db
from sqlalchemy import text

with app.app_context():
    print("🔧 Fixing guides table...")
    
    # Create a new table with the correct schema
    print("Creating new table...")
    db.session.execute(text('''
        CREATE TABLE guides_new (
            id INTEGER NOT NULL, 
            name VARCHAR(100) NOT NULL, 
            max_riders_per_ride INTEGER DEFAULT 8,
            is_active BOOLEAN DEFAULT 1,
            notes TEXT,
            created_at DATETIME,
            PRIMARY KEY (id)
        )
    '''))
    
    # Copy data from old table
    print("Copying existing data...")
    db.session.execute(text('''
        INSERT INTO guides_new (id, name, is_active, notes, created_at)
        SELECT id, name, is_active, notes, created_at FROM guides
    '''))
    
    # Drop the old table
    print("Dropping old table...")
    db.session.execute(text('DROP TABLE guides'))
    
    # Rename the new table
    print("Renaming new table...")
    db.session.execute(text('ALTER TABLE guides_new RENAME TO guides'))
    
    db.session.commit()
    print("✅ Guides table fixed successfully!")
    
    # Verify the new structure
    result = db.session.execute(text("PRAGMA table_info(guides)")).fetchall()
    print("\n📋 New columns in guides table:")
    for col in result:
        print(f"  {col[1]} - {col[2]}")