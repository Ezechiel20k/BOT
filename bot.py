import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)
from scraper import search_game, get_password_from_url
from database import add_user, get_all_users

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── CONFIG ───────────────────────────────────────────────
BOT_TOKEN = os.environ.get("BOT_TOKEN", "ENTRE_TON_TOKEN_ICI")
CHANNELS = ["@johnnyezgaming", "@johnnygamingstorage"]

# ─── ÉTATS CONVERSATION ───────────────────────────────────
WAITING_GAME_NAME = 1
WAITING_PASSWORD_LINK = 2

# ─── MENU PRINCIPAL ───────────────────────────────────────
def main_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎮 Télécharger un jeu", callback_data="download")],
        [InlineKeyboardButton("🔑 Mot de passe", callback_data="password")],
        [InlineKeyboardButton("💬 Discuter", callback_data="chat")],
    ])

# ─── /start ───────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    add_user(user.id, user.first_name)

    await update.message.reply_text(
        f"👋 Salut *{user.first_name}* !\n\n"
        "🎮 Bienvenue sur *JOHNNY GAMING BOT*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Je peux t'aider à :\n"
        "• Trouver & télécharger des jeux 🕹️\n"
        "• Récupérer les mots de passe 🔑\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Que veux-tu faire ?",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard()
    )
    return ConversationHandler.END

# ─── CALLBACK BOUTONS ─────────────────────────────────────
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "download":
        await query.message.reply_text(
            "🎮 *Recherche de jeu*\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Entrez le nom du jeu :\n"
            "_(ex: FC 26, GTA V, Minecraft)_\n\n"
            "💡 *Astuce :* Sois précis pour de meilleurs résultats !",
            parse_mode="Markdown"
        )
        return WAITING_GAME_NAME

    elif data == "password":
        await query.message.reply_text(
            "🔑 *Mot de passe*\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Envoyez le lien de l'article :\n"
            "_(ex: https://johnnygaming.org/...)_",
            parse_mode="Markdown"
        )
        return WAITING_PASSWORD_LINK

    elif data == "chat":
        await query.message.reply_text(
            "💬 *Bientôt disponible !*\n\n"
            "Cette fonctionnalité arrive très bientôt 🚀",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )
        return ConversationHandler.END

    elif data == "menu":
        await query.message.reply_text(
            "🎮 *JOHNNY GAMING BOT*\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Que veux-tu faire ?",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )
        return ConversationHandler.END

# ─── RECHERCHE JEU ────────────────────────────────────────
async def handle_game_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    game_name = update.message.text.strip()

    msg = await update.message.reply_text(
        f"🔍 Recherche de *{game_name}* en cours...\n_Patientez un moment_ ⏳",
        parse_mode="Markdown"
    )

    results = search_game(game_name)

    if not results:
        await msg.edit_text(
            f"❌ *Aucun résultat pour :* `{game_name}`\n\n"
            "• Vérifiez l'orthographe\n"
            "• Essayez un nom plus court\n"
            "• Ex: `FC 26` au lieu de `FIFA FC 26 Android`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 Réessayer", callback_data="download")],
                [InlineKeyboardButton("🏠 Menu principal", callback_data="menu")],
            ])
        )
        return ConversationHandler.END

    await msg.edit_text(
        f"✅ *{len(results)} résultat(s) trouvé(s) pour :* `{game_name}`\n\n"
        "📤 Envoi en cours...",
        parse_mode="Markdown"
    )

    for i, result in enumerate(results):
        await send_game_result(update.message, result, i + 1, len(results))

    await update.message.reply_text(
        f"✅ *Fin des résultats* ({len(results)} jeu(x) trouvé(s))",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔍 Nouvelle recherche", callback_data="download")],
            [InlineKeyboardButton("🏠 Menu principal", callback_data="menu")],
        ])
    )
    return ConversationHandler.END


async def send_game_result(message, result, index, total):
    """Envoie titre + 5 images + bouton télécharger pour un article"""
    title = result.get("title", "Jeu")
    images = result.get("images", [])
    download_url = result.get("url", "#")

    caption = (
        f"🎮 *{title}*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 Résultat {index}/{total}\n"
        f"🖼️ {len(images)} image(s) disponible(s)\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📥 Appuie sur *TÉLÉCHARGER* pour accéder au jeu !"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 TÉLÉCHARGER", url=download_url)],
    ])

    if images:
        try:
            media_group = []
            for i, img_url in enumerate(images):
                if i == 0:
                    media_group.append(InputMediaPhoto(
                        media=img_url,
                        caption=caption,
                        parse_mode="Markdown"
                    ))
                else:
                    media_group.append(InputMediaPhoto(media=img_url))

            await message.reply_media_group(media=media_group)
            await message.reply_text(
                f"👆 *{title}*\nClique pour télécharger 👇",
                parse_mode="Markdown",
                reply_markup=keyboard
            )
        except Exception as e:
            logger.error(f"Erreur envoi images: {e}")
            await message.reply_text(caption, parse_mode="Markdown", reply_markup=keyboard)
    else:
        await message.reply_text(caption, parse_mode="Markdown", reply_markup=keyboard)


# ─── MOT DE PASSE ─────────────────────────────────────────
async def handle_password_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()

    if "johnnygaming.org" not in url:
        await update.message.reply_text(
            "⚠️ *Lien invalide !*\n\n"
            "Le lien doit venir de *johnnygaming.org*\n"
            "_(ex: https://johnnygaming.org/...)_",
            parse_mode="Markdown"
        )
        return WAITING_PASSWORD_LINK

    msg = await update.message.reply_text("🔍 Recherche du mot de passe... ⏳")
    password = get_password_from_url(url)

    if password:
        await msg.edit_text(
            f"🔑 *Mot de passe trouvé !*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"`{password}`\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📋 Appuie sur le mot de passe pour le copier !",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 Menu principal", callback_data="menu")]
            ])
        )
    else:
        await msg.edit_text(
            "✅ *Aucun mot de passe requis* pour ce jeu !\n\n"
            "Tu peux télécharger directement 🎮",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 Menu principal", callback_data="menu")]
            ])
        )
    return ConversationHandler.END

# ─── ANNULER ──────────────────────────────────────────────
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❌ *Action annulée.*",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard()
    )
    return ConversationHandler.END

# ─── MESSAGE INCONNU ──────────────────────────────────────
async def unknown_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Salut ! Je suis *JOHNNY GAMING BOT* 🎮\n\n"
        "Utilise le menu ci-dessous pour commencer :",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard()
    )

# ─── BROADCAST ────────────────────────────────────────────
async def broadcast_new_game(app, result):
    title = result.get("title", "Nouveau jeu")
    images = result.get("images", [])
    download_url = result.get("url", "#")

    caption = (
        f"🆕 *NOUVEAU JEU DISPONIBLE !*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🎮 *{title}*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📥 Télécharge maintenant sur Johnny Gaming !"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 TÉLÉCHARGER", url=download_url)],
    ])

    targets = CHANNELS + get_all_users()

    for target in targets:
        try:
            if images:
                media_group = []
                for i, img_url in enumerate(images):
                    if i == 0:
                        media_group.append(InputMediaPhoto(media=img_url, caption=caption, parse_mode="Markdown"))
                    else:
                        media_group.append(InputMediaPhoto(media=img_url))
                await app.bot.send_media_group(chat_id=target, media=media_group)
                await app.bot.send_message(chat_id=target, text="👆 Clique pour télécharger :", reply_markup=keyboard)
            else:
                await app.bot.send_message(chat_id=target, text=caption, parse_mode="Markdown", reply_markup=keyboard)
        except Exception as e:
            logger.error(f"Erreur broadcast vers {target}: {e}")

# ─── MAIN ─────────────────────────────────────────────────
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CallbackQueryHandler(button_handler),
        ],
        states={
            WAITING_GAME_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_game_search)
            ],
            WAITING_PASSWORD_LINK: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_password_request)
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", start),
        ],
        per_message=False,
    )

    app.add_handler(conv_handler)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown_message))

    from rss_checker import start_rss_checker
    import asyncio

    async def post_init(application):
        asyncio.create_task(start_rss_checker(application))

    app.post_init = post_init

    logger.info("🚀 JOHNNY GAMING BOT démarré !")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
