# Arena Plus v3 · Django va 3D frontend

Bitta loyihada chipta sayti, Django REST API, administrator paneli va sinov ma’lumotlari bor. Python 3.12 bilan sinovdan o‘tkazildi. Dastlab kompyuteringizda ishlating. Arxivda haqiqiy hisoblar, karta ma’lumotlari, bazalar yoki xizmat kalitlari yo‘q.

## Ticket3D’ni yangilash

Asosiy saytni `python run.py` orqali oching. Django yangi `frontend/` papkasini ishlatadi. `npm run dev` avvalgi React prototipini ochadi. Uning `src/` papkasi va eski `backend/core/` kodi saqlangan. Arena Plus sozlamalari `backend/config/` ichida.

Eski nusxangizda `.env` bo‘lsa, uni avval loyiha tashqarisida xavfsiz saqlang. `python setup_env.py` mavjud faylni o‘zgartirmaydi. Alohida sinov uchun yangi nusxada yangi `.env` yarating. Eski bazani zaxiralang. Arena Plus yangi sxemadan foydalanadi va eski buyurtmalarni avtomatik ko‘chirmaydi.

## Birinchi marta ochish

1. GitHub’dan loyihani klonlang yoki ZIP faylni to‘liq oching. PyCharm’da File → Open orqali `run.py` turgan papkani tanlang.
2. Python 3.12 bilan virtual muhit tanlang. PyCharm terminalida `python -m pip install -r requirements.txt` buyrug‘ini bajaring.
3. `run.py` faylini o‘ng tugma bilan bosing va Run tanlang. Dastur .env yaratadi, migratsiyalarni ishga tushiradi, 18 ta namunaviy tadbir va keyingi 14 kunlik seanslarni bazaga joylaydi. Brauzer ochilmasa, [mahalliy saytni oching](http://127.0.0.1:8081/).
4. To‘xtatish uchun PyCharm’da Stop yoki terminalda Ctrl+C bosing. Keyingi safar `run.py` ni ishga tushirish kifoya.

Ubuntu uchun loyiha papkasida `bash start-ubuntu.sh` ham ishlaydi. U .venv yaratib, paketlarni o‘rnatadi. Windows uchun `start-windows.bat` bor. Paketlarni birinchi marta yuklashga internet kerak. Port band bo‘lsa, .env fayliga `PORT=8091` qatorini kiriting va dasturni qayta ishga tushiring.

Frontend Django orqali ochiladi. Faqat `frontend/index.html` faylini bosish serverni ishga tushirmaydi. Bu paketda `frontend/src` va `backend` birga kerak.

## Telegram bot

Avval saytni ishga tushiring. Botni alohida terminalda ishga tushirish uchun muhitga `TELEGRAM_BOT_TOKEN` va `TICKET_API=http://127.0.0.1:8081/api/v1` o‘zgaruvchilarini kiriting. Portni o‘zgartirgan bo‘lsangiz, API manzilini ham yangilang. So‘ng `python telegram_bot/bot.py` buyrug‘ini bajaring. Bot `/events` orqali ochiq tadbirlar va ularning eng yaqin seanslari shaharlarini ko‘rsatadi. Tokenni GitHub’ga yuklamang.

## 3 daqiqalik sinov

1. Profil belgisini bosing. Masalan, sinov uchun `+998000000001` yozing va kod so‘rang. Ekrandagi 6 xonali kodni kiriting. Dastlabki sozlamalarda SMS jo‘natilmaydi. Bir xil raqam bilan keyinroq kirganda sevimlilar va chiptalar bazadan qaytadi.
2. Afishada **Filtrlar** ni oching. 4 kishi va jami 140000 so‘m kiriting. Mos tadbirni oching. Avtomatik tavsiya yonma-yon joy tanlaydi. Bu bosqichda joy hali band qilinmaydi.
3. Tanlangan joydan qarang. Birinchi o‘rindiqni taqqoslashga saqlab, ikkinchisini tanlang va **Solishtirish** ni bosing. WebGL bo‘lmasa 2D ko‘rinish ochiladi.
4. **10 daqiqaga band qilish** tugmasini bosing. Ikkinchi brauzer yoki inkognito oynasida boshqa raqam bilan o‘sha seansga kiring. Bandlik 5 soniyada yangilanadi. Bitta hisob faqat bir vaqtda bitta faol bron saqlaydi. Seans tezroq boshlansa, muddat o‘sha vaqtda tugaydi.
5. Bronni bekor qiling yoki **Sinov chiptasini olish** ni bosing. Pul olinmaydi. Har bir joyga alohida QR va PDF beriladi. **Chiptalarim** oynasidan ularni qayta ochish mumkin.
6. 140 000 so‘mlik sinov xaridi 1 400 ball beradi. Keyingi buyurtmada **Bonus ishlatish** ni belgilang. Tanlangan boshlang‘ich qoida bo‘yicha 1 ball 1 so‘mga teng. To‘langan summadan 1% butun ballga yaxlitlanadi va keyingi xaridning 20% gacha qismini qoplaydi. Ball faqat muvaffaqiyatli to‘lovda sarflanadi.

## Administrator va nazorat

Avval `run.py` yoki `python run.py --setup` orqali bazani tayyorlang. So‘ng loyiha terminalida quyidagini bajaring.

    python backend/manage.py createsuperuser

Administrator ismi va parolini o‘zingiz kiriting. [Admin sahifasi](http://127.0.0.1:8081/admin/) orqali kiring. Oddiy telefon bilan kirgan mijoz administrator bo‘lmaydi. Xodim bo‘lib kirgach, sayt bosh sahifasining pastidagi **Tashkilotchi** tugmasi ko‘rinadi.

- Django Admin orqali tadbir va seans yarating. Kino, futbol yoki konsert kategoriyasini tanlang. Tadbir published va seans active bo‘lganda, kelgusi 14 kun oralig‘ida afishaga chiqadi. Yangi seans uchun mos zalni tanlang. Narx serverda tiyinda saqlanadi. 35 000 so‘m uchun 3500000 kiriting.
- Konstruktorda 2–12 qator, har qatorda 4–16 joy va 1–2 metr oralig‘ini belgilash mumkin. Superuser o‘zgarishlari shu turdagi zalning kelgusi seanslariga tatbiq qilinadi. Amaldagi bron yoki sotilgan chipta bo‘lsa, o‘zgarish rad etiladi.
- Statistika xaridlar, faol bronlar, so‘nggi 7 kun va sinov tushumini ko‘rsatadi. QR tekshiruviga seans raqamini hamda skaner o‘qigan matnni kiriting. QR o‘qiydigan tashqi ilova yoki USB skaner ishlatish mumkin. Qayta kirish rad etiladi. Sinov chiptasi haqiqiy kirishga yaroqsiz.
- Yangi demo kunlarni qo‘shish uchun `python backend/manage.py seed_demo`. Bu buyruq avvalgi buyurtmalarni o‘chirmaydi. `run.py` ishga tushganda bu jarayon avtomatik bajariladi.

## PostgreSQL va Redis bilan ishga tushirish

`run.py` orqali odatiy mahalliy sinov SQLite bilan ishlaydi. Docker Compose profili PostgreSQL 16, Redis, Django/Gunicorn va bron muddatlarini har 15 soniyada tekshiruvchi alohida jarayonni ishga tushiradi. Ikki usul alohida baza ishlatadi. Ma’lumot biridan ikkinchisiga avtomatik ko‘chmaydi. Bir xil 8081 porti ishlatilgani uchun ikki usulni bir vaqtda yoqmang.

Docker Compose o‘rnatilgan kompyuterda loyiha papkasida bajaring.

    python3 setup_env.py
    docker compose up --build -d
    docker compose ps
    docker compose exec backend python manage.py createsuperuser

Bosh sahifa http://127.0.0.1:8081/ manzilida. Loglar uchun `docker compose logs --tail=100 backend`. To‘xtatish uchun `docker compose down`. Ma’lumotlar dbdata tomida qoladi. Docker’siz PostgreSQL uchun .env ichida DB_ENGINE=postgres, DB_HOST, DB_PORT, POSTGRES_DB, POSTGRES_USER va POSTGRES_PASSWORD ni sozlang.

## Server, SMS va to‘lovlar

Dastlab `DEBUG=1`, `OTP_DEMO=1`, `PAYMENT_MODE=demo` va `SEED_DEMO=1`. Bunday rejimni faqat mahalliy sinovda ishlating. Haqiqiy foydalanuvchilar uchun alohida toza baza, yangi maxfiy kalitlar, HTTPS va xizmatlar bilan yakuniy integratsiya sinovi kerak. Kalitlarni GitHub’ga yoki chatga yubormang.

- SMS uchun `OTP_DEMO=0` va Twilio qiymatlarini .env ichida belgilang. `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` va `TWILIO_MESSAGING_SERVICE_SID` talab qilinadi. OTP 5 daqiqa amal qiladi. Qayta so‘rash oralig‘i 60 soniya, tekshirish 5 urinish bilan cheklangan. Bazada kodning xeshi saqlanadi. Xizmat javob bermasa, kirish kodi ekranga chiqarilmaydi.
- `PAYMENT_MODE=disabled` to‘lovni yopadi. `sandbox` sinov kalitlari bilan Payme uchun. `PAYME_MERCHANT_ID`, `PAYME_LOGIN` va `PAYME_KEY` kerak. Merchant hisob maydoni `order_id`. Callback yo‘li `/api/v1/payments/payme/`.
- Click SHOP uchun `CLICK_MERCHANT_ID`, `CLICK_SERVICE_ID` va `CLICK_SECRET` kerak. Prepare va Complete manzili `/api/v1/payments/click/`. Click buyurtma identifikatori merchant_trans_id orqali keladi. Click tugmasi faqat live rejimida sozlangan bo‘lsa chiqadi.
- `PAYMENT_MODE=live` faqat production rejimida HTTPS manzil bilan ishlaydi. `PRODUCTION=1`, `DEBUG=0`, `SEED_DEMO=0`, `OTP_DEMO=0`, `PUBLIC_ORIGIN`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, PostgreSQL va REDIS_URL ni sozlang. HTTPS proksi X-Forwarded-Proto qiymatini o‘zi bersin. Mahalliy Compose fayli tayyor ommaviy hosting emas. To‘lovni faqat server tekshirgan xabar tasdiqlaydi. Brauzerga qaytishning o‘zi chipta bermaydi. Provayder kabineti, fiskal chek va hisob-kitob talablari bilan ishga tushirishdan oldin alohida tekshiring.
- Bu paketda real raqamga SMS va bank orqali to‘lov sinovi bajarilmagan. Mock sinovlarda mahalliy so‘rovlar yuboriladi. Haqiqiy kalitlar arxivga qo‘shilmagan.

## Tekshirish

Yangi bazani tayyorlang. Odatdagi PyCharm terminalida quyidagilarni bajaring.

    python backend/manage.py check
    python backend/manage.py test booking
    python backend/manage.py makemigrations --check --dry-run

PostgreSQL uchun test foydalanuvchisiga alohida vaqtinchalik test bazasi yaratish huquqi kerak. PostgreSQL’da parallel bron testi ham ishlaydi. SQLite’da bu test o‘tkazib yuboriladi. Eski Stage 8 bazasi bo‘lsa, avval zaxira nusxasini oling. Bu arxiv yangi baza uchun tayyorlangan. Eski jadvallar va migratsiyalar mosligi alohida tekshirilishi kerak.

## Fayllar

| Yo‘l | Vazifa |
|---|---|
| run.py | PyCharm kirish fayli va mahalliy server |
| setup_env.py | .env va tasodifiy mahalliy kalitlarni bir marta yaratish |
| frontend/src | Afisha, server bilan aloqa, o‘rindiqlar va 3D kamera |
| backend/config | Django sozlamalari va API yo‘llari |
| backend/accounts | Telefon, OTP, sevimlilar va bonus tarixi |
| backend/catalog | Tadbirlar, zallar, seanslar, tavsiya va statistika |
| backend/booking | Bron, bekor qilish, muddatlar va testlar |
| backend/payments | Sinov to‘lovi va provayder xabarlari |
| backend/tickets | QR, PDF va kirish nazorati |
| API.md | So‘rov va javoblar bo‘yicha qisqa qo‘llanma |

