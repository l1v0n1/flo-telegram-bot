import os
import logging
from datetime import datetime, timedelta
from typing import Optional
import asyncio

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters
)

from database import Database
from models import User, Cycle, Symptom, Mood
from reminders import ReminderService

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния для ConversationHandler
(MAIN_MENU, TRACKING_PERIOD, TRACKING_SYMPTOMS, TRACKING_MOOD, 
 SETTINGS, SET_CYCLE_LENGTH, SET_PERIOD_LENGTH, TRACKING_SEX,
 TRACKING_WEIGHT, TRACKING_TEMPERATURE, TRACKING_DISCHARGE,
 TRACKING_ACTIVITY, TRACKING_SLEEP, TRACKING_NOTE, PARTNER_MENU,
 ADD_PARTNER) = range(16)

# Инициализация базы данных
db = Database()


async def safe_edit_message(query, text: str, reply_markup=None):
    """Безопасное редактирование сообщения с обработкой ошибок"""
    try:
        await query.edit_message_text(text, reply_markup=reply_markup)
    except Exception as e:
        logger.warning(f"Не удалось отредактировать сообщение: {e}")
        try:
            await query.message.reply_text(text, reply_markup=reply_markup)
        except:
            pass


def get_main_menu_keyboard():
    """Главное меню бота"""
    keyboard = [
        [KeyboardButton("📅 Календарь"), KeyboardButton("📊 Статистика")],
        [KeyboardButton("➕ Отметить месячные"), KeyboardButton("❤️ Секс")],
        [KeyboardButton("😊 Настроение"), KeyboardButton("🤒 Симптомы")],
        [KeyboardButton("📝 Дополнительно"), KeyboardButton("👥 Партнеры")],
        [KeyboardButton("⚙️ Настройки")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user_id = update.effective_user.id
    username = update.effective_user.username or update.effective_user.first_name
    
    # Проверяем, является ли пользователь партнером
    partner_user_id = db.get_user_by_partner(user_id)
    if partner_user_id:
        # Это партнер - показываем календарь основного пользователя
        user = db.get_user(partner_user_id)
        if user:
            last_cycle = db.get_last_cycle(partner_user_id)
            if last_cycle:
                cycle_length = user.cycle_length or 28
                period_length = user.period_length or 5
                
                last_period_start = datetime.strptime(last_cycle.start_date, "%Y-%m-%d")
                next_period_start = last_period_start + timedelta(days=cycle_length)
                ovulation_date = next_period_start - timedelta(days=14)
                
                calendar_text = (
                    f"👥 **Календарь партнера**\n\n"
                    f"**Последняя менструация:**\n"
                    f"Начало: {last_cycle.start_date}\n"
                    f"Конец: {last_cycle.end_date or 'Не указано'}\n\n"
                    f"**Следующая менструация:**\n"
                    f"Ожидаемое начало: {next_period_start.strftime('%d.%m.%Y')}\n\n"
                    f"**Овуляция:**\n"
                    f"Ожидаемая дата: {ovulation_date.strftime('%d.%m.%Y')}\n"
                )
                
                await update.message.reply_text(calendar_text, parse_mode='Markdown')
                return ConversationHandler.END
            else:
                await update.message.reply_text(
                    "У партнера пока нет записей о менструации."
                )
                return ConversationHandler.END
    
    # Проверяем, есть ли пользователь в базе
    user = db.get_user(user_id)
    if not user:
        # Создаем нового пользователя
        db.create_user(user_id, username)
        await update.message.reply_text(
            f"👋 Привет, {username}!\n\n"
            "Добро пожаловать в Flo Bot - твой личный помощник для отслеживания менструального цикла.\n\n"
            "Я помогу тебе:\n"
            "📅 Отслеживать менструальный цикл\n"
            "📊 Анализировать статистику\n"
            "😊 Записывать настроение и симптомы\n"
            "❤️ Отслеживать сексуальную активность\n"
            "👥 Делиться данными с партнером\n"
            "🔔 Напоминать о важных датах\n\n"
            "Начнем с настройки. Сколько дней длится твой цикл? (обычно 21-35 дней)",
            reply_markup=get_main_menu_keyboard()
        )
        return SET_CYCLE_LENGTH
    else:
        await update.message.reply_text(
            f"👋 С возвращением, {username}!\n\n"
            "Выбери действие из меню:",
            reply_markup=get_main_menu_keyboard()
        )
        return MAIN_MENU


async def set_cycle_length(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Установка длины цикла"""
    try:
        cycle_length = int(update.message.text)
        if 15 <= cycle_length <= 45:
            user_id = update.effective_user.id
            user = db.get_user(user_id)
            db.update_user_cycle_length(user_id, cycle_length)
            
            # Если это настройка (у пользователя уже есть period_length), возвращаемся в меню
            if user and user.period_length:
                await update.message.reply_text(
                    f"✅ Длина цикла обновлена: {cycle_length} дней",
                    reply_markup=get_main_menu_keyboard()
                )
                return MAIN_MENU
            else:
                await update.message.reply_text(
                    f"✅ Длина цикла установлена: {cycle_length} дней\n\n"
                    "Сколько дней обычно длится менструация? (обычно 3-7 дней)"
                )
                return SET_PERIOD_LENGTH
        else:
            await update.message.reply_text(
                "❌ Пожалуйста, введи число от 15 до 45 дней"
            )
            return SET_CYCLE_LENGTH
    except ValueError:
        await update.message.reply_text(
            "❌ Пожалуйста, введи число"
        )
        return SET_CYCLE_LENGTH


async def set_period_length(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Установка длины менструации"""
    try:
        period_length = int(update.message.text)
        if 1 <= period_length <= 10:
            user_id = update.effective_user.id
            user = db.get_user(user_id)
            db.update_user_period_length(user_id, period_length)
            
            if user and user.cycle_length:
                # Это обновление в настройках
                await update.message.reply_text(
                    f"✅ Длина менструации обновлена: {period_length} дней",
                    reply_markup=get_main_menu_keyboard()
                )
            else:
                # Первоначальная настройка
                await update.message.reply_text(
                    f"✅ Длина менструации установлена: {period_length} дней\n\n"
                    "Отлично! Теперь ты можешь начать отслеживать свой цикл.\n"
                    "Используй кнопку '➕ Отметить месячные' когда начнутся месячные.",
                    reply_markup=get_main_menu_keyboard()
                )
            return MAIN_MENU
        else:
            await update.message.reply_text(
                "❌ Пожалуйста, введи число от 1 до 10 дней"
            )
            return SET_PERIOD_LENGTH
    except ValueError:
        await update.message.reply_text(
            "❌ Пожалуйста, введи число"
        )
        return SET_PERIOD_LENGTH


async def show_calendar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать календарь менструального цикла"""
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    
    if not user:
        await update.message.reply_text("Сначала настрой профиль командой /start")
        return
    
    # Получаем последний цикл
    last_cycle = db.get_last_cycle(user_id)
    
    if not last_cycle:
        await update.message.reply_text(
            "📅 У тебя пока нет записей о менструации.\n"
            "Используй кнопку '➕ Отметить месячные' чтобы начать отслеживание."
        )
        return
    
    # Вычисляем следующие даты
    cycle_length = user.cycle_length or 28
    period_length = user.period_length or 5
    
    last_period_start = datetime.strptime(last_cycle.start_date, "%Y-%m-%d")
    next_period_start = last_period_start + timedelta(days=cycle_length)
    next_period_end = next_period_start + timedelta(days=period_length - 1)
    
    # Вычисляем овуляцию (примерно за 14 дней до следующей менструации)
    ovulation_date = next_period_start - timedelta(days=14)
    
    # Проверяем текущую фазу
    today = datetime.now().date()
    days_since_last = (today - last_period_start.date()).days
    
    if days_since_last < period_length:
        phase = "🔴 Менструация"
        phase_info = f"День {days_since_last + 1} из {period_length}"
    elif days_since_last < cycle_length - 7:
        phase = "🟢 Фолликулярная фаза"
        days_to_ovulation = (ovulation_date.date() - today).days
        phase_info = f"До овуляции: ~{days_to_ovulation} дней"
    elif days_since_last < cycle_length - 2:
        phase = "🟡 Овуляция"
        phase_info = "Период высокой фертильности"
    else:
        phase = "🔵 Лютеиновая фаза"
        days_to_period = (next_period_start.date() - today).days
        phase_info = f"До менструации: ~{days_to_period} дней"
    
    # Получаем дни с сексом за последний месяц
    recent_sex = db.get_recent_sex_activity(user_id, 30)
    sex_dates = [s.date for s in recent_sex]
    
    calendar_text = (
        f"📅 **Календарь цикла**\n\n"
        f"**Текущая фаза:** {phase}\n"
        f"{phase_info}\n\n"
        f"**Последняя менструация:**\n"
        f"Начало: {last_cycle.start_date}\n"
        f"Конец: {last_cycle.end_date or 'Не указано'}\n\n"
        f"**Следующая менструация:**\n"
        f"Ожидаемое начало: {next_period_start.strftime('%d.%m.%Y')}\n"
        f"Ожидаемое окончание: {next_period_end.strftime('%d.%m.%Y')}\n\n"
        f"**Овуляция:**\n"
        f"Ожидаемая дата: {ovulation_date.strftime('%d.%m.%Y')}\n\n"
    )
    
    if sex_dates:
        calendar_text += f"**Сексуальная активность (последние 30 дней):**\n"
        calendar_text += f"Всего дней: {len(sex_dates)}\n"
        calendar_text += f"Последний раз: {sex_dates[0]}\n\n"
    
    calendar_text += (
        f"Длина цикла: {cycle_length} дней\n"
        f"Длина менструации: {period_length} дней"
    )
    
    await update.message.reply_text(calendar_text, parse_mode='Markdown')


async def track_period(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать отслеживание менструации"""
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    
    if not user:
        await update.message.reply_text("Сначала настрой профиль командой /start")
        return
    
    # Проверяем, есть ли активная менструация
    active_cycle = db.get_active_cycle(user_id)
    
    if active_cycle:
        keyboard = [
            [InlineKeyboardButton("✅ Завершить менструацию", callback_data="end_period")],
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            f"📝 У тебя уже есть активная менструация, начавшаяся {active_cycle.start_date}.\n"
            "Хочешь завершить её?",
            reply_markup=reply_markup
        )
    else:
        # Создаем новую запись
        today = datetime.now().strftime("%Y-%m-%d")
        db.create_cycle(user_id, today)
        await update.message.reply_text(
            f"✅ Менструация отмечена на {today}\n\n"
            "Не забудь отметить окончание, когда месячные закончатся!"
        )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на inline кнопки"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    if query.data == "end_period":
        active_cycle = db.get_active_cycle(user_id)
        if active_cycle:
            today = datetime.now().strftime("%Y-%m-%d")
            db.end_cycle(active_cycle.id, today)
            await safe_edit_message(
                query,
                f"✅ Менструация завершена {today}\n\n"
                "Спасибо за отслеживание! 📊"
            )
            return MAIN_MENU
    
    elif query.data == "setting_cycle_length":
        await query.message.reply_text(
            "Введи новую длину цикла (15-45 дней):"
        )
        return SET_CYCLE_LENGTH
    
    elif query.data == "setting_period_length":
        await query.message.reply_text(
            "Введи новую длину менструации (1-10 дней):"
        )
        return SET_PERIOD_LENGTH
    
    elif query.data == "back_to_menu":
        await safe_edit_message(query, "Главное меню:")
        await query.message.reply_text(
            "Выбери действие из меню:",
            reply_markup=get_main_menu_keyboard()
        )
        return MAIN_MENU
    
    elif query.data == "add_partner":
        await add_partner_handler(update, context)
        return ADD_PARTNER
    
    elif query.data == "track_weight":
        await track_weight_handler(update, context)
        return TRACKING_WEIGHT
    
    elif query.data == "track_temperature":
        await track_temperature_handler(update, context)
        return TRACKING_TEMPERATURE
    
    elif query.data == "track_discharge":
        await track_discharge_handler(update, context)
        return TRACKING_DISCHARGE
    
    elif query.data == "track_activity":
        await track_activity_handler(update, context)
        return TRACKING_ACTIVITY
    
    elif query.data == "track_sleep":
        await track_sleep_handler(update, context)
        return TRACKING_SLEEP
    
    elif query.data == "track_note":
        await track_note_handler(update, context)
        return TRACKING_NOTE
    
    elif query.data and query.data.startswith("discharge_"):
        user_id = update.effective_user.id
        today = datetime.now().strftime("%Y-%m-%d")
        discharge_type = query.data.replace("discharge_", "")
        
        type_map = {
            "dry": "Сухо",
            "sticky": "Липкие",
            "creamy": "Кремовые",
            "watery": "Водянистые",
            "egg_white": "Яичный белок"
        }
        
        db.create_discharge(user_id, today, discharge_type)
        await safe_edit_message(
            query,
            f"✅ Выделения сохранены: {type_map.get(discharge_type, discharge_type)}"
        )
        return MAIN_MENU
    
    elif query.data and query.data.startswith("activity_"):
        activity_type = query.data.replace("activity_", "")
        context.user_data['activity_type'] = activity_type
        await query.message.reply_text(
            "⏱️ Введи длительность активности в минутах (или 0, если не знаешь):"
        )
        return TRACKING_ACTIVITY
    
    elif query.data and query.data.startswith("sleep_quality_"):
        await sleep_quality_callback(update, context)
        return MAIN_MENU
    
    elif query.data and query.data.startswith("sex_"):
        # Обработка callback для секса
        user_id = update.effective_user.id
        today = datetime.now().strftime("%Y-%m-%d")
        
        protection_map = {
            "sex_condom": "С презервативом",
            "sex_pill": "На ОК",
            "sex_none": "Без защиты"
        }
        
        protection = query.data.replace("sex_", "")
        protection_text = protection_map.get(query.data, "Не указано")
        
        try:
            db.create_sex_activity(user_id, today, protection)
            await safe_edit_message(
                query,
                f"✅ Сексуальная активность отмечена: {protection_text}"
            )
        except Exception as e:
            logger.error(f"Ошибка при сохранении сексуальной активности: {e}")
            await query.answer("❌ Ошибка при сохранении", show_alert=True)
        
        return MAIN_MENU
    
    elif query.data == "cancel":
        await safe_edit_message(query, "❌ Отменено")
        return MAIN_MENU
    
    # Если callback не обработан, логируем
    logger.warning(f"button_callback: Необработанный callback: {query.data}")
    await query.answer("Команда не распознана", show_alert=True)


async def track_symptoms(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отслеживание симптомов"""
    keyboard = [
        [
            InlineKeyboardButton("💊 Боль в животе", callback_data="symptom_cramps"),
            InlineKeyboardButton("😰 Головная боль", callback_data="symptom_headache")
        ],
        [
            InlineKeyboardButton("😴 Усталость", callback_data="symptom_fatigue"),
            InlineKeyboardButton("🌡️ Температура", callback_data="symptom_fever")
        ],
        [
            InlineKeyboardButton("💧 Вздутие", callback_data="symptom_bloating"),
            InlineKeyboardButton("😓 Потливость", callback_data="symptom_sweating")
        ],
        [
            InlineKeyboardButton("✅ Готово", callback_data="symptoms_done"),
            InlineKeyboardButton("❌ Отмена", callback_data="cancel")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "🤒 Выбери симптомы, которые ты испытываешь сегодня:",
        reply_markup=reply_markup
    )
    return TRACKING_SYMPTOMS


async def symptom_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора симптомов"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "symptoms_done":
        await safe_edit_message(query, "✅ Симптомы сохранены!")
        return MAIN_MENU
    elif query.data == "cancel":
        await safe_edit_message(query, "❌ Отменено")
        return MAIN_MENU
    
    # Сохраняем симптом
    user_id = update.effective_user.id
    symptom_name = query.data.replace("symptom_", "")
    today = datetime.now().strftime("%Y-%m-%d")
    
    symptom_map = {
        "cramps": "Боль в животе",
        "headache": "Головная боль",
        "fatigue": "Усталость",
        "fever": "Температура",
        "bloating": "Вздутие",
        "sweating": "Потливость"
    }
    
    db.create_symptom(user_id, today, symptom_map.get(symptom_name, symptom_name))
    await query.answer(f"✅ {symptom_map.get(symptom_name, symptom_name)} добавлено")


async def track_mood(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отслеживание настроения"""
    keyboard = [
        [
            InlineKeyboardButton("😊 Хорошее", callback_data="mood_good"),
            InlineKeyboardButton("😐 Нормальное", callback_data="mood_normal")
        ],
        [
            InlineKeyboardButton("😔 Плохое", callback_data="mood_bad"),
            InlineKeyboardButton("😢 Очень плохое", callback_data="mood_very_bad")
        ],
        [
            InlineKeyboardButton("😍 Отличное", callback_data="mood_excellent"),
            InlineKeyboardButton("❌ Отмена", callback_data="cancel")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "😊 Как ты себя чувствуешь сегодня?",
        reply_markup=reply_markup
    )
    return TRACKING_MOOD


async def mood_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора настроения"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "cancel":
        await safe_edit_message(query, "❌ Отменено")
        return MAIN_MENU
    
    user_id = update.effective_user.id
    mood_value = query.data.replace("mood_", "")
    today = datetime.now().strftime("%Y-%m-%d")
    
    mood_map = {
        "excellent": "Отличное",
        "good": "Хорошее",
        "normal": "Нормальное",
        "bad": "Плохое",
        "very_bad": "Очень плохое"
    }
    
    db.create_mood(user_id, today, mood_map.get(mood_value, mood_value))
    await safe_edit_message(
        query,
        f"✅ Настроение сохранено: {mood_map.get(mood_value, mood_value)}"
    )
    return MAIN_MENU


async def show_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать статистику"""
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    
    if not user:
        await update.message.reply_text("Сначала настрой профиль командой /start")
        return
    
    cycles = db.get_user_cycles(user_id)
    
    if not cycles:
        await update.message.reply_text(
            "📊 У тебя пока нет данных для статистики.\n"
            "Начни отслеживать свой цикл!"
        )
        return
    
    # Вычисляем среднюю длину цикла
    if len(cycles) > 1:
        cycle_lengths = []
        for i in range(len(cycles) - 1):
            start1 = datetime.strptime(cycles[i].start_date, "%Y-%m-%d")
            start2 = datetime.strptime(cycles[i + 1].start_date, "%Y-%m-%d")
            cycle_lengths.append((start2 - start1).days)
        
        avg_cycle = sum(cycle_lengths) / len(cycle_lengths)
    else:
        avg_cycle = user.cycle_length or 28
    
    # Получаем последние симптомы и настроение
    recent_symptoms = db.get_recent_symptoms(user_id, 30)
    recent_moods = db.get_recent_moods(user_id, 30)
    
    stats_text = (
        f"📊 **Статистика**\n\n"
        f"**Циклы:**\n"
        f"Всего записей: {len(cycles)}\n"
        f"Средняя длина цикла: {avg_cycle:.1f} дней\n\n"
    )
    
    if recent_symptoms:
        symptom_counts = {}
        for symptom in recent_symptoms:
            symptom_counts[symptom.name] = symptom_counts.get(symptom.name, 0) + 1
        
        stats_text += "**Частые симптомы:**\n"
        for symptom, count in sorted(symptom_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
            stats_text += f"• {symptom}: {count} раз\n"
        stats_text += "\n"
    
    if recent_moods:
        mood_counts = {}
        for mood in recent_moods:
            mood_counts[mood.mood] = mood_counts.get(mood.mood, 0) + 1
        
        stats_text += "**Настроение (последние 30 дней):**\n"
        for mood, count in sorted(mood_counts.items(), key=lambda x: x[1], reverse=True):
            stats_text += f"• {mood}: {count} раз\n"
        stats_text += "\n"
    
    # Добавляем статистику по сексуальной активности
    recent_sex = db.get_recent_sex_activity(user_id, 30)
    if recent_sex:
        stats_text += f"**Сексуальная активность:**\n"
        stats_text += f"Всего записей за 30 дней: {len(recent_sex)}\n\n"
    
    # Добавляем статистику по весу
    recent_weight = db.get_recent_weight(user_id, 90)
    if recent_weight:
        weights = [w.weight for w in recent_weight]
        if len(weights) > 1:
            weight_change = weights[0] - weights[-1]
            stats_text += f"**Вес:**\n"
            stats_text += f"Текущий: {weights[0]} кг\n"
            if weight_change != 0:
                stats_text += f"Изменение за 90 дней: {weight_change:+.1f} кг\n\n"
    
    await update.message.reply_text(stats_text, parse_mode='Markdown')


async def settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Настройки"""
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    
    if not user:
        await update.message.reply_text("Сначала настрой профиль командой /start")
        return
    
    keyboard = [
        [InlineKeyboardButton("📏 Изменить длину цикла", callback_data="setting_cycle_length")],
        [InlineKeyboardButton("📅 Изменить длину менструации", callback_data="setting_period_length")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    settings_text = (
        f"⚙️ **Настройки**\n\n"
        f"Длина цикла: {user.cycle_length or 'Не установлено'} дней\n"
        f"Длина менструации: {user.period_length or 'Не установлено'} дней"
    )
    
    await update.message.reply_text(settings_text, reply_markup=reply_markup, parse_mode='Markdown')
    return SETTINGS


async def track_sex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отслеживание сексуальной активности"""
    user_id = update.effective_user.id
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Проверяем, есть ли уже запись за сегодня
    existing = db.get_sex_activity(user_id, today)
    
    if existing:
        keyboard = [
            [InlineKeyboardButton("❌ Удалить запись", callback_data="delete_sex_today")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            f"❤️ Сексуальная активность уже отмечена на сегодня ({today})\n"
            f"Защита: {existing.protection or 'Не указано'}",
            reply_markup=reply_markup
        )
    else:
        keyboard = [
            [
                InlineKeyboardButton("✅ С презервативом", callback_data="sex_condom"),
                InlineKeyboardButton("💊 На ОК", callback_data="sex_pill")
            ],
            [
                InlineKeyboardButton("🚫 Без защиты", callback_data="sex_none"),
                InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "❤️ Отметить сексуальную активность на сегодня.\nВыбери тип защиты:",
            reply_markup=reply_markup
        )
    return TRACKING_SEX


async def sex_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора защиты при сексе"""
    query = update.callback_query
    if not query:
        return
    
    await query.answer()
    
    if query.data == "back_to_menu":
        await safe_edit_message(query, "Главное меню:")
        await query.message.reply_text(
            "Выбери действие из меню:",
            reply_markup=get_main_menu_keyboard()
        )
        return MAIN_MENU
    
    if query.data == "delete_sex_today":
        user_id = update.effective_user.id
        today = datetime.now().strftime("%Y-%m-%d")
        db.delete_sex_activity(user_id, today)
        await safe_edit_message(query, "✅ Запись удалена")
        return MAIN_MENU
    
    # Обрабатываем выбор типа защиты
    if query.data and query.data.startswith("sex_"):
        user_id = update.effective_user.id
        today = datetime.now().strftime("%Y-%m-%d")
        
        protection_map = {
            "sex_condom": "С презервативом",
            "sex_pill": "На ОК",
            "sex_none": "Без защиты"
        }
        
        protection = query.data.replace("sex_", "")
        protection_text = protection_map.get(query.data, "Не указано")
        
        db.create_sex_activity(user_id, today, protection)
        await safe_edit_message(
            query,
            f"✅ Сексуальная активность отмечена: {protection_text}"
        )
        return MAIN_MENU
    
    # Если callback не распознан, возвращаемся в главное меню
    logger.warning(f"sex_callback: необработанный callback {query.data}")
    return MAIN_MENU


async def show_partners_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню партнеров"""
    user_id = update.effective_user.id
    partners = db.get_partners(user_id)
    
    keyboard = [
        [InlineKeyboardButton("➕ Добавить партнера", callback_data="add_partner")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
    ]
    
    if partners:
        text = "👥 **Твои партнеры:**\n\n"
        for partner in partners:
            text += f"• {partner.partner_name} (ID: {partner.partner_user_id})\n"
            text += f"  Доступ: {'Полный' if partner.access_level == 'full' else 'Только чтение'}\n\n"
    else:
        text = "👥 У тебя пока нет добавленных партнеров.\n\n"
        text += "Партнеры могут видеть твой календарь цикла и статистику."
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(text, reply_markup=reply_markup, parse_mode='Markdown')
    return PARTNER_MENU


async def add_partner_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик добавления партнера"""
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(
            "👥 Чтобы добавить партнера, отправь его Telegram ID.\n\n"
            "Партнер должен сначала запустить бота командой /start, "
            "затем отправить тебе свой Telegram ID.\n\n"
            "💡 Как узнать свой Telegram ID:\n"
            "1. Найди бота @userinfobot в Telegram\n"
            "2. Отправь ему /start\n"
            "3. Он покажет твой ID\n\n"
            "Введи ID партнера:"
        )
        return ADD_PARTNER
    else:
        # Обработка текстового ввода
        try:
            partner_id = int(update.message.text)
            user_id = update.effective_user.id
            
            if partner_id == user_id:
                await update.message.reply_text(
                    "❌ Нельзя добавить самого себя как партнера."
                )
                return ADD_PARTNER
            
            # Проверяем, что партнер существует в базе
            partner_user = db.get_user(partner_id)
            if not partner_user:
                await update.message.reply_text(
                    "❌ Пользователь с таким ID не найден. "
                    "Партнер должен сначала запустить бота командой /start."
                )
                return ADD_PARTNER
            
            # Добавляем партнера
            partner_name = partner_user.username or f"Пользователь {partner_id}"
            db.add_partner(user_id, partner_id, partner_name, "read")
            
            # Отправляем уведомление партнеру
            try:
                await context.bot.send_message(
                    partner_id,
                    f"👥 Тебя добавили как партнера!\n\n"
                    f"Теперь ты можешь видеть календарь цикла. "
                    f"Используй команду /start для просмотра."
                )
            except:
                pass  # Если не удалось отправить сообщение партнеру
            
            await update.message.reply_text(
                f"✅ Партнер {partner_name} добавлен!\n\n"
                "Партнер теперь может видеть твой календарь цикла.",
                reply_markup=get_main_menu_keyboard()
            )
            return MAIN_MENU
        except ValueError:
            await update.message.reply_text(
                "❌ Пожалуйста, введи число (Telegram ID)"
            )
            return ADD_PARTNER


async def show_additional_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню дополнительных функций"""
    keyboard = [
        [
            InlineKeyboardButton("⚖️ Вес", callback_data="track_weight"),
            InlineKeyboardButton("🌡️ Температура", callback_data="track_temperature")
        ],
        [
            InlineKeyboardButton("💧 Выделения", callback_data="track_discharge"),
            InlineKeyboardButton("🏃 Активность", callback_data="track_activity")
        ],
        [
            InlineKeyboardButton("😴 Сон", callback_data="track_sleep"),
            InlineKeyboardButton("📝 Заметки", callback_data="track_note")
        ],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "📝 **Дополнительные функции отслеживания:**\n\n"
        "Выбери, что хочешь отметить:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )


async def track_weight_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик отслеживания веса"""
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(
            "⚖️ Введи свой вес в килограммах (например: 65.5):"
        )
        return TRACKING_WEIGHT
    else:
        try:
            weight = float(update.message.text.replace(",", "."))
            if 20 <= weight <= 200:
                user_id = update.effective_user.id
                today = datetime.now().strftime("%Y-%m-%d")
                db.create_weight(user_id, today, weight)
                await update.message.reply_text(
                    f"✅ Вес сохранен: {weight} кг",
                    reply_markup=get_main_menu_keyboard()
                )
                return MAIN_MENU
            else:
                await update.message.reply_text("❌ Пожалуйста, введи вес от 20 до 200 кг")
                return TRACKING_WEIGHT
        except ValueError:
            await update.message.reply_text("❌ Пожалуйста, введи число")
            return TRACKING_WEIGHT


async def track_temperature_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик отслеживания базальной температуры"""
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(
            "🌡️ Введи базальную температуру в градусах Цельсия (например: 36.6):"
        )
        return TRACKING_TEMPERATURE
    else:
        try:
            temperature = float(update.message.text.replace(",", "."))
            if 35.0 <= temperature <= 40.0:
                user_id = update.effective_user.id
                today = datetime.now().strftime("%Y-%m-%d")
                db.create_basal_temperature(user_id, today, temperature)
                await update.message.reply_text(
                    f"✅ Температура сохранена: {temperature}°C",
                    reply_markup=get_main_menu_keyboard()
                )
                return MAIN_MENU
            else:
                await update.message.reply_text("❌ Пожалуйста, введи температуру от 35.0 до 40.0°C")
                return TRACKING_TEMPERATURE
        except ValueError:
            await update.message.reply_text("❌ Пожалуйста, введи число")
            return TRACKING_TEMPERATURE


async def track_discharge_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик отслеживания выделений"""
    query = update.callback_query
    if query:
        await query.answer()
        keyboard = [
            [
                InlineKeyboardButton("Сухо", callback_data="discharge_dry"),
                InlineKeyboardButton("Липкие", callback_data="discharge_sticky")
            ],
            [
                InlineKeyboardButton("Кремовые", callback_data="discharge_creamy"),
                InlineKeyboardButton("Водянистые", callback_data="discharge_watery")
            ],
            [
                InlineKeyboardButton("Яичный белок", callback_data="discharge_egg_white"),
                InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text(
            "💧 Выбери тип выделений:",
            reply_markup=reply_markup
        )
        return TRACKING_DISCHARGE


async def track_activity_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик отслеживания активности"""
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        keyboard = [
            [
                InlineKeyboardButton("🏃 Бег", callback_data="activity_run"),
                InlineKeyboardButton("🚴 Велосипед", callback_data="activity_bike")
            ],
            [
                InlineKeyboardButton("🧘 Йога", callback_data="activity_yoga"),
                InlineKeyboardButton("🏋️ Тренажерный зал", callback_data="activity_gym")
            ],
            [
                InlineKeyboardButton("🚶 Прогулка", callback_data="activity_walk"),
                InlineKeyboardButton("🏊 Плавание", callback_data="activity_swim")
            ],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text(
            "🏃 Выбери тип активности:",
            reply_markup=reply_markup
        )
        return TRACKING_ACTIVITY
    else:
        # Обработка текстового ввода
        try:
            duration = int(update.message.text)
            user_id = update.effective_user.id
            today = datetime.now().strftime("%Y-%m-%d")
            activity_type = context.user_data.get('activity_type', 'other')
            db.create_activity(user_id, today, activity_type, duration if duration > 0 else None)
            
            type_map = {
                "run": "Бег",
                "bike": "Велосипед",
                "yoga": "Йога",
                "gym": "Тренажерный зал",
                "walk": "Прогулка",
                "swim": "Плавание"
            }
            
            duration_text = f" ({duration} мин)" if duration > 0 else ""
            await update.message.reply_text(
                f"✅ Активность сохранена: {type_map.get(activity_type, activity_type)}{duration_text}",
                reply_markup=get_main_menu_keyboard()
            )
            context.user_data.pop('activity_type', None)
            return MAIN_MENU
        except ValueError:
            await update.message.reply_text("❌ Пожалуйста, введи число")
            return TRACKING_ACTIVITY


async def track_sleep_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик отслеживания сна"""
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(
            "😴 Введи количество часов сна (например: 7.5):"
        )
        return TRACKING_SLEEP
    else:
        try:
            hours = float(update.message.text.replace(",", "."))
            if 0 <= hours <= 24:
                user_id = update.effective_user.id
                today = datetime.now().strftime("%Y-%m-%d")
                
                # Спрашиваем о качестве сна
                keyboard = [
                    [
                        InlineKeyboardButton("😊 Хороший", callback_data=f"sleep_quality_good_{hours}"),
                        InlineKeyboardButton("😐 Нормальный", callback_data=f"sleep_quality_normal_{hours}")
                    ],
                    [
                        InlineKeyboardButton("😔 Плохой", callback_data=f"sleep_quality_bad_{hours}"),
                        InlineKeyboardButton("⏭️ Пропустить", callback_data=f"sleep_quality_none_{hours}")
                    ]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await update.message.reply_text(
                    f"✅ Часы сна сохранены: {hours} ч\n\nКак оцениваешь качество сна?",
                    reply_markup=reply_markup
                )
                return TRACKING_SLEEP
            else:
                await update.message.reply_text("❌ Пожалуйста, введи число от 0 до 24")
                return TRACKING_SLEEP
        except ValueError:
            await update.message.reply_text("❌ Пожалуйста, введи число")
            return TRACKING_SLEEP


async def sleep_quality_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик качества сна"""
    query = update.callback_query
    await query.answer()
    
    data = query.data.replace("sleep_quality_", "")
    quality, hours = data.rsplit("_", 1)
    hours = float(hours)
    
    user_id = update.effective_user.id
    today = datetime.now().strftime("%Y-%m-%d")
    
    quality_map = {
        "good": "Хороший",
        "normal": "Нормальный",
        "bad": "Плохой",
        "none": None
    }
    
    db.create_sleep(user_id, today, hours, quality if quality != "none" else None)
    
    quality_text = f", качество: {quality_map.get(quality, quality)}" if quality != "none" else ""
    await safe_edit_message(
        query,
        f"✅ Сон сохранен: {hours} ч{quality_text}"
    )
    return MAIN_MENU


async def track_note_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик заметок"""
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(
            "📝 Введи заметку (можно несколько строк):"
        )
        return TRACKING_NOTE
    else:
        text = update.message.text
        if text:
            user_id = update.effective_user.id
            today = datetime.now().strftime("%Y-%m-%d")
            db.create_note(user_id, today, text)
            await update.message.reply_text(
                "✅ Заметка сохранена!",
                reply_markup=get_main_menu_keyboard()
            )
            return MAIN_MENU


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений"""
    text = update.message.text
    
    if text == "📅 Календарь":
        await show_calendar(update, context)
    elif text == "📊 Статистика":
        await show_statistics(update, context)
    elif text == "➕ Отметить месячные":
        await track_period(update, context)
    elif text == "❤️ Секс":
        await track_sex(update, context)
    elif text == "😊 Настроение":
        await track_mood(update, context)
    elif text == "🤒 Симптомы":
        await track_symptoms(update, context)
    elif text == "👥 Партнеры":
        await show_partners_menu(update, context)
    elif text == "📝 Дополнительно":
        await show_additional_menu(update, context)
    elif text == "⚙️ Настройки":
        await settings(update, context)
    else:
        await update.message.reply_text(
            "Используй кнопки меню для навигации",
            reply_markup=get_main_menu_keyboard()
        )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена текущей операции"""
    await update.message.reply_text(
        "Операция отменена.",
        reply_markup=get_main_menu_keyboard()
    )
    return ConversationHandler.END


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Exception while handling an update: {context.error}", exc_info=context.error)
    
    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Произошла ошибка. Попробуй еще раз или используй команду /start"
            )
        except:
            pass


def main():
    """Запуск бота"""
    # Получаем токен из переменной окружения
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logger.error("TELEGRAM_BOT_TOKEN не установлен!")
        return
    
    # Создаем приложение
    application = Application.builder().token(token).build()
    
    # Инициализируем базу данных
    db.init_db()
    
    # Создаем сервис напоминаний
    bot_instance = application.bot
    reminder_service = ReminderService(bot_instance, db)
    
    # Добавляем обработчики
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            SET_CYCLE_LENGTH: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_cycle_length)],
            SET_PERIOD_LENGTH: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_period_length)],
            MAIN_MENU: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text),
                CallbackQueryHandler(button_callback)
            ],
            TRACKING_SYMPTOMS: [CallbackQueryHandler(symptom_callback)],
            TRACKING_MOOD: [CallbackQueryHandler(mood_callback)],
            TRACKING_SEX: [CallbackQueryHandler(sex_callback)],
            TRACKING_WEIGHT: [MessageHandler(filters.TEXT & ~filters.COMMAND, track_weight_handler)],
            TRACKING_TEMPERATURE: [MessageHandler(filters.TEXT & ~filters.COMMAND, track_temperature_handler)],
            TRACKING_DISCHARGE: [CallbackQueryHandler(button_callback)],
            TRACKING_ACTIVITY: [
                CallbackQueryHandler(button_callback),
                MessageHandler(filters.TEXT & ~filters.COMMAND, track_activity_handler)
            ],
            TRACKING_SLEEP: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, track_sleep_handler),
                CallbackQueryHandler(sleep_quality_callback)
            ],
            TRACKING_NOTE: [MessageHandler(filters.TEXT & ~filters.COMMAND, track_note_handler)],
            PARTNER_MENU: [CallbackQueryHandler(button_callback)],
            ADD_PARTNER: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_partner_handler)],
            SETTINGS: [
                CallbackQueryHandler(button_callback),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
            ]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_message=True,  # Изменено на True для правильной обработки callback
        per_chat=True,
        per_user=True
    )
    
    # Добавляем ConversationHandler ПЕРВЫМ
    application.add_handler(conv_handler)
    
    # Добавляем обработчик текстовых сообщений
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    # Добавляем обработчик ошибок
    application.add_error_handler(error_handler)
    
    # Включаем логирование для отладки
    logging.getLogger("telegram").setLevel(logging.INFO)
    
    # Запускаем сервис напоминаний
    async def post_init(application: Application):
        await reminder_service.start()
    
    application.post_init = post_init
    
    # Запускаем бота
    logger.info("Бот запущен...")
    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True
    )


if __name__ == "__main__":
    main()

