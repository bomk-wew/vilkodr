import telebot
from telebot import types
import time
import logging
import json
import os
import threading
from datetime import datetime, time as dt_time
import schedule

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== КОНФИГУРАЦИЯ ====================

TOKEN = '8882565636:AAE91gLzgyHO4NQJxJ4OqNMTo3aHCR9uY_g'
CHANNEL_ID = '-1001853765926'  # ID канала
ADMIN_IDS = [5273499795]  # ID администраторов

# НАСТРОЙКА ПРОКСИ (если нужно)
# Раскомментируйте и укажите свои прокси
# PROXY = {
#     'https': 'socks5://user:pass@host:port'  # или 'http://user:pass@host:port'
# }
PROXY = None  # <-- ДОБАВЬТЕ ЭТУ СТРОКУ

# Время публикации
PUBLISH_TIMES = [
    '08:00',
    '11:00',
    '15:00',
    '19:00',
    '23:00',
    '02:00'
]

# Файл для хранения постов
POSTS_FILE = 'posts.json'

# Создаем бота
if PROXY is not None:  # <-- ИЗМЕНИТЕ ЭТУ СТРОКУ
    from telebot import apihelper

    apihelper.proxy = PROXY

bot = telebot.TeleBot(TOKEN)

# Временное хранилище для админа
temp_post_data = {}


# ==================== РАБОТА С ПОСТАМИ ====================

def init_posts():
    """Инициализирует файл с постами"""
    if not os.path.exists(POSTS_FILE):
        posts = []
        save_posts(posts)
    return load_posts()


def save_posts(posts):
    """Сохраняет посты в файл"""
    with open(POSTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(posts, f, ensure_ascii=False, indent=2)


def load_posts():
    """Загружает посты из файла"""
    try:
        with open(POSTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def add_post(photo_id, caption=""):
    """Добавляет пост в очередь"""
    posts = load_posts()
    post = {
        'photo_id': photo_id,
        'caption': caption,
        'created_at': datetime.now().isoformat()
    }
    posts.append(post)
    save_posts(posts)
    return True


def get_all_posts():
    """Получает все посты"""
    return load_posts()


def clear_all_posts():
    """Очищает все посты"""
    save_posts([])
    return True


def delete_post(index):
    """Удаляет пост по индексу"""
    posts = load_posts()
    if 0 <= index < len(posts):
        deleted = posts.pop(index)
        save_posts(posts)
        return True, deleted
    return False, None


# ==================== ПРОВЕРКА ПОДКЛЮЧЕНИЯ ====================

def check_bot_connection():
    """Проверяет соединение с Telegram API"""
    try:
        bot.get_me()
        return True
    except Exception as e:
        logger.error(f"Connection error: {e}")
        return False


# ==================== КОМАНДЫ БОТА ====================

@bot.message_handler(commands=['start'])
def start(message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    user_name = message.from_user.first_name

    if user_id not in ADMIN_IDS:
        bot.send_message(message.chat.id, "❌ У вас нет доступа к этому боту.")
        return

    show_admin_panel(message.chat.id)


def show_admin_panel(chat_id):
    """Показывает админ-панель"""
    posts = get_all_posts()

    markup = types.InlineKeyboardMarkup(row_width=2)
    btn1 = types.InlineKeyboardButton("➕ Добавить пост", callback_data="add_post")
    btn2 = types.InlineKeyboardButton("📋 Список постов", callback_data="list_posts")
    btn3 = types.InlineKeyboardButton("🗑 Очистить очередь", callback_data="clear_queue")
    btn4 = types.InlineKeyboardButton("⏰ Расписание", callback_data="show_schedule")
    btn5 = types.InlineKeyboardButton("📊 Статус бота", callback_data="bot_status")
    btn6 = types.InlineKeyboardButton("❌ Удалить пост", callback_data="delete_post")
    markup.add(btn1, btn2, btn3, btn4, btn5, btn6)

    text = (
        "🔐 **Админ-панель**\n\n"
        f"📊 **Постов в очереди:** {len(posts)}\n"
        f"⏰ **Расписание:** {', '.join(PUBLISH_TIMES)}\n"
        f"📅 {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
        "Выберите действие:"
    )

    bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')


# ==================== ДОБАВЛЕНИЕ ПОСТА ====================

@bot.callback_query_handler(func=lambda call: call.data == "add_post")
def add_post_callback(call):
    """Начинает процесс добавления поста"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    bot.answer_callback_query(call.id)

    msg = bot.send_message(
        call.message.chat.id,
        "📸 **Добавление поста**\n\n"
        "1️⃣ **Сначала отправь фото** (как фото, не документ)\n"
        "2️⃣ Затем я попрошу ввести подпись к фото\n\n"
        "❗️ Можно отправить фото сразу с подписью!",
        parse_mode='Markdown'
    )
    bot.register_next_step_handler(msg, process_first_photo)


def process_first_photo(message):
    """Обработка первого фото"""
    user_id = message.from_user.id

    if user_id not in ADMIN_IDS:
        return

    if not message.photo:
        bot.send_message(
            message.chat.id,
            "❌ **Это не фото!**\n\nОтправь фото как изображение.",
            parse_mode='Markdown'
        )
        msg = bot.send_message(
            message.chat.id,
            "📤 Отправь фото",
            parse_mode='Markdown'
        )
        bot.register_next_step_handler(msg, process_first_photo)
        return

    file_id = message.photo[-1].file_id

    # Если есть подпись у фото
    if message.caption:
        add_post(file_id, message.caption)

        posts = get_all_posts()
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("➕ Добавить еще", callback_data="add_post"))
        markup.add(types.InlineKeyboardButton("🔙 В админ-панель", callback_data="back_admin"))

        bot.send_message(
            message.chat.id,
            f"✅ **Пост добавлен в очередь!**\n\n"
            f"📝 Подпись: {message.caption[:100]}{'...' if len(message.caption) > 100 else ''}\n"
            f"📊 Всего постов в очереди: {len(posts)}\n\n"
            f"🕐 Следующая публикация в одно из времён: {', '.join(PUBLISH_TIMES)}",
            reply_markup=markup,
            parse_mode='Markdown'
        )
        return

    # Сохраняем фото и просим подпись
    temp_post_data[user_id] = {
        'file_id': file_id
    }

    msg = bot.send_message(
        message.chat.id,
        "📝 **Введи подпись для этого фото:**\n\n"
        "Например: 'Красивый закат' или 'Новости дня'\n\n"
        "Этот текст будет опубликован вместе с фото.",
        parse_mode='Markdown'
    )
    bot.register_next_step_handler(msg, process_caption)


def process_caption(message):
    """Обработка подписи к фото"""
    user_id = message.from_user.id

    if user_id not in ADMIN_IDS:
        return

    if user_id not in temp_post_data:
        bot.send_message(message.chat.id, "❌ Ошибка! Начни заново через /start")
        return

    caption = message.text.strip()
    if not caption:
        caption = "🖼 Фото"

    file_id = temp_post_data[user_id]['file_id']

    # Добавляем пост
    add_post(file_id, caption)
    del temp_post_data[user_id]

    posts = get_all_posts()
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("➕ Добавить еще", callback_data="add_post"))
    markup.add(types.InlineKeyboardButton("🔙 В админ-панель", callback_data="back_admin"))

    bot.send_message(
        message.chat.id,
        f"✅ **Пост добавлен в очередь!**\n\n"
        f"📝 Подпись: {caption[:100]}{'...' if len(caption) > 100 else ''}\n"
        f"📊 Всего постов в очереди: {len(posts)}\n\n"
        f"🕐 Следующая публикация в одно из времён: {', '.join(PUBLISH_TIMES)}",
        reply_markup=markup,
        parse_mode='Markdown'
    )


# ==================== СПИСОК ПОСТОВ ====================

@bot.callback_query_handler(func=lambda call: call.data == "list_posts")
def list_posts_callback(call):
    """Показывает список постов"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    bot.answer_callback_query(call.id)

    posts = get_all_posts()

    if not posts:
        text = "📭 **В очереди нет постов.**"
    else:
        text = f"📋 **Посты в очереди:** {len(posts)}\n\n"
        for i, post in enumerate(posts, 1):
            caption_preview = post['caption'][:50] + "..." if len(post['caption']) > 50 else post['caption']
            created_time = datetime.fromisoformat(post['created_at']).strftime("%d.%m %H:%M")
            text += f"{i}. {caption_preview}\n   🕐 {created_time}\n"

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 Назад", callback_data="back_admin"))

    bot.edit_message_text(
        text,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode='Markdown'
    )


# ==================== УДАЛЕНИЕ ПОСТА ====================

@bot.callback_query_handler(func=lambda call: call.data == "delete_post")
def delete_post_callback(call):
    """Начинает процесс удаления поста"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    bot.answer_callback_query(call.id)

    posts = get_all_posts()
    if not posts:
        bot.send_message(
            call.message.chat.id,
            "📭 **В очереди нет постов для удаления.**",
            parse_mode='Markdown'
        )
        return

    # Создаем клавиатуру с номерами постов
    markup = types.InlineKeyboardMarkup(row_width=3)
    for i, post in enumerate(posts, 1):
        caption_preview = post['caption'][:20] + "..." if len(post['caption']) > 20 else post['caption']
        markup.add(types.InlineKeyboardButton(
            f"{i}. {caption_preview}",
            callback_data=f"delete_post_{i - 1}"
        ))
    markup.add(types.InlineKeyboardButton("🔙 Отмена", callback_data="back_admin"))

    bot.edit_message_text(
        "🗑 **Выберите пост для удаления:**",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode='Markdown'
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith('delete_post_'))
def confirm_delete_post(call):
    """Подтверждение удаления поста"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    try:
        index = int(call.data.replace('delete_post_', ''))
        success, deleted = delete_post(index)

        if success:
            bot.answer_callback_query(call.id, "✅ Пост удален!")

            posts = get_all_posts()
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 В админ-панель", callback_data="back_admin"))

            bot.edit_message_text(
                f"✅ **Пост удален!**\n\n"
                f"📝 Подпись: {deleted['caption'][:100]}{'...' if len(deleted['caption']) > 100 else ''}\n"
                f"📊 Осталось постов: {len(posts)}",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=markup,
                parse_mode='Markdown'
            )
        else:
            bot.answer_callback_query(call.id, "❌ Пост не найден!", show_alert=True)

    except Exception as e:
        logger.error(f"Error deleting post: {e}")
        bot.answer_callback_query(call.id, "❌ Ошибка при удалении!", show_alert=True)


# ==================== ОЧИСТКА ОЧЕРЕДИ ====================

@bot.callback_query_handler(func=lambda call: call.data == "clear_queue")
def clear_queue_callback(call):
    """Очищает очередь постов"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    bot.answer_callback_query(call.id)

    posts = get_all_posts()
    if not posts:
        bot.answer_callback_query(call.id, "📭 Очередь уже пуста!", show_alert=True)
        return

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Да, очистить всё", callback_data="confirm_clear_queue"))
    markup.add(types.InlineKeyboardButton("❌ Нет, отмена", callback_data="back_admin"))

    bot.edit_message_text(
        f"⚠️ **ВНИМАНИЕ!**\n\n"
        f"Вы уверены, что хотите удалить все {len(posts)} постов из очереди?\n"
        f"Это действие нельзя отменить!",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode='Markdown'
    )


@bot.callback_query_handler(func=lambda call: call.data == "confirm_clear_queue")
def confirm_clear_queue(call):
    """Подтверждение очистки очереди"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    posts = get_all_posts()
    count = len(posts)
    clear_all_posts()

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 В админ-панель", callback_data="back_admin"))

    bot.edit_message_text(
        f"🗑 **Очередь очищена!**\n\n"
        f"Удалено {count} постов.",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode='Markdown'
    )


# ==================== РАСПИСАНИЕ ====================

@bot.callback_query_handler(func=lambda call: call.data == "show_schedule")
def show_schedule_callback(call):
    """Показывает расписание публикаций"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    bot.answer_callback_query(call.id)

    posts = get_all_posts()

    schedule_text = "⏰ **Расписание публикаций:**\n\n"
    for t in PUBLISH_TIMES:
        schedule_text += f"• {t}\n"

    schedule_text += f"\n📊 Постов в очереди: {len(posts)}"
    schedule_text += f"\n📅 Текущее время: {datetime.now().strftime('%H:%M:%S')}"

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 Назад", callback_data="back_admin"))

    bot.edit_message_text(
        schedule_text,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode='Markdown'
    )


# ==================== СТАТУС БОТА ====================

@bot.callback_query_handler(func=lambda call: call.data == "bot_status")
def bot_status_callback(call):
    """Показывает статус бота"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    bot.answer_callback_query(call.id)

    posts = get_all_posts()

    status_text = (
        f"🤖 *Статус бота*\n\n"
        f"📊 Постов в очереди: {len(posts)}\n"
        f"🕐 Расписание: {', '.join(PUBLISH_TIMES)}\n"
        f"📅 Текущее время: {datetime.now().strftime('%H:%M:%S')}\n"
        f"📆 Дата: {datetime.now().strftime('%d.%m.%Y')}\n"
        f"👑 Админов: {len(ADMIN_IDS)}\n"
        f"📢 Канал: {CHANNEL_ID}"
    )

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 Назад", callback_data="back_admin"))

    bot.edit_message_text(
        status_text,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode='Markdown'
    )


# ==================== ВОЗВРАТ В АДМИН-ПАНЕЛЬ ====================

@bot.callback_query_handler(func=lambda call: call.data == "back_admin")
def back_to_admin(call):
    """Возвращает в админ-панель"""
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "⛔ Нет прав!", show_alert=True)
        return

    bot.answer_callback_query(call.id)
    show_admin_panel(call.message.chat.id)


# ==================== ФУНКЦИЯ ПУБЛИКАЦИИ ====================

def publish_post():
    """Публикует один пост из очереди в канал"""
    posts = load_posts()

    if not posts:
        logger.info("Нет постов для публикации")
        return

    try:
        post = posts.pop(0)
        save_posts(posts)

        bot.send_photo(
            chat_id=CHANNEL_ID,
            photo=post['photo_id'],
            caption=post['caption']
        )
        logger.info(f"✅ Опубликован пост: {post['caption'][:50]}...")

        # Уведомляем админов
        for admin_id in ADMIN_IDS:
            try:
                bot.send_message(
                    admin_id,
                    f"✅ *Пост опубликован в канал!*\n\n"
                    f"📝 {post['caption'][:100]}{'...' if len(post['caption']) > 100 else ''}\n"
                    f"🕐 Время: {datetime.now().strftime('%H:%M:%S')}\n"
                    f"📊 Осталось постов: {len(posts)}",
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Не удалось уведомить админа {admin_id}: {e}")

    except Exception as e:
        logger.error(f"❌ Ошибка при публикации: {e}")
        # Если ошибка, возвращаем пост обратно
        posts.insert(0, post)
        save_posts(posts)


# ==================== ПЛАНИРОВЩИК ====================

def schedule_checker():
    """Проверяет расписание и публикует посты"""
    while True:
        try:
            schedule.run_pending()
        except Exception as e:
            logger.error(f"Ошибка в планировщике: {e}")
        time.sleep(10)


def setup_schedule():
    """Настраивает расписание"""
    schedule.clear()

    for time_str in PUBLISH_TIMES:
        hours, minutes = map(int, time_str.split(':'))
        schedule.every().day.at(f"{hours:02d}:{minutes:02d}").do(publish_post)

    logger.info(f"🔄 Планировщик запущен. Расписание: {PUBLISH_TIMES}")


# ==================== ЗАПУСК БОТА ====================

if __name__ == "__main__":
    # Инициализация
    init_posts()
    setup_schedule()

    print("=" * 50)
    print("🤖 Бот для публикации в канал запущен!")
    print("=" * 50)
    print(f"📢 Канал: {CHANNEL_ID}")
    print(f"👑 Админы: {ADMIN_IDS}")
    print(f"⏰ Расписание: {', '.join(PUBLISH_TIMES)}")
    print(f"📊 Постов в очереди: {len(get_all_posts())}")
    print("=" * 50)
    print("Нажмите Ctrl+C для остановки")
    print("=" * 50)

    # Запускаем поток для планировщика
    scheduler_thread = threading.Thread(target=schedule_checker, daemon=True)
    scheduler_thread.start()

    # Бесконечный цикл с переподключением
    while True:
        try:
            bot.polling(none_stop=True, interval=1, timeout=20)
        except Exception as e:
            logger.error(f"Polling error: {e}")
            print(f"⚠️ Ошибка подключения: {e}")
            print("🔄 Переподключение через 10 секунд...")
            time.sleep(10)
            continue