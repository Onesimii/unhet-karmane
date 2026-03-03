from aiogram import Router, types, F
from database.db import async_session
from database.models import Product, User
from sqlalchemy import select
from keyboards.product_buttons import get_product_actions
from keyboards.main_menu import get_main_menu
from services.calculations import get_financial_stats

router = Router()

@router.message(F.text == "📦 Склад")
async def show_warehouse(message: types.Message):
    async with async_session() as session:
        # Get user for currency
        user_res = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = user_res.scalar_one()
        
        from services.calculations import get_currency_symbol
        symbol = get_currency_symbol(user.currency)
        
        stats = await get_financial_stats(session, message.from_user.id)
        
        result = await session.execute(
            select(Product).where(Product.owner_id == user.id)
        )
        products = result.scalars().all()
        
        if not products:
            await message.answer("Ваш склад пуст.")
            return

        # Summary message
        summary = (
            "🏦 **Сводка по складу**\n"
            "──────────────────\n"
            f"📥 **Вложено (закуп):** `{stats.get('invested', 0):.2f} {symbol}`\n"
            f"📦 **Остаток:** `{stats.get('stock_qty', 0)} шт.`\n"
            "──────────────────"
        )
        await message.answer(summary, parse_mode="Markdown")
            
        for p in products:
            text = (
                f"🏷 **{p.name}**\n"
                f"💰 Себестоимость: `{p.cost_price:.2f} {symbol}`\n"
                f"📦 Количество: `{p.quantity} {p.unit}`\n"
                f"💎 Ценность: `{p.cost_price * p.quantity:.2f} {symbol}`"
            )
            if p.photo_id:
                await message.answer_photo(p.photo_id, caption=text, reply_markup=get_product_actions(p.id), parse_mode="Markdown")
            else:
                await message.answer(text, reply_markup=get_product_actions(p.id), parse_mode="Markdown")
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

class EditProduct(StatesGroup):
    waiting_for_cost_price = State()

@router.callback_query(F.data.startswith("delete_product:"))
async def process_delete_product(callback: types.CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        product = await session.get(Product, product_id)
        user_res = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = user_res.scalar_one()

        if not product or product.owner_id != user.id:
            await callback.answer("❌ Товар не найден или доступ запрещен", show_alert=True)
            return

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirm_delete:{product_id}"),
                InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_delete:{product_id}")
            ]
        ])
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()

@router.callback_query(F.data.startswith("confirm_delete:"))
async def confirm_delete(callback: types.CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        product = await session.get(Product, product_id)
        user_res = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = user_res.scalar_one()

        if product and product.owner_id == user.id:
            await session.delete(product)
            await session.commit()
            await callback.message.edit_text(f"✅ Товар **{product.name}** успешно удален.", parse_mode="Markdown")
        else:
            await callback.answer("❌ Ошибка при удалении", show_alert=True)
    await callback.answer()

@router.callback_query(F.data.startswith("cancel_delete:"))
async def cancel_delete(callback: types.CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    await callback.message.edit_reply_markup(reply_markup=get_product_actions(product_id))
    await callback.answer("Удаление отменено")

@router.callback_query(F.data.startswith("edit_product:"))
async def process_edit_product(callback: types.CallbackQuery, state: FSMContext):
    product_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        product = await session.get(Product, product_id)
        user_res = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = user_res.scalar_one()

        if not product or product.owner_id != user.id:
            await callback.answer("❌ Товар не найден или доступ запрещен", show_alert=True)
            return

        await state.update_data(edit_product_id=product_id)
        await state.set_state(EditProduct.waiting_for_cost_price)
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_edit")]
        ])
        
        await callback.message.answer(
            f"📝 Редактирование: **{product.name}**\nВведите новую себестоимость:", 
            reply_markup=kb,
            parse_mode="Markdown"
        )
        await callback.answer()

@router.callback_query(F.data == "cancel_edit")
async def process_cancel_edit(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Редактирование отменено.")
    await callback.message.answer("Выберите действие в меню:", reply_markup=get_main_menu())
    await callback.answer()

@router.message(F.text.lower() == "отмена", EditProduct.waiting_for_cost_price)
async def process_text_cancel_edit(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Редактирование отменено.", reply_markup=get_main_menu())

@router.message(EditProduct.waiting_for_cost_price)
async def process_edit_cost_price(message: types.Message, state: FSMContext):
    try:
        new_price = float(message.text)
        if new_price < 0: raise ValueError
    except ValueError:
        await message.answer("❌ Пожалуйста, введите корректное число (ноль или больше).")
        return

    data = await state.get_data()
    product_id = data.get("edit_product_id")

    async with async_session() as session:
        product = await session.get(Product, product_id)
        if product:
            product.cost_price = new_price
            await session.commit()
            await message.answer(f"✅ Себестоимость товара **{product.name}** обновлена до `{new_price:.2f}`", parse_mode="Markdown")
        else:
            await message.answer("❌ Товар не найден.")
    
    await state.clear()
