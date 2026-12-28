# Arena Plus API

Bazaviy manzil `/api/v1/`. Veb-sayt server bilan bitta manzilda ishlaydi. `GET state/` CSRF tokeni, joriy foydalanuvchi, bonuslar va sinov rejimini qaytaradi. Brauzer so‘rovlarida cookie va `X-CSRFToken` ishlatiladi. Kirgandan so‘ng yangi tokenni oling. Alohida mijoz uchun OTP tasdiqlashdan JWT ham olish mumkin.

| Usul | Yo‘l | Maqsad |
|---|---|---|
| GET | health/ | Server ishlashini tekshirish |
| GET | state/ | Joriy vaqt, rejim, CSRF va hisob |
| POST | auth/otp/ | +998 bilan boshlanadigan 9 xonali raqamga kod so‘rash |
| POST | auth/login/ | phone, code va ixtiyoriy name orqali brauzerga kirish |
| POST | auth/signout/ | Veb-sessiyadan chiqish |
| POST | auth/verify/ | Telefon va kod bilan access hamda refresh token olish |
| POST | auth/refresh/ yoki auth/logout/ | JWT yangilash yoki refresh tokenni bekor qilish |
| GET, PATCH | auth/me/ | Profilni o‘qish yoki ismni o‘zgartirish |
| PUT, DELETE | favorites/{event_pk}/ | Sevimlilarga qo‘shish yoki olib tashlash |
| GET | schedule/ | 14 kunlik afisha, zal va joylar |
| GET | events/ | `city` va `category` bo‘yicha filtrlash. `city` eng yaqin kelgusi faol seans shahrini bildiradi. Seans yo‘q bo‘lsa, qiymat bo‘sh satr bo‘ladi. |
| GET | events/{id}/sessions/ | Tadbir seanslari |
| GET | sessions/{id}/seats/ | Yangilangan narx va bandlik |
| GET | sessions/{id}/suggest/ | Yonma-yon bo‘sh joylarni topish |
| GET | layouts/{id}/scene/ | Zal geometriyasi va koordinatalar |
| POST, GET | orders/ | Bron yaratish yoki oxirgi 100 buyurtmani olish |
| GET, POST | orders/{id}/ | O‘z buyurtmasini olish yoki bronni bekor qilish |
| GET | orders/{id}/payment-options/ | Tegishli to‘lov usullari |
| POST | orders/{id}/demo-pay/ | Mahalliy demo to‘lovi |
| POST | payments/payme/ | Payme Merchant API |
| POST | payments/click/ | Click Prepare va Complete |
| GET | tickets/ | O‘z chiptalari va foydalanilganligi |
| GET | tickets/{id}/qr/ | Egasi uchun PNG |
| GET | tickets/{id}/pdf/ | Egasi uchun PDF |
| POST | tickets/scan/ | Xodim tekshiruvi, token va session_id |
| GET | manage/stats/ | Xodimlar uchun savdo statistikasi |
| POST | manage/resize/ | Administrator uchun zal versiyasini yangilash |
| POST | manage/halls/, manage/events/, manage/sessions/ | Administrator uchun yangi obyekt yaratish |

## Misol

Afisha javobida tadbirning `pk` qiymati bazadagi identifikator, `id` esa interfeysdagi identifikator. Seans `slots` ichidagi boshlanish vaqti orqali topiladi. Har bir `places` yozuvida tartib bilan seat_id, joy nomi, tiyindagi narx va bandlik belgisi keladi. 1 band, 0 bo‘sh degani.

Masalan, `GET /api/v1/sessions/15/suggest/?count=4&style=best&budget=14000000` so‘rovi 4 kishiga jami 140 000 so‘m ichidagi variantni qidiradi. `style` uchun best, cheap, edge va vip mavjud. Keyingi variant uchun `offset=1` yuboring. Javobdagi seat_ids ni buyurtmada ishlating.

`POST /api/v1/orders/` uchun namunaviy JSON

```json
{
  "session_id": 15,
  "seat_ids": [44,45,46,47],
  "expected_total": 14000000,
  "use_bonus": false
}
```

Identifikatorlar misol uchun berilgan. Server narxni bazadan hisoblaydi. expected_total bo‘lsa, chegirmadan oldingi summa bilan tekshiriladi. Bir joy band bo‘lsa ham butun guruh rad etiladi. 409 javobida xaritani qayta oling. Muvaffaqiyatli javob 201 bo‘ladi. expires_at va server_time asosida qolgan vaqtni hisoblang.

To‘lovlarda Payme summasi tiyinda keladi. Click summasi so‘mdan tiyinga o‘giriladi. Tashqi tranzaksiya identifikatori bir provayder doirasida yagona. Takroriy tasdiqlash ikkinchi QR yoki bonus bermaydi. Ruxsat etilgan Payme bekor qilish xabarida hali ishlatilmagan chipta, joy va bonus qaytariladi. Ishlatilgan chiptaga qaytarish amal qilmaydi.

