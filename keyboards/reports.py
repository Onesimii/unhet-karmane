from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def get_reports_menu():
    buttons = [
        [InlineKeyboardButton(text="💵 Общий финансовый отчет", callback_data="report_general")],
        [InlineKeyboardButton(text="📦 Отчет по товарам", callback_data="report_products")],
        [InlineKeyboardButton(text="📅 Отчет по периоду", callback_data="report_period")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_period_menu():
    buttons = [
        [InlineKeyboardButton(text="Сегодня", callback_data="period_0")],
        [InlineKeyboardButton(text="7 дней", callback_data="period_7")],
        [InlineKeyboardButton(text="30 дней", callback_data="period_30")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="report_period_back")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)
