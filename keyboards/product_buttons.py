from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def get_product_actions(product_id: int):
    buttons = [
        [
            InlineKeyboardButton(text="💵 Продать 1", callback_data=f"sell_1_{product_id}"),
            InlineKeyboardButton(text="📦 Продать много", callback_data=f"sell_many_{product_id}")
        ],
        [InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_product:{product_id}")],
        [InlineKeyboardButton(text="❌ Удалить", callback_data=f"delete_product:{product_id}")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)
