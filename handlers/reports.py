from aiogram import Router, F
from aiogram.types import Message
from database.db import async_session
from services.calculations import get_financial_stats

router = Router()

@router.message(F.text == "📊 Отчеты")
async def show_reports(message: Message):
    async with async_session() as session:
        stats = await get_financial_stats(session, message.from_user.id)
        
    if not stats:
        await message.answer("Нет данных для отчета.")
        return
        
    text = (
        "📈 **Финансовый отчет**\n"
        "──────────────────\n"
        f"📦 **Остаток товара:** `{stats['stock_qty']} шт.`\n"
        f"💰 **Вложено в товар:** `{stats['invested']:.2f}`\n"
        f"📊 **Общая выручка:** `{stats['revenue']:.2f}`\n"
        f"➕ **Валовая прибыль:** `{stats['gross_profit']:.2f}`\n"
        f"➖ **Расходы:** `{stats['expenses']:.2f}`\n"
        "──────────────────\n"
        f"💎 **Чистая прибыль:** `{stats['net_profit']:.2f}`"
    )
    await message.answer(text, parse_mode="Markdown")
