import asyncio
import random
import aiosqlite
import aiohttp

from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext

BOT_TOKEN = "PASTE_BOT_TOKEN_HERE"
WITHDRAW_CHANNEL_ID = -1001234567890
CRYPTO_PAY_TOKEN = "PASTE_CRYPTO_PAY_API_TOKEN_HERE"

COMMISSION_PERCENT = 0.10

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

class DepositState(StatesGroup):
    amount = State()

class WithdrawState(StatesGroup):
    amount = State()

class DuelState(StatesGroup):
    bet = State()

async def init_db():
    async with aiosqlite.connect("db.sqlite3") as db:
        await db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, balance REAL DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS invoices (invoice_id TEXT, user_id INTEGER, amount REAL, status TEXT)")
        await db.commit()

async def ensure_user(user_id):
    async with aiosqlite.connect("db.sqlite3") as db:
        await db.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        await db.commit()

async def get_balance(uid):
    await ensure_user(uid)
    async with aiosqlite.connect("db.sqlite3") as db:
        async with db.execute("SELECT balance FROM users WHERE user_id=?", (uid,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0

async def update_balance(uid, amount):
    await ensure_user(uid)
    async with aiosqlite.connect("db.sqlite3") as db:
        await db.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, uid))
        await db.commit()

def menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile")],
        [InlineKeyboardButton(text="💰 Пополнить", callback_data="deposit"),
         InlineKeyboardButton(text="📤 Вывод", callback_data="withdraw")],
        [InlineKeyboardButton(text="🎮 Дуэль", callback_data="duel")]
    ])

@dp.message(Command("start"))
async def start(msg: types.Message):
    await ensure_user(msg.from_user.id)
    await msg.answer("Бот работает!", reply_markup=menu())

@dp.callback_query(F.data == "profile")
async def profile(call: types.CallbackQuery):
    bal = await get_balance(call.from_user.id)
    await call.message.answer(f"Баланс: {bal}")

@dp.callback_query(F.data == "duel")
async def duel(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("Введите ставку:")
    await state.set_state(DuelState.bet)

duels = {}

@dp.message(DuelState.bet)
async def duel_process(msg: types.Message, state: FSMContext):
    try:
        bet = float(msg.text)
    except:
        return await msg.answer("Введите число")

    bal = await get_balance(msg.from_user.id)
    if bal < bet:
        return await msg.answer("Недостаточно средств")

    duels[msg.from_user.id] = bet
    await msg.answer("Ожидание соперника...")

    for user_id, user_bet in list(duels.items()):
        if user_id != msg.from_user.id and user_bet == bet:

            await update_balance(user_id, -bet)
            await update_balance(msg.from_user.id, -bet)

            r1 = random.randint(1, 6)
            r2 = random.randint(1, 6)

            if r1 == r2:
                await update_balance(user_id, bet)
                await update_balance(msg.from_user.id, bet)
                await msg.answer("Ничья")
                return

            winner = user_id if r1 > r2 else msg.from_user.id
            win = bet * 2 * (1 - COMMISSION_PERCENT)

            await update_balance(winner, win)

            text = f"{r1} vs {r2}\nПобедитель: {winner}\nВыигрыш: {win}"

            await bot.send_message(user_id, text)
            await bot.send_message(msg.from_user.id, text)

            del duels[user_id]
            del duels[msg.from_user.id]
            break

    await state.clear()

async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
