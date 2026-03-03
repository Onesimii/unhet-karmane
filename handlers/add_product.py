from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from database.db import async_session
from database.models import Product, User
from sqlalchemy import select, and_

router = Router()

class AddProduct(StatesGroup):
    name = State()
    unit = State()
    unit_custom = State()
    quantity = State()
    cost_price = State()
    photo = State()

def get_units_kb():
    buttons = [
        [KeyboardButton(text="Штуки"), KeyboardButton(text="Граммы")],
        [KeyboardButton(text="Литры"), KeyboardButton(text="Другое")],
        [KeyboardButton(text="❌ Отмена")]
    ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

def get_photo_kb():
    buttons = [
        [KeyboardButton(text="Пропустить")],
        [KeyboardButton(text="❌ Отмена")]
    ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

def get_cancel_kb():
    buttons = [
        [KeyboardButton(text="❌ Отмена")]
    ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

@router.message(F.text == "❌ Отмена")
async def cancel_handler(message: types.Message, state: FSMContext):
    await state.clear()
    from keyboards.main_menu import get_main_menu
    await message.answer("❌ Действие отменено.", reply_markup=get_main_menu())

@router.message(F.text == "➕ Добавить товар")
async def start_add_product(message: types.Message, state: FSMContext):
    await state.set_state(AddProduct.name)
    await message.answer("📦 Введите название товара:", reply_markup=get_cancel_kb())

@router.message(AddProduct.name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if not message.text:
        return
    await state.update_data(name=message.text)
    await state.set_state(AddProduct.unit)
    await message.answer("📏 Выберите единицу измерения:", reply_markup=get_units_kb())

@router.message(AddProduct.unit, F.text)
async def process_unit(message: types.Message, state: FSMContext):
    if not message.text:
        return
    if message.text == "Другое":
        await state.set_state(AddProduct.unit_custom)
        await message.answer("Введите единицу измерения вручную:", reply_markup=get_cancel_kb())
    else:
        await state.update_data(unit=message.text)
        await state.set_state(AddProduct.quantity)
        await message.answer("📊 Сколько пришло? (только число):", reply_markup=get_cancel_kb())

@router.message(AddProduct.unit_custom, F.text)
async def process_unit_custom(message: types.Message, state: FSMContext):
    if not message.text:
        return
    await state.update_data(unit=message.text)
    await state.set_state(AddProduct.quantity)
    await message.answer("📊 Сколько пришло? (только число):")

@router.message(AddProduct.quantity, F.text)
async def process_quantity(message: types.Message, state: FSMContext):
    if not message.text:
        return
    try:
        qty = int(message.text)
        await state.update_data(quantity=qty)
        await state.set_state(AddProduct.cost_price)
        await message.answer("💰 Себестоимость за 1 единицу? (только число):", reply_markup=get_cancel_kb())
    except ValueError:
        await message.answer("❌ Ошибка! Введите целое число.")

@router.message(AddProduct.cost_price, F.text)
async def process_cost_price(message: types.Message, state: FSMContext):
    if not message.text:
        return
    try:
        price = float(message.text)
        await state.update_data(cost_price=price)
        await state.set_state(AddProduct.photo)
        await message.answer("📸 Хотите добавить фото?", reply_markup=get_photo_kb())
    except ValueError:
        await message.answer("❌ Ошибка! Введите число (можно с точкой).")

async def save_product_to_db(message: types.Message, state: FSMContext, photo_id: str = None):
    data = await state.get_data()
    async with async_session() as session:
        # Get user
        user_res = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = user_res.scalar_one()
        
        # Check if exists
        existing_res = await session.execute(
            select(Product).where(
                and_(Product.name == data['name'], Product.owner_id == user.id)
            )
        )
        product = existing_res.scalar_one_or_none()
        
        if product:
            product.quantity += data['quantity']
            product.cost_price = data['cost_price']
            product.unit = data['unit']
            if photo_id:
                product.photo_id = photo_id
        else:
            product = Product(
                name=data['name'],
                unit=data['unit'],
                quantity=data['quantity'],
                cost_price=data['cost_price'],
                photo_id=photo_id,
                owner_id=user.id
            )
            session.add(product)
        
        await session.commit()
    
    confirm_text = (
        "✅ **Товар добавлен:**\n"
        f"**Название:** {data['name']}\n"
        f"**Ед. изм.:** {data['unit']}\n"
        f"**Количество:** {data['quantity']}\n"
        f"**Себестоимость:** {data['cost_price']:.2f}"
    )
    
    from keyboards.main_menu import get_main_menu
    await message.answer(confirm_text, reply_markup=get_main_menu(), parse_mode="Markdown")
    await state.clear()

@router.message(AddProduct.photo, F.photo)
async def process_photo_handler(message: types.Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await save_product_to_db(message, state, photo_id)

@router.message(AddProduct.photo, F.text == "Пропустить")
async def process_skip_photo(message: types.Message, state: FSMContext):
    await save_product_to_db(message, state, None)

@router.message(AddProduct.photo)
async def process_wrong_photo(message: types.Message):
    await message.answer("Отправьте фото или нажмите 'Пропустить'")
