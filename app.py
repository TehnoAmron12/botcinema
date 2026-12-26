import random
from flask import Flask, render_template, request, redirect, url_for, session
from logic import DB_Manager
from config import DATABASE

app = Flask(__name__)
app.secret_key = 'botcinema_kz_super_secret_key'

manager = DB_Manager(DATABASE)
manager.create_tables()

def get_current_user_id():
    if 'user_id' not in session:
        guest_id = random.randint(10000, 999999)
        session['user_id'] = guest_id
        session['username'] = f"Гость_{guest_id}"
        manager.add_user(guest_id, session['username'])
    return session['user_id']

@app.route('/')
def index():
    user_id = get_current_user_id()
    category = request.args.get('category', 'all')
    query = request.args.get('q', '').strip()
    tab = request.args.get('tab', 'home')

    movies = manager.get_feed_movies(category=category, query=query)
    watchlist = manager.get_watchlist(user_id)
    rating = manager.get_rating()

    return render_template(
        'index.html',
        movies=movies,
        watchlist=watchlist,
        rating=rating,
        category=category,
        query=query,
        tab=tab,
        current_user=session.get('username', f'ID: {user_id}')
    )

@app.route('/login', methods=['POST'])
def login():
    tg_id = request.form.get('tg_id', '').strip()
    if tg_id.isdigit():
        uid = int(tg_id)
        session['user_id'] = uid
        session['username'] = f"TG_User_{uid}"
        manager.add_user(uid, session['username'])
    return redirect(url_for('index'))

@app.route('/add_watch', methods=['POST'])
def add_watch():
    user_id = get_current_user_id()
    title = request.form.get('title')
    topic = request.form.get('topic', 'С сайта BotCinema.kz')
    if title:
        manager.add_to_watchlist(user_id, title, topic)
    return redirect(request.referrer or url_for('index'))

@app.route('/watch/<int:item_id>')
def mark_watched(item_id):
    user_id = get_current_user_id()
    manager.mark_watched(item_id, user_id)
    return redirect(url_for('index', tab='watchlist'))

@app.route('/delete/<int:item_id>')
def delete_item(item_id):
    manager.delete_from_watchlist(item_id)
    return redirect(url_for('index', tab='watchlist'))

if __name__ == '__main__':
    app.run(debug=True, port=8080)
