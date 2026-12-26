import sqlite3
from datetime import datetime
from config import DATABASE

class DB_Manager:
    def __init__(self, database):
        self.database = database
        
    def create_tables(self):
        conn = sqlite3.connect(self.database)
        with conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS watchlist (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER,
                            movie_title TEXT,
                            topic TEXT DEFAULT 'Общее',
                            status TEXT DEFAULT 'Хочу посмотреть'
                        )''')
            conn.execute('''CREATE TABLE IF NOT EXISTS user_stats (
                            user_id INTEGER PRIMARY KEY,
                            username TEXT,
                            points INTEGER DEFAULT 0
                        )''')
            # НОВАЯ ТАБЛИЦА: История поисковых запросов
            conn.execute('''CREATE TABLE IF NOT EXISTS search_history (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER,
                            query_text TEXT,
                            created_at TEXT
                        )''')
            conn.commit()

    def __executemany(self, sql, data):
        conn = sqlite3.connect(self.database)
        with conn:
            conn.executemany(sql, data)
            conn.commit()
    
    def __select_data(self, sql, data=tuple()):
        conn = sqlite3.connect(self.database)
        with conn:
            cur = conn.cursor()
            cur.execute(sql, data)
            return cur.fetchall()

    def add_user(self, user_id, username):
        sql = 'INSERT OR IGNORE INTO user_stats (user_id, username) VALUES (?, ?)'
        self.__executemany(sql, [(user_id, username)])

    def get_random_movie(self):
        sql = '''SELECT movies.title, movies.release_date, movies.vote_average, directors.name, movies.overview 
                 FROM movies 
                 INNER JOIN directors ON movies.director_id = directors.id 
                 ORDER BY RANDOM() LIMIT 1'''
        res = self.__select_data(sql)
        return res[0] if res else None

    def search_movie(self, title):
        sql = '''SELECT movies.title, movies.release_date, movies.vote_average, directors.name, movies.overview 
                 FROM movies 
                 INNER JOIN directors ON movies.director_id = directors.id 
                 WHERE movies.title LIKE ? LIMIT 1'''
        res = self.__select_data(sql, (f'%{title}%',))
        return res[0] if res else None

    def get_quiz_movies(self):
        sql = '''SELECT title, tagline FROM movies 
                 WHERE tagline IS NOT NULL AND tagline != '' 
                 ORDER BY RANDOM() LIMIT 3'''
        return self.__select_data(sql)

    def add_to_watchlist(self, user_id, movie_title, topic='Общее'):
        sql = 'INSERT INTO watchlist (user_id, movie_title, topic) VALUES (?, ?, ?)'
        self.__executemany(sql, [(user_id, movie_title, topic)])

    def get_watchlist(self, user_id, topic=None):
        if topic:
            sql = 'SELECT id, movie_title, topic, status FROM watchlist WHERE user_id = ? AND topic = ?'
            return self.__select_data(sql, (user_id, topic))
        sql = 'SELECT id, movie_title, topic, status FROM watchlist WHERE user_id = ?'
        return self.__select_data(sql, (user_id,))

    def mark_watched(self, item_id, user_id):
        self.__executemany("UPDATE watchlist SET status = 'Просмотрено ✅' WHERE id = ?", [(item_id,)])
        self.__executemany("UPDATE user_stats SET points = points + 10 WHERE user_id = ?", [(user_id,)])

    def delete_from_watchlist(self, item_id):
        self.__executemany("DELETE FROM watchlist WHERE id = ?", [(item_id,)])

    def add_points(self, user_id, points):
        self.__executemany("UPDATE user_stats SET points = points + ? WHERE user_id = ?", [(points, user_id)])

    def get_rating(self):
        sql = 'SELECT username, points FROM user_stats ORDER BY points DESC LIMIT 10'
        return self.__select_data(sql)

    def get_feed_movies(self, category='all', query=''):
        base_sql = '''SELECT movies.id, movies.title, movies.release_date, movies.vote_average, 
                             directors.name, movies.overview, movies.tagline
                      FROM movies 
                      INNER JOIN directors ON movies.director_id = directors.id '''
        if query:
            sql = base_sql + 'WHERE movies.title LIKE ? ORDER BY movies.vote_average DESC LIMIT 24'
            return self.__select_data(sql, (f'%{query}%',))
        if category == 'top':
            sql = base_sql + 'WHERE movies.vote_average >= 8.0 ORDER BY movies.vote_average DESC LIMIT 24'
            return self.__select_data(sql)
        elif category == 'new':
            sql = base_sql + 'ORDER BY movies.release_date DESC LIMIT 24'
            return self.__select_data(sql)
        else:
            sql = base_sql + 'ORDER BY RANDOM() LIMIT 24'
            return self.__select_data(sql)

    # --- НОВЫЕ МЕТОДЫ ДОРАБОТКИ ---
    def log_search(self, user_id, query_text):
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        sql = 'INSERT INTO search_history (user_id, query_text, created_at) VALUES (?, ?, ?)'
        self.__executemany(sql, [(user_id, query_text, now)])

    def get_search_history(self, user_id):
        sql = 'SELECT query_text, created_at FROM search_history WHERE user_id = ? ORDER BY id DESC LIMIT 10'
        return self.__select_data(sql, (user_id,))

    def get_user_topics(self, user_id):
        sql = 'SELECT topic, COUNT(*) FROM watchlist WHERE user_id = ? GROUP BY topic'
        return self.__select_data(sql, (user_id,))

    def get_top_movies_db(self):
        sql = 'SELECT title, vote_average, release_date FROM movies ORDER BY vote_average DESC LIMIT 10'
        return self.__select_data(sql)

if __name__ == '__main__':
    manager = DB_Manager(DATABASE)
    manager.create_tables()
