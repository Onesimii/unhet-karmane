from aiogram import Router, types
from aiogram.filters import CommandStart
from database.db import async_session
from database.models import User
from sqlalchemy import select
from keyboards.main_menu import get_main_menu

router = Router()

@router.message(CommandStart())
async def cmd_start(message: types.Message):
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one_or_none()
        
        if not user:
            user = User(telegram_id=message.from_user.id, username=message.from_user.username)
            session.add(user)
            await session.commit()
            
    await message.answer(
        f"Привет, {message.from_user.full_name}! Это бот для учета товаров. Выберите действие в меню.",
        reply_markup=get_main_menu()
    )
