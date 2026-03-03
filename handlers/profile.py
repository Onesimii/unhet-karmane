from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from database.db import async_session
from database.models import User, Product, Sale, Expense
from sqlalchemy import select, func, and_
from datetime import datetime, timedelta

router = Router()

async def get_profile_stats(session, user_id, days=None):
    """
    Calculates profile statistics for a given user and period.
    :param days: Number of days. If None, calculates for 'All time'.
    """
    # 1. Base filter
    sale_filters = [Sale.user_id == user_id]
    expense_filters = [Expense.user_id == user_id]
    
    if days is not None:
        start_date = datetime.utcnow() - timedelta(days=days)
        sale_filters.append(Sale.created_at >= start_date)
        expense_filters.append(Expense.created_at >= start_date)

    # 2. Revenue and Profit from Sales
    sales_res = await session.execute(
        select(
            func.sum(Sale.sale_price * Sale.quantity).label("revenue"),
            func.sum(Sale.profit).label("gross_profit")
        ).where(and_(*sale_filters))
    )
    sales_data = sales_res.one()
    revenue = float(sales_data.revenue or 0.0)
    gross_profit = float(sales_data.gross_profit or 0.0)

    # 3. Total Expenses
    expense_res = await session.execute(
        select(func.sum(Expense.amount)).where(and_(*expense_filters))
    )
    total_expenses = float(expense_res.scalar() or 0.0)

    # 4. Net Profit and Margin
    net_profit = gross_profit - total_expenses
    margin = (gross_profit / revenue * 100) if revenue > 0 else 0.0

    # 5. Status Indicator
    if net_profit > 0:
        status = "🟢 Развиваемся (Прибыль)"
    elif net_profit < 0:
        status = "🔴 В минусе (Убытки)"
    else:
        status = "🟡 В нуле (Точка безубыточности)"

    return {
        "revenue": revenue,
        "gross_profit": gross_profit,
        "expenses": total_expenses,
        "net_profit": net_profit,
        "margin": margin,
        "status": status,
        "days": days
    }

def get_profile_kb(can_change=True):
    buttons = [
        [
            InlineKeyboardButton(text="📅 7 дней", callback_data="profile_period:7"),
            InlineKeyboardButton(text="📅 30 дней", callback_data="profile_period:30")
        ],
        [InlineKeyboardButton(text="♾ Всё время", callback_data="profile_period:all")]
    ]
    if can_change:
        buttons.append([
            InlineKeyboardButton(text="🇰🇬 KGS", callback_data="change_currency:KGS"),
            InlineKeyboardButton(text="🇰🇿 KZT", callback_data="change_currency:KZT"),
            InlineKeyboardButton(text="🇷🇺 RUB", callback_data="change_currency:RUB"),
            InlineKeyboardButton(text="🇺🇸 USD", callback_data="change_currency:USD")
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

async def check_user_has_data(session, user_id):
    # Check products
    p_res = await session.execute(select(func.count(Product.id)).where(Product.owner_id == user_id))
    if p_res.scalar() > 0: return True
    # Check sales
    s_res = await session.execute(select(func.count(Sale.id)).where(Sale.user_id == user_id))
    if s_res.scalar() > 0: return True
    return False

def format_profile_text(user, stats, product_count, can_change=True):
    from services.calculations import get_currency_symbol
    symbol = get_currency_symbol(user.currency)
    
    reg_date = user.created_at.strftime("%d.%m.%Y")
    period_str = f"{stats['days']} дн." if stats['days'] else "всё время"
    
    change_status = "✅ Доступна" if can_change else "❌ Заблокирована (есть данные)"
    
    return (
        f"👤 **Профиль пользователя**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🆔 **ID:** `{user.telegram_id}`\n"
        f"📅 **Регистрация:** `{reg_date}`\n"
        f"📦 **Товаров в базе:** `{product_count}`\n"
        f"💱 **Валюта:** `{user.currency} ({symbol})`\n"
        f"🔓 **Смена валюты:** {change_status}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📊 **Период:** `{period_str}`\n"
        f"💰 **Выручка:** `{stats['revenue']:.2f} {symbol}`\n"
        f"📈 **Валовая прибыль:** `{stats['gross_profit']:.2f} {symbol}`\n"
        f"💸 **Расходы:** `{stats['expenses']:.2f} {symbol}`\n"
        f"──────────────────\n"
        f"🏆 **Чистая прибыль:** `{stats['net_profit']:.2f} {symbol}`\n"
        f"🎯 **Маржа:** `{stats['margin']:.1f}%`\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📌 **Статус:** {stats['status']}\n"
        f"━━━━━━━━━━━━━━━━━━"
    )

@router.message(F.text == "👤 Мой профиль")
async def profile_handler(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == message.from_user.id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            await message.answer("❌ Профиль не найден.")
            return

        product_count_res = await session.execute(
            select(func.count(Product.id)).where(Product.owner_id == user.id)
        )
        product_count = product_count_res.scalar() or 0
        
        has_data = await check_user_has_data(session, user.id)
        stats = await get_profile_stats(session, user.id, days=None)
        text = format_profile_text(user, stats, product_count, can_change=not has_data)
        
        await message.answer(text, reply_markup=get_profile_kb(can_change=not has_data), parse_mode="Markdown")

@router.callback_query(F.data.startswith("profile_period:"))
async def process_profile_period(callback: types.CallbackQuery):
    period = callback.data.split(":")[1]
    days = int(period) if period != "all" else None
    
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == callback.from_user.id)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            await callback.answer("❌ Пользователь не найден.")
            return

        product_count_res = await session.execute(
            select(func.count(Product.id)).where(Product.owner_id == user.id)
        )
        product_count = product_count_res.scalar() or 0
        
        has_data = await check_user_has_data(session, user.id)
        stats = await get_profile_stats(session, user.id, days=days)
        text = format_profile_text(user, stats, product_count, can_change=not has_data)
        
        try:
            await callback.message.edit_text(text, reply_markup=get_profile_kb(can_change=not has_data), parse_mode="Markdown")
        except Exception:
            pass
    await callback.answer()

@router.callback_query(F.data.startswith("change_currency:"))
async def process_change_currency(callback: types.CallbackQuery):
    new_currency = callback.data.split(":")[1]
    
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == callback.from_user.id)
        )
        user = result.scalar_one_or_none()
        
        if user:
            has_data = await check_user_has_data(session, user.id)
            if has_data:
                await callback.answer("❌ Смена валюты невозможна: у вас уже есть данные (товары или продажи).", show_alert=True)
                return

            user.currency = new_currency
            await session.commit()
            
            # Refresh profile view
            product_count_res = await session.execute(
                select(func.count(Product.id)).where(Product.owner_id == user.id)
            )
            product_count = product_count_res.scalar() or 0
            
            stats = await get_profile_stats(session, user.id, days=None)
            text = format_profile_text(user, stats, product_count)
            
            await callback.message.edit_text(text, reply_markup=get_profile_kb(), parse_mode="Markdown")
            await callback.answer(f"✅ Валюта изменена на {new_currency}")
        else:
            await callback.answer("❌ Ошибка при смене валюты", show_alert=True)
