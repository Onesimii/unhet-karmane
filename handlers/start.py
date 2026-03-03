from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from database.db import async_session
from database.models import User
from sqlalchemy import select
from keyboards.main_menu import get_main_menu
from aiogram import F
router = Router()

@router.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one_or_none()
        
        if not user:
            user = User(telegram_id=message.from_user.id, username=message.from_user.username)
            session.add(user)
            await session.commit()
            await session.refresh(user)
        
        if not user.currency:
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="🇰🇬 KGS", callback_data="set_init_curr:KGS"),
                    InlineKeyboardButton(text="🇰🇿 KZT", callback_data="set_init_curr:KZT")
                ],
                [
                    InlineKeyboardButton(text="🇷🇺 RUB", callback_data="set_init_curr:RUB"),
                    InlineKeyboardButton(text="🇺🇸 USD", callback_data="set_init_curr:USD")
                ]
            ])
            await message.answer(
                f"👋 Привет, {message.from_user.full_name}!\n"
                "Для начала работы выберите основную валюту учета.\n"
                "**Внимание:** смену валюты можно будет произвести только пока у вас нет товаров и продаж.",
                reply_markup=kb,
                parse_mode="Markdown"
            )
            return

    await message.answer(
        f"Привет, {message.from_user.full_name}! Это бот для учета товаров. Выберите действие в меню.",
        reply_markup=get_main_menu()
    )

@router.callback_query(F.data.startswith("set_init_curr:"))
async def process_set_init_currency(callback: types.CallbackQuery):
    currency = callback.data.split(":")[1]
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = result.scalar_one_or_none()
        if user:
            user.currency = currency
            await session.commit()
            await callback.message.answer(
                f"✅ Валюта `{currency}` установлена! Теперь вы можете пользоваться всеми функциями бота.",
                reply_markup=get_main_menu(),
                parse_mode="Markdown"
            )
            await callback.message.delete()
    await callback.answer()
