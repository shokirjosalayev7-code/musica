"""
🎵 Telegram Music Bot — Professional Edition
YouTube'dan qo'shiqlarni qidirish va MP3 formatida yuklab olish

Xususiyatlar:
  • yt-dlp bilan mustahkam integratsiya (retry, timeout, fallback)
  • Concurrent yuklamalar cheklovi (semaphore)
  • Rate limiting (spam himoyasi)
  • FFmpeg mavjudligini tekshirish
  • Thumbnail (muqova rasmi) yuborish
  • Yuklab olish tarixi va statistika
  • Admin panel (/stats)
  • Professional logging (fayl + konsol)
  • Graceful shutdown

aiogram 3.x  •  yt-dlp  •  Python 3.10+
"""

import asyncio
import logging
import logging.handlers
import os
import re
import shutil
import signal
import sys
import tempfile
import time
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    URLInputFile,
)

import yt_dlp

# ═══════════════════════════════════════════════════════════════════════════════
# KONFIGURATSIYA
# ═══════════════════════════════════════════════════════════════════════════════

load_dotenv()

# ── Bot ──
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
if not BOT_TOKEN:
    sys.exit("❌  BOT_TOKEN .env faylida topilmadi!")

ADMIN_IDS: list[int] = [
    int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
]

# ── Yuklab olish sozlamalari ──
MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
DOWNLOAD_TIMEOUT: int = int(os.getenv("DOWNLOAD_TIMEOUT", "300"))        # 5 daqiqa
MAX_CONCURRENT_DOWNLOADS: int = int(os.getenv("MAX_CONCURRENT", "5"))
RETRY_ATTEMPTS: int = int(os.getenv("RETRY_ATTEMPTS", "3"))
RETRY_DELAY: float = float(os.getenv("RETRY_DELAY", "2.0"))
SEARCH_RESULTS_COUNT: int = int(os.getenv("SEARCH_COUNT", "7"))

# ── Rate limiting ──
RATE_LIMIT_SECONDS: int = int(os.getenv("RATE_LIMIT", "3"))

# ── Loglar ──
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_DIR: Path = Path(os.getenv("LOG_DIR", "logs"))
TEMP_DIR: Path = Path(tempfile.gettempdir()) / "music_bot_downloads"

# ═══════════════════════════════════════════════════════════════════════════════
# LOGGING — Professional Setup (fayl + konsol)
# ═══════════════════════════════════════════════════════════════════════════════

LOG_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)

_log_fmt = logging.Formatter(
    fmt="%(asctime)s │ %(levelname)-8s │ %(name)-20s │ %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# Konsolga chiqarish
_console = logging.StreamHandler(sys.stdout)
_console.setFormatter(_log_fmt)
_console.setLevel(logging.INFO)

# Faylga yozish (kunlik rotatsiya, 7 kun saqlash)
_file_handler = logging.handlers.TimedRotatingFileHandler(
    LOG_DIR / "music_bot.log",
    when="midnight",
    backupCount=7,
    encoding="utf-8",
)
_file_handler.setFormatter(_log_fmt)
_file_handler.setLevel(logging.DEBUG)

logging.basicConfig(level=getattr(logging, LOG_LEVEL, logging.INFO), handlers=[_console, _file_handler])
logger = logging.getLogger("music_bot")

# yt-dlp loglarini pasaytirish
logging.getLogger("yt_dlp").setLevel(logging.WARNING)

# ═══════════════════════════════════════════════════════════════════════════════
# BOT VA DISPATCHER
# ═══════════════════════════════════════════════════════════════════════════════

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
router = Router(name="music")
dp.include_router(router)

# ═══════════════════════════════════════════════════════════════════════════════
# STATISTIKA VA IN-MEMORY STORAGE
# ═══════════════════════════════════════════════════════════════════════════════

class BotStats:
    """Bot uchun yig'ilgan statistika"""

    def __init__(self) -> None:
        self.started_at: datetime = datetime.now()
        self.total_searches: int = 0
        self.total_downloads: int = 0
        self.failed_downloads: int = 0
        self.unique_users: set[int] = set()
        self.download_history: list[dict] = []          # oxirgi 200 ta
        self.search_cache: Dict[int, list[dict]] = {}   # user_id -> natijalar
        self._rate_limits: Dict[int, float] = {}        # user_id -> last_request_ts

    # ── Rate Limiter ──
    def check_rate_limit(self, user_id: int) -> Tuple[bool, int]:
        """True=ruxsat, False=bloklangan. Ikkinchi qiymat — qolgan vaqt (sekund)."""
        now = time.time()
        last = self._rate_limits.get(user_id, 0)
        diff = now - last
        if diff < RATE_LIMIT_SECONDS:
            remaining = int(RATE_LIMIT_SECONDS - diff) + 1
            return False, remaining
        self._rate_limits[user_id] = now
        return True, 0

    def register_user(self, user_id: int) -> None:
        self.unique_users.add(user_id)

    def log_download(self, user_id: int, title: str, video_id: str) -> None:
        self.total_downloads += 1
        record = {
            "user_id": user_id,
            "title": title,
            "video_id": video_id,
            "time": datetime.now().isoformat(),
        }
        self.download_history.append(record)
        if len(self.download_history) > 200:
            self.download_history = self.download_history[-200:]

    @property
    def uptime(self) -> str:
        delta = datetime.now() - self.started_at
        hours, remainder = divmod(int(delta.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours}s {minutes}d {seconds}s"


stats = BotStats()

# ═══════════════════════════════════════════════════════════════════════════════
# YT-DLP ENGINE — Mustahkam qidirish va yuklab olish
# ═══════════════════════════════════════════════════════════════════════════════

# Concurrent download limiter
_download_semaphore = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)
_thread_pool = ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DOWNLOADS + 2)


def _check_ffmpeg() -> bool:
    """FFmpeg o'rnatilganligini tekshirish."""
    return shutil.which("ffmpeg") is not None


HAS_FFMPEG: bool = _check_ffmpeg()
if not HAS_FFMPEG:
    logger.warning("⚠️  FFmpeg topilmadi! Audio konvertatsiya ishlamasligi mumkin.")
    logger.warning("   O'rnatish: https://ffmpeg.org/download.html")


def _yt_dlp_search_opts() -> dict:
    """Qidirish uchun yt-dlp sozlamalari."""
    return {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "ignoreerrors": False,  # Xatolarni aniq ko'rish uchun
        "no_color": True,
        "geo_bypass": True,
        "nocheckcertificate": True,
        "socket_timeout": 20,
        "headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        },
    }


def _yt_dlp_download_opts(output_path: str) -> dict:
    """Yuklab olish uchun yt-dlp sozlamalari — barcha edge-case'lar uchun."""
    opts: dict[str, Any] = {
        "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
        "outtmpl": output_path,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": False,
        "no_color": True,
        "geo_bypass": True,
        "source_address": "0.0.0.0",
        "socket_timeout": 30,
        "retries": RETRY_ATTEMPTS,
        "fragment_retries": RETRY_ATTEMPTS,
        "file_access_retries": RETRY_ATTEMPTS,
        "extractor_retries": RETRY_ATTEMPTS,
        # Hajm chegarasi
        "max_filesize": MAX_FILE_SIZE_MB * 1024 * 1024,
        # HTTP sozlamalari
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
        # Thumbnail
        "writethumbnail": True,
        "embedthumbnail": False,
    }

    # FFmpeg mavjud bo'lsa — MP3 ga konvertatsiya
    if HAS_FFMPEG:
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            },
        ]
    else:
        opts["format"] = "bestaudio[ext=m4a]/bestaudio/best"

    return opts


def _sync_search(query: str, count: int) -> list[dict]:
    """
    YouTube qidirish (synchronous — executor ichida chaqiriladi).
    Natija: [{"id", "title", "duration", "channel", "view_count", "thumbnail", "url"}, ...]
    """
    search_str = f"ytsearch{count * 2}:{query}"
    logger.debug(f"🔍 YouTube qidiruv boshlandi: {search_str}")
    
    with yt_dlp.YoutubeDL(_yt_dlp_search_opts()) as ydl:
        try:
            data = ydl.extract_info(search_str, download=False)
            if not data:
                logger.warning("⚠️ YouTube'dan hech qanday ma'lumot qaytmadi.")
                return []
            
            entries = data.get("entries") or []
            logger.info(f"🔎 Topilgan jami natijalar: {len(entries)}")

            results: list[dict] = []
            seen_ids: set[str] = set()

            for entry in entries:
                if not entry:
                    continue
                
                # ID olish (har xil formatlarda bo'lishi mumkin)
                vid = entry.get("id") or entry.get("video_id")
                if not vid or vid in seen_ids:
                    continue
                
                seen_ids.add(vid)
                duration = int(entry.get("duration") or 0)

                # podcast/mix emasligini tekshirish (ixtiyoriy)
                if duration > 1500: # 25 daqiqa
                    continue

                results.append({
                    "id": vid,
                    "title": entry.get("title") or entry.get("display_id") or "Nomsiz",
                    "duration": duration,
                    "channel": entry.get("channel") or entry.get("uploader") or entry.get("uploader_id") or "—",
                    "view_count": entry.get("view_count") or 0,
                    "thumbnail": entry.get("thumbnail") or (entry.get("thumbnails")[-1].get("url") if entry.get("thumbnails") else ""),
                    "url": f"https://www.youtube.com/watch?v={vid}",
                })
                
                if len(results) >= count:
                    break

            return results
        except Exception as e:
            logger.error(f"❌ _sync_search xatosi: {e}")
            return []


def _sync_download(url: str, output_path: str) -> dict:
    """
    Audio yuklab olish (synchronous — executor ichida chaqiriladi).
    Natija: {"file_path": str, "title": str, "duration": int, "thumbnail": str}
    """
    opts = _yt_dlp_download_opts(output_path)

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if info is None:
            raise RuntimeError("yt-dlp hech qanday ma'lumot qaytarmadi")

        title = info.get("title", "Nomsiz")
        duration = info.get("duration", 0)
        thumbnail = info.get("thumbnail", "")

        # Yuklab olingan fayl yo'lini aniqlash
        if HAS_FFMPEG:
            expected = f"{output_path}.mp3"
        else:
            ext = info.get("ext", "m4a")
            expected = f"{output_path}.{ext}"

        # Fallback: papkadan topish
        if not os.path.exists(expected):
            parent = os.path.dirname(output_path)
            base = os.path.basename(output_path)
            for f in os.listdir(parent):
                if f.startswith(base):
                    expected = os.path.join(parent, f)
                    break

        return {
            "file_path": expected,
            "title": title,
            "duration": duration,
            "thumbnail": thumbnail,
        }


async def search_youtube(query: str, count: int = SEARCH_RESULTS_COUNT) -> list[dict]:
    """YouTube'da qo'shiq qidirish (async, non-blocking)."""
    loop = asyncio.get_running_loop()
    try:
        return await asyncio.wait_for(
            loop.run_in_executor(_thread_pool, _sync_search, query, count),
            timeout=60,
        )
    except asyncio.TimeoutError:
        logger.error("Qidiruv vaqti tugadi (timeout 60s)")
        return []
    except Exception as e:
        logger.error(f"YouTube qidiruv xatosi: {e}")
        return []


async def download_audio(url: str, user_id: int) -> Optional[dict]:
    """
    Audio yuklab olish (async, semaphore bilan cheklangan).
    Retry mexanizmi ichiga o'rnatilgan.
    Natija: {"file_path", "title", "duration", "thumbnail"} yoki None
    """
    download_id = uuid.uuid4().hex[:8]
    output_path = str(TEMP_DIR / f"{user_id}_{download_id}")

    async with _download_semaphore:
        loop = asyncio.get_running_loop()

        for attempt in range(1, RETRY_ATTEMPTS + 1):
            try:
                logger.info(f"⬇️  Yuklab olish #{attempt}/{RETRY_ATTEMPTS} | user={user_id} | {url}")
                result = await asyncio.wait_for(
                    loop.run_in_executor(_thread_pool, _sync_download, url, output_path),
                    timeout=DOWNLOAD_TIMEOUT,
                )

                file_path = result.get("file_path", "")
                if not os.path.exists(file_path):
                    raise FileNotFoundError(f"Fayl topilmadi: {file_path}")

                file_size = os.path.getsize(file_path)
                if file_size > MAX_FILE_SIZE_MB * 1024 * 1024:
                    os.remove(file_path)
                    raise ValueError(f"Fayl hajmi {file_size / 1024 / 1024:.1f} MB — cheklovdan oshdi")

                if file_size < 10_000:  # 10 KB dan kichik — buzilgan
                    os.remove(file_path)
                    raise ValueError("Yuklab olingan fayl juda kichik — buzilgan bo'lishi mumkin")

                logger.info(f"✅ Muvaffaqiyatli yuklandi: {result['title']} ({file_size / 1024 / 1024:.1f} MB)")
                return result

            except asyncio.TimeoutError:
                logger.warning(f"⏱️  Timeout (urinish {attempt}/{RETRY_ATTEMPTS})")
            except Exception as e:
                logger.warning(f"⚠️  Xato (urinish {attempt}/{RETRY_ATTEMPTS}): {e}")

            if attempt < RETRY_ATTEMPTS:
                await asyncio.sleep(RETRY_DELAY * attempt)

        # Barcha urinishlar muvaffaqiyatsiz
        logger.error(f"❌ Yuklash muvaffaqiyatsiz: {url} (barcha {RETRY_ATTEMPTS} urinish)")
        stats.failed_downloads += 1
        return None


def cleanup_temp_file(file_path: str) -> None:
    """Vaqtinchalik faylni xavfsiz o'chirish."""
    try:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
            logger.debug(f"🗑️  Tozalandi: {file_path}")
        # Thumbnail ham o'chirish
        for ext in (".jpg", ".png", ".webp"):
            thumb = file_path.rsplit(".", 1)[0] + ext if "." in file_path else file_path + ext
            if os.path.exists(thumb):
                os.remove(thumb)
    except OSError:
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# YORDAMCHI FUNKSIYALAR
# ═══════════════════════════════════════════════════════════════════════════════

def format_duration(seconds: int) -> str:
    """Sekundlarni MM:SS yoki HH:MM:SS formatga o'tkazish."""
    if not seconds or seconds <= 0:
        return "—:——"
    if seconds >= 3600:
        h, remainder = divmod(seconds, 3600)
        m, s = divmod(remainder, 60)
        return f"{h}:{m:02d}:{s:02d}"
    m, s = divmod(seconds, 60)
    return f"{m}:{s:02d}"


def format_views(count: int) -> str:
    """Ko'rishlar sonini ixcham formatda ko'rsatish."""
    if count >= 1_000_000_000:
        return f"{count / 1_000_000_000:.1f}B"
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M"
    if count >= 1_000:
        return f"{count / 1_000:.1f}K"
    return str(count)


def sanitize_filename(name: str) -> str:
    """Fayl nomi uchun ruxsat etilmagan belgilarni tozalash."""
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    name = name.strip(". ")
    return name[:100] or "audio"


def human_size(size_bytes: int) -> str:
    """Bayt hajmini o'qiladigan formatga o'tkazish."""
    for unit in ("B", "KB", "MB", "GB"):
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024  # type: ignore[assignment]
    return f"{size_bytes:.1f} TB"


# ═══════════════════════════════════════════════════════════════════════════════
# KLAVIATURALAR
# ═══════════════════════════════════════════════════════════════════════════════

def kb_main() -> ReplyKeyboardMarkup:
    """Asosiy menyu."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎵 Qo'shiq Qidirish")],
            [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="💡 Yordam")],
        ],
        resize_keyboard=True,
    )


def kb_cancel() -> ReplyKeyboardMarkup:
    """Bekor qilish tugmasi."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True,
    )


def kb_search_results(results: list[dict]) -> InlineKeyboardMarkup:
    """Qidiruv natijalari inline tugmalari."""
    buttons: list[list[InlineKeyboardButton]] = []
    for i, r in enumerate(results):
        title_short = r["title"][:42]
        dur = format_duration(r["duration"])
        views = format_views(r["view_count"])

        buttons.append([
            InlineKeyboardButton(
                text=f"{'🎵'} {title_short} [{dur}] 👁{views}",
                callback_data=f"dl:{i}",
            )
        ])

    buttons.append([
        InlineKeyboardButton(text="❌ Yopish", callback_data="close_results"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def kb_after_download() -> InlineKeyboardMarkup:
    """Yuklab olingandan keyin tugmalar."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔍 Yana qidirish", callback_data="search_again"),
            InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="go_home"),
        ],
    ])


# ═══════════════════════════════════════════════════════════════════════════════
# FSM — XOLATLAR
# ═══════════════════════════════════════════════════════════════════════════════

class MusicStates(StatesGroup):
    waiting_for_query = State()


# ═══════════════════════════════════════════════════════════════════════════════
# HANDLERLAR — Asosiy komandalar
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Bot bilan tanishish."""
    await state.clear()
    stats.register_user(message.from_user.id)

    text = (
        "🎵 <b>Qo'shiq Botiga Xush Kelibsiz!</b>\n\n"
        "YouTube'dan istalgan qo'shiqni qidiring va\n"
        "MP3 formatida yuklab oling — <b>bepul va tezkor!</b>\n\n"
        "📌 <b>Qanday ishlatish:</b>\n"
        "  • <code>/search qo'shiq nomi</code> — qidirish\n"
        "  • 🎵 <b>Qo'shiq Qidirish</b> tugmasini bosing\n"
        "  • Yoki to'g'ridan-to'g'ri qo'shiq nomini yozing!\n\n"
        "🚀 <i>Tezkor, ishonchli va qulay!</i>"
    )
    await message.answer(text, reply_markup=kb_main())


@router.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext) -> None:
    """Yordam."""
    await state.clear()
    text = (
        "💡 <b>Yordam — Qo'shiq Bot</b>\n\n"
        "<b>Komandalar:</b>\n"
        "  /start — Bosh sahifa\n"
        "  /search <i>nom</i> — Qo'shiq qidirish\n"
        "  /help — Yordam (shu xabar)\n"
        "  /about — Bot haqida\n\n"
        "<b>Tugmalar:</b>\n"
        "  🎵 Qo'shiq Qidirish — Qo'shiq nomini kiriting\n"
        "  📊 Statistika — Bot statistikasi\n"
        "  💡 Yordam — Shu xabar\n\n"
        "<b>Misollar:</b>\n"
        "  <code>/search Shahzoda Billur</code>\n"
        "  <code>/search Imagine Dragons Believer</code>\n"
        "  <code>/search Sardor Mamadaliyev</code>\n\n"
        "<b>Eslatmalar:</b>\n"
        "  ✅ Qo'shiq MP3 formatida, 320 kbps sifatda yuboriladi\n"
        "  ✅ Hajm chegarasi: {max_mb} MB\n"
        "  ✅ 20 daqiqadan uzun videolar o'tkazib yuboriladi\n"
        "  ⚡ Bir vaqtda {concurrent} ta yuklab olish mumkin"
    ).format(max_mb=MAX_FILE_SIZE_MB, concurrent=MAX_CONCURRENT_DOWNLOADS)
    await message.answer(text, reply_markup=kb_main())


@router.message(Command("about"))
async def cmd_about(message: Message, state: FSMContext) -> None:
    """Bot haqida."""
    await state.clear()
    ffmpeg_status = "✅ O'rnatilgan" if HAS_FFMPEG else "❌ Topilmadi"
    text = (
        "ℹ️ <b>Qo'shiq Bot Haqida</b>\n\n"
        "<b>Tavsif:</b>\n"
        "YouTube'dan ixtiyoriy qo'shiqlarni qidirish va\n"
        "yuqori sifatli MP3 formatida yuklab olish boti.\n\n"
        "<b>Texnologiyalar:</b>\n"
        f"  🐍 Python {sys.version_info.major}.{sys.version_info.minor}\n"
        "  🤖 aiogram 3.x\n"
        "  🎵 yt-dlp (eng so'nggi versiya)\n"
        f"  🔧 FFmpeg: {ffmpeg_status}\n\n"
        "<b>Xususiyatlar:</b>\n"
        "  • 320 kbps MP3 sifat\n"
        "  • Avtomatik qayta urinish (retry)\n"
        "  • Spam himoyasi (rate limiting)\n"
        f"  • Hajm chegarasi: {MAX_FILE_SIZE_MB} MB\n"
        f"  • Bir vaqtda {MAX_CONCURRENT_DOWNLOADS} ta yuklash\n"
    )
    await message.answer(text, reply_markup=kb_main())


# ═══════════════════════════════════════════════════════════════════════════════
# HANDLERLAR — Qidirish
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("search"))
async def cmd_search(message: Message, state: FSMContext) -> None:
    """Bevosita qidiruv komandasi: /search <query>"""
    await state.clear()
    stats.register_user(message.from_user.id)

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "📝 <b>Qo'shiq nomini ham kiriting:</b>\n"
            "<code>/search Shahzoda Billur</code>",
        )
        return
    await _do_search(message, parts[1].strip())


@router.message(F.text == "🎵 Qo'shiq Qidirish")
async def btn_search(message: Message, state: FSMContext) -> None:
    """Qidirish tugmasi — FSM orqali."""
    stats.register_user(message.from_user.id)
    await message.answer("🔍 Qo'shiq nomini kiriting:", reply_markup=kb_cancel())
    await state.set_state(MusicStates.waiting_for_query)


@router.message(MusicStates.waiting_for_query, F.text == "❌ Bekor qilish")
async def btn_cancel(message: Message, state: FSMContext) -> None:
    """Bekor qilish."""
    await state.clear()
    await message.answer("❌ Bekor qilindi.", reply_markup=kb_main())


@router.message(MusicStates.waiting_for_query)
async def handle_query_input(message: Message, state: FSMContext) -> None:
    """Foydalanuvchi qo'shiq nomini kiritganda."""
    await state.clear()
    if not message.text or len(message.text.strip()) < 2:
        await message.answer("⚠️ Qo'shiq nomi juda qisqa. Kamida 2 belgi kiriting.")
        return
    await _do_search(message, message.text.strip())


async def _do_search(message: Message, query: str) -> None:
    """Asosiy qidiruv jarayoni."""
    user_id = message.from_user.id

    # Rate limit tekshirish
    allowed, remaining = stats.check_rate_limit(user_id)
    if not allowed:
        await message.answer(f"⏳ Iltimos, {remaining} sekund kuting…")
        return

    status_msg = await message.answer(
        f"🔍 <b>Qidiriyapman:</b> <i>{query}</i>\n⏳ Kuting…",
        reply_markup=ReplyKeyboardRemove(),
    )

    stats.total_searches += 1
    results = await search_youtube(query)

    if not results:
        await status_msg.edit_text(
            "❌ <b>Natija topilmadi.</b>\n\n"
            "💡 <i>Boshqa nom bilan qidiring yoki inglizcha yozib ko'ring.</i>"
        )
        await message.answer("—", reply_markup=kb_main())
        return

    # Natijalarni keshga saqlash
    stats.search_cache[user_id] = results

    # Natijalar ro'yxatini ko'rsatish
    header = (
        f"🎯 <b>Natijalar:</b> «{query}» — <b>{len(results)}</b> ta topildi\n\n"
        "⬇️ Yuklab olish uchun qo'shiqni tanlang:"
    )
    await status_msg.edit_text(header, reply_markup=kb_search_results(results))


# ═══════════════════════════════════════════════════════════════════════════════
# HANDLERLAR — Yuklab olish (Download)
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("dl:"))
async def cb_download(query: CallbackQuery) -> None:
    """Qidiruv natijasidan qo'shiq tanlash va yuklab olish."""
    user_id = query.from_user.id

    # Rate limit
    allowed, remaining = stats.check_rate_limit(user_id)
    if not allowed:
        await query.answer(f"⏳ {remaining} sekund kuting…", show_alert=True)
        return

    # Indeksni olish
    try:
        idx = int(query.data.split(":")[1])
    except (ValueError, IndexError):
        await query.answer("⚠️ Xato. Qayta qidiring.", show_alert=True)
        return

    # Keshdan natijani olish
    results = stats.search_cache.get(user_id)
    if not results or idx < 0 or idx >= len(results):
        await query.answer("⚠️ Natija eskirgan. Qayta qidiring.", show_alert=True)
        return

    selected = results[idx]
    title = selected["title"]
    url = selected["url"]
    video_id = selected["id"]

    await query.answer("⏳ Yuklab olinmoqda…")
    await query.message.edit_text(
        f"⬇️ <b>Yuklab olinmoqda:</b>\n"
        f"🎵 <i>{title}</i>\n"
        f"⏱ {format_duration(selected['duration'])} | 👁 {format_views(selected['view_count'])}\n\n"
        f"⏳ <i>Iltimos, kuting… (retry: {RETRY_ATTEMPTS}x)</i>"
    )

    # Yuklash
    result = await download_audio(url, user_id)

    if not result:
        await query.message.edit_text(
            f"❌ <b>Yuklab bo'lmadi:</b> <i>{title}</i>\n\n"
            "Sabablari:\n"
            "  • Video cheklangan bo'lishi mumkin\n"
            "  • Server vaqtincha ishlamayotgan bo'lishi mumkin\n"
            "  • Internet ulanishi muammolari\n\n"
            "💡 Boshqa qo'shiqni tanlang yoki keyinroq urinib ko'ring.",
            reply_markup=kb_after_download(),
        )
        return

    file_path = result["file_path"]
    actual_title = result.get("title", title)
    safe_name = sanitize_filename(actual_title)

    try:
        # Faylni o'qish va yuborish
        file_size = os.path.getsize(file_path)
        with open(file_path, "rb") as f:
            audio_bytes = f.read()

        audio_input = BufferedInputFile(
            file=audio_bytes,
            filename=f"{safe_name}.mp3",
        )

        # Thumbnail yuborish (agar mavjud bo'lsa)
        thumb_input = None
        thumb_url = result.get("thumbnail", "")
        if thumb_url:
            try:
                thumb_input = URLInputFile(thumb_url)
            except Exception:
                thumb_input = None

        caption = (
            f"🎵 <b>{actual_title}</b>\n"
            f"⏱ {format_duration(result.get('duration', 0))} • "
            f"📦 {human_size(file_size)} • 🎧 MP3 320kbps\n\n"
            f"🤖 <i>@music_download_bot orqali yuklandi</i>"
        )

        await query.message.answer_audio(
            audio=audio_input,
            title=actual_title[:64],
            performer=selected.get("channel", ""),
            thumbnail=thumb_input,
            caption=caption,
            duration=result.get("duration", 0),
        )

        # Statistika
        stats.log_download(user_id, actual_title, video_id)

        await query.message.edit_text(
            f"✅ <b>Muvaffaqiyatli yuklandi!</b>\n"
            f"🎵 <i>{actual_title}</i>",
            reply_markup=kb_after_download(),
        )

    except Exception as e:
        logger.error(f"Audio yuborishda xato: {e}", exc_info=True)
        await query.message.edit_text(
            f"❌ <b>Faylni yuborishda xato:</b>\n<i>{str(e)[:200]}</i>",
            reply_markup=kb_after_download(),
        )
    finally:
        cleanup_temp_file(file_path)


# ═══════════════════════════════════════════════════════════════════════════════
# HANDLERLAR — Callback tugmalari
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "search_again")
async def cb_search_again(query: CallbackQuery, state: FSMContext) -> None:
    """Yana qidirish."""
    await query.answer()
    await query.message.answer("🔍 Qo'shiq nomini kiriting:", reply_markup=kb_cancel())
    await state.set_state(MusicStates.waiting_for_query)


@router.callback_query(F.data == "go_home")
async def cb_go_home(query: CallbackQuery, state: FSMContext) -> None:
    """Bosh menyuga qaytish."""
    await query.answer()
    await state.clear()
    await query.message.answer("🏠 Bosh menyu:", reply_markup=kb_main())


@router.callback_query(F.data == "close_results")
async def cb_close_results(query: CallbackQuery) -> None:
    """Natijalarni yopish."""
    await query.answer()
    await query.message.delete()


# ═══════════════════════════════════════════════════════════════════════════════
# HANDLERLAR — Statistika va Admin
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📊 Statistika")
@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    """Statistika ko'rsatish."""
    text = (
        "📊 <b>Bot Statistikasi</b>\n\n"
        f"  👥 Jami foydalanuvchilar: <b>{len(stats.unique_users)}</b>\n"
        f"  🔍 Jami qidiruvlar: <b>{stats.total_searches}</b>\n"
        f"  ✅ Muvaffaqiyatli yuklamalar: <b>{stats.total_downloads}</b>\n"
        f"  ❌ Muvaffaqiyatsiz yuklamalar: <b>{stats.failed_downloads}</b>\n"
        f"  ⏱ Bot ishlash vaqti: <b>{stats.uptime}</b>\n"
        f"  🔧 FFmpeg: <b>{'✅' if HAS_FFMPEG else '❌'}</b>\n"
    )

    # Admin uchun qo'shimcha ma'lumot
    if message.from_user.id in ADMIN_IDS:
        recent = stats.download_history[-5:]
        if recent:
            text += "\n<b>Oxirgi 5 ta yuklash:</b>\n"
            for r in reversed(recent):
                text += f"  • {r['title'][:30]} ({r['time'][:16]})\n"

    await message.answer(text, reply_markup=kb_main())


@router.message(F.text == "💡 Yordam")
async def btn_help(message: Message, state: FSMContext) -> None:
    """Yordam tugmasi."""
    await cmd_help(message, state)


# ═══════════════════════════════════════════════════════════════════════════════
# HANDLERLAR — Default (noma'lum xabarlar → avtomatik qidirish)
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text)
async def handle_text_as_search(message: Message, state: FSMContext) -> None:
    """
    Foydalanuvchi oddiy matn yuborganda — avtomatik qidirish.
    Bu botni yanada qulay qiladi: /search yozmasdan to'g'ridan-to'g'ri qo'shiq nomini yozsa bo'ladi.
    """
    current_state = await state.get_state()
    if current_state:
        return  # FSM da bo'lsa — bu yerda ishlamasin

    text = message.text.strip()
    if len(text) < 2 or text.startswith("/"):
        await message.answer(
            "🎵 Qo'shiq qidirish uchun qo'shiq nomini yozing\n"
            "yoki /help komandasini kiriting.",
            reply_markup=kb_main(),
        )
        return

    stats.register_user(message.from_user.id)
    await _do_search(message, text)


# ═══════════════════════════════════════════════════════════════════════════════
# BOTNI ISHGA TUSHIRISH
# ═══════════════════════════════════════════════════════════════════════════════

async def on_startup(bot: Bot) -> None:
    """Bot ishga tushganda."""
    me = await bot.get_me()
    logger.info("═" * 60)
    logger.info(f"🎵 Bot ishga tushdi: @{me.username} (ID: {me.id})")
    try:
        import yt_dlp.version
        logger.info(f"   yt-dlp versiyasi: {yt_dlp.version.__version__}")
    except ImportError:
        pass
    logger.info(f"   FFmpeg: {'✅' if HAS_FFMPEG else '❌ TOPILMADI'}")
    logger.info(f"   Max fayl hajmi: {MAX_FILE_SIZE_MB} MB")
    logger.info(f"   Concurrent downloads: {MAX_CONCURRENT_DOWNLOADS}")
    logger.info(f"   Retry urinishlar: {RETRY_ATTEMPTS}")
    logger.info(f"   Rate limit: {RATE_LIMIT_SECONDS}s")
    logger.info(f"   Adminlar: {ADMIN_IDS or 'belgilanmagan'}")
    logger.info(f"   Temp papka: {TEMP_DIR}")
    logger.info(f"   Log papka: {LOG_DIR}")
    logger.info("═" * 60)


async def on_shutdown(bot: Bot) -> None:
    """Bot to'xtaganda — resurslarni tozalash."""
    logger.info("🛑 Bot to'xtatilmoqda…")

    # Vaqtinchalik fayllarni tozalash
    try:
        if TEMP_DIR.exists():
            count = 0
            for f in TEMP_DIR.iterdir():
                try:
                    f.unlink()
                    count += 1
                except OSError:
                    pass
            logger.info(f"🗑️  {count} ta vaqtinchalik fayl tozalandi")
    except Exception as e:
        logger.warning(f"Temp tozalash xatosi: {e}")

    # Thread pool to'xtatish
    _thread_pool.shutdown(wait=False)

    logger.info(
        f"📊 Yakuniy statistika: "
        f"foydalanuvchilar={len(stats.unique_users)}, "
        f"qidiruvlar={stats.total_searches}, "
        f"yuklamalar={stats.total_downloads}, "
        f"xatolar={stats.failed_downloads}, "
        f"uptime={stats.uptime}"
    )
    logger.info("✅ Bot to'xtatildi.")


async def main() -> None:
    """Asosiy ishga tushirish funksiyasi."""
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    try:
        logger.info("🚀 Bot polling boshlanmoqda…")
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
            close_bot_session=True,
        )
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot foydalanuvchi tomonidan to'xtatildi")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
