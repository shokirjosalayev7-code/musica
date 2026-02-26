import os
from dotenv import load_dotenv

load_dotenv()

# ── Bot Token ──
TOKEN = os.getenv("BOT_TOKEN", "")

if not TOKEN:
    raise ValueError(
        "❌ BOT_TOKEN topilmadi!\n"
        "1. @BotFather ga /newbot yuboring\n"
        "2. Token oling\n"
        "3. .env fayliga BOT_TOKEN=your_token qo'shing\n"
        "4. Botni qayta ishga tushiring"
    )

# ── Admin IDs ──
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()]

# ── Yuklab olish ──
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
DOWNLOAD_TIMEOUT = int(os.getenv("DOWNLOAD_TIMEOUT", "300"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "5"))
RETRY_ATTEMPTS = int(os.getenv("RETRY_ATTEMPTS", "3"))
SEARCH_COUNT = int(os.getenv("SEARCH_COUNT", "7"))

# ── Rate Limit ──
RATE_LIMIT_SECONDS = int(os.getenv("RATE_LIMIT", "3"))

# ── Log ──
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
