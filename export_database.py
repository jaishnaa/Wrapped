import csv
from db_config import get_db_connection

def export_to_csv():
    conn = get_db_connection()
    if not conn:
        print("Could not connect to database.")
        return

    cursor = conn.cursor(dictionary=True)
    
    # Query to get a complete overview of the music history
    query = """
        SELECT 
            u.name as User, 
            s.title as Song_Title, 
            a.name as Artist, 
            h.play_count as Plays,
            h.last_listened as Last_Played,
            s.spotify_url as Link
        FROM listening_history h
        JOIN users u ON h.user_id = u.user_id
        JOIN songs s ON h.song_id = s.song_id
        JOIN artists a ON s.artist_id = a.artist_id
        ORDER BY u.name, h.play_count DESC
    """
    
    try:
        cursor.execute(query)
        rows = cursor.fetchall()
        
        filename = "spotify_wrapped_export.csv"
        
        if not rows:
            print("No data found in history to export.")
            return

        keys = rows[0].keys()
        
        with open(filename, 'w', newline='', encoding='utf-8') as output_file:
            dict_writer = csv.DictWriter(output_file, fieldnames=keys)
            dict_writer.writeheader()
            dict_writer.writerows(rows)
            
        print(f"Successfully exported {len(rows)} records to {filename}!")
        print("You can now open this file in Excel.")
        
    except Exception as e:
        print(f"Export Error: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    export_to_csv()
