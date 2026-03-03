from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.db import async_session
from database.models import User, Expense
from sqlalchemy import select

router = Router()

class AddExpense(StatesGroup):
    info = State()

@router.message(F.text == "💸 Расходы")
async def start_add_expense(message: types.Message, state: FSMContext):
    await state.set_state(AddExpense.info)
    await message.answer(
        "📝 Введите данные расхода через пробел:\n"
        "**Сумма Описание**\n\n"
        "Пример: 1500 Аренда",
        parse_mode="Markdown"
    )

@router.message(AddExpense.info)
async def process_expense(message: types.Message, state: FSMContext):
    if not message.text:
        await message.answer("❌ Ошибка! Введите данные в формате: Сумма Описание")
        return

    try:
        parts = message.text.split()
        amount = float(parts[0])
        description = " ".join(parts[1:]) if len(parts) > 1 else "Прочее"
        
        async with async_session() as session:
            result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
            user = result.scalar_one()
            
            expense = Expense(
                user_id=user.id,
                amount=amount,
                description=description
            )
            session.add(expense)
            await session.commit()
            
            await message.answer(f"✅ Расход '{description}' на сумму {amount} записан.")
    except (ValueError, IndexError):
        await message.answer("❌ Ошибка! Введите: Сумма Описание\nПример: 1500 Аренда")
    finally:
        await state.clear()
