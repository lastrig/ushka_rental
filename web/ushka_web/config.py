import os

from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
PORT = int(os.getenv("PORT", "8080"))
STORAGE_SECRET = os.getenv("WEB_STORAGE_SECRET", "change-me-in-env")
TIMEZONE = os.getenv("TIMEZONE", "Asia/Omsk")
CURRENCY = os.getenv("CURRENCY", "₽")
CONTACT_PHONE = os.getenv("CONTACT_PHONE", "+7 (900) 000-00-00")
CONTACT_HOURS = os.getenv("CONTACT_HOURS", "Ежедневно с 9:00 до 21:00")
