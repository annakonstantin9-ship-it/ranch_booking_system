from app import app, db
from sqlalchemy import text

with app.app_context():
    print("⚠️ COMPLETELY RESETTING GUIDES TABLE...")
    
    # Save existing data
    existing = db.session.execute(
        text("SELECT id, name, is_active, notes, created_at FROM guides")
    ).fetchall()
    print(f"Found {len(existing)} existing guides to preserve")
    
    # Drop the table completely
    db.session.execute(text('DROP TABLE IF EXISTS guides'))
    print("✓ Old table dropped")
    
    # Create new table with correct schema
    db.session.execute(text('''
        CREATE TABLE guides (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            max_riders_per_ride INTEGER DEFAULT 8,
            is_active BOOLEAN DEFAULT 1,
            notes TEXT,
            created_at DATETIME
        )
    '''))
    print("✓ New table created with max_riders_per_ride column")
    
    # Restore data
    for guide in existing:
        db.session.execute(
            text("""
                INSERT INTO guides (id, name, is_active, notes, created_at)
                VALUES (:id, :name, :is_active, :notes, :created_at)
            """),
            {
                "id": guide[0],
                "name": guide[1],
                "is_active": guide[2] if len(guide) > 2 else 1,
                "notes": guide[3] if len(guide) > 3 else None,
                "created_at": guide[4] if len(guide) > 4 else None
            }
        )
    print(f"✓ Restored {len(existing)} guides")
    
    db.session.commit()
    print("✅ Guides table reset complete!")
    
    # Verify
    result = db.session.execute(text("PRAGMA table_info(guides)")).fetchall()
    print("\n📋 New table structure:")
    for col in result:
        print(f"  {col[1]} - {col[2]}")