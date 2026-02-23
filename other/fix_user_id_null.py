# fix_user_id_null.py
from app import app, db
from sqlalchemy import text

with app.app_context():
    print("🔧 Fixing user_id constraint in bookings table...")
    
    # Check current schema
    result = db.session.execute(text("PRAGMA table_info(bookings)")).fetchall()
    print("\n📋 Current columns in bookings table:")
    user_id_nullable = None
    for col in result:
        nullable = "NULL" if col[3] == 0 else "NOT NULL"
        print(f"  {col[1]} - {nullable}")
        if col[1] == 'user_id':
            user_id_nullable = (col[3] == 0)  # True if nullable
    
    if user_id_nullable is False:
        print("\n⚠️ user_id is currently NOT NULL. Fixing...")
        
        # Create a new table with correct schema
        db.session.execute(text('''
            CREATE TABLE bookings_new (
                id INTEGER NOT NULL, 
                ride_id INTEGER NOT NULL, 
                user_id INTEGER,  -- This is now nullable!
                booking_reference VARCHAR(20) NOT NULL UNIQUE, 
                customer_name VARCHAR(100) NOT NULL, 
                customer_email VARCHAR(120) NOT NULL, 
                customer_phone VARCHAR(20), 
                total_riders INTEGER NOT NULL, 
                special_requests TEXT, 
                status VARCHAR(20), 
                admin_notes TEXT, 
                waiver_status VARCHAR(20), 
                payment_status VARCHAR(20), 
                square_payment_id VARCHAR(100), 
                square_card_id VARCHAR(100), 
                card_on_file_manual BOOLEAN, 
                card_on_file_notes TEXT, 
                card_setup_date TIMESTAMP, 
                created_at TIMESTAMP, 
                updated_at TIMESTAMP, 
                confirmed_at TIMESTAMP, 
                cancelled_at TIMESTAMP, 
                completed_at TIMESTAMP, 
                cancellation_fee_charged BOOLEAN, 
                PRIMARY KEY (id), 
                FOREIGN KEY(ride_id) REFERENCES rides (id),
                FOREIGN KEY(user_id) REFERENCES users (id)
            )
        '''))
        
        # Copy all data
        print("📦 Copying data to new table...")
        db.session.execute(text('''
            INSERT INTO bookings_new 
            SELECT * FROM bookings
        '''))
        
        # Drop old table
        print("🗑️ Dropping old table...")
        db.session.execute(text('DROP TABLE bookings'))
        
        # Rename new table
        print("✏️ Renaming new table...")
        db.session.execute(text('ALTER TABLE bookings_new RENAME TO bookings'))
        
        db.session.commit()
        print("✅ Schema updated successfully!")
    else:
        print("✅ user_id is already nullable. No fix needed.")
    
    # Verify the fix
    result = db.session.execute(text("PRAGMA table_info(bookings)")).fetchall()
    print("\n📋 Updated columns in bookings table:")
    for col in result:
        nullable = "NULL" if col[3] == 0 else "NOT NULL"
        print(f"  {col[1]} - {nullable}")
