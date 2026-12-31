# rtsplays — Promo Admin Open Tracking

`promo_admin.html`-এ সিক্রেট দিয়ে ওপেন হলেই নতুন ফাইলে রেকর্ড হবে:
কখন ওপেন হলো, কোন সিক্রেট দিয়ে হলো, মোট কতবার ওপেন হলো — সব কাউন্ট হবে।

## ফাইলসমূহ

| ফাইল | কাজ |
|---|---|
| `data/promo_open_log.php` | **নতুন ফাইল।** সিক্রেট যাচাই করে ওপেন রেকর্ড করে, কাউন্ট/হিস্টোরি দেয় |
| `data/promo_open_log_data.php` | অটো-তৈরি হবে প্রথম ওপেনে। সব রেকর্ড এখানে সেভ থাকে (সরাসরি খুললে 403) |
| `data/promo_admin.html` | আপডেটেড অ্যাডমিন পেজ — ON/OFF বাটন + Open Tracking স্ট্যাটিস্টিক্স |
| `data/promo_toggle.php` | আগের টগল এন্ডপয়েন্টের compatible replacement (`switch_app.json`-এর `promo_on` ফ্ল্যাগ) |

## সার্ভারে ইনজেক্ট করা (upload)

সার্ভারের `/data/` ফোল্ডারে (যেখানে এখন `promo_admin.html` আছে) এই দুইটা ফাইল
আপলোড করলেই চলবে:

1. `promo_admin.html` (আপডেটেড ভার্সন)
2. `promo_open_log.php` (নতুন ফাইল)

`promo_toggle.php` শুধুমাত্র তখনই আপলোড করো যদি পুরনো file-টা হারিয়ে গিয়ে থাকে
বা বদলাতে চাও — নইলে পুরনোটাই থাকুক, কোনো সমস্যা নেই।

## সিক্রেট সেট করা

`promo_open_log.php`-এর উপরে:

```php
define('PROMO_LOG_SECRET', '');
```

- এখানে তোমার promo admin সিক্রেটটা বসিয়ে দাও (সবচেয়ে ভালো উপায়), **অথবা**
- খালি রাখো — তাহলে একই ফোল্ডারের `config.php` থেকে
  `PROMO_SECRET` / `ADMIN_SECRET` / `PANEL_SECRET` / `SECRET_KEY` / `SECRET`
  কনস্ট্যান্ট নেবে।
- দুই জায়গাতেই সিক্রেট না থাকলে এন্ডপয়েন্ট বন্ধ থাকবে (500) — ভুল সিক্রেটে কখনোই কাউন্ট বাড়বে না।

> `promo_toggle.php` আপলোড করলে সেখানেও একইভাবে `PROMO_TOGGLE_SECRET`-এ একই সিক্রেট বসাও।

## কীভাবে কাজ করে

1. তুমি `promo_admin.html` ওপেন করো (Settings-এ সেভ করা সিক্রেট থাকলে অটো, অথবা URL-এ `?secret=XXX` দিলে)।
2. পেজ প্রথমে `promo_toggle.php` দিয়ে সিক্রেট যাচাই করে।
3. সিক্রেট ঠিক থাকলে `promo_open_log.php?action=log` কল হয় → `promo_open_log_data.php`-তে
   `{ time, secret, ip, user_agent }` রেকর্ড যোগ হয়, কাউন্ট বাড়ে।
4. Stats কার্ডে দেখায়: **মোট ওপেন**, **শেষ ওপেন**, **প্রথম ওপেন** এবং সাম্প্রতিক হিস্টোরি।
5. ভুল সিক্রেট হলে কোনো রেকর্ড সেভ হয় না।

## প্রয়োজনীয়তা

- সার্ভারের `/data/` ফোল্ডার PHP-এর জন্য **writable** হতে হবে (লগ ফাইল তৈরির জন্য)।
- প্রথম ওপেনে `promo_open_log_data.php` আর ডিরেক্টরিতে `.htaccess` (যদি না থাকে) অটো তৈরি হবে,
  যাতে লগ ফাইল সরাসরি ব্রাউজারে না খোলে।

## টেস্ট (সরাসরি)

```
https://rtsplays.com/data/promo_open_log.php?action=log&secret=YOUR_SECRET
→ {"ok":true,"total_opens":1,"last_open":"2026-12-31T..."}

https://rtsplays.com/data/promo_open_log.php?action=stats&secret=YOUR_SECRET
→ {"ok":true,"total_opens":1,"first_open":"...","last_open":"...","opens":[...]}
```
