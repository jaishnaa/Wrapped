from flask import Flask, render_template, request, session, redirect, url_for, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from db_config import get_db_connection
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import os

app = Flask(__name__)
app.secret_key = 'super_secret_music_key'

# --- Spotify Config ---
SPOTIPY_CLIENT_ID = 'e4942d059b814a59a3e68399c01fd02c'
SPOTIPY_CLIENT_SECRET = '27858083d56e46e09fdf8ac556313a58'
SPOTIPY_REDIRECT_URI = 'http://127.0.0.1:5000/callback'

def create_spotify_oauth(user_id=None):
    cache_path = None
    if user_id:
        # Create a unique cache file for each user so tokens don't mix up on the server
        cache_path = f".cache-{user_id}"
        
    return SpotifyOAuth(
        client_id=SPOTIPY_CLIENT_ID,
        client_secret=SPOTIPY_CLIENT_SECRET,
        redirect_uri=SPOTIPY_REDIRECT_URI,
        scope="user-top-read user-read-recently-played",
        cache_path=cache_path,
        show_dialog=True
    )

# --- Authentication Routes ---

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        hashed = generate_password_hash(password)
        
        conn = get_db_connection()
        if not conn: return "Database error", 500
        
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)", (name, email, hashed))
            conn.commit()
            return redirect(url_for('login'))
        except Exception as e:
            conn.rollback()
            return render_template('register.html', error="Email already exists or error occurred!")
        finally:
            cursor.close()
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['user_id']
            session['user_name'] = user['name']
            return redirect(url_for('home'))
        else:
            return render_template('login.html', error="Invalid email or password.")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# --- Main Routes ---

@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    user_id = session.get('user_id')
    sp_oauth = create_spotify_oauth(user_id)
    token_info = sp_oauth.get_cached_token()
    
    has_spotify = token_info is not None
    return render_template('index.html', user_name=session.get('user_name'), has_spotify=has_spotify)

# --- Spotify Integration ---

@app.route('/spotify/login')
def spotify_login():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session.get('user_id')
    sp_oauth = create_spotify_oauth(user_id)
    
    # We use show_dialog=True specifically to force Spotify to show the login page
    # and not just auto-authorize the current browser session.
    auth_url = sp_oauth.get_authorize_url()
    return redirect(auth_url)

@app.route('/spotify/logout')
def spotify_logout():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    user_id = session.get('user_id')
    cache_file = f".cache-{user_id}"
    
    # Clear session and delete the physical cache file to force a fresh login
    session.pop('token_info', None)
    if os.path.exists(cache_file):
        os.remove(cache_file)
        
    return redirect(url_for('home'))

@app.route('/callback')
def callback():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    user_id = session.get('user_id')
    sp_oauth = create_spotify_oauth(user_id)
    code = request.args.get('code')
    token_info = sp_oauth.get_access_token(code)
    session['token_info'] = token_info
    try:
        sp = spotipy.Spotify(auth=token_info['access_token'])
        
        # Sync tracks from both short and medium term to local DB
        for time_range in ['short_term', 'medium_term']:
            sync_spotify_to_db(sp, user_id, time_range=time_range)
            
        # Fallback sync: Recently Played
        sync_spotify_to_db(sp, user_id, is_recent=True)
            
    except Exception as e:
        print("Spotify syncing error:", e)
        
    return redirect(url_for('home'))

def sync_spotify_to_db(sp, user_id, time_range='short_term', is_recent=False):
    """Helper to pull data from Spotify and push into MySQL"""
    try:
        if is_recent:
            results = sp.current_user_recently_played(limit=20)
            items = [item['track'] for item in results['items']]
        else:
            results = sp.current_user_top_tracks(limit=20, time_range=time_range)
            items = results['items']
            
        if not items: return

        conn = get_db_connection()
        cursor = conn.cursor()
        
        for track in items:
            artist_name = track['artists'][0]['name']
            song_title = track['name']
            duration = track['duration_ms'] // 1000
            spotify_url = track['external_urls'].get('spotify', '')
            
            # Upsert artist
            cursor.execute("SELECT artist_id FROM artists WHERE name = %s", (artist_name,))
            artist = cursor.fetchone()
            artist_id = artist[0] if artist else -1
            if artist_id == -1:
                cursor.execute("INSERT INTO artists (name) VALUES (%s)", (artist_name,))
                artist_id = cursor.lastrowid
                
            # Upsert song
            cursor.execute("SELECT song_id FROM songs WHERE title = %s AND artist_id = %s", (song_title, artist_id))
            song = cursor.fetchone()
            if song:
                song_id = song[0]
                cursor.execute("UPDATE songs SET spotify_url = %s WHERE song_id = %s", (spotify_url, song_id))
            else:
                cursor.execute("INSERT INTO songs (title, artist_id, duration_seconds, spotify_url) VALUES (%s, %s, %s, %s)", (song_title, artist_id, duration, spotify_url))
                song_id = cursor.lastrowid
                
            # Log as listening history if not exists
            cursor.execute("SELECT history_id FROM listening_history WHERE user_id = %s AND song_id = %s", (user_id, song_id))
            history = cursor.fetchone()
            if not history:
                cursor.execute("INSERT INTO listening_history (user_id, song_id, play_count) VALUES (%s, %s, 1)", (user_id, song_id))
                
        conn.commit()
    except Exception as e:
        print(f"Sync error ({time_range}):", e)
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals(): conn.close()


# --- API Routes Keep Working As Before ---

@app.route('/api/songs', methods=['GET'])
def get_songs():
    conn = get_db_connection()
    user_id = session.get('user_id')
    sp_oauth = create_spotify_oauth(user_id)
    token_info = sp_oauth.get_cached_token()
    
    cursor = conn.cursor(dictionary=True)
    
    res = {
        "has_spotify": False,
        "top_artists": [],
        "top_tracks": [],
        "message": "Start listening more on Spotify to see your deep insights here!",
        "discover": []
    }

    try:
        # 1. ALWAYS Get some local discover songs first as a base
        cursor.execute("SELECT s.song_id, s.title, s.duration_seconds, s.spotify_url, a.name as artist_name FROM songs s JOIN artists a ON s.artist_id = a.artist_id ORDER BY RAND() LIMIT 8")
        res["discover"] = [dict(row) for row in cursor.fetchall()]

        # 2. If we have Spotify tokens, try to enrich with real insights
        if token_info:
            res["has_spotify"] = True
            try:
                sp = spotipy.Spotify(auth=token_info['access_token'])
                
                # RECOVERY CHECK: If this user's local history is empty, force a sync now!
                cursor.execute("SELECT count(*) as total FROM listening_history WHERE user_id = %s", (user_id,))
                hist_count = cursor.fetchone()['total']
                if hist_count == 0:
                    print(f"Auto-Recovering history for user {user_id}...")
                    sync_spotify_to_db(sp, user_id, time_range='short_term')
                    sync_spotify_to_db(sp, user_id, is_recent=True)
                
                # 2.1 Fetch Top Artists (Try multiple time ranges)
                for tr in ['short_term', 'medium_term', 'long_term']:
                    artists_req = sp.current_user_top_artists(limit=5, time_range=tr)
                    if artists_req['items']:
                        res["top_artists"] = [{"name": a['name'], "url": a['external_urls'].get('spotify', '#')} for a in artists_req['items']]
                        break
                
                # 2.2 Fetch Top Tracks (Try multiple time ranges)
                tracks_items = []
                for tr in ['short_term', 'medium_term', 'long_term']:
                    tracks_req = sp.current_user_top_tracks(limit=5, time_range=tr)
                    if tracks_req['items']:
                        tracks_items = tracks_req['items']
                        res["message"] = f"AI discovered your top vibes from {tr.replace('_', ' ')}! You have a truly unique taste."
                        break
                
                # 2.3 FINAL FALLBACK: Recently Played
                if not tracks_items:
                    recent = sp.current_user_recently_played(limit=5)
                    if recent['items']:
                        tracks_items = [item['track'] for item in recent['items']]
                        res["message"] = "You haven't had a chance to build up rankings yet, so here are your recently played hits!"

                if tracks_items:
                    for track in tracks_items:
                        artist_name = track['artists'][0]['name']
                        song_title = track['name']
                        # ... (Logic to pull song_id and artist_id)
                        cursor.execute("SELECT artist_id FROM artists WHERE name = %s", (artist_name,))
                        artist_row = cursor.fetchone()
                        artist_id = artist_row['artist_id'] if artist_row else -1
                        if artist_id == -1:
                            cursor.execute("INSERT INTO artists (name) VALUES (%s)", (artist_name,))
                            artist_id = cursor.lastrowid
                        
                        cursor.execute("SELECT song_id FROM songs WHERE title = %s AND artist_id = %s", (song_title, artist_id))
                        song_row = cursor.fetchone()
                        song_id = song_row['song_id'] if song_row else -1
                        if song_id == -1:
                            cursor.execute("INSERT INTO songs (title, artist_id, duration_seconds, spotify_url) VALUES (%s, %s, %s, %s)", 
                                           (song_title, artist_id, track['duration_ms']//1000, track['external_urls'].get('spotify', '')))
                            song_id = cursor.lastrowid
                        
                        res["top_tracks"].append({
                            "song_id": song_id,
                            "title": song_title,
                            "artist": artist_name,
                            "url": track['external_urls'].get('spotify', '')
                        })
                    conn.commit()
                    
                    try:
                        features = sp.audio_features([tracks_items[0]['id']])[0]
                        if features and 'valence' in features:
                            v = features['valence']
                            if v < 0.4:
                                res["message"] = "AI Sentiment Analysis shows your #1 song is actually quite somber. Remember atticus: you've got this! Keep your head up!"
                            elif v > 0.7:
                                res["message"] = "Analysis shows your favorite track is incredibly happy! Way to go, keep riding that wave of positivity!"
                    except: pass
            except Exception as e:
                print("Spotify data fetch error:", e)
                if "403" in str(e):
                    res["message"] = "Spotify Status (403): This user is not whitelisted in your Spotify Developer Dashboard. Please add their email to the 'User Management' section on Spotify's developer portal."
                # We still return has_spotify: True because they HAVE tokens, just couldn't fetch data
                
    except Exception as e:
        print("General API Error:", e)
    finally:
        cursor.close()
        conn.close()

    return jsonify(res)

@app.route('/api/listen', methods=['POST'])
def record_listen():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    user_id = session['user_id']
    song_id = request.json.get('song_id')
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # 1. Fetch current song info
    cursor.execute("""
        SELECT s.title, a.name as artist_name, s.spotify_url 
        FROM songs s JOIN artists a ON s.artist_id = a.artist_id 
        WHERE s.song_id = %s
    """, (song_id,))
    song_data = cursor.fetchone()
    
    if not song_data:
        cursor.close()
        conn.close()
        return jsonify({"error": "Song not found"}), 404

    spotify_url = song_data.get('spotify_url') or ""

    # 2. SMART SEARCH: If link is missing, find it on Spotify!
    sp_oauth = create_spotify_oauth(user_id)
    token_info = sp_oauth.get_cached_token()

    if (not spotify_url or spotify_url == "") and token_info:
        try:
            sp = spotipy.Spotify(auth=token_info['access_token'])
            
            # Clean title (remove "From Product" or "Album Name" in brackets)
            clean_title = song_data['title'].split(' (')[0].split(' - ')[0]
            search_query = f"track:{clean_title} artist:{song_data['artist_name']}"
            
            results = sp.search(q=search_query, limit=1, type='track')
            
            if results['tracks']['items']:
                spotify_url = results['tracks']['items'][0]['external_urls'].get('spotify', '')
                # Save it to our DB so we have it next time!
                cursor.execute("UPDATE songs SET spotify_url = %s WHERE song_id = %s", (spotify_url, song_id))
            else:
                # Fallback: even Broader search
                results = sp.search(q=f"{clean_title} {song_data['artist_name']}", limit=1, type='track')
                if results['tracks']['items']:
                    spotify_url = results['tracks']['items'][0]['external_urls'].get('spotify', '')
                    cursor.execute("UPDATE songs SET spotify_url = %s WHERE song_id = %s", (spotify_url, song_id))
        except Exception as e:
            print("Smart Search Error:", e)

    # 3. Log the history as usual
    cursor.execute("SELECT history_id, play_count FROM listening_history WHERE user_id = %s AND song_id = %s", (user_id, song_id))
    history = cursor.fetchone()
    if history:
        cursor.execute("UPDATE listening_history SET play_count = play_count + 1 WHERE history_id = %s", (history['history_id'],))
    else:
        cursor.execute("INSERT INTO listening_history (user_id, song_id, play_count) VALUES (%s, %s, 1)", (user_id, song_id))
        
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({"success": True, "spotify_url": spotify_url})

@app.route('/api/history', methods=['GET'])
def get_history():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = """
        SELECT s.song_id, s.title, s.spotify_url, a.name as artist_name, h.play_count 
        FROM listening_history h 
        JOIN songs s ON h.song_id = s.song_id 
        JOIN artists a ON s.artist_id = a.artist_id 
        WHERE h.user_id = %s ORDER BY h.play_count DESC LIMIT 6
    """
    cursor.execute(query, (user_id,))
    rows = cursor.fetchall()
    history = []
    for row in rows:
        history.append({
            "song_id": row['song_id'],
            "title": row['title'],
            "artist_name": row['artist_name'],
            "play_count": row['play_count'],
            "url": row['spotify_url']
        })
    cursor.close()
    conn.close()
    return jsonify(history)

if __name__ == '__main__':
    # You MUST set port=5000 exactly so the redirect matches
    app.run(port=5000, debug=True)