from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from database.db import async_session
from database.models import Product, Sale, User
from sqlalchemy import select

router = Router()

class SellProduct(StatesGroup):
    waiting_for_info = State()

@router.callback_query(F.data.startswith("sell_1_"))
async def process_sell_one(callback: CallbackQuery, state: FSMContext):
    product_id = int(callback.data.split("_")[2])
    
    async with async_session() as session:
        product = await session.get(Product, product_id)
        if not product or product.quantity < 1:
            await callback.answer("❌ Товар закончился или не найден", show_alert=True)
            return
            
    await state.update_data(product_id=product_id, quantity=1)
    await state.set_state(SellProduct.waiting_for_info)
    
    await callback.message.answer(
        f"💰 Продажа: **{product.name}** (1 шт.)\nВведите цену продажи:",
        parse_mode="Markdown"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("sell_many_"))
async def process_sell_many(callback: CallbackQuery, state: FSMContext):
    product_id = int(callback.data.split("_")[2])
    
    async with async_session() as session:
        product = await session.get(Product, product_id)
        if not product or product.quantity < 1:
            await callback.answer("❌ Товар закончился или не найден", show_alert=True)
            return

    await state.update_data(product_id=product_id)
    await state.set_state(SellProduct.waiting_for_info)
    
    await callback.message.answer(
        f"📝 Продажа: **{product.name}**\nВведите количество и цену через пробел:\nПример: `5 750`",
        parse_mode="Markdown"
    )
    await callback.answer()

@router.message(SellProduct.waiting_for_info)
async def process_sell_input(message: Message, state: FSMContext):
    if not message.text:
        return

    try:
        data = await state.get_data()
        product_id = data['product_id']
        
        parts = message.text.split()
        
        if 'quantity' in data:
            quantity = data['quantity']
            sale_price = float(parts[0])
        else:
            quantity = int(parts[0])
            sale_price = float(parts[1])
            
        async with async_session() as session:
            product = await session.get(Product, product_id)
            user_res = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
            user = user_res.scalar_one()
            
            if not product or product.quantity < quantity:
                await message.answer(f"❌ Недостаточно товара! Доступно: {product.quantity if product else 0}")
                await state.clear()
                return
            
            profit = (sale_price - product.cost_price) * quantity
            
            sale = Sale(
                product_id=product.id,
                user_id=user.id,
                quantity=quantity,
                sale_price=sale_price,
                profit=profit,
                # sale_currency is now deprecated, we use user.currency globally
            )
            
            product.quantity -= quantity
            session.add(sale)
            await session.commit()
            
            from services.calculations import get_currency_symbol
            symbol = get_currency_symbol(user.currency)
            
            await message.answer(
                f"✅ **Успешно продано!**\n"
                f"📦 Товар: {product.name}\n"
                f"🔢 Кол-во: {quantity}\n"
                f"💰 Прибыль: {profit:.2f} {symbol}\n"
                f"📉 Остаток: {product.quantity}",
                parse_mode="Markdown"
            )
            
    except (ValueError, IndexError):
        await message.answer("❌ Ошибка ввода. Попробуйте еще раз.\nПример: `5 750` или просто цена для 1 шт.")
    finally:
        await state.clear()
