import mysql.connector
from db_config import DB_HOST, DB_USER, DB_PASSWORD, DB_NAME
from database_setup import setup_database

def reset_db():
    try:
        conn = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD)
        cursor = conn.cursor()
        print(f"Dropping database {DB_NAME}...")
        cursor.execute(f"DROP DATABASE IF EXISTS {DB_NAME}")
        conn.commit()
        cursor.close()
        conn.close()
        
        # Now run setup database again
        print("Recreating database...")
        setup_database()
    except Exception as e:
        print(f"Error resetting database: {e}")

if __name__ == "__main__":
    reset_db()
