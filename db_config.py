# We keep the database configuration here so you only have to change your password in one place!
DB_HOST = "localhost"
DB_USER = "root"

# IMPORTANT: Change this to your actual MySQL root password if you have one.
# If you use XAMPP, the password is usually an empty string ""
DB_PASSWORD = "12345678"

DB_NAME = "digital_music_store"

def get_db_connection(use_database=True):
    import mysql.connector
    try:
        config = {
            "host": DB_HOST,
            "user": DB_USER,
            "password": DB_PASSWORD,
        }
        if use_database:
            config["database"] = DB_NAME
            
        return mysql.connector.connect(**config)
    except Exception as e:
        print(f"Error connecting to MySQL: {e}")
        print("Please check your DB_PASSWORD in db_config.py and ensure MySQL is running.")
        return None
