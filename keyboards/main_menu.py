from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def get_main_menu():
    buttons = [
        [KeyboardButton(text="➕ Добавить товар"), KeyboardButton(text="📦 Склад")],
        [KeyboardButton(text="💸 Расходы"), KeyboardButton(text="📊 Отчеты")],
        [KeyboardButton(text="🏢 Мой профиль")]
    ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)
