from aiogram import Router, F, types
from aiogram.types import Message, CallbackQuery
from sqlalchemy import select
from database.db import async_session
from database.models import User
from services.calculations import get_financial_stats, get_product_analytics
from keyboards.reports import get_reports_menu
from keyboards.main_menu import get_main_menu

router = Router()

@router.message(F.text == "📊 Отчеты")
async def show_reports_menu(message: Message):
    await message.answer("📊 **Выберите тип отчета:**", reply_markup=get_reports_menu(), parse_mode="Markdown")

@router.callback_query(F.data == "report_general")
async def process_general_report(callback: CallbackQuery):
    async with async_session() as session:
        # Get user for currency
        user_res = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = user_res.scalar_one()
        
        from services.calculations import get_currency_symbol
        symbol = get_currency_symbol(user.currency)
        
        stats = await get_financial_stats(session, callback.from_user.id)
        
    if not stats:
        await callback.message.answer("Нет данных для отчета.")
        await callback.answer()
        return
        
    text = (
        "📈 **Финансовый отчет**\n"
        "──────────────────\n"
        f"📦 **Остаток товара:** `{stats['stock_qty']} шт.`\n"
        f"💰 **Вложено в товар:** `{stats['invested']:.2f} {symbol}`\n"
        f"📊 **Общая выручка:** `{stats['revenue']:.2f} {symbol}`\n"
        f"➕ **Валовая прибыль:** `{stats['gross_profit']:.2f} {symbol}`\n"
        f"➖ **Расходы:** `{stats['expenses']:.2f} {symbol}`\n"
        "──────────────────\n"
        f"💎 **Чистая прибыль:** `{stats['net_profit']:.2f} {symbol}`"
    )
    await callback.message.answer(text, parse_mode="Markdown")
    await callback.answer()

@router.callback_query(F.data == "report_products")
async def process_products_report(callback: CallbackQuery):
    async with async_session() as session:
        # Get internal user id
        user_res = await session.execute(select(User.id).where(User.telegram_id == callback.from_user.id))
        user_id = user_res.scalar()
        
        if not user_id:
            await callback.message.answer("Пользователь не найден.")
            await callback.answer()
            return
            
        stats = await get_product_analytics(session, user_id)
        
    # Get currency symbol helper
    async with async_session() as session:
        user_res = await session.execute(select(User).where(User.id == user_id))
        user = user_res.scalar_one()
        from services.calculations import get_currency_symbol
        symbol = get_currency_symbol(user.currency)
        
    report_lines = ["📈 **Аналитика по товарам**\n"]
    for row in stats:
        line = (
            f"📦 **{row[0]}**\n"
            f"Продано: `{row[1]}`\n"
            f"Выручка: `{row[2]:.2f} {symbol}`\n"
            f"Прибыль: `{row[3]:.2f} {symbol}`\n"
            f"Средняя цена: `{row[4]:.2f} {symbol}`\n"
        )
        report_lines.append(line)
        
    await callback.message.answer("\n".join(report_lines), parse_mode="Markdown")
    await callback.answer()

@router.callback_query(F.data == "report_period")
async def process_period_report(callback: CallbackQuery):
    from keyboards.reports import get_period_menu
    await callback.message.edit_text("📅 **Выберите период:**", reply_markup=get_period_menu(), parse_mode="Markdown")
    await callback.answer()

@router.callback_query(F.data.startswith("period_"))
async def process_specific_period(callback: CallbackQuery):
    days = int(callback.data.split("_")[1])
    from services.calculations import get_periodic_stats, get_currency_symbol
    
    async with async_session() as session:
        # Get user for currency
        user_res = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = user_res.scalar_one()
        symbol = get_currency_symbol(user.currency)
        
        stats = await get_periodic_stats(session, callback.from_user.id, days)
        
    if not stats or stats.get("qty", 0) == 0 and stats.get("expenses", 0) == 0:
        await callback.message.answer("За этот период данных нет.")
        await callback.answer()
        return

    period_name = "Сегодня" if days == 0 else f"Последние {days} дней"
    
    text = (
        f"📅 **Отчет: {period_name}**\n"
        "──────────────────\n"
        f"💰 **Выручка:** `{stats['revenue']:.2f} {symbol}`\n"
        f"🔢 **Продаж:** `{stats['qty']} ед.`\n"
        f"📊 **Вал. прибыль:** `{stats['gross_profit']:.2f} {symbol}`\n"
        f"💸 **Расходы:** `{stats['expenses']:.2f} {symbol}`\n"
        "──────────────────\n"
        f"💎 **Чистая прибыль:** `{stats['net_profit']:.2f} {symbol}`"
    )
    await callback.message.answer(text, parse_mode="Markdown")
    await callback.answer()

@router.callback_query(F.data == "report_period_back")
async def process_period_back(callback: CallbackQuery):
    from keyboards.reports import get_reports_menu
    await callback.message.edit_text("📊 **Выберите тип отчета:**", reply_markup=get_reports_menu(), parse_mode="Markdown")
    await callback.answer()

@router.callback_query(F.data == "back_to_main")
async def process_back_to_main(callback: CallbackQuery):
    await callback.message.answer("Главное меню", reply_markup=get_main_menu())
    await callback.message.delete()
    await callback.answer()
