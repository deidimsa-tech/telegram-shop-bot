import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome! Send your message here and it will be delivered "
        "privately to the support administrator."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    user_id = message.from_user.id

    if user_id == ADMIN_ID:
        if message.reply_to_message:
            original_id = message.reply_to_message.message_id
            recipient = context.bot_data.get(original_id)

            if recipient:
                await context.bot.copy_message(
                    chat_id=recipient,
                    from_chat_id=ADMIN_ID,
                    message_id=message.message_id,
                )
        return

    copied = await context.bot.copy_message(
        chat_id=ADMIN_ID,
        from_chat_id=user_id,
        message_id=message.message_id,
    )

    context.bot_data[copied.message_id] = user_id

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "Finish Conversation",
            callback_data=f"finish:{user_id}"
        )
    ]])

    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=f"Message from user ID: {user_id}\nReply directly to their copied message.",
        reply_markup=keyboard,
        reply_to_message_id=copied.message_id,
    )


async def finish_conversation(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.answer(
            "Only the administrator can finish conversations.",
            show_alert=True
        )
        return

    user_id = int(query.data.split(":")[1])

    await context.bot.send_message(
        chat_id=user_id,
        text="This conversation has been closed. Thank you!"
    )

    await query.edit_message_text("Conversation finished.")


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(
        CallbackQueryHandler(finish_conversation, pattern=r"^finish:")
    )
    app.add_handler(
        MessageHandler(filters.ALL & ~filters.COMMAND, handle_message)
    )

    print("Support bot is running!")
    app.run_polling()


if name == "main":
    main()