import mysql.connector
from db_config import DB_HOST, DB_USER, DB_PASSWORD, DB_NAME

def setup_database():
    try:
        # First, connect to MySQL server without specifying a database
        print("Connecting to MySQL server...")
        conn = mysql.connector.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()

        # Create the database if it doesn't exist
        print(f"Creating database '{DB_NAME}' if it does not exist...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
        
        # Select the newly created database
        cursor.execute(f"USE {DB_NAME}")

        # Define table creation queries
        tables = {
            "users": """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            "artists": """
                CREATE TABLE IF NOT EXISTS artists (
                    artist_id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(150) NOT NULL,
                    genre VARCHAR(100),
                    bio TEXT
                )
            """,
            "songs": """
                CREATE TABLE IF NOT EXISTS songs (
                    song_id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(200) NOT NULL,
                    artist_id INT,
                    duration_seconds INT,
                    release_year INT,
                    spotify_url VARCHAR(500),
                    FOREIGN KEY (artist_id) REFERENCES artists(artist_id) ON DELETE CASCADE
                )
            """,
            "favorite_artists": """
                CREATE TABLE IF NOT EXISTS favorite_artists (
                    user_id INT,
                    artist_id INT,
                    PRIMARY KEY (user_id, artist_id),
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (artist_id) REFERENCES artists(artist_id) ON DELETE CASCADE
                )
            """,
            "favorite_songs": """
                CREATE TABLE IF NOT EXISTS favorite_songs (
                    user_id INT,
                    song_id INT,
                    PRIMARY KEY (user_id, song_id),
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (song_id) REFERENCES songs(song_id) ON DELETE CASCADE
                )
            """,
            "listening_history": """
                CREATE TABLE IF NOT EXISTS listening_history (
                    history_id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    song_id INT,
                    play_count INT DEFAULT 1,
                    last_listened TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (song_id) REFERENCES songs(song_id) ON DELETE CASCADE
                )
            """
        }

        # Execute table creation queries
        for table_name, table_query in tables.items():
            print(f"Creating table '{table_name}'...")
            cursor.execute(table_query)

        # Let's insert some sample data to make testing easier
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            print("Inserting default dummy data...")
            
            # Default user with password 'password123'
            dummy_hash = 'scrypt:32768:8:1$nKVnUBqK2mD9kMnt$081d0dfa02d68ed2a0edbfbbbb82be5fc0e8d0e51cc24ab15eb89e6eb7b9b1686df765d774a383d4e73b2257d0b3a32371b697ef6fedbdba8f52285df64c39dc'
            cursor.execute("INSERT INTO users (name, email, password_hash) VALUES ('Jaishnaa', 'jaishnaa@music.com', %s)", (dummy_hash,))
            user_id = cursor.lastrowid
            
            # Sample Artists
            cursor.execute("INSERT INTO artists (name, genre, bio) VALUES ('The Weeknd', 'Pop/R&B', 'Canadian singer and songwriter.')")
            artist_id_1 = cursor.lastrowid
            
            cursor.execute("INSERT INTO artists (name, genre, bio) VALUES ('Taylor Swift', 'Pop', 'American singer-songwriter.')")
            artist_id_2 = cursor.lastrowid

            # Sample Songs
            cursor.execute(f"INSERT INTO songs (title, artist_id, duration_seconds) VALUES ('Blinding Lights', {artist_id_1}, 200)")
            cursor.execute(f"INSERT INTO songs (title, artist_id, duration_seconds) VALUES ('Starboy', {artist_id_1}, 230)")
            cursor.execute(f"INSERT INTO songs (title, artist_id, duration_seconds) VALUES ('Anti-Hero', {artist_id_2}, 200)")
            cursor.execute(f"INSERT INTO songs (title, artist_id, duration_seconds) VALUES ('Cruel Summer', {artist_id_2}, 178)")

        conn.commit()
        cursor.close()
        conn.close()
        print("Database setup complete successfully!")

    except mysql.connector.Error as err:
        print(f"Error: {err}")
        print("Please check your DB_PASSWORD in db_config.py!")

if __name__ == "__main__":
    setup_database()
