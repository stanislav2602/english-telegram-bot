import telebot
import psycopg2
import random

TOKEN = 'Токен'
DB_NAME = 'Имя базы данных'
DB_USER = 'имя пользователя базой данных'
DB_PASS = 'пароль от базы данных'

bot = telebot.TeleBot(TOKEN)


def connect():
    return psycopg2.connect(database=DB_NAME, user=DB_USER, password=DB_PASS)


def create_tables():
    conn = connect()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    user_id BIGINT UNIQUE NOT NULL,
    username VARCHAR(255)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS words (
    id SERIAL PRIMARY KEY,
    word VARCHAR(255) NOT NULL,
    translation VARCHAR(255) NOT NULL,
    user_id BIGINT REFERENCES users(user_id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS common_words (
    id SERIAL PRIMARY KEY,
    word VARCHAR(255) UNIQUE NOT NULL,
    translation VARCHAR(255) NOT NULL
    );
    """)

    common_words = [
        ('red', 'красный'), ('blue', 'синий'), ('green', 'зелёный'),
        ('I', 'я'), ('you', 'ты'), ('he', 'он'), ('she', 'она'),
        ('it', 'это'), ('we', 'мы'), ('they', 'они'), ('dog', 'собака')
    ]

    for word, translation in common_words:
        cursor.execute("""
        INSERT INTO common_words (word, translation)
        VALUES (%s, %s)
        ON CONFLICT (word) DO NOTHING
        """, (word, translation))

    conn.commit()

@bot.message_handler(commands=['start'])
def start_message(message):
    bot.send_message(message.chat.id, "Привет 👋 Давай попрактикуемся в английском языке. "
                                      "Тренировки можешь проходить в удобном для себя темпе. "
                                      "У тебя есть возможность использовать тренажёр, как конструктор, "
                                      "и собирать свою собственную базу для обучения. Для этого воспользуйся инструментами: "
                                      "добавить слово ➕, удалить слово 🔙. Ну что, погнали ⬇️")
    menu(message)


def menu(message):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add('Добавить слово ➕', 'Удалить слово 🔙', 'Тренировка 📚')
    bot.send_message(message.chat.id, "Выбирай действие:", reply_markup=markup)


@bot.message_handler(func=lambda message: message.text == 'Добавить слово ➕')
def add_word(message):
    bot.send_message(message.chat.id, "Вводи английское слово и его русский перевод в формате: слово-перевод")
    bot.register_next_step_handler(message, process_new_word)


def process_new_word(message):
    try:
        word, translation = message.text.split('-')
        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                INSERT INTO users (user_id, username) 
                VALUES (%s, %s)
                ON CONFLICT (user_id) DO NOTHING
                """, (message.chat.id, message.from_user.username))

                cursor.execute("""
                INSERT INTO words (word, translation, user_id) 
                VALUES (%s, %s, %s)
                """, (word.strip(), translation.strip(), message.chat.id))

                conn.commit()
        bot.send_message(message.chat.id, "Твое слово добавлено!")
    except ValueError:
        bot.send_message(message.chat.id, "Неверный формат. Используй формат: слово-перевод")
    except Exception as e:
        bot.send_message(message.chat.id, f"Ошибка при добавлении слова: {str(e)}")


@bot.message_handler(func=lambda message: message.text == 'Удалить слово 🔙')
def delete_word(message):
    bot.send_message(message.chat.id, "Введи слово для удаления:")
    bot.register_next_step_handler(message, process_del_word)


def process_del_word(message):
    with connect() as conn:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM words WHERE word = %s AND user_id = %s",
                           (message.text.strip(), message.chat.id))
            conn.commit()
            bot.send_message(message.chat.id, "Слово удалено!")


@bot.message_handler(func=lambda message: message.text == 'Тренировка 📚')
def training(message):
    try:
        with connect() as conn:
            with conn.cursor() as cursor:

                cursor.execute("""
                SELECT word, translation 
                FROM (
                    SELECT word, translation 
                    FROM common_words

                    UNION ALL

                    SELECT word, translation 
                    FROM words 
                    WHERE user_id = %s
                ) AS combined_words
                ORDER BY RANDOM()
                LIMIT 4
                """, (message.chat.id,))

                words = cursor.fetchall()

                if not words:
                    bot.send_message(message.chat.id, "Твой словарь пуст. Добавь слова или используй общий словарь.")
                    return menu(message)

                question_word, correct_translation = random.choice(words)

                cursor.execute("""
                SELECT translation 
                FROM (
                    SELECT translation 
                    FROM common_words
                    WHERE translation != %s

                    UNION ALL

                    SELECT translation 
                    FROM words 
                    WHERE user_id = %s AND translation != %s
                ) AS wrong_options
                ORDER BY RANDOM()
                LIMIT 3
                """, (correct_translation, message.chat.id, correct_translation))

                options = [correct_translation] + [row[0] for row in cursor.fetchall()]

                markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
                for option in options:
                    markup.add(option)
                markup.add("Выйти из тренировки ❌")

                bot.send_message(message.chat.id,
                                 f"Какой перевод у слова '{question_word}'?",
                                 reply_markup=markup)
                bot.register_next_step_handler(
                    message,
                    lambda m: check_answer(m, question_word, correct_translation))
    except Exception as e:
        bot.send_message(message.chat.id, f"Произошла ошибка: {str(e)}")
        menu(message)

def check_answer(message, word, correct_translation):
    if message.text == correct_translation:
        bot.send_message(message.chat.id, "Правильно! 🎉")
    else:
        bot.send_message(message.chat.id, "Неправильно. Пробуй снова!")

    if message.text == "Выйти из тренировки ❌":
        menu(message)
    else:
        training(message)

print("Бот запущен")
create_tables()
if __name__ == '__main__':
    bot.polling()