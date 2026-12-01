import os, io, zipfile, asyncio
from telegram import Update
from telegram.error import TimedOut, NetworkError
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

TOKEN = os.environ["TOKEN"]
URL = os.environ["RENDER_EXTERNAL_URL"]
PORT = int(os.environ.get("PORT", 10000))

async def retry(fn, tries=4):
    for n in range(tries):
        try:
            return await fn()
        except (TimedOut, NetworkError):
            if n == tries - 1:
                raise
            await asyncio.sleep(2 * (n + 1))

async def on_sticker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    st = msg.sticker
    if not st.set_name:
        await retry(lambda: msg.reply_text("این استیکر پک ندارد."))
        return

    pack = await retry(lambda: context.bot.get_sticker_set(st.set_name))
    await retry(lambda: msg.reply_text(f"در حال دانلود {len(pack.stickers)} استیکر..."))

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for i, s in enumerate(pack.stickers, 1):
            f = await retry(lambda: s.get_file())
            data = await retry(lambda: f.download_as_bytearray())
            if s.is_animated:
                ext = ".tgs"
            elif s.is_video:
                ext = ".webm"
            else:
                ext = ".webp"
            z.writestr(f"{i:03d}{ext}", bytes(data))

    if buf.tell() > 49 * 1024 * 1024:
        await retry(lambda: msg.reply_text("حجم زیپ از سقف ۵۰ مگابایت بیشتر شد."))
        return

    async def send():
        buf.seek(0)
        return await msg.reply_document(
            buf, filename=f"{pack.name}.zip",
            read_timeout=300, write_timeout=300, connect_timeout=30, pool_timeout=30,
        )

    await retry(send)

async def on_error(update, context):
    print("خطا:", context.error)

app = (ApplicationBuilder().token(TOKEN)
       .connect_timeout(30).read_timeout(60)
       .write_timeout(120).pool_timeout(30).build())
app.add_handler(MessageHandler(filters.Sticker.ALL, on_sticker))
app.add_error_handler(on_error)

app.run_webhook(
    listen="0.0.0.0",
    port=PORT,
    url_path=TOKEN,
    webhook_url=f"{URL}/{TOKEN}",
)
