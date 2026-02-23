# fix_dates.py
from app import app, db
from sqlalchemy import text
from datetime import datetime

with app.app_context():
    print("Checking for invalid date values...")
    
    # Check bookings table for NULL dates in datetime columns
    tables_to_check = [
        ('bookings', ['created_at', 'updated_at', 'confirmed_at', 'cancelled_at', 'completed_at', 'card_setup_date']),
        ('users', ['created_at', 'last_login', 'date_of_birth']),
        ('rides', ['created_at', 'updated_at']),
        ('riders', ['date_of_birth', 'waiver_signed_at']),
        ('payments', ['created_at', 'completed_at', 'refunded_at']),
        ('activity_logs', ['timestamp'])
    ]
    
    for table_name, columns in tables_to_check:
        print(f"\n📋 Checking {table_name} table...")
        for column in columns:
            # Check for NULL values in datetime columns
            result = db.session.execute(
                text(f"SELECT COUNT(*) FROM {table_name} WHERE {column} IS NULL")
            ).scalar()
            if result > 0:
                print(f"  - {column}: {result} NULL values (these are fine)")
            
            # Check for empty string values in datetime columns
            if table_name != 'users' or column != 'date_of_birth':  # Skip date_of_birth as it can be empty string
                result = db.session.execute(
                    text(f"SELECT COUNT(*) FROM {table_name} WHERE {column} = ''")
                ).scalar()
                if result > 0:
                    print(f"  - {column}: {result} empty string values - FIXING...")
                    db.session.execute(
                        text(f"UPDATE {table_name} SET {column} = NULL WHERE {column} = ''")
                    )
            
            # Check for invalid date formats
            if table_name == 'bookings' and column in ['created_at', 'updated_at']:
                # These should never be NULL
                result = db.session.execute(
                    text(f"SELECT COUNT(*) FROM {table_name} WHERE {column} IS NULL")
                ).scalar()
                if result > 0:
                    print(f"  - {column}: {result} NULL values - setting to current timestamp...")
                    db.session.execute(
                        text(f"UPDATE {table_name} SET {column} = CURRENT_TIMESTAMP WHERE {column} IS NULL")
                    )
    
    db.session.commit()
    print("\n✅ Database cleanup complete!")