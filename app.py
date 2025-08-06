
from flask import Flask, render_template, request, redirect, url_for, session, abort, send_file
import requests
import os
import json
from datetime import datetime
import logging
from utils import storage

app = Flask(__name__)
app.secret_key = "2ec6e8492a9fad6ffc3da5603c70714d677c5732d3b4d12f74abf973a4cd6a6c"

# Discord OAuth2 settings
DISCORD_CLIENT_ID = "1401262869752057966"
DISCORD_CLIENT_SECRET = "KYXaugyy_9uNYA0DNetMi0oSP7jD0a6o"
DISCORD_REDIRECT_URI = "https://discord.com/oauth2/authorize?client_id=1401262869752057966&response_type=code&redirect_uri=https%3A%2F%2Fcf248110-68f7-4857-8a92-20c2b1f24dd0-00-22eu0sb1rm6a6.pike.replit.dev%2Fauth%2Fdiscord%2Fcallback&scope=identify"
DISCORD_API_ENDPOINT = 'https://discord.com/api/v10'

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.route('/')
def index():
    if 'user' not in session:
        return render_template('login.html')
    
    user = session['user']
    # Get user's transcripts
    transcripts = get_user_transcripts(user['id'])
    # Get categories from bot data
    categories = get_ticket_categories()
    
    return render_template('dashboard.html', user=user, transcripts=transcripts, categories=categories)

@app.route('/login')
def login():
    discord_login_url = (
        f"{DISCORD_API_ENDPOINT}/oauth2/authorize"
        f"?client_id={DISCORD_CLIENT_ID}"
        f"&redirect_uri={DISCORD_REDIRECT_URI}"
        f"&response_type=code"
        f"&scope=identify"
    )
    return redirect(discord_login_url)

@app.route('/callback')
def callback():
    code = request.args.get('code')
    if not code:
        return redirect(url_for('index'))
    
    # Exchange code for access token
    data = {
        'client_id': DISCORD_CLIENT_ID,
        'client_secret': DISCORD_CLIENT_SECRET,
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': DISCORD_REDIRECT_URI
    }
    
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    
    try:
        response = requests.post(f"{DISCORD_API_ENDPOINT}/oauth2/token", data=data, headers=headers)
        response.raise_for_status()
        token_data = response.json()
        
        # Get user info
        user_headers = {'Authorization': f"Bearer {token_data['access_token']}"}
        user_response = requests.get(f"{DISCORD_API_ENDPOINT}/users/@me", headers=user_headers)
        user_response.raise_for_status()
        user_data = user_response.json()
        
        # Store user in session
        session['user'] = {
            'id': user_data['id'],
            'username': user_data['username'],
            'discriminator': user_data.get('discriminator', '0'),
            'avatar': user_data['avatar']
        }
        
        return redirect(url_for('index'))
        
    except requests.RequestException as e:
        logger.error(f"OAuth error: {e}")
        return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/transcript/<ticket_number>')
def view_transcript(ticket_number):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user']['id']
    
    # Check if user owns this transcript
    if not user_owns_transcript(user_id, ticket_number):
        abort(403)
    
    # Serve the HTML transcript
    transcript_path = f"transcripts/html/{user_id}/ticket_{ticket_number}.html"
    if os.path.exists(transcript_path):
        return send_file(transcript_path)
    else:
        abort(404)

def get_user_transcripts(user_id):
    """Get all transcripts for a specific user"""
    transcripts = []
    user_transcript_dir = f"transcripts/html/{user_id}"
    
    if os.path.exists(user_transcript_dir):
        for filename in os.listdir(user_transcript_dir):
            if filename.startswith('ticket_') and filename.endswith('.html'):
                ticket_number = filename.replace('ticket_', '').replace('.html', '')
                
                # Get ticket info from storage
                ticket_info = storage.get_ticket_info(ticket_number)
                if ticket_info:
                    transcripts.append({
                        'ticket_number': ticket_number,
                        'category': ticket_info.get('category', 'Unknown'),
                        'created_date': ticket_info.get('created_date', 'Unknown'),
                        'status': ticket_info.get('status', 'Closed')
                    })
    
    return sorted(transcripts, key=lambda x: x['created_date'], reverse=True)

def get_ticket_categories():
    """Get available ticket categories"""
    return ['Dungeon Carry', 'Slayer Carry', 'General Support']

def user_owns_transcript(user_id, ticket_number):
    """Check if user owns the transcript"""
    ticket_info = storage.get_ticket_info(ticket_number)
    return ticket_info and ticket_info.get('user_id') == user_id

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
