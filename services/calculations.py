from sqlalchemy import select, func, and_
from database.models import Product, Sale, Expense, User
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, time

async def get_total_expenses(session: AsyncSession, user_id: int):
    result = await session.execute(select(func.sum(Expense.amount)).where(Expense.user_id == user_id))
    return result.scalar() or 0.0

async def get_financial_stats(session: AsyncSession, telegram_id: int):
    user_res = await session.execute(select(User.id).where(User.telegram_id == telegram_id))
    user_id = user_res.scalar()
    
    if not user_id:
        return {}
        
    # Invested in stock (Stock balance)
    inv_res = await session.execute(
        select(func.sum(Product.cost_price * Product.quantity)).where(Product.owner_id == user_id)
    )
    invested = inv_res.scalar() or 0.0
    
    # Total Revenue (sum(sale_price * quantity))
    rev_res = await session.execute(
        select(func.sum(Sale.sale_price * Sale.quantity)).where(Sale.user_id == user_id)
    )
    revenue = rev_res.scalar() or 0.0
    
    # Gross Profit (sum of all sale.profit)
    gp_res = await session.execute(
        select(func.sum(Sale.profit)).where(Sale.user_id == user_id)
    )
    gross_profit = gp_res.scalar() or 0.0
    
    # Total Expenses
    expenses = await get_total_expenses(session, user_id)
    
    # Total stock qty (Balance)
    stock_res = await session.execute(
        select(func.sum(Product.quantity)).where(Product.owner_id == user_id)
    )
    stock_qty = stock_res.scalar() or 0
    
    return {
        "stock_qty": stock_qty,
        "invested": invested,
        "revenue": revenue,
        "gross_profit": gross_profit,
        "expenses": expenses,
        "net_profit": gross_profit - expenses
    }

async def get_daily_user_stats(session: AsyncSession, user_id: int):
    today_start = datetime.combine(datetime.utcnow().date(), time.min)
    
    result = await session.execute(
        select(
            func.sum(Sale.sale_price * Sale.quantity),
            func.sum(Sale.profit)
        ).where(
            and_(
                Sale.user_id == user_id,
                Sale.created_at >= today_start
            )
        )
    )
    res = result.one()
    return res[0] or 0.0, res[1] or 0.0
