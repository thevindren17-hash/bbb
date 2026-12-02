"""Telegram bot, polling-based. Supports department routing via /dept command
or per-group mapping so each Telegram group can be tied to one department."""

import logging
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from answer_engine import get_answer
from jd_generator import generate_interview_questions, generate_job_ad
from sqlalchemy import text as sql_text

from db_client import get_pool

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

COMPANY_NAME = os.environ.get("COMPANY_NAME", "Star Media Group")
DEFAULT_DEPARTMENT = os.environ.get("DEFAULT_DEPARTMENT", "general")

START_TEXT = (
    "Hi! I'm the {company} Knowledge Assistant.\n\n"
    "Ask me a question about company policy, procedures, or guidelines.\n\n"
    "Commands:\n"
    "/dept <name> — switch department (e.g. /dept hr, /dept engineering)\n"
    "/dept — show current department\n"
    "/jd <title> ; <department> ; <responsibilities> ; <requirements>\n"
    "/interview <general|technical|management>"
)


def _get_department(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> str:
    """Resolve department: check per-chat override first, then check if this
    Telegram group is mapped to a department in Cloud SQL, then fall back to
    the default."""
    per_chat = (context.chat_data or {}).get("department")
    if per_chat:
        return per_chat

    pool = get_pool()
    if pool:
        try:
            with pool.connect() as conn:
                row = conn.execute(
                    sql_text(
                        "SELECT department FROM department_mappings "
                        "WHERE channel = :channel AND channel_id = :channel_id"
                    ),
                    {"channel": "telegram", "channel_id": str(chat_id)},
                ).mappings().first()
                if row:
                    return row["department"]
        except Exception:
            pass

    return DEFAULT_DEPARTMENT


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dept = _get_department(context, update.effective_chat.id)
    text = START_TEXT.format(company=COMPANY_NAME)
    if dept != "general":
        text += f"\n\nCurrently answering from: *{dept}* department"
    await update.message.reply_text(text, parse_mode="Markdown")


async def dept_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = update.message.text.partition(" ")[2].strip().lower()
    if not raw:
        current = _get_department(context, update.effective_chat.id)
        await update.message.reply_text(f"Current department: *{current}*", parse_mode="Markdown")
        return

    context.chat_data["department"] = raw
    await update.message.reply_text(
        f"Switched to *{raw}* department. Questions will now search {raw} documents only.",
        parse_mode="Markdown",
    )


async def handle_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text
    dept = _get_department(context, update.effective_chat.id)
    result = get_answer(query, company=COMPANY_NAME, department=dept)

    answer = result["answer"]
    if result.get("confidence") == "low":
        answer = f"⚠️ Low confidence answer:\n\n{answer}"

    await update.message.reply_text(answer)


async def jd_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = update.message.text.partition(" ")[2]
    parts = [p.strip() for p in raw.split(";")]
    if len(parts) != 4:
        await update.message.reply_text(
            "Usage:\n/jd <title> ; <department> ; <responsibility1, responsibility2> ; <requirement1, requirement2>"
        )
        return

    title, department, responsibilities_raw, requirements_raw = parts
    responsibilities = [r.strip() for r in responsibilities_raw.split(",") if r.strip()]
    requirements = [r.strip() for r in requirements_raw.split(",") if r.strip()]

    ad = generate_job_ad(
        title=title,
        company=COMPANY_NAME,
        department=department,
        responsibilities=responsibilities,
        requirements=requirements,
        contact_email=os.environ.get("HR_CONTACT_EMAIL", "hr@example.com"),
    )
    await update.message.reply_text(ad)


async def interview_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    category = update.message.text.partition(" ")[2].strip().lower() or "general"
    questions = generate_interview_questions(role_category=category, company=COMPANY_NAME)
    reply = f"Interview questions ({category}):\n\n" + "\n".join(
        f"{i}. {q}" for i, q in enumerate(questions, 1)
    )
    await update.message.reply_text(reply)


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Set the TELEGRAM_BOT_TOKEN environment variable before running the bot.")

    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("dept", dept_command))
    app.add_handler(CommandHandler("jd", jd_command))
    app.add_handler(CommandHandler("interview", interview_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_question))

    # Cloud Run only runs containers that serve HTTP, so a bare polling loop
    # (which never listens on a port) gets killed/restarted unpredictably
    # there. Set WEBHOOK_URL (the deployed Cloud Run service URL) to switch
    # to webhook mode for that environment; leave it unset for local/Cloud
    # Shell testing, where polling (no public URL needed) keeps working
    # exactly as before.
    webhook_url = os.environ.get("WEBHOOK_URL")
    if webhook_url:
        port = int(os.environ.get("PORT", "8080"))
        secret_token = os.environ.get("TELEGRAM_WEBHOOK_SECRET")
        if not secret_token:
            raise RuntimeError("Set TELEGRAM_WEBHOOK_SECRET when running with WEBHOOK_URL set.")
        url_path = "webhook"
        logger.info("Knowledge Assistant bot starting (webhook on port %s)...", port)
        app.run_webhook(
            listen="0.0.0.0",
            port=port,
            url_path=url_path,
            webhook_url=f"{webhook_url.rstrip('/')}/{url_path}",
            secret_token=secret_token,
        )
    else:
        logger.info("Knowledge Assistant bot starting (polling)...")
        app.run_polling()


if __name__ == "__main__":
    main()
