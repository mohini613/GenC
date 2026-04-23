from app import app, db
from sqlalchemy import text

with app.app_context():
    # Check if is_paid exists in user table
    try:
        db.session.execute(text("SELECT is_paid FROM \"user\" LIMIT 1"))
        print("Column is_paid already exists.")
    except Exception:
        db.session.rollback()
        print("Adding is_paid column to user table...")
        try:
            db.session.execute(text("ALTER TABLE \"user\" ADD COLUMN is_paid BOOLEAN DEFAULT FALSE"))
            db.session.commit()
            print("is_paid column added.")
        except Exception as e:
            print(f"Error adding column: {e}")
            db.session.rollback()
    
    # create_all will create the CertificateRecord table if it doesn't exist
    try:
        db.create_all()
        print("Tables created/verified.")
    except Exception as e:
        print(f"Error creating tables: {e}")
