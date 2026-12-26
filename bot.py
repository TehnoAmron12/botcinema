import random
from telebot import TeleBot, types
from logic import DB_Manager
from config import TOKEN, DATABASE

bot = TeleBot(TOKEN)
manager = DB_Manager(DATABASE)
manager.create_tables()

user_temp_movie = {}
user_quiz_answer = {}

def main_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row('🎲 Случайный фильм', '🔍 Найти фильм')
    markup.row('📋 Мой список', '➕ Добавить задачу')
    markup.row('🎯 Кино-викторина', '🏆 Топ киноманов')
    return markup

@bot.message_handler(commands=['start'])
def start_command(message):
    username = message.from_user.username or message.from_user.first_name
    manager.add_user(message.chat.id, username)
    bot.send_message(
        message.chat.id,
        "Привет! Я **BotCinema.kz** 🎬\n"
        "Помогу выбрать фильм, сохранить список задач на просмотр по темам и проверить знания в кино-викторине!",
        parse_mode="Markdown",
        reply_markup=main_keyboard()
    )

@bot.message_handler(commands=['random'])
@bot.message_handler(func=lambda msg: msg.text == '🎲 Случайный фильм')
def random_movie(message):
    movie = manager.get_random_movie()
    send_movie_card(message.chat.id, movie)

@bot.message_handler(commands=['search'])
@bot.message_handler(func=lambda msg: msg.text == '🔍 Найти фильм')
def ask_search_movie(message):
    msg = bot.send_message(message.chat.id, "Введи название фильма для поиска (например, *Avatar* или *Matrix*):", parse_mode="Markdown")
    bot.register_next_step_handler(msg, process_search_movie)

def process_search_movie(message):
    movie = manager.search_movie(message.text)
    send_movie_card(message.chat.id, movie)

def send_movie_card(chat_id, movie):
    if not movie:
        bot.send_message(chat_id, "Фильм не найден 😔 Попробуй другой запрос.")
        return
    title, release_date, rating, director, overview = movie
    user_temp_movie[chat_id] = title
    
    text = (f"🎬 **{title}** ({release_date})\n"
            f"⭐ Рейтинг: {rating}/10\n"
            f"🎥 Режиссёр: {director}\n\n"
            f"📖 {overview[:350]}...")
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⭐ В список «Посмотреть»", callback_data="save_found_movie"))
    bot.send_message(chat_id, text, parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "save_found_movie")
def callback_save_movie(call):
    title = user_temp_movie.get(call.message.chat.id)
    if title:
        msg = bot.send_message(call.message.chat.id, f"Напиши тематику для «{title}» (например: *На вечер*, *С друзьями*, *Классика*):", parse_mode="Markdown")
        bot.register_next_step_handler(msg, lambda m: save_task_step(m, title))
    bot.answer_callback_query(call.id)

@bot.message_handler(commands=['add_task'])
@bot.message_handler(func=lambda msg: msg.text == '➕ Добавить задачу')
def add_custom_task(message):
    msg = bot.send_message(message.chat.id, "Напиши название фильма или задачу на просмотр:")
    bot.register_next_step_handler(msg, ask_task_topic)

def ask_task_topic(message):
    title = message.text
    msg = bot.send_message(message.chat.id, "Укажи тематику (например: *Комедии*, *Выходные*, *Топ-фильмы*):", parse_mode="Markdown")
    bot.register_next_step_handler(msg, lambda m: save_task_step(m, title))

def save_task_step(message, title):
    topic = message.text.strip()
    manager.add_to_watchlist(message.chat.id, title, topic)
    bot.send_message(message.chat.id, f"✅ Фильм **«{title}»** добавлен в тему **{topic}**!", parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(commands=['my_list'])
@bot.message_handler(func=lambda msg: msg.text == '📋 Мой список')
def show_watchlist(message):
    items = manager.get_watchlist(message.chat.id)
    if not items:
        bot.send_message(message.chat.id, "Твой список пока пуст. Найди фильм или добавь его через меню!")
        return

    bot.send_message(message.chat.id, "📋 **Твой список фильмов (задач):**", parse_mode="Markdown")
    for item_id, title, topic, status in items:
        markup = types.InlineKeyboardMarkup()
        if status != 'Просмотрено ✅':
            markup.add(
                types.InlineKeyboardButton("✅ Просмотрено (+10 б.)", callback_data=f"watch_{item_id}"),
                types.InlineKeyboardButton("🗑 Удалить", callback_data=f"del_{item_id}")
            )
        else:
            markup.add(types.InlineKeyboardButton("🗑 Удалить", callback_data=f"del_{item_id}"))
            
        bot.send_message(message.chat.id, f"🎬 **{title}**\n🏷 Тема: _{topic}_ | Статус: {status}", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("watch_") or call.data.startswith("del_"))
def handle_list_actions(call):
    action, item_id = call.data.split("_")
    item_id = int(item_id)
    
    if action == "watch":
        manager.mark_watched(item_id, call.message.chat.id)
        bot.edit_message_text("✅ Статус обновлён: **Просмотрено!** Начислено +10 баллов.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    elif action == "del":
        manager.delete_from_watchlist(item_id)
        bot.edit_message_text("🗑 Запись удалена из списка.", call.message.chat.id, call.message.message_id)
    bot.answer_callback_query(call.id)

@bot.message_handler(commands=['quiz'])
@bot.message_handler(func=lambda msg: msg.text == '🎯 Кино-викторина')
def start_quiz(message):
    movies = manager.get_quiz_movies()
    if len(movies) < 3:
        bot.send_message(message.chat.id, "Недостаточно фильмов со слоганами для викторины.")
        return
        
    correct_title, tagline = movies[0]
    user_quiz_answer[message.chat.id] = correct_title
    
    options = [m[0] for m in movies]
    random.shuffle(options)
    
    markup = types.InlineKeyboardMarkup()
    for opt in options:
        markup.add(types.InlineKeyboardButton(opt, callback_data=f"quiz_{opt[:25]}"))
        
    bot.send_message(message.chat.id, f"🎯 **Угадай фильм по слогану:**\n\n_«{tagline}»_", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("quiz_"))
def check_quiz(call):
    chosen = call.data.replace("quiz_", "")
    correct = user_quiz_answer.get(call.message.chat.id, "")
    
    if correct and correct.startswith(chosen):
        manager.add_points(call.message.chat.id, 15)
        bot.edit_message_text(f"🎉 Верно! Это фильм **«{correct}»**.\nНачислено **+15 баллов**!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    else:
        bot.edit_message_text(f"❌ Не угадал! Правильный ответ: **«{correct}»**.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    bot.answer_callback_query(call.id)

@bot.message_handler(commands=['rating'])
@bot.message_handler(func=lambda msg: msg.text == '🏆 Топ киноманов')
def show_rating(message):
    top = manager.get_rating()
    if not top:
        bot.send_message(message.chat.id, "Рейтинг пока пуст!")
        return
    text = "🏆 **Топ-10 киноманов:**\n\n"
    for i, (username, points) in enumerate(top, 1):
        text += f"{i}. @{username} — **{points}** баллов\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['myid'])
def send_my_id(message):
    bot.send_message(
        message.chat.id,
        f"🔑 Твой Telegram ID для входа на сайт **BotCinema.kz**:\n`{message.chat.id}`",
        parse_mode="Markdown"
    )


if __name__ == '__main__':
    bot.infinity_polling()
