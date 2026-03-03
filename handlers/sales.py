from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.db import async_session
from database.models import Product, Sale, User
from sqlalchemy import select

router = Router()

class SellProduct(StatesGroup):
    info = State()

@router.callback_query(F.data.startswith("sell_start_"))
async def start_sale(callback: types.CallbackQuery, state: FSMContext):
    product_id = int(callback.data.split("_")[2])
    await state.update_data(product_id=product_id)
    await state.set_state(SellProduct.info)
    await callback.message.answer(
        "📝 Введите данные продажи через пробел:\n"
        "**Количество ЦенаПродажи**\n\n"
        "Пример: 5 750",
        parse_mode="Markdown"
    )
    await callback.answer()

@router.message(SellProduct.info)
async def process_sell_info(message: types.Message, state: FSMContext):
    if not message.text:
        await message.answer("❌ Ошибка! Введите данные в формате: Количество ЦенаПродажи")
        return

    try:
        parts = message.text.split()
        quantity = int(parts[0])
        sale_price = float(parts[1])
        
        data = await state.get_data()
        product_id = data['product_id']
        
        async with async_session() as session:
            product = await session.get(Product, product_id)
            user_result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
            user = user_result.scalar_one()
            
            if not product or product.quantity < quantity:
                await message.answer(f"❌ Недостаточно товара! Доступно: {product.quantity if product else 0}")
                await state.clear()
                return
            
            # Profit: (SalePrice - CostPrice) * Quantity
            total_profit = (sale_price - product.cost_price) * quantity
            
            sale = Sale(
                product_id=product.id,
                user_id=user.id,
                quantity=quantity,
                sale_price=sale_price,
                profit=total_profit
            )
            product.quantity -= quantity
            session.add(sale)
            await session.commit()
            
            await message.answer(
                f"✅ Продано: {quantity} шт. {product.name}\n"
                f"💰 Прибыль: {total_profit:.2f}\n"
                f"📦 Остаток: {product.quantity} шт."
            )
    except (ValueError, IndexError):
        await message.answer("❌ Ошибка ввода. Введите: Количество ЦенаПродажи\nПример: 5 750")
    finally:
        await state.clear()
