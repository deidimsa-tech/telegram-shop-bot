import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 6957346235

active_chat_user = None
pending_requests = set()


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

    def log_message(self, *args):
        pass


def run_web_server():
    port = int(os.getenv("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome! Use /request to contact the administrator privately."
    )


async def request_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if user.id == ADMIN_ID:
        await update.message.reply_text("You are the administrator.")
        return

    if active_chat_user is not None:
        await update.message.reply_text("Another support chat is active. Please wait.")
        return

    if user.id in pending_requests:
        await update.message.reply_text("Your request is already pending.")
        return

    pending_requests.add(user.id)

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Accept", callback_data=f"accept:{user.id}"),
            InlineKeyboardButton("Decline", callback_data=f"decline:{user.id}"),
        ]
    ])

    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=f"New support request from {user.full_name} (@{user.username or 'no username'}).",
        reply_markup=keyboard,
    )

    await update.message.reply_text("Your request has been sent. Please wait.")


async def handle_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global active_chat_user

    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.edit_message_text("Only the administrator can respond.")
        return

    action, user_id = query.data.split(":")
    user_id = int(user_id)

    if user_id not in pending_requests:
        await query.edit_message_text("This request is no longer available.")
        return

    pending_requests.discard(user_id)

    if action == "accept":
        if active_chat_user is not None:
            await query.edit_message_text("Another chat is already active.")
            return

        active_chat_user = user_id

        await context.bot.send_message(
            chat_id=user_id,
            text="Your support request has been accepted! You can now send messages here. Use /end to finish."
        )

        await query.edit_message_text(f"Support chat started with user {user_id}.")

    elif action == "decline":
        await context.bot.send_message(
            chat_id=user_id,
            text="Sorry, your support request was declined."
        )
        await query.edit_message_text("Request declined.")


async def end_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global active_chat_user

    user_id = update.effective_user.id

    if user_id == ADMIN_ID and active_chat_user is not None:
        other_user = active_chat_user
        active_chat_user = None

        await context.bot.send_message(
            chat_id=other_user,
            text="The administrator has ended the support chat."
        )
        await update.message.reply_text("Support chat ended.")

    elif user_id == active_chat_user:
        active_chat_user = None

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text="The user has ended the support chat."
        )
        await update.message.reply_text("Support chat ended.")

    else:
        await update.message.reply_text("You don't have an active support chat.")


async def relay_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if active_chat_user is None:
        return

    if user_id == active_chat_user:
        destination = ADMIN_ID
    elif user_id == ADMIN_ID:
        destination = active_chat_user
    else:
        return

    try:
        await context.bot.copy_message(
            chat_id=destination,
            from_chat_id=update.effective_chat.id,
            message_id=update.message.message_id,
        )
    except Exception as error:
        print(f"Message relay error: {error}")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id == ADMIN_ID:
        if active_chat_user is None:
            await update.message.reply_text("No active support chat.")
        else:
            await update.message.reply_text(
                f"Active support user ID: {active_chat_user}"
            )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("Please set the BOT_TOKEN environment variable.")

    threading.Thread(target=run_web_server, daemon=True).start()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("request", request_chat))
    app.add_handler(CommandHandler("end", end_chat))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CallbackQueryHandler(handle_request))
    app.add_handler(
        MessageHandler(filters.ALL & ~filters.COMMAND, relay_message)
    )

    print("Bot is running...")
    app.run_polling()


if name == "main":
    main()