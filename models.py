from dataclasses import dataclass
from typing import Optional


@dataclass
class User:
    id: int
    username: str
    cycle_length: Optional[int] = None
    period_length: Optional[int] = None
    partner_id: Optional[int] = None  # ID партнера для доступа к данным
    created_at: Optional[str] = None


@dataclass
class Cycle:
    id: int
    user_id: int
    start_date: str
    end_date: Optional[str] = None
    is_active: bool = True
    created_at: Optional[str] = None


@dataclass
class Symptom:
    id: int
    user_id: int
    date: str
    name: str
    created_at: Optional[str] = None


@dataclass
class Mood:
    id: int
    user_id: int
    date: str
    mood: str
    created_at: Optional[str] = None


@dataclass
class SexActivity:
    id: int
    user_id: int
    date: str
    protection: Optional[str] = None  # "condom", "pill", "none", etc.
    created_at: Optional[str] = None


@dataclass
class Partner:
    id: int
    user_id: int  # ID основного пользователя
    partner_user_id: int  # ID партнера в Telegram
    partner_name: str
    access_level: str = "read"  # "read" или "full"
    created_at: Optional[str] = None


@dataclass
class Weight:
    id: int
    user_id: int
    date: str
    weight: float
    created_at: Optional[str] = None


@dataclass
class BasalTemperature:
    id: int
    user_id: int
    date: str
    temperature: float
    created_at: Optional[str] = None


@dataclass
class Discharge:
    id: int
    user_id: int
    date: str
    type: str  # "dry", "sticky", "creamy", "watery", "egg_white"
    created_at: Optional[str] = None


@dataclass
class Activity:
    id: int
    user_id: int
    date: str
    type: str  # "sport", "walk", "yoga", etc.
    duration: Optional[int] = None  # в минутах
    created_at: Optional[str] = None


@dataclass
class Sleep:
    id: int
    user_id: int
    date: str
    hours: float
    quality: Optional[str] = None  # "good", "bad", "normal"
    created_at: Optional[str] = None


@dataclass
class Note:
    id: int
    user_id: int
    date: str
    text: str
    created_at: Optional[str] = None

