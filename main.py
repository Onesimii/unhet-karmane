import asyncio
import logging
from aiogram import Bot, Dispatcher
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN
from database.db import init_db, async_session
from handlers import start, add_product, warehouse, sales, reports, expenses, profile
from services.calculations import get_daily_user_stats
from database.models import User
from sqlalchemy import select

logging.basicConfig(level=logging.INFO)

async def send_daily_report(bot: Bot):
    async with async_session() as session:
        result = await session.execute(select(User))
        users = result.scalars().all()
        
        for user in users:
            revenue, profit = await get_daily_user_stats(session, user.id)
            
            if revenue > 0:
                report_text = (
                    "🌒 **Ежедневный отчет**\n"
                    "──────────────────\n"
                    f"📈 Выручка за сегодня: `{revenue:.2f}`\n"
                    f"💎 Чистая прибыль (грязная): `{profit:.2f}`\n"
                    "──────────────────"
                )
                try:
                    await bot.send_message(user.telegram_id, report_text, parse_mode="Markdown")
                except Exception as e:
                    logging.error(f"Failed to send report to {user.telegram_id}: {e}")

async def main():
    # Initialize DB
    await init_db()

    # Initialize Bot and Dispatcher
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Register Routers
    dp.include_router(start.router)
    dp.include_router(add_product.router)
    dp.include_router(warehouse.router)
    dp.include_router(sales.router)
    dp.include_router(reports.router)
    dp.include_router(expenses.router)
    dp.include_router(profile.router)

    # Setup Scheduler
    scheduler = AsyncIOScheduler(timezone="Asia/Bishkek")
    scheduler.add_job(send_daily_report, 'cron', hour=21, minute=0, args=[bot])
    scheduler.start()

    # Start Polling
    logging.info("Bot started...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
