# telegram_gemini_bot.py
import os
import logging
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
import google.generativeai as genai

load_dotenv()  # safe to keep for local testing; Render uses env vars
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "models/text-bison-001")
ALLOWED_CHAT_ID = os.getenv("TELEGRAM_ALLOWED_CHAT_ID")  # optional safety

if not TELEGRAM_TOKEN or not GEMINI_API_KEY:
    raise SystemExit("Set TELEGRAM_TOKEN and GEMINI_API_KEY in environment variables")

# Configure Gemini SDK
genai.configure(api_key=GEMINI_API_KEY)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def call_gemini_simple(prompt: str, temperature: float = 0.0, max_output_tokens: int = 512) -> str:
    # Uses google-genai generate_text convenience call; SDK versions differ slightly
    resp = genai.generate_text(
        model=GEMINI_MODEL,
        prompt=prompt,
        temperature=temperature,
        max_output_tokens=max_output_tokens
    )
    # handle common response shapes
    text = getattr(resp, "text", None) or getattr(resp, "output_text", None) or str(resp)
    return str(text).strip()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hi — Gemini bot is active. Send any message and I'll reply.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # optional guard: allow only one chat id (put your numeric id in env)
    if ALLOWED_CHAT_ID and str(update.effective_chat.id) != str(ALLOWED_CHAT_ID):
        await update.message.reply_text("Unauthorized chat.")
        return

    user_text = update.message.text or ""
    await update.message.chat.send_action("typing")

    system_preamble = "You are a helpful assistant (Gemini). Reply concisely and helpfully."
    prompt = f"{system_preamble}\nUser: {user_text}\nAssistant:"

    try:
        reply_text = call_gemini_simple(prompt, temperature=0.0, max_output_tokens=400)
    except Exception as e:
        logger.exception("Gemini call failed")
        await update.message.reply_text(f"Error calling Gemini: {e}")
        return

    # Trim to Telegram limits
    if len(reply_text) > 4000:
        reply_text = reply_text[:3990] + "\n...[truncated]"
    await update.message.reply_text(reply_text)

def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("Bot started (polling).")
    app.run_polling()

if __name__ == "__main__":
    main()
