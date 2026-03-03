from aiogram import Router, types, F
from database.db import async_session
from database.models import Product, User
from sqlalchemy import select
from keyboards.product_buttons import get_product_actions
from services.calculations import get_financial_stats

router = Router()

@router.message(F.text == "📦 Склад")
async def show_warehouse(message: types.Message):
    async with async_session() as session:
        stats = await get_financial_stats(session, message.from_user.id)
        
        result = await session.execute(
            select(Product).join(User).where(User.telegram_id == message.from_user.id)
        )
        products = result.scalars().all()
        
        if not products:
            await message.answer("Ваш склад пуст.")
            return

        # Summary message
        summary = (
            "🏦 **Сводка по складу**\n"
            "──────────────────\n"
            f"📥 **Вложено (закуп):** `{stats.get('invested', 0):.2f}`\n"
            f"📦 **Остаток:** `{stats.get('stock_qty', 0)} шт.`\n"
            "──────────────────"
        )
        await message.answer(summary, parse_mode="Markdown")
            
        for p in products:
            text = (
                f"🏷 **{p.name}**\n"
                f"💰 Себестоимость: `{p.cost_price:.2f}`\n"
                f"📦 Количество: `{p.quantity}`\n"
                f"💎 Ценность: `{p.cost_price * p.quantity:.2f}`"
            )
            await message.answer(text, reply_markup=get_product_actions(p.id), parse_mode="Markdown")
