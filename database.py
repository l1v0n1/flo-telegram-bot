import sqlite3
import os
from datetime import datetime, timedelta
from typing import List, Optional
from models import (
    User, Cycle, Symptom, Mood, SexActivity, Partner,
    Weight, BasalTemperature, Discharge, Activity, Sleep, Note
)


class Database:
    def __init__(self, db_path: str = "flo_bot.db"):
        self.db_path = db_path
        self.init_db()
    
    def get_connection(self):
        """Получить соединение с базой данных"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def init_db(self):
        """Инициализация базы данных"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Таблица пользователей
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT,
                cycle_length INTEGER DEFAULT 28,
                period_length INTEGER DEFAULT 5,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Таблица циклов
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cycles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица симптомов
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS symptoms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                name TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица настроения
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS moods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                mood TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица сексуальной активности
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sex_activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                protection TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица партнеров
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS partners (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                partner_user_id INTEGER NOT NULL,
                partner_name TEXT NOT NULL,
                access_level TEXT DEFAULT 'read',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                UNIQUE(user_id, partner_user_id)
            )
        """)
        
        # Обновляем таблицу users для добавления partner_id
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN partner_id INTEGER")
        except sqlite3.OperationalError:
            pass  # Колонка уже существует
        
        # Таблица веса
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS weight (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                weight REAL NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица базальной температуры
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS basal_temperature (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                temperature REAL NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица выделений
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS discharge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                type TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица физической активности
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                type TEXT NOT NULL,
                duration INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица сна
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sleep (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                hours REAL NOT NULL,
                quality TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Таблица заметок
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        conn.commit()
        conn.close()
    
    def create_user(self, user_id: int, username: str):
        """Создать нового пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO users (id, username) VALUES (?, ?)",
            (user_id, username)
        )
        conn.commit()
        conn.close()
    
    def get_user(self, user_id: int) -> Optional[User]:
        """Получить пользователя по ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            # Проверяем наличие колонки partner_id (может отсутствовать в старых базах)
            partner_id = None
            try:
                if 'partner_id' in row.keys():
                    partner_id = row['partner_id']
            except (KeyError, AttributeError):
                pass
            
            return User(
                id=row['id'],
                username=row['username'],
                cycle_length=row['cycle_length'],
                period_length=row['period_length'],
                partner_id=partner_id,
                created_at=row['created_at']
            )
        return None
    
    def update_user_cycle_length(self, user_id: int, cycle_length: int):
        """Обновить длину цикла пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET cycle_length = ? WHERE id = ?",
            (cycle_length, user_id)
        )
        conn.commit()
        conn.close()
    
    def update_user_period_length(self, user_id: int, period_length: int):
        """Обновить длину менструации пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET period_length = ? WHERE id = ?",
            (period_length, user_id)
        )
        conn.commit()
        conn.close()
    
    def create_cycle(self, user_id: int, start_date: str):
        """Создать новый цикл"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Деактивируем предыдущие активные циклы
        cursor.execute(
            "UPDATE cycles SET is_active = 0 WHERE user_id = ? AND is_active = 1",
            (user_id,)
        )
        
        # Создаем новый цикл
        cursor.execute(
            "INSERT INTO cycles (user_id, start_date, is_active) VALUES (?, ?, 1)",
            (user_id, start_date)
        )
        conn.commit()
        conn.close()
    
    def get_active_cycle(self, user_id: int) -> Optional[Cycle]:
        """Получить активный цикл пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM cycles WHERE user_id = ? AND is_active = 1 ORDER BY id DESC LIMIT 1",
            (user_id,)
        )
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return Cycle(
                id=row['id'],
                user_id=row['user_id'],
                start_date=row['start_date'],
                end_date=row['end_date'],
                is_active=bool(row['is_active']),
                created_at=row['created_at']
            )
        return None
    
    def get_last_cycle(self, user_id: int) -> Optional[Cycle]:
        """Получить последний цикл пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM cycles WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,)
        )
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return Cycle(
                id=row['id'],
                user_id=row['user_id'],
                start_date=row['start_date'],
                end_date=row['end_date'],
                is_active=bool(row['is_active']),
                created_at=row['created_at']
            )
        return None
    
    def get_user_cycles(self, user_id: int) -> List[Cycle]:
        """Получить все циклы пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM cycles WHERE user_id = ? ORDER BY id DESC",
            (user_id,)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Cycle(
                id=row['id'],
                user_id=row['user_id'],
                start_date=row['start_date'],
                end_date=row['end_date'],
                is_active=bool(row['is_active']),
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    def end_cycle(self, cycle_id: int, end_date: str):
        """Завершить цикл"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE cycles SET end_date = ?, is_active = 0 WHERE id = ?",
            (end_date, cycle_id)
        )
        conn.commit()
        conn.close()
    
    def create_symptom(self, user_id: int, date: str, name: str):
        """Создать запись о симптоме"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO symptoms (user_id, date, name) VALUES (?, ?, ?)",
            (user_id, date, name)
        )
        conn.commit()
        conn.close()
    
    def get_recent_symptoms(self, user_id: int, days: int = 30) -> List[Symptom]:
        """Получить симптомы за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM symptoms WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Symptom(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                name=row['name'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    def create_mood(self, user_id: int, date: str, mood: str):
        """Создать запись о настроении"""
        conn = self.get_connection()
        cursor = conn.cursor()
        # Удаляем старое настроение за этот день, если есть
        cursor.execute(
            "DELETE FROM moods WHERE user_id = ? AND date = ?",
            (user_id, date)
        )
        cursor.execute(
            "INSERT INTO moods (user_id, date, mood) VALUES (?, ?, ?)",
            (user_id, date, mood)
        )
        conn.commit()
        conn.close()
    
    def get_recent_moods(self, user_id: int, days: int = 30) -> List[Mood]:
        """Получить настроения за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM moods WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Mood(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                mood=row['mood'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    # Методы для сексуальной активности
    def create_sex_activity(self, user_id: int, date: str, protection: Optional[str] = None):
        """Создать запись о сексуальной активности"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO sex_activity (user_id, date, protection) VALUES (?, ?, ?)",
            (user_id, date, protection)
        )
        conn.commit()
        conn.close()
    
    def get_sex_activity(self, user_id: int, date: str) -> Optional[SexActivity]:
        """Получить запись о сексуальной активности за дату"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM sex_activity WHERE user_id = ? AND date = ?",
            (user_id, date)
        )
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return SexActivity(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                protection=row['protection'],
                created_at=row['created_at']
            )
        return None
    
    def get_recent_sex_activity(self, user_id: int, days: int = 30) -> List[SexActivity]:
        """Получить сексуальную активность за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM sex_activity WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            SexActivity(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                protection=row['protection'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    def delete_sex_activity(self, user_id: int, date: str):
        """Удалить запись о сексуальной активности"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM sex_activity WHERE user_id = ? AND date = ?",
            (user_id, date)
        )
        conn.commit()
        conn.close()
    
    # Методы для партнеров
    def add_partner(self, user_id: int, partner_user_id: int, partner_name: str, access_level: str = "read"):
        """Добавить партнера"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO partners (user_id, partner_user_id, partner_name, access_level) VALUES (?, ?, ?, ?)",
            (user_id, partner_user_id, partner_name, access_level)
        )
        conn.commit()
        conn.close()
    
    def get_partners(self, user_id: int) -> List[Partner]:
        """Получить список партнеров пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM partners WHERE user_id = ?",
            (user_id,)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Partner(
                id=row['id'],
                user_id=row['user_id'],
                partner_user_id=row['partner_user_id'],
                partner_name=row['partner_name'],
                access_level=row['access_level'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    def get_user_by_partner(self, partner_user_id: int) -> Optional[int]:
        """Получить ID пользователя по ID партнера"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT user_id FROM partners WHERE partner_user_id = ? LIMIT 1",
            (partner_user_id,)
        )
        row = cursor.fetchone()
        conn.close()
        
        return row['user_id'] if row else None
    
    def remove_partner(self, user_id: int, partner_user_id: int):
        """Удалить партнера"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM partners WHERE user_id = ? AND partner_user_id = ?",
            (user_id, partner_user_id)
        )
        conn.commit()
        conn.close()
    
    # Методы для веса
    def create_weight(self, user_id: int, date: str, weight: float):
        """Создать запись о весе"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM weight WHERE user_id = ? AND date = ?",
            (user_id, date)
        )
        cursor.execute(
            "INSERT INTO weight (user_id, date, weight) VALUES (?, ?, ?)",
            (user_id, date, weight)
        )
        conn.commit()
        conn.close()
    
    def get_recent_weight(self, user_id: int, days: int = 90) -> List[Weight]:
        """Получить вес за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM weight WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Weight(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                weight=row['weight'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    # Методы для базальной температуры
    def create_basal_temperature(self, user_id: int, date: str, temperature: float):
        """Создать запись о базальной температуре"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM basal_temperature WHERE user_id = ? AND date = ?",
            (user_id, date)
        )
        cursor.execute(
            "INSERT INTO basal_temperature (user_id, date, temperature) VALUES (?, ?, ?)",
            (user_id, date, temperature)
        )
        conn.commit()
        conn.close()
    
    def get_recent_basal_temperature(self, user_id: int, days: int = 30) -> List[BasalTemperature]:
        """Получить базальную температуру за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM basal_temperature WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            BasalTemperature(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                temperature=row['temperature'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    # Методы для выделений
    def create_discharge(self, user_id: int, date: str, discharge_type: str):
        """Создать запись о выделениях"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM discharge WHERE user_id = ? AND date = ?",
            (user_id, date)
        )
        cursor.execute(
            "INSERT INTO discharge (user_id, date, type) VALUES (?, ?, ?)",
            (user_id, date, discharge_type)
        )
        conn.commit()
        conn.close()
    
    def get_recent_discharge(self, user_id: int, days: int = 30) -> List[Discharge]:
        """Получить выделения за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM discharge WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Discharge(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                type=row['type'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    # Методы для физической активности
    def create_activity(self, user_id: int, date: str, activity_type: str, duration: Optional[int] = None):
        """Создать запись о физической активности"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO activity (user_id, date, type, duration) VALUES (?, ?, ?, ?)",
            (user_id, date, activity_type, duration)
        )
        conn.commit()
        conn.close()
    
    def get_recent_activity(self, user_id: int, days: int = 30) -> List[Activity]:
        """Получить активность за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM activity WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Activity(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                type=row['type'],
                duration=row['duration'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    # Методы для сна
    def create_sleep(self, user_id: int, date: str, hours: float, quality: Optional[str] = None):
        """Создать запись о сне"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM sleep WHERE user_id = ? AND date = ?",
            (user_id, date)
        )
        cursor.execute(
            "INSERT INTO sleep (user_id, date, hours, quality) VALUES (?, ?, ?, ?)",
            (user_id, date, hours, quality)
        )
        conn.commit()
        conn.close()
    
    def get_recent_sleep(self, user_id: int, days: int = 30) -> List[Sleep]:
        """Получить сон за последние N дней"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT * FROM sleep WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, cutoff_date)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Sleep(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                hours=row['hours'],
                quality=row['quality'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    # Методы для заметок
    def create_note(self, user_id: int, date: str, text: str):
        """Создать заметку"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO notes (user_id, date, text) VALUES (?, ?, ?)",
            (user_id, date, text)
        )
        conn.commit()
        conn.close()
    
    def get_notes(self, user_id: int, date: Optional[str] = None) -> List[Note]:
        """Получить заметки"""
        conn = self.get_connection()
        cursor = conn.cursor()
        if date:
            cursor.execute(
                "SELECT * FROM notes WHERE user_id = ? AND date = ? ORDER BY created_at DESC",
                (user_id, date)
            )
        else:
            cursor.execute(
                "SELECT * FROM notes WHERE user_id = ? ORDER BY date DESC, created_at DESC",
                (user_id,)
            )
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Note(
                id=row['id'],
                user_id=row['user_id'],
                date=row['date'],
                text=row['text'],
                created_at=row['created_at']
            )
            for row in rows
        ]
    
    def delete_note(self, note_id: int):
        """Удалить заметку"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
        conn.close()

