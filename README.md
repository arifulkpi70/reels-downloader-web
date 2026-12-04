# রিলস ডাউনলোডার (Reels Downloader)

Facebook, Instagram, YouTube ও TikTok-এর পাবলিক ভিডিও/রিলস ডাউনলোড করার ওয়েবসাইট — ওয়াটারমার্ক ছাড়া।

তৈরি করেছেন: মোঃ আরিফুল ইসলাম আকাশ (Diploma in Mechanical Technology — Diploma Engineer), কুষ্টিয়া, বাংলাদেশ।

## Render-এ চালানো

1. এই ফোল্ডারের সব ফাইল GitHub রিপোজিটরিতে আপলোড করো।
2. render.com-এ GitHub দিয়ে সাইন ইন করে New → Web Service → এই রিপোজিটরি বেছে নাও।
3. `render.yaml` থাকায় সেটিংস নিজে থেকেই বসে যাবে (build: `pip install -r requirements.txt`, start: `gunicorn app:app`)।
4. Deploy চাপলেই কয়েক মিনিটে লাইভ লিংক পাওয়া যাবে — সেই লিংক সবাইকে শেয়ার করা যাবে, সবাই ডাউনলোড করতে পারবে।

## ফাইলসমূহ

- `app.py` — মূল সার্ভার (Flask + yt-dlp)
- `requirements.txt` — দরকারি প্যাকেজ
- `render.yaml` — Render-এর সেটিংস
- `static/akash.jpg` — নির্মাতার ছবি
- `counter.json` — ডাউনলোড কাউন্টার (সার্ভার নিজে বানায়; Render-এ রিস্টার্ট হলে আবার ০ থেকে শুরু হতে পারে)
