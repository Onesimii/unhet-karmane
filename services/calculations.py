from sqlalchemy import select, func, and_
from database.models import Product, Sale, Expense, User
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, time

def get_currency_symbol(currency_code: str) -> str:
    symbols = {
        "KGS": "сом",
        "KZT": "₸",
        "RUB": "₽",
        "USD": "$"
    }
    return symbols.get(currency_code, currency_code)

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
            )
        )
    )
    res = result.one()
    return res[0] or 0.0, res[1] or 0.0

async def get_periodic_stats(session: AsyncSession, telegram_id: int, days: int):
    # Get user id
    user_res = await session.execute(select(User.id).where(User.telegram_id == telegram_id))
    user_id = user_res.scalar()
    if not user_id:
        return {}

    from datetime import timedelta
    start_date = datetime.combine(datetime.utcnow().date() - timedelta(days=days), time.min)
    
    sales_res = await session.execute(
        select(
            func.sum(Sale.sale_price * Sale.quantity).label("revenue"),
            func.sum(Sale.quantity).label("qty"),
            func.sum(Sale.profit).label("profit")
        ).where(
            and_(
                Sale.user_id == user_id,
                Sale.created_at >= start_date
            )
        )
    )
    sales = sales_res.one()
    
    # Since periodic stats are aggregated, we'll use user's default currency for the total
    user_curr_res = await session.execute(select(User.currency).where(User.id == user_id))
    user_currency = user_curr_res.scalar() or "KGS"
    
    # Expenses analytics
    exp_res = await session.execute(
        select(func.sum(Expense.amount)).where(
            and_(
                Expense.user_id == user_id,
                Expense.created_at >= start_date
            )
        )
    )
    expenses = exp_res.scalar() or 0.0
    
    return {
        "revenue": float(sales[0] or 0.0),
        "qty": int(sales[1] or 0),
        "gross_profit": float(sales[2] or 0.0),
        "expenses": expenses,
        "net_profit": float(sales[2] or 0.0) - expenses,
        "currency": user_currency
    }
async def get_product_analytics(session: AsyncSession, user_id: int):
    # Aggregated stats per product
    # SUM(quantity), SUM(quantity * sale_price), SUM(profit), AVG(sale_price)
    result = await session.execute(
        select(
            Product.name,
            func.sum(Sale.quantity).label("total_sold"),
            func.sum(Sale.sale_price * Sale.quantity).label("total_revenue"),
            func.sum(Sale.profit).label("total_profit"),
            func.avg(Sale.sale_price).label("avg_price"),
            Sale.sale_currency
        )
        .join(Sale, Sale.product_id == Product.id)
        .where(Sale.user_id == user_id)
        .group_by(Product.id, Product.name, Sale.sale_currency)
    )
    
    return result.all()
