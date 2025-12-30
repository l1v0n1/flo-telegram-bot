import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
from telegram import Bot
from database import Database

logger = logging.getLogger(__name__)


class ReminderService:
    def __init__(self, bot: Bot, db: Database):
        self.bot = bot
        self.db = db
        self.running = False
        self.task = None
    
    async def check_and_send_reminders(self):
        """Проверка и отправка напоминаний"""
        while self.running:
            try:
                # Получаем всех пользователей
                conn = self.db.get_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users")
                users = cursor.fetchall()
                conn.close()
                
                today = datetime.now().date()
                
                for user_row in users:
                    try:
                        user_id = user_row['id']
                        user = self.db.get_user(user_id)
                        
                        if not user:
                            continue
                        
                        last_cycle = self.db.get_last_cycle(user_id)
                        if not last_cycle:
                            continue
                        
                        cycle_length = user.cycle_length or 28
                        period_length = user.period_length or 5
                        
                        last_period_start = datetime.strptime(last_cycle.start_date, "%Y-%m-%d").date()
                        next_period_start = last_period_start + timedelta(days=cycle_length)
                        ovulation_date = next_period_start - timedelta(days=14)
                        
                        days_to_period = (next_period_start - today).days
                        days_to_ovulation = (ovulation_date - today).days
                        
                        # Напоминание за 3 дня до менструации
                        if days_to_period == 3:
                            await self.bot.send_message(
                                user_id,
                                f"🔔 Напоминание: менструация ожидается через 3 дня ({next_period_start.strftime('%d.%m.%Y')})"
                            )
                        
                        # Напоминание за 1 день до менструации
                        elif days_to_period == 1:
                            await self.bot.send_message(
                                user_id,
                                f"🔔 Напоминание: менструация ожидается завтра ({next_period_start.strftime('%d.%m.%Y')})"
                            )
                        
                        # Напоминание об овуляции за 2 дня
                        elif days_to_ovulation == 2:
                            await self.bot.send_message(
                                user_id,
                                f"🔔 Напоминание: овуляция ожидается через 2 дня ({ovulation_date.strftime('%d.%m.%Y')})"
                            )
                        
                        # Напоминание об овуляции в день
                        elif days_to_ovulation == 0:
                            await self.bot.send_message(
                                user_id,
                                f"🔔 Сегодня ожидается овуляция ({ovulation_date.strftime('%d.%m.%Y')}) - период высокой фертильности"
                            )
                    except Exception as e:
                        logger.error(f"Ошибка при отправке напоминания пользователю {user_id}: {e}")
                        continue
                
                # Проверяем каждый час
                await asyncio.sleep(3600)
                
            except Exception as e:
                logger.error(f"Ошибка в напоминаниях: {e}")
                await asyncio.sleep(3600)
    
    async def start(self):
        """Запустить сервис напоминаний"""
        self.running = True
        self.task = asyncio.create_task(self.check_and_send_reminders())
        logger.info("Сервис напоминаний запущен")
    
    def stop(self):
        """Остановить сервис напоминаний"""
        self.running = False
        if self.task:
            self.task.cancel()
        logger.info("Сервис напоминаний остановлен")

