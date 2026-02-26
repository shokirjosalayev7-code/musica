# Telegram Qoshiq Botsi 🎵

YouTube'dan qoshiqlarni qidirish va **video'dan audio chiqarish** uchun Telegram boti.

## Tavsif

Bu bot YouTube'da ixtiyoriy qoshiqni qidirish, video fayldan audio chiqarib olish va MP3 formatida Telegramga yuborish imkoniyatini beradi.

**Asosiy Xususiyatlari:**
- Video fayldan MP3 audio chiqarish
- YouTube'dan qoshiq qidirish va yuklab olish
- Audio fayllarni qabul qilish va qayta yuborish

## Xususiyatlari

- ✅ **YouTube Qidiruv** - Milyonlab qoshiqni qidirish
- ✅ **Video'dan Audio Chiqarish** - Video fayldan MP3 chiqarib olish (MP4, AVI, MKV...)
- ✅ **MP3 Formati** - Toza audio fayli sifatida yuklab olish  
- ✅ **Tezkor Ishlash** - Har qanday qoshiqni 1-2 minut ichida
- ✅ **Oson Foydalanish** - Sodda tugmalar va komandalor
- ✅ **Ko'p Tilga Qo'llab-quvvatlash** - Uzbek, Ingliz va boshqa tillar
- ✅ **Inline Tugmalar** - Qidirish natijalarini tanlash
- ✅ **Fayl Yuborish** - Audio va video fayllar qabul qilish

## Mavjud Komandalor

| Komanda | Tavsif |
|---------|--------|
| `/start` | Botni ishga tushirish |
| `/search [nomi]` | Qoshiq qidirish |
| `/help` | Yordam ma'lumoti |
| `/about` | Bot haqida ma'lumot |

| Funksiya | Tavsif |
|---------|--------|
| **Video Yuborish** | Video fayldan audio chiqarish (.mp4, .avi, .mkv) |
| **Audio Yuborish** | Audio fayl yuborish (.mp3, .wav, .m4a) |
| **🎵 Qoshiq Qidirish** | YouTube'dan qoshiq qidirish tugmasi |

## Texnologiyalar

- **Python 3.8+** - Dasturlash tili
- **aiogram 3.24** - Telegram Bot API  
- **yt-dlp** - YouTube yuklash
- **FFmpeg** - Audio/Video konversiyasi (ZARUR!)

## O'rnatish

### 1. Repozitori klonlash yoki fayllarni yuklab olish

```bash
git clone <repository-url>
cd monbu
```

### 2. Virtual muhit yaratish (tavsiya etiladi)

**Windows:**
```bash
python -m venv venv
```

**Linux/Mac:**
```bash
python3 -m venv venv
```

### 3. Virtual muhitni faollashtirish

**Windows:**
```bash
venv\Scripts\activate
```

**Linux/Mac:**
```bash
source venv/bin/activate
```

### 4. Paketlarni o'rnatish

```bash
pip install -r requirements.txt
```

### 5. FFmpeg o'rnatish

**Windows (Chocolatey orqali):**
```bash
choco install ffmpeg
```

**Windows (Manual):**
https://ffmpeg.org/download.html dan yuklab oling

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install ffmpeg
```

**Mac (Homebrew):**
```bash
brew install ffmpeg
```

### 6. .env fayili yaratish

Bot tokenini olish uchun [@BotFather](https://t.me/botfather)ga murojaat qiling:

1. `/newbot` komandasini yuboring
2. Bot nomi kiriting (masalan: `MyMusicBot`)
3. Bot username kiriting (masalan: `my_music_bot_123`)
4. Token oling

`.env` fayilini yaratish:

```
BOT_TOKEN=YOUR_TOKEN_HERE
```

Tokenni to'g'ri o'rnatganini tekshiring:

```bash
python test_import.py
```

### 7. Botni ishga tushirish

```bash
python math_bot.py
```

Yoki:

```bash
python music_bot.py
```

## Ishlash Tartibi

### **Usul 1: YouTube Qidiruv**
1. `/search Yulduz Usmonova` yozing
2. Natijalari ko'ring
3. Qoshiqni tanlang
4. Bot MP3 sifatida yuboradi

### **Usul 2: Video'dan Audio Chiqarish**
1. Video faylni Telegramga yuboring (.mp4, .avi, .mkv)
2. Bot avtomatik audio chiqarib oladi
3. MP3 sifatida qaytariladi
4. Istiqlol qilish mumkin yoki boshqa videoni yuboring

### **Usul 3: Audio Fayl Yuborish**
1. Audio faylni Telegramga yuboring (.mp3, .wav, .m4a)
2. Bot uni avtomatik yuklab oladi va qaytariladi
3. Tugmalarni bosish orqali boshqa qoshiq qidirish mumkin

### **Buyruqlar:**
- `/start` - Botni boshlash
- `/search [nomi]` - Qidirish (masalan: `/search Pop music`)
- `/help` - Yordam
- `/about` - Bot haqida

## Papka Strukturasi

```
monbu/
├── math_bot.py          # Asosiy bot fayli
├── music_bot.py         # Musiqiy bot versiyasi
├── config.py            # Konfiguratsiya (TOKEN)
├── requirements.txt     # Python paketlari
├── .env                 # Muhit o'zgaruvchilari
├── test_import.py       # Import testi
├── README.md            # Bu fayl
├── SETUP_GUIDE.md       # Qo'shimcha o'rnatish qo'llanmasi
└── Procfile             # Heroku deploy uchun
```

## Misollar

### Komanda orqali qidirish:
```
/search Sherali Juraev
/search Uzbek traditional music
/search Pop songs
```

### Tugma orqali qidirish:
- 🎵 "Qoshiq Qidirish" tugmasini bosing
- Qoshiq nomini kiriting
- Natijalardan birini tanlang

## Xatolar va Yechimi

### Xato: "BOT_TOKEN topilmadi!"
**Yechim:** `.env` fayilida `BOT_TOKEN` mavjudligini tekshiring

### Xato: "FFmpeg topilmadi"
**Yechim:** FFmpeg o'rnatilganini tekshiring:
```bash
ffmpeg -version
```
Agar o'rnatilmagan bo'lsa, qarang: o'rnatish bo'limi

### Xato: "Qoshiq topilmadi"
**Yechim:** 
- Qoshiq nomini ishonch bilan yozing
- Boshqa nomi bilan qidiring
- Internet ulanishini tekshiring

### Xato: "Audioga o'girish xatosi. Video formatini tekshiring."
**Yechim:** 
- Video formatini tekshiring (.mp4, .avi, .mkv bo'lishi kerak)
- Video fayli buzilmagan bo'lishini tekshiring
- Boshqa video yuborib ko'ring

### Fayl juda katta
**Yechim:** Telegram 50MB chekoviga tushishi mumkin. Boshqa qoshiq tanlang

### Video faylni yuklab olishda xato
**Yechim:**
- Video fayl hajmini tekshiring
- Telegaram app'ini qayta ishga tushiring
- Bot server(i)ni qayta ishga tushiring

## Foydalanish Shartlari

⚠️ **Diqqat:**
- Faqat shaxsiy foydalanish uchun qoshiq yuklab oling
- Qoshiq mualliflik huquqlari qo'riqlanadi
- Bot noki foydalanish uchun javobgarlik ko'rsatmang

## Qo'shimcha

### Bot parollarini o'zgartirish
[config.py](config.py) faylida `BOT_TOKEN` o'zgarting

### Qidiruv natijalari soni
[math_bot.py](math_bot.py) 64-qatorida 5 ta natija qaytariladi, o'zgartirish mumkin

### FFmpeg sozlamalari  
[math_bot.py](math_bot.py) 95-qatorida sifat sozlanadi

## Moshinaga joylashtirish (Deployment)

### Heroku'da (Bepul)

1. Heroku akkauntini yarating: https://www.heroku.com

2. CLI o'rnatish:
```bash
npm install -g heroku
heroku login
```

3. Ushbu komandalari bajarish:
```bash
heroku create your-app-name
heroku config:set BOT_TOKEN=YOUR_TOKEN
git push heroku main
```

### Railway'da
https://railway.app/template/H6YNxl

## Ko'makka Muhtojmasiz?

Bu qo'llanmani o'qing: [SETUP_GUIDE.md](SETUP_GUIDE.md)

## Litsenziya

MIT License

## Muallif

Telegram Bot API'dan foydalanib yaratilgan ✨

## Batafsil Havolalar

- [aiogram Dokumentasiyasi](https://docs.aiogram.dev/)
- [Telegram Bot API](https://core.telegram.org/bots/api)
- [yt-dlp Dokumentasiyasi](https://github.com/yt-dlp/yt-dlp)
- [@BotFather](https://t.me/botfather) - Bot yaratish

venv\Scripts\activate
```

**Linux/Mac:**
```bash
source venv/bin/activate
```

### 4. Bog'liqliklarni o'rnating

```bash
pip install -r requirements.txt
```

### 5. `.env` faylini yarating

`.env.example` faylini `.env` ga nusxalang:
```bash
copy .env.example .env
```

### 6. Bot tokenini oling

1. Telegramda [@BotFather](https://t.me/botfather) ni toping
2. `/newbot` buyrug'ini yuboring
3. Bot yaratish bo'yicha ko'rsatmalarga amal qiling
4. Olingan tokenni nusxalang

### 7. Tokenni sozlang

`.env` faylini oching va tokeningizni qo'ying:
```
BOT_TOKEN=sizning_tokeningiz
```

## Ishga tushirish

Botni quyidagi buyruq bilan ishga tushiring:

```bash
python math_bot.py
```

Quyidagi xabarni ko'rishingiz kerak:
```
INFO:__main__:Bot ishga tushmoqda...
```

## 📱 Foydalanish

1. Telegramda botingizni toping
2. `/start` buyrug'ini yuboring
3. Harakatni tanlang:
   - **🎓 Fanni tanlash** - fan tanlash menyu (8 ta fan)
   - **❓ Yordam** - ko'rsatma olish
   - **👤 Muallif haqida** - bot haqida ma'lumot

### Buyruqlar

- `/start` - asosiy menyuni ko'rsatish

## Test qanday ishlaydi

1. "Fanni tanlash" tugmasini bosganingizdan keyin fanlar ro'yxati ko'rsatiladi
2. Fanni tanlaganingizdan keyin bot birinchi savolni yuboradi
3. Har bir savol ostida 4 ta javob varianti bilan tugmalar
4. Javob tanlaganingizdan keyin pop-up xabar paydo bo'ladi:
   - ✅ "To'g'ri!" - agar javob to'g'ri bo'lsa
   - ❌ "Noto'g'ri! To'g'ri javob: X" - agar javob noto'g'ri bo'lsa
5. Keyingi savol avtomatik yuklanadi
6. 10-savoldan keyin natijalar ko'rsatiladi:
   - Fanning nomi
   - To'g'ri javoblar soni
   - To'g'ri javoblar foizi
   - Shaxsiylashtirilgan xabar

## Savollar

**Matematika fanida:**
- **Oson savollar**: 1 dan 100 gacha sonlar bilan qo'shish va ayirish
- **O'rta savollar**: 2 dan 15 gacha sonlar bilan ko'paytirish va bo'lish
- **Qiyin savollar**: 
  - Darajalar (masalan: 2³ + 5²)
  - Tenglamalar (masalan: x + 15 = 42)
  - Murakkab amallar (masalan: (12 + 8) × 3 - 10)

**Boshqa fanlar:**
- Turli qiyinlikdagi 10 ta savoldan iborat
- Fanning o'ziga xos savollari

## Baholash tizimi

- **100%** - 🏆 Matematika dahosi!
- **80-99%** - 🎉 A'lo!
- **60-79%** - 👍 Yaxshi!
- **40-59%** - 📖 Yomon emas!
- **0-39%** - 💪 Mashq sizni kuchli qiladi!

## Loyiha tuzilmasi

```
.
├── math_bot.py          # Asosiy bot fayli
├── config.py            # Konfiguratsiya (token yuklash)
├── requirements.txt     # Bog'liqliklar
├── .env.example        # Muhit o'zgaruvchilari uchun shablon
├── .env               # Sizning muhit o'zgaruvchilaringiz (qo'lda yaratiladi)
└── README.md          # Ushbu fayl
```

## Muammolarni hal qilish

### Bot ishga tushmaydi yoki `TelegramUnauthorizedError` xatosi
- `.env` faylida **haqiqiy** BOT_TOKEN ko'rsatilganligini tekshiring
- Test tokeni (123456:ABC-DEF...) emas, haqiqiy tokenini qo'ying
- Tokenni @BotFather'dan yangi olishni sinab ko'ring

### Bot javob bermaydi
- Bot ishga tushganligiga ishonch hosil qiling
- Internet aloqasini tekshiring
- Xatolar uchun loglarni tekshiring

### Haqiqiy tokenni qanday olish?
1. Telegramda [@BotFather](https://t.me/botfather) ni toping
2. `/newbot` buyrug'ini yuboring
3. Bot yaratish bo'yicha ko'rsatmalarga amal qiling
4. Olingan tokenni `BOT_TOKEN=` dan keyin `.env` fayliga qo'ying
5. Botni qayta ishga tushiring

## Litsenziya

Ushbu loyiha ta'lim maqsadlarida yaratilgan va erkin foydalanish uchun ochiq.