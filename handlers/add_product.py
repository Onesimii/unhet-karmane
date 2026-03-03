from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.db import async_session
from database.models import Product, User
from sqlalchemy import select, and_

router = Router()

class AddProduct(StatesGroup):
    info = State()

@router.message(F.text == "➕ Добавить товар")
async def start_add_product(message: types.Message, state: FSMContext):
    await state.set_state(AddProduct.info)
    await message.answer(
        "📝 Введите данные прихода через пробел:\n"
        "**Название Количество Себестоимость**\n\n"
        "Пример: Футболка 20 500",
        parse_mode="Markdown"
    )

@router.message(AddProduct.info)
async def process_add_info(message: types.Message, state: FSMContext):
    if not message.text:
        await message.answer("❌ Ошибка! Введите данные в формате: Название Количество Себестоимость")
        return

    try:
        parts = message.text.split()
        if len(parts) < 3:
            raise ValueError()
            
        cost_price = float(parts[-1])
        quantity = int(parts[-2])
        name = " ".join(parts[:-2])
        
        async with async_session() as session:
            # Get user
            user_res = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
            user = user_res.scalar_one()
            
            # Check if product exists
            existing_res = await session.execute(
                select(Product).where(
                    and_(Product.name == name, Product.owner_id == user.id)
                )
            )
            product = existing_res.scalar_one_or_none()
            
            if product:
                # Update existing
                product.quantity += quantity
                product.cost_price = cost_price
                await message.answer(f"✅ Остаток товара '{name}' увеличен на {quantity}. Новая себестоимость: {cost_price}")
            else:
                # Create new
                product = Product(
                    name=name,
                    quantity=quantity,
                    cost_price=cost_price,
                    owner_id=user.id
                )
                session.add(product)
                await message.answer(f"✅ Товар '{name}' добавлен на склад.")
            
            await session.commit()
            
    except (ValueError, IndexError):
        await message.answer("❌ Ошибка! Введите: Название Количество Себестоимость\nПример: Футболка 20 500")
    finally:
        await state.clear()
