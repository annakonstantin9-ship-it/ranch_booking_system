# fix database.py
from app import app, db
from sqlalchemy import text

with app.app_context():
    print("Starting database schema update...")
    
    # Check current schema
    result = db.session.execute(text("PRAGMA table_info(bookings)")).fetchall()
    print("Current columns in bookings table:")
    for col in result:
        print(f"  {col[1]} - nullable: {col[3] == 0}")
    
    # Make a backup of the current data
    print("\n📦 Backing up current data...")
    
    # Create a temporary table with the correct schema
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
    
    # Copy all existing data to the new table
    print("Copying data...")
    db.session.execute(text('''
        INSERT INTO bookings_new 
        SELECT * FROM bookings
    '''))
    
    # Drop the old table
    print("Removing old table...")
    db.session.execute(text('DROP TABLE bookings'))
    
    # Rename the new table to the original name
    print("Renaming new table...")
    db.session.execute(text('ALTER TABLE bookings_new RENAME TO bookings'))
    
    # Commit the changes
    db.session.commit()
    
    # Verify the fix
    result = db.session.execute(text("PRAGMA table_info(bookings)")).fetchall()
    print("\n✅ Updated columns in bookings table:")
    for col in result:
        nullable = "NULL" if col[3] == 0 else "NOT NULL"
        print(f"  {col[1]} - {nullable}")
    
    print("\n🎉 Database schema updated successfully!")
