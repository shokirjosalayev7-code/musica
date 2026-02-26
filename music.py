"""
Telegram Qoshiq Botsi (YouTube va Instagram)
YouTube va Instagramdan qoshiqlarni qidirish va bajarish boti

aiogram 3.24 yordamida Telegram Bot API bilan ishlaydi
"""

import asyncio
import logging
import os
import tempfile
from typing import Dict, List, Optional
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    InputFile,
)
from aiogram.filters.callback_data import CallbackData

import yt_dlp
import requests

# Muhit o'zgaruvchilarini yuklash
load_dotenv()

# Konfiguratsiyani import qilish
import config

# Loglarni sozlash
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Bot va dispetcherni ishga tushirish
BOT_TOKEN = config.TOKEN
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN muhit o'zgaruvchilarida topilmadi!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ============================================================================
# XOLAT BOSHQARUVI (STATE MANAGEMENT)
# ============================================================================

class MusicStates(StatesGroup):
    """Qoshiq botiga oid xolatlar"""
    waiting_for_song = State()
    searching_song = State()
    downloading_song = State()


class SearchCallback(CallbackData, prefix="search"):
    """Qidiruv natijalari uchun callback"""
    video_id: str
    title: str
    

# Qidiruv natijalari vaqtincha saqlash
search_results: Dict[int, List[dict]] = {}


# ============================================================================
# ASOSIY FUNKSIYALAR
# ============================================================================

def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Asosiy klaviatura tugmalari"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎵 Qoshiq Qidirish")],
            [KeyboardButton(text="💡 Yordam"), KeyboardButton(text="ℹ️ Bot Haqida")]
        ],
        resize_keyboard=True
    )


async def search_youtube(query: str) -> List[dict]:
    """YouTube'da qoshiq qidirish"""
    try:
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'skip_download': True,
            'format': 'best',
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch20:{query}", download=False)
            
            results = []
            for item in info.get('entries', [])[0:5]:  # Birinchi 5 natijani olish
                results.append({
                    'id': item.get('id'),
                    'title': item.get('title'),
                    'duration': item.get('duration', 0),
                    'url': f"https://www.youtube.com/watch?v={item.get('id')}"
                })
            
            return results
    except Exception as e:
        logger.error(f"YouTube qidiruv xatosi: {e}")
        return []


async def download_audio(url: str, output_path: str) -> Optional[str]:
    """YouTube'dan audio yuklab olish"""
    try:
        ydl_opts = {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'outtmpl': output_path,
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
            return f"{output_path}.mp3"
    except Exception as e:
        logger.error(f"Audio yuklab olish xatosi: {e}")
        return None


def format_duration(seconds: int) -> str:
    """Vaqt formatlash (sekundlar -> MM:SS)"""
    if not seconds:
        return "??:??"
    
    mins = seconds // 60
    secs = seconds % 60
    return f"{mins}:{secs:02d}"


async def extract_audio_from_video(video_file_path: str, output_path: str) -> Optional[str]:
    """Video fayldan audio chiqarib olish"""
    try:
        import subprocess
        
        output_file = f"{output_path}.mp3"
        
        # FFmpeg buyrug'i
        cmd = [
            'ffmpeg',
            '-i', video_file_path,
            '-q:a', '9',
            '-n',
            output_file
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode == 0 and os.path.exists(output_file):
            return output_file
        else:
            logger.error(f"FFmpeg xatosi: {stderr.decode()}")
            return None
            
    except Exception as e:
        logger.error(f"Audio chiqarish xatosi: {e}")
        return None


# ============================================================================
# BOT KOMANDALARI VA XANDALARI
# ============================================================================

@dp.message(Command("start"))
async def start_handler(message: Message, state: FSMContext):
    """Bot ishga tushganda"""
    await state.clear()
    
    welcome_text = """
🎵 <b>Qoshiq Botiga Xush Kelibsiz!</b>

Bu bot YouTube'dan qoshiqlarni qidirish va video'dan audio chiqarish uchun mo'ljallangan.

<b>Imkoniyatlar:</b>
✅ YouTube'dan qoshiq qidirish
✅ Video'dan audio chiqarish (MP4, AVI, MKV...)
✅ Audio formatida yuklab olish
✅ Har qanday qoshiq janri

<b>Foydalanish Usullari:</b>
1️⃣ /search [qoshiq nomi] - YouTube dan qidirish
2️⃣ 📹 Video yuboring - Video'dan audio chiqarish
3️⃣ 🎵 Qoshiq Qidirish - Tugma orqali qidirish

<b>Komandalor:</b>
/search [nomi] - Qidirish
/help - Yordam
/about - Bot haqida

Pastdagi tugmalarni bosing yoki komanda yuboring:
"""
    
    await message.answer(welcome_text, reply_markup=get_main_keyboard())


@dp.message(Command("search"))
async def search_command_handler(message: Message, state: FSMContext):
    """Qoshiq qidirish komandasini qayta ishlash"""
    args = message.text.split(maxsplit=1)
    
    if len(args) < 2:
        await message.answer("📝 Iltimos, qoshiq nomini kiriting:\n/search [qoshiq nomi]")
        return
    
    query = args[1]
    await perform_search(message, query, state)


@dp.message(F.text == "🎵 Qoshiq Qidirish")
async def search_button_handler(message: Message, state: FSMContext):
    """Qidirish tugmasini bosish"""
    await message.answer("🔍 Iltimos, qoshiq nomini kiriting:", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True
    ))
    await state.set_state(MusicStates.waiting_for_song)


@dp.message(MusicStates.waiting_for_song)
async def song_input_handler(message: Message, state: FSMContext):
    """Foydalanuvchi qoshiq nomini kiritganda"""
    if message.text == "❌ Bekor qilish":
        await state.clear()
        await message.answer("Bekor qilindi ❌", reply_markup=get_main_keyboard())
        return
    
    await perform_search(message, message.text, state)


async def perform_search(message: Message, query: str, state: FSMContext):
    """Qidiruvni bajarish"""
    try:
        await message.answer("🔍 Qidiryapmiz...", reply_markup=None)
        
        results = await search_youtube(query)
        
        if not results:
            await message.answer("❌ Qoshiq topilmadi. Boshqa nomi bilan qidiring.", 
                               reply_markup=get_main_keyboard())
            await state.clear()
            return
        
        # Natijalani saqlash
        search_results[message.from_user.id] = results
        
        # Inline tugmalari yaratish
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(
                    text=f"🎵 {result['title'][:40]}... ({format_duration(result['duration'])})",
                    callback_data=SearchCallback(
                        video_id=result['id'],
                        title=result['title']
                    ).pack()
                )] 
                for result in results
            ]
        )
        
        await message.answer(
            f"🎯 <b>Qidirish natijalari ({len(results)} ta):</b>\n\nQoshiqni tanlang:",
            reply_markup=keyboard
        )
        
        await state.clear()
        
    except Exception as e:
        logger.error(f"Qidiruv xatosi: {e}")
        await message.answer("❌ Qidiruv xatosi. Iltimos, qayta urinib ko'ring.", 
                           reply_markup=get_main_keyboard())
        await state.clear()


@dp.callback_query(SearchCallback.filter())
async def download_callback_handler(query: CallbackQuery, callback_data: SearchCallback, 
                                   state: FSMContext):
    """Qoshiqni tanlash va yuklab olish"""
    try:
        user_id = query.from_user.id
        video_id = callback_data.video_id
        title = callback_data.title
        
        await query.answer("⏳ Yuklab olinmoqda...", show_alert=False)
        await query.message.edit_text("⏳ Qoshiq yuklab olinmoqda, iltimos kutib turing...")
        
        url = f"https://www.youtube.com/watch?v={video_id}"
        
        # Vaqtinchalik papka
        temp_dir = tempfile.gettempdir()
        output_path = os.path.join(temp_dir, f"music_{user_id}_{video_id}")
        
        # Audio yuklab olish
        audio_file = await download_audio(url, output_path)
        
        if not audio_file or not os.path.exists(audio_file):
            await query.message.edit_text("❌ Audio yuklab olishda xato. Iltimos, qayta urinib ko'ring.")
            return
        
        # Faylni yuborish
        file_size = os.path.getsize(audio_file)
        
        # Fayl hajmini tekshirish (50 MB gacha)
        if file_size > 50 * 1024 * 1024:
            await query.message.edit_text("❌ Fayl juda katta (50 MB dan oshiq). Boshqa qoshiq tanlang.")
            os.remove(audio_file)
            return
        
        with open(audio_file, 'rb') as f:
            await query.message.answer_audio(
                audio=InputFile(f, filename=f"{title}.mp3"),
                title=title,
                caption=f"🎵 <b>{title}</b>\n\n✅ YouTube'dan yuklab olindi"
            )
        
        # Vaqtinchalik faylni o'chirish
        os.remove(audio_file)
        
        await query.message.edit_text(
            "✅ Yuklab olindi! Qoshiq yuborildi.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="🔍 Yana qidirish", callback_data="search_again")]
                ]
            )
        )
        
    except Exception as e:
        logger.error(f"Yuklash xatosi: {e}")
        await query.message.edit_text("❌ Xato yuz berdi. Iltimos, qayta urinib ko'ring.")


@dp.callback_query(F.data == "search_again")
async def search_again_handler(query: CallbackQuery, state: FSMContext):
    """Yana qidirish"""
    await query.answer()
    await query.message.answer("🔍 Qoshiq nomini kiriting:", 
                              reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True
    ))
    await state.set_state(MusicStates.waiting_for_song)


@dp.message(Command("help"))
async def help_handler(message: Message, state: FSMContext):
    """Yordam"""
    await state.clear()
    help_text = """
<b>🎵 Qoshiq Botisidan Foydalanish:</b>

<b>Komandalor:</b>
/search [qoshiq nomi] - Qoshiq qidirish
/start - Bosh sahifa
/help - Bu xabar
/about - Bot haqida

<b>Misollar:</b>
/search Yulduz Usmonova
/search Sherali Juraev
/search Uzbek music

<b>Tugmalar va Funksiyalar:</b>
🎵 Qoshiq Qidirish - YouTube dan qidirish
💡 Yordam - Bu xabar
ℹ️ Bot Haqida - Bot haqida ma'lumot
📹 Video Yuborish - Video'dan audio chiqarish
📁 Fayl Yuborish - Audio fail yuborish

<b>Video/Audio Yuborish:</b>
✅ Videoni Telegramga yuborish
✅ Bot avtomatik audio chiqarib MP3 ga o'giradi
✅ Qabul qilinuvchi: .mp4, .avi, .mkv, .mp3, .wav, .m4a

<b>Eslatma:</b>
✅ YouTube'dan istalgan qoshiqni qidirish va yuklab olish
✅ Video'dan audio chiqarish
✅ Audio MP3 formatida yuboriladi
✅ Juda katta fayllar Telegram chekloviga tushishi mumkin

Savol bo'lsa, @botning_nomi ga yozing!
"""
    await message.answer(help_text, reply_markup=get_main_keyboard())


@dp.message(F.text == "💡 Yordam")
async def help_button_handler(message: Message, state: FSMContext):
    """Yordam tugmasini bosish"""
    await help_handler(message, state)


@dp.message(Command("about"))
async def about_handler(message: Message, state: FSMContext):
    """Bot haqida ma'lumot"""
    await state.clear()
    about_text = """
<b>ℹ️ Qoshiq Botsi Haqida:</b>

<b>Tavsif:</b>
Bu bot YouTube'dan qoshiqlarni qidirish va 
video fayllardan audio chiqarib olish imkoniyatini beradi.

<b>Imkoniyatlar:</b>
✅ YouTube qidiruv
✅ MP3 formatida yuklab olish
✅ Video'dan audio chiqarish
✅ Har qanday til va janrdagi qoshiq
✅ Tezkor yuklash va jo'natish
✅ Qabul qilinuvchi formatlar: .mp4, .avi, .mkv, .mp3, .wav

<b>Texnologiyalar:</b>
🐍 Python 3.8+ - Dasturlash tili
🤖 aiogram 3.24 - Telegram Bot API
🎵 yt-dlp - YouTube yuklash
⚙️ FFmpeg - Video/Audio konversiyasi

<b>Foydalanish Schematica:</b>
1. /start yoki tugmalarni bosing
2. /search yoki video yuboring
3. Natijalardan tanlang
4. Audio yuklab olinadi va yuboriladi

<b>Shartlar va Ehtiyotlar:</b>
• Faqat o'z qo'llashingiz uchun fayl yuklab olish
• Mualliflik huquqlari qo'riqlanadi
• Juda katta fayllar (50MB+) Telegram chekloviga tushishi mumkin
• FFmpeg o'rnatilgan bo'lishi kerak

<b>Ko'makka muhtoj bo'lsa:</b>
Iltimos /help komandasini kiriting yoki 
@botning_nomi ga murojaat qiling
"""
    await message.answer(about_text, reply_markup=get_main_keyboard())


@dp.message(F.text == "ℹ️ Bot Haqida")
async def about_button_handler(message: Message, state: FSMContext):
    """Bot haqida tugmasini bosish"""
    await about_handler(message, state)


@dp.message(F.video)
async def video_handler(message: Message, state: FSMContext):
    """Video yuborilganda - audio chiqarish"""
    try:
        if not message.video:
            return
        
        await message.answer("⏳ Video yuklab olinmoqda...")
        await state.set_state(MusicStates.downloading_song)
        
        # Video fayl ma'lumotlari
        file_id = message.video.file_id
        file_name = message.video.file_name or "video.mp4"
        video_duration = message.video.duration
        
        # Vaqtinchalik papka
        temp_dir = tempfile.gettempdir()
        video_file_path = os.path.join(temp_dir, f"video_{message.from_user.id}_{file_id}.mp4")
        
        # Videoni yuklab olish
        video_file = await bot.get_file(file_id)
        await bot.download_file(video_file.file_path, video_file_path)
        
        await message.answer("🎞️ Audonya chiqarilmoqda, iltimos kutib turing...")
        
        # Audio chiqarish
        output_path = os.path.join(temp_dir, f"audio_{message.from_user.id}_{file_id}")
        audio_file = await extract_audio_from_video(video_file_path, output_path)
        
        # Video faylni o'chirish
        if os.path.exists(video_file_path):
            os.remove(video_file_path)
        
        if not audio_file or not os.path.exists(audio_file):
            await message.answer("❌ Audioga o'girish xatosi. Video formatini tekshiring.")
            await state.clear()
            return
        
        # Fayl hajmini tekshirish
        file_size = os.path.getsize(audio_file)
        if file_size > 50 * 1024 * 1024:
            await message.answer("❌ Fayl juda katta (50 MB dan oshiq).")
            if os.path.exists(audio_file):
                os.remove(audio_file)
            await state.clear()
            return
        
        # Audio yuborish
        try:
            with open(audio_file, 'rb') as f:
                await message.answer_audio(
                    audio=InputFile(f, filename=file_name.replace('.mp4', '.mp3')),
                    title=file_name.replace('.mp4', ''),
                    duration=video_duration,
                    caption=f"🎵 <b>Video'dan chiqarilgan audio</b>\n\nVaqti: {format_duration(video_duration)}"
                )
        finally:
            # Audio faylni o'chirish
            if os.path.exists(audio_file):
                os.remove(audio_file)
        
        await message.answer(
            "✅ Audio tayyor! Boshqa video yoki qoshiq qidirash uchun tugmalarni bosing.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="🎵 Qoshiq Qidirish", callback_data="search_again")],
                    [InlineKeyboardButton(text="ℹ️ Bot Haqida", callback_data="about_info")]
                ]
            )
        )
        
        await state.clear()
        
    except Exception as e:
        logger.error(f"Video qayta ishlash xatosi: {e}")
        await message.answer(f"❌ Xato: {str(e)[:100]}", reply_markup=get_main_keyboard())
        await state.clear()


@dp.message(F.document)
async def document_handler(message: Message, state: FSMContext):
    """Fayl yuborilganda (audio yoki video) - qayta ishlash"""
    try:
        if not message.document:
            return
        
        file_name = message.document.file_name or "file"
        file_mime = message.document.mime_type or ""
        
        # Video fayllar uchun
        if file_mime.startswith("video/"):
            await video_handler(message, state)
            return
        
        # Audio fayllar uchun - to'g'ridan-to'g'ri yuborish
        if file_mime.startswith("audio/"):
            file_id = message.document.file_id
            
            await message.answer_audio(
                audio=file_id,
                title=file_name.replace('.mp3', '').replace('.wav', '').replace('.m4a', ''),
                caption=f"🎵 <b>{file_name}</b>"
            )
            
            await message.answer(
                "✅ Audio tayyor!",
                reply_markup=get_main_keyboard()
            )
            return
        
        await message.answer(
            "❌ Iltimos video yoki audio fayli yuboring!\n\n"
            "Qabul qilinuvchi formatlar: .mp4, .avi, .mkv, .mp3, .wav, .m4a",
            reply_markup=get_main_keyboard()
        )
        
    except Exception as e:
        logger.error(f"Hujjat qayta ishlash xatosi: {e}")
        await message.answer("❌ Fayl qayta ishlanishda xato", reply_markup=get_main_keyboard())


@dp.callback_query(F.data == "about_info")
async def about_callback_handler(query: CallbackQuery, state: FSMContext):
    """Bot haqida callback"""
    await query.answer()
    await about_handler(query.message, state)


@dp.message()
async def default_handler(message: Message, state: FSMContext):
    """Boshqa xabarlarni qayta ishlash - matnni avtomatik qoshiq sifatida qidirish"""
    if not message.text:
        await message.answer(
            "🎵 Iltimos matn yuboring!\n\n"
            "Foydalanish:\n"
            "• Qoshiq nomini yozing\n"
            "• /search [nomi]/\n"
            "• Video yuboring",
            reply_markup=get_main_keyboard()
        )
        return
    
    # Foydalanuvchi yozgan matnni qoshiq nomi sifatida qidirish
    query = message.text.strip()
    
    # Agar matn 2 ta harfdan kam bo'lsa, rad qilish
    if len(query) < 2:
        await message.answer(
            "❌ Qoshiq nomini to'liqroq yozing (hammasida 2 ta belgidan ko'p bo'lishi kerak)",
            reply_markup=get_main_keyboard()
        )
        return
    
    await perform_search(message, query, state)


# ============================================================================
# BOTNI ISHGA TUSHIRISH
# ============================================================================

async def main():
    """Ana main funksiyasi"""
    logger.info("🎵 Qoshiq Botsi ishga tushmoqda...")
    
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except KeyboardInterrupt:
        logger.info("Bot to'xtatildi")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
