import asyncio
import logging
import sys
import os
import aiosqlite
from typing import Dict, Optional
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# --- CONFIG ---
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
DOMAIN = os.getenv("DOMAIN", "https://clothes-crave-crawling.ngrok-free.dev/")
DB_PATH = "database.db"

# --- DATABASE ---
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, lang TEXT)"
        )
        await db.commit()

async def get_user_lang(user_id: int) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT lang FROM users WHERE user_id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else "en"

async def set_user_lang(user_id: int, lang: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO users (user_id, lang) VALUES (?, ?)",
            (user_id, lang),
        )
        await db.commit()

# --- TEXTS ---
TEXTS = {
    "uz": {
        "welcome": "Xush kelibsiz! Tilni tanlang:",
        "main_menu": "Asosiy menyu:",
        "buy_premium": "💎 Telegram Premium sotib olish",
        "buy_stars": "⭐ Telegram Stars sotib olish",
        "change_lang": "🌐 Tilni o'zgartirish",
        "choose_plan": "Rejani tanlang:",
        "choose_amount": "Miqdorni tanlang:",
        "month_1": "1 oy",
        "year_1": "1 yil",
        "back": "⬅️ Orqaga",
        "selected": "Siz tanladingiz:",
        "price": "Narxi:",
        "pay_button": "To'lov qilish 💳",
        "pay_instruction": "To'lov qilish uchun pastdagi tugmani bosing:",
    },
    "ru": {
        "welcome": "Добро пожаловать! Выберите язык:",
        "main_menu": "Главное меню:",
        "buy_premium": "💎 Купить Telegram Premium",
        "buy_stars": "⭐ Купить Telegram Stars",
        "change_lang": "🌐 Изменить язык",
        "choose_plan": "Выберите план:",
        "choose_amount": "Выберите количество:",
        "month_1": "1 месяц",
        "year_1": "1 год",
        "back": "⬅️ Назад",
        "selected": "Вы выбрали:",
        "price": "Цена:",
        "pay_button": "Оплатить 💳",
        "pay_instruction": "Нажмите кнопку ниже для оплаты:",
    },
    "en": {
        "welcome": "Welcome! Choose a language:",
        "main_menu": "Main Menu:",
        "buy_premium": "💎 Buy Telegram Premium",
        "buy_stars": "⭐ Buy Telegram Stars",
        "change_lang": "🌐 Change Language",
        "choose_plan": "Choose plan:",
        "choose_amount": "Choose amount:",
        "month_1": "1 month",
        "year_1": "1 year",
        "back": "⬅️ Back",
        "selected": "You selected:",
        "price": "Price:",
        "pay_button": "Pay 💳",
        "pay_instruction": "Click the button below to pay:",
    },
}

# --- STARS PRICES ---
STARS_PRICES = [
    {"stars": 100, "uzs": "30 000", "rub": "215", "usd": "2.4"},
    {"stars": 150, "uzs": "45 000", "rub": "325", "usd": "3.6"},
    {"stars": 250, "uzs": "70 000", "rub": "500", "usd": "5.6"},
    {"stars": 350, "uzs": "95 000", "rub": "685", "usd": "7.6"},
    {"stars": 500, "uzs": "130 000", "rub": "940", "usd": "10.4"},
    {"stars": 750, "uzs": "195 000", "rub": "1 400", "usd": "15.6"},
    {"stars": 1000, "uzs": "255 000", "rub": "1 840", "usd": "20.4"},
    {"stars": 1500, "uzs": "400 000", "rub": "2 890", "usd": "32"},
    {"stars": 2500, "uzs": "650 000", "rub": "4 700", "usd": "52"},
    {"stars": 5000, "uzs": "1 250 000", "rub": "9 000", "usd": "100"},
    {"stars": 10000, "uzs": "2 500 000", "rub": "18 000", "usd": "200"},
]

# --- PREMIUM PRICES ---
PREMIUM_PRICES = [
    {"id": "p_1", "uzs": "55 000", "rub": "400", "usd": "4.5", "key": "month_1"},
    {"id": "p_12", "uzs": "450 000", "rub": "3 250", "usd": "36", "key": "year_1"},
]

# --- KEYBOARDS ---
def get_lang_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="lang_uz")],
            [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru")],
            [InlineKeyboardButton(text="🇬🇧 English", callback_data="lang_en")],
        ]
    )

def get_main_menu(lang: str):
    t = TEXTS[lang]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t["buy_premium"], callback_data="buy_premium")],
            [InlineKeyboardButton(text=t["buy_stars"], callback_data="buy_stars")],
            [InlineKeyboardButton(text=t["change_lang"], callback_data="change_lang")],
        ]
    )

def get_premium_menu(lang: str):
    t = TEXTS[lang]
    keyboard = []
    
    # Select currency based on language
    currency_map = {
        "uz": ("uzs", "UZS"),
        "ru": ("rub", "RUB"),
        "en": ("usd", "$")
    }
    
    key, symbol = currency_map.get(lang, ("usd", "$"))
    
    for item in PREMIUM_PRICES:
        duration_text = t[item["key"]]
        price = item[key]
        if key == "usd":
            text = f"{duration_text} - {symbol}{price}"
        else:
            text = f"{duration_text} - {price} {symbol}"
            
        keyboard.append([InlineKeyboardButton(text=text, callback_data=item["id"])])
    
    keyboard.append([InlineKeyboardButton(text=t["back"], callback_data="main_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_stars_menu(lang: str):
    t = TEXTS[lang]
    keyboard = []
    
    # Select currency based on language
    currency_map = {
        "uz": ("uzs", "UZS"),
        "ru": ("rub", "RUB"),
        "en": ("usd", "$")
    }
    
    key, symbol = currency_map.get(lang, ("usd", "$"))
    
    for item in STARS_PRICES:
        price = item[key]
        if key == "usd":
            text = f"{item['stars']} ⭐ - {symbol}{price}"
        else:
            text = f"{item['stars']} ⭐ - {price} {symbol}"
            
        keyboard.append([InlineKeyboardButton(text=text, callback_data=f"s_{item['stars']}")])
    
    keyboard.append([InlineKeyboardButton(text=t["back"], callback_data="main_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

# --- HANDLERS ---
router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message):
    lang = await get_user_lang(message.from_user.id)
    await message.answer(TEXTS[lang]["welcome"], reply_markup=get_lang_keyboard())

@router.callback_query(F.data.startswith("lang_"))
async def set_lang_handler(callback: CallbackQuery):
    lang = callback.data.split("_")[1]
    await set_user_lang(callback.from_user.id, lang)
    await callback.message.edit_text(TEXTS[lang]["main_menu"], reply_markup=get_main_menu(lang))
    await callback.answer()

@router.callback_query(F.data == "main_menu")
async def show_main_menu(callback: CallbackQuery):
    lang = await get_user_lang(callback.from_user.id)
    await callback.message.edit_text(TEXTS[lang]["main_menu"], reply_markup=get_main_menu(lang))
    await callback.answer()

@router.callback_query(F.data == "buy_premium")
async def buy_premium(callback: CallbackQuery):
    lang = await get_user_lang(callback.from_user.id)
    await callback.message.edit_text(TEXTS[lang]["choose_plan"], reply_markup=get_premium_menu(lang))
    await callback.answer()

@router.callback_query(F.data == "buy_stars")
async def buy_stars(callback: CallbackQuery):
    lang = await get_user_lang(callback.from_user.id)
    await callback.message.edit_text(TEXTS[lang]["choose_amount"], reply_markup=get_stars_menu(lang))
    await callback.answer()

@router.callback_query(F.data == "change_lang")
async def change_lang(callback: CallbackQuery):
    lang = await get_user_lang(callback.from_user.id)
    await callback.message.edit_text(TEXTS[lang]["welcome"], reply_markup=get_lang_keyboard())
    await callback.answer()

@router.callback_query(F.data.startswith("p_"))
@router.callback_query(F.data.startswith("s_"))
async def process_selection(callback: CallbackQuery):
    lang = await get_user_lang(callback.from_user.id)
    t = TEXTS[lang]
    data = callback.data
    
    # Currency mapping
    currency_map = {
        "uz": ("uzs", "UZS"),
        "ru": ("rub", "RUB"),
        "en": ("usd", "$")
    }
    cur_key, cur_symbol = currency_map.get(lang, ("usd", "$"))
    
    item_name = ""
    price_str = ""
    product_type = ""
    
    if data.startswith("s_"):
        stars_count = int(data.split("_")[1])
        product_type = "stars"
        item_name = f"{stars_count} ⭐"
        # Find price
        for item in STARS_PRICES:
            if item["stars"] == stars_count:
                price_val = item[cur_key]
                price_str = f"{price_val} {cur_symbol}" if cur_key != "usd" else f"{cur_symbol}{price_val}"
                break
    elif data.startswith("p_"):
        product_type = "premium"
        # Find premium plan
        for item in PREMIUM_PRICES:
            if item["id"] == data:
                item_name = f"Telegram Premium ({t[item['key']]})"
                price_val = item[cur_key]
                price_str = f"{price_val} {cur_symbol}" if cur_key != "usd" else f"{cur_symbol}{price_val}"
                break
    
    if not item_name:
        await callback.answer("Error finding item", show_alert=True)
        return

    # Generate payment link
    pay_url = f"{DOMAIN}pay?user_id={callback.from_user.id}&product={product_type}"
    
    # Message content
    msg_text = (
        f"<b>{t['selected']}</b> {item_name}\n"
        f"<b>{t['price']}</b> {price_str}\n\n"
        f"{t['pay_instruction']}"
    )
    
    # Keyboard with Pay and Back buttons
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t["pay_button"], url=pay_url)],
        [InlineKeyboardButton(text=t["back"], callback_data="buy_" + product_type)]
    ])
    
    await callback.message.edit_text(msg_text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- MAIN ---
async def main():
    if not BOT_TOKEN:
        print("Error: BOT_TOKEN is not set in .env file")
        return

    await init_db()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    print("Bot is starting...")
    try:
        await dp.start_polling(bot)
    except Exception as e:
        print(f"Bot failed to start: {e}")

if __name__ == "__main__":
    asyncio.run(main())
