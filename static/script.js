document.addEventListener('DOMContentLoaded', () => {
    loadSongs();
    loadHistory();
});

async function loadSongs() {
    try {
        const response = await fetch('/api/songs');
        const data = await response.json();
        
        let songs = [];
        
        if (data.has_spotify !== undefined) {
            songs = data.discover;
            
            if (data.has_spotify) {
                const formatBubbles = (arr, isTrack, isArtist) => {
                    if (arr.length === 0) {
                        return `
                            <div class="stat-bubble" style="grid-column: 1 / -1; width: 100%; text-align: center; padding: 3rem;">
                                <h4 style="font-size: 1.5rem;">Ready to reveal your vibes?</h4>
                                <p style="font-size: 1rem; opacity: 0.7;">Start listening to more music on Spotify and your results will appear here automatically!</p>
                            </div>`;
                    }
                    return arr.map((item, index) => {
                        const isTop = index === 0 ? 'top-rank' : '';
                        let title = isTrack ? item.title : (isArtist ? item.name : item);
                        let subtitle = isTrack ? `by ${item.artist}` : '';
                        let action = "";
                        
                        if (isArtist) {
                            action = `<a href="${item.url}" target="_blank" class="spotify-btn bubble-action" style="font-size: 0.7rem; padding: 0.6rem 1.5rem;">Explore</a>`;
                        } else if (isTrack) {
                            const songUrl = item.url && item.url !== "None" ? item.url : "#";
                            const logClick = `fetch('/api/listen', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({song_id:${item.song_id}})})`;
                            
                            if (songUrl !== "#") {
                                action = `
                                    <div class="bubble-action">
                                        <a href="${songUrl}" target="_blank" class="btn-play" style="text-decoration:none; font-size:0.7rem; padding:0.4rem 1rem;" onclick="${logClick}">Play</a>
                                    </div>`;
                            } else {
                                action = `
                                    <div class="bubble-action">
                                        <button class="btn-play" style="font-size: 0.7rem; padding: 0.4rem 1rem;" onclick="listenToSong(${item.song_id}, '${item.title.replace(/'/g, "\\'")}', '')">Play</button>
                                    </div>`;
                            }
                        }

                        return `
                            <div class="stat-bubble ${isTop}">
                                <div class="rank">#${index + 1}</div>
                                <h4>${title}</h4>
                                <p>${subtitle}</p>
                                ${action}
                            </div>`;
                    }).join('');
                };

                const statArtist = document.getElementById('stat-artist');
                const statTrack = document.getElementById('stat-track');
                const statMsg = document.getElementById('stat-msg');
                
                if (statArtist) {
                    statArtist.className = 'funky-grid';
                    statArtist.innerHTML = formatBubbles(data.top_artists, false, true);
                }
                if (statTrack) {
                    statTrack.className = 'funky-grid';
                    statTrack.innerHTML = formatBubbles(data.top_tracks, true, false);
                }
                if (statMsg) statMsg.innerHTML = data.message;
            }
        } else {
            songs = data;
        }
        
        const songList = document.getElementById('song-list');
        songList.innerHTML = '';
        
        songs.forEach(song => {
            const div = document.createElement('div');
            div.className = 'list-item';
            
            // Format duration from seconds to M:SS
            const mins = Math.floor(song.duration_seconds / 60);
            const secs = song.duration_seconds % 60;
            const duration = `${mins}:${secs.toString().padStart(2, '0')}`;
            
            div.innerHTML = `
                <div class="item-info">
                    <h4>${song.title}</h4>
                    <p>${song.artist_name} &bull; ${duration}</p>
                </div>
                ${song.url && song.url !== "None" ? 
                    `<a href="${song.url}" target="_blank" class="btn-play" style="text-decoration:none;" onclick="fetch('/api/listen', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({song_id:${song.song_id}})})">Play</a>` : 
                    `<button class="btn-play" onclick="listenToSong(${song.song_id}, '${song.title.replace(/'/g, "\\'")}', '')">Play</button>`
                }
            `;
            songList.appendChild(div);
        });
    } catch (error) {
        console.error("Error loading songs:", error);
        const songList = document.getElementById('song-list');
        songList.innerHTML = '<p style="color: var(--accent)">Dashboard Error: Could not connect to the database. Try refreshing.</p>';
        
        const statMsg = document.getElementById('stat-msg');
        if (statMsg) statMsg.innerHTML = "Insights currently unavailable.";
    }
}

async function loadHistory() {
    try {
        const response = await fetch('/api/history');
        const history = await response.json();
        
        const historyList = document.getElementById('history-list');
        historyList.innerHTML = '';
        
        if (history.length === 0) {
            historyList.innerHTML = '<p style="color: var(--text-muted)">No listening history yet. Play some songs!</p>';
            return;
        }

        history.forEach(item => {
            const div = document.createElement('div');
            div.className = 'history-item';
            div.innerHTML = `
                <div class="item-info">
                    <h4>${item.title}</h4>
                    <p>${item.artist_name}</p>
                    
                    <div style="display: flex; align-items: baseline; gap: 8px; margin-top: 10px;">
                        <span style="font-size: 2.2rem; font-weight: 900; color: var(--accent); line-height: 1;">${item.play_count}</span>
                        <span style="font-size: 0.8rem; font-weight: 800; color: var(--text-muted); text-transform: uppercase; letter-spacing: 1px;">Plays</span>
                    </div>
                </div>
                
                <div>
                    ${item.url && item.url !== "None" ? 
                        `<a href="${item.url}" target="_blank" class="btn-play" style="text-decoration:none; padding: 0.6rem 2.0rem;" onclick="fetch('/api/listen', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({song_id:${item.song_id}})})">Play</a>` : 
                        `<button class="btn-play" style="padding: 0.6rem 2.0rem;" onclick="listenToSong(${item.song_id}, '${item.title.replace(/'/g, "\\'")}', '')">Play</button>`
                    }
                </div>
            `;
            historyList.appendChild(div);
        });
    } catch (error) {
        console.error("Error loading history:", error);
    }
}

async function listenToSong(songId, songTitle, songUrl) {
    try {
        showToast(`Syncing with DBMS...`);
        
        // Log the listen in our local database & get the link if missing!
        const response = await fetch('/api/listen', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ song_id: songId })
        });
        
        const result = await response.json();
        const finalUrl = songUrl && songUrl !== "None" && songUrl !== "" ? songUrl : result.spotify_url;

        // Launch the actual song on Spotify
        if (finalUrl && finalUrl !== "None" && finalUrl !== "") {
            window.open(finalUrl, '_blank');
        } else {
            showToast(`Error: Could not find Spotify link for this track.`);
        }
        
        showToast(`Now Playing: ${songTitle}`);
        loadHistory(); // Refresh history
    } catch (error) {
        console.error("Error reporting listen:", error);
    }
}

function showToast(message) {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.classList.add('show');
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}
