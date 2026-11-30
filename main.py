import asyncio
import io
import os
import random
import string
from datetime import datetime, timedelta
from contextlib import asynccontextmanager

import aiohttp
import aiosqlite
import qrcode
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CopyTextButton,
    BufferedInputFile,
)

# ================= ТВОИ НАСТРОЙКИ =================
BOT_TOKEN = os.getenv("BOT_TOKEN", "9168297495:AAGudQmZ5n7S3tXV0ImrTz4Tk-gFsmLEzQ4")
ADMIN_ID = int(os.getenv("ADMIN_ID", "123456789"))  # Твой цифровой Telegram ID

OPERATOR_URL = os.getenv("OPERATOR_URL", "https://t.me/твой_оператор")
DEFAULT_USDT_WALLET = os.getenv("USDT_WALLET", "TMNjByb99B2QzmLPNmdBj1A31iV5NKZM9A")
DEFAULT_LTC_WALLET = os.getenv("LTC_WALLET", "LhV2UMGZKtmqwLq8GGGkbpr6v66SANmL64")

DB_PATH = "shop_bot.db"

# ================= КАТАЛОГ ТОЧ-В-ТОЧ СО СКРИНОВ =================
CITIES = [
    "Кишинёв", "Бельцы",
    "Оргеев", "Кагул",
    "Единцы", "Унгены",
    "Дрокия", "Сороки",
    "Комрат", "Фалешты",
    "Флорешты", "Чадыр-Лунга",
    "Тараклия", "Леова",
    "Калараш"
]

DISTRICTS = {
    "Кишинёв": [
        "Центр", "Ботаника",
        "Буюканы", "Рышкановка",
        "Чеканы", "Телецентр",
        "Старая Почта", "Пошта Веке",
        "Скулянка", "Дурлешты",
        "Малая Малина", "Кодру",
        "Трушены", "Вадул-луй-Водэ"
    ],
    "default": ["Центр", "Север", "Юг", "Восток", "Запад"]
}

PRODUCTS = [
    {"id": 1, "name": "[Exclusive] 🟢💎 (Sare Verde) 0.5", "price": 19},
    {"id": 2, "name": "[Exclusive] 🟢💎 (Sare Verde) 2", "price": 50},
    {"id": 3, "name": "[Exclusive] 🟢💎 (Sare Verde) 5", "price": 95},
    {"id": 4, "name": "[Exclusive] 🟢💎 (Sare Verde) 10", "price": 155},
    {"id": 5, "name": "😻 (Мяу) 10", "price": 155},
    {"id": 6, "name": "🥦 (TOP Q. OG KYSH) 1", "price": 20},
    {"id": 7, "name": "[Exclusive] 🐐 (KTMN) 0.5", "price": 33},
    {"id": 8, "name": "💎 (Sare) 0.3", "price": 16},
    {"id": 9, "name": "💎 (Sare) 0.5", "price": 20},
    {"id": 10, "name": "💎 (Sare) 2", "price": 45},
    {"id": 11, "name": "😻 (May) 0.5", "price": 20},
    {"id": 12, "name": "😻 (May) 1", "price": 29},
    {"id": 13, "name": "😻 (May) 2", "price": 45},
    {"id": 14, "name": "🥥 (Coco chanel) 1", "price": 170},
    {"id": 15, "name": "🍫 (TRUMP) 1", "price": 26},
    {"id": 16, "name": "🍫 (TRUMP) 2", "price": 45},
    {"id": 17, "name": "🍫 (Dubai) 2", "price": 45},
    {"id": 18, "name": "🥦 (Super Lemon) 1", "price": 25},
    {"id": 19, "name": "🥦 (Super Lemon) 2", "price": 45},
    {"id": 20, "name": "🥦 (TOP Q. OG KYSH) 2", "price": 45},
    {"id": 21, "name": "🌼 (Ромашка) 1", "price": 15},
    {"id": 22, "name": "🌼 (Ромашка) 2", "price": 24},
    {"id": 23, "name": "🌼 (Ромашка) 5", "price": 46},
    {"id": 24, "name": "⚡ (Flash) 0.5", "price": 22},
    {"id": 25, "name": "⚡ (Flash) 1", "price": 35},
    {"id": 26, "name": "⚡ (Flash) 2", "price": 60},
]


# ================= БАЗА ДАННЫХ =================
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY,
                user_id INTEGER,
                username TEXT,
                city TEXT,
                district TEXT,
                product_name TEXT,
                price_usd REAL,
                pay_method TEXT,
                pay_amount TEXT,
                wallet TEXT,
                pin TEXT,
                expires_at TEXT,
                status TEXT DEFAULT 'pending'
            )
        """)
        await db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('usdt_wallet', ?)",
            (DEFAULT_USDT_WALLET,)
        )
        await db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('ltc_wallet', ?)",
            (DEFAULT_LTC_WALLET,)
        )
        await db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('operator_url', ?)",
            (OPERATOR_URL,)
        )
        await db.commit()


async def get_setting(key: str) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = await cur.fetchone()
        return row[0] if row else ""


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value)
        )
        await db.commit()


async def get_ltc_price() -> float:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                "https://api.coingecko.com/api/v3/simple/price?ids=litecoin&vs_currencies=usd",
                timeout=5
            ) as resp:
                data = await resp.json()
                return float(data["litecoin"]["usd"])
    except Exception:
        return 85.0


# ================= TELEGRAM БОТ =================
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


class AdminEditState(StatesGroup):
    waiting_usdt = State()
    waiting_ltc = State()
    waiting_operator = State()


def build_cities_kb() -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(CITIES), 2):
        pair = CITIES[i:i + 2]
        rows.append([InlineKeyboardButton(text=c, callback_data=f"city:{c}") for c in pair])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_products_kb(city: str) -> InlineKeyboardMarkup:
    rows = []
    for p in PRODUCTS:
        btn_text = f"{p['name']} {p['price']}USD"
        rows.append([InlineKeyboardButton(text=btn_text, callback_data=f"prod:{city}:{p['id']}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад к выбору города", callback_data="back_cities")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_districts_kb(city: str, prod_id: int) -> InlineKeyboardMarkup:
    d_list = DISTRICTS.get(city, DISTRICTS["default"])
    rows = []
    for i in range(0, len(d_list), 2):
        pair = d_list[i:i + 2]
        rows.append([
            InlineKeyboardButton(text=d, callback_data=f"dist:{city}:{prod_id}:{d}")
            for d in pair
        ])
    rows.append([InlineKeyboardButton(text="⬅️ Назад к товарам", callback_data=f"city:{city}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_name = message.from_user.first_name or "Unknown"
    op_url = await get_setting("operator_url")
    text = (
        f"Дорогой {user_name} !\n\n"
        f"БОТ ПРЕДЛАГАЕТ БОНУСЫ ДЛЯ ВИДЕОИГР!\n\n"
        f"ВНИМАНИЕ ❗️\n"
        f"Контакты оператора,\n"
        f"{op_url}\n\n"
        f"Сохрани чтобы не потерять связь!\n\n"
        f"Выберите город:"
    )
    await message.answer(text, reply_markup=build_cities_kb(), disable_web_page_preview=True)


@dp.callback_query(F.data == "back_cities")
async def cb_back_cities(call: types.CallbackQuery):
    user_name = call.from_user.first_name or "Unknown"
    op_url = await get_setting("operator_url")
    text = (
        f"Дорогой {user_name} !\n\n"
        f"БОТ ПРЕДЛАГАЕТ БОНУСЫ ДЛЯ ВИДЕОИГР!\n\n"
        f"ВНИМАНИЕ ❗️\n"
        f"Контакты оператора,\n"
        f"{op_url}\n\n"
        f"Сохрани чтобы не потерять связь!\n\n"
        f"Выберите город:"
    )
    await call.message.edit_text(text, reply_markup=build_cities_kb(), disable_web_page_preview=True)


@dp.callback_query(F.data.startswith("city:"))
async def cb_select_city(call: types.CallbackQuery):
    city = call.data.split(":", 1)[1]
    text = (
        f"Вы выбрали город {city}.\n"
        f"Какой товар интересует?\n\n"
        f"Товары могут отличаться от тех, что на фото! Из-за динамичного пополнения новинками, мы не успеваем обновлять фотографии."
    )
    await call.message.edit_text(text, reply_markup=build_products_kb(city))


@dp.callback_query(F.data.startswith("prod:"))
async def cb_select_product(call: types.CallbackQuery):
    _, city, prod_id_str = call.data.split(":", 2)
    prod_id = int(prod_id_str)
    product = next((p for p in PRODUCTS if p["id"] == prod_id), None)
    if not product:
        return await call.answer("Товар не найден", show_alert=True)

    text = (
        f"Избран продукт: {product['name']} {product['price']}USD.\n"
        f"Цена: {product['price']} USD\n"
        f"Выберите подходящий район:"
    )
    await call.message.edit_text(text, reply_markup=build_districts_kb(city, prod_id))


@dp.callback_query(F.data.startswith("dist:"))
async def cb_create_order(call: types.CallbackQuery):
    _, city, prod_id_str, district = call.data.split(":", 3)
    prod_id = int(prod_id_str)
    product = next((p for p in PRODUCTS if p["id"] == prod_id), None)
    if not product:
        return await call.answer("Товар не найден", show_alert=True)

    order_id = random.randint(2400000, 2999999)
    pin = "".join(random.choices(string.digits, k=6))
    expires_dt = datetime.now() + timedelta(hours=1)
    expires_str = expires_dt.strftime("%d-%m | %H : %M : %S")

    ltc_rate = await get_ltc_price()
    ltc_amount = round(product["price"] / ltc_rate, 8)
    usdt_amount = product["price"]

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO orders (order_id, user_id, username, city, district, product_name, price_usd, pin, expires_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'created')
        """, (
            order_id,
            call.from_user.id,
            call.from_user.username or "",
            city,
            district,
            product["name"],
            product["price"],
            pin,
            expires_str
        ))
        await db.commit()

    await call.message.edit_text("Заказ создан! Адрес забронирован!")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"USDT TRC20. К оплате: {usdt_amount} USDT",
            callback_data=f"pay:usdt:{order_id}:{usdt_amount}"
        )],
        [InlineKeyboardButton(
            text=f"LTC. К оплате: {ltc_amount:.8f} LTC",
            callback_data=f"pay:ltc:{order_id}:{ltc_amount:.8f}"
        )],
        [InlineKeyboardButton(
            text="Отменить оплату",
            callback_data=f"cancel_order:{order_id}"
        )]
    ])

    text = (
        f"Ваш заказ № {order_id}:\n"
        f"Город: {city}.\n"
        f"Район: {district}.\n"
        f"Товар: {product['name']}.\n"
        f"Цена: {product['price']} USD\n"
        f"Выберите удобный метод оплаты:"
    )
    await call.message.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("pay:"))
async def cb_show_wallet(call: types.CallbackQuery):
    _, method, order_id_str, amount = call.data.split(":", 3)
    order_id = int(order_id_str)

    if method == "usdt":
        method_label = "USDT TRC20"
        unit = "USDT"
        wallet = await get_setting("usdt_wallet")
    else:
        method_label = "LTC"
        unit = "LTC"
        wallet = await get_setting("ltc_wallet")

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,))
        order = await cur.fetchone()
        if not order:
            return await call.answer("Заказ не найден", show_alert=True)

        await db.execute(
            "UPDATE orders SET pay_method = ?, pay_amount = ?, wallet = ?, status = 'waiting' WHERE order_id = ?",
            (method_label, f"{amount} {unit}", wallet, order_id)
        )
        await db.commit()

    text = (
        f"Ваш заказ № {order['order_id']}:\n"
        f"Город: {order['city']}.\n"
        f"Район: {order['district']}.\n"
        f"Товар: {order['product_name']}.\n"
        f"Цена: {int(order['price_usd'])} USD\n"
        f"Оплатить до: {order['expires_at']}\n"
        f"Чтобы отследить заказ на сайте, оставить отзыв или написать запрос в службу поддержки, воспользуйтесь своим /pin и номером заказа {order['order_id']}.\n\n"
        f"Выбран метод оплаты: <b>{method_label}</b>.\n"
        f"Сумма к оплате: <code>{amount}</code> {unit}\n\n"
        f"Реквизиты для оплаты в {method_label} <i>(нажмите на адрес, чтобы скопировать)</i>:\n"
        f"<code>{wallet}</code>\n\n"
        f"После оплаты нажмите кнопку «Я оплатил».\n\n"
        f"После оплаты воспользуйтесь командой /status для проверки статуса Вашего платежа."
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Скопировать адрес кошелька", copy_text=CopyTextButton(text=wallet))],
        [InlineKeyboardButton(text="✅ Я оплатил / Посмотреть статус", callback_data=f"check_status:{order_id}")],
        [InlineKeyboardButton(text="❌ Отменить заказ", callback_data=f"cancel_order:{order_id}")]
    ])

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=kb)

    try:
        await bot.send_message(
            ADMIN_ID,
            f"🔔 <b>Новый заказ №{order_id}</b>\n"
            f"Покупатель: @{call.from_user.username or 'без_ника'} (ID: <code>{call.from_user.id}</code>)\n"
            f"Город/Район: {order['city']} — {order['district']}\n"
            f"Товар: {order['product_name']} ({int(order['price_usd'])} USD)\n"
            f"Метод: {method_label} (<code>{amount} {unit}</code>)",
            parse_mode="HTML"
        )
    except Exception:
        pass


@dp.callback_query(F.data.startswith("check_status:"))
async def cb_check_status(call: types.CallbackQuery):
    order_id = int(call.data.split(":")[1])
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,))
        order = await cur.fetchone()

    if not order:
        return await call.answer("Заказ не найден", show_alert=True)

    text = (
        f"Оплата ожидается\n"
        f"Если вы оплатили свой заказ и с момента оплаты прошло не более 10 минут, не стоит волноваться. "
        f"При оплате с помощью криптовалюты возможны задержки до нескольких часов, в зависимости от комиссии и загруженности сети.\n\n"
        f"Чтобы отследить заказ на сайте, оставить отзыв или написать запрос в службу поддержки, воспользуйтесь своим /pin и номером заказа.\n\n"
        f"Ваш заказ № {order['order_id']}:\n"
        f"Город: {order['city']}.\n"
        f"Район: {order['district']}.\n"
        f"Товар: {order['product_name']}.\n"
        f"Цена: {int(order['price_usd'])} USD\n"
        f"Чтобы отследить заказ на сайте, оставить отзыв или написать запрос в службу поддержки, воспользуйтесь своим /pin и номером заказа {order['order_id']}.\n\n"
        f"👀 Для просмотра QR кода с реквизитами для оплаты заказа, отправьте боту команду /qrcode"
    )
    await call.message.answer(text)
    await call.answer()


@dp.callback_query(F.data.startswith("cancel_order:"))
async def cb_cancel_order(call: types.CallbackQuery):
    order_id = int(call.data.split(":")[1])
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = ?", (order_id,))
        await db.commit()
    await call.message.edit_text(f"❌ Заказ № {order_id} отменён. Чтобы оформить заново, нажмите /start.")


@dp.message(Command("status"))
async def cmd_status(message: types.Message):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY order_id DESC LIMIT 1",
            (message.from_user.id,)
        )
        order = await cur.fetchone()

    if not order:
        return await message.answer("У вас пока нет активных заказов. Нажмите /start для выбора товара.")

    await message.answer(
        f"Заказ № {order['order_id']}\n"
        f"Статус: ⏳ Ожидание подтверждения оплаты\n"
        f"Товар: {order['product_name']}\n"
        f"К оплате: {order['pay_amount'] or str(int(order['price_usd'])) + ' USD'}"
    )


@dp.message(Command("pin"))
async def cmd_pin(message: types.Message):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY order_id DESC LIMIT 1",
            (message.from_user.id,)
        )
        order = await cur.fetchone()

    if not order:
        return await message.answer("Активных заказов не найдено.")

    await message.answer(
        f"🔐 Ваш PIN для заказа № {order['order_id']}: <code>{order['pin']}</code>",
        parse_mode="HTML"
    )


@dp.message(Command("qrcode"))
async def cmd_qrcode(message: types.Message):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY order_id DESC LIMIT 1",
            (message.from_user.id,)
        )
        order = await cur.fetchone()

    wallet = order["wallet"] if (order and order["wallet"]) else await get_setting("usdt_wallet")
    img = qrcode.make(wallet)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    await message.answer_photo(
        BufferedInputFile(buf.read(), filename="qrcode.png"),
        caption=f"QR-код для оплаты:\n<code>{wallet}</code>",
        parse_mode="HTML"
    )


# ================= ЗАКРЫТАЯ АДМИНКА ДЛЯ ТЕБЯ (/admin) =================
@dp.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await state.clear()
    usdt = await get_setting("usdt_wallet")
    ltc = await get_setting("ltc_wallet")
    op = await get_setting("operator_url")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Изменить USDT TRC20", callback_data="adm:usdt")],
        [InlineKeyboardButton(text="✏️ Изменить LTC кошелёк", callback_data="adm:ltc")],
        [InlineKeyboardButton(text="✏️ Изменить ссылку оператора", callback_data="adm:op")],
    ])
    await message.answer(
        f"⚙️ <b>Админ-панель реквизитов</b>\n\n"
        f"<b>USDT TRC20:</b>\n<code>{usdt}</code>\n\n"
        f"<b>LTC:</b>\n<code>{ltc}</code>\n\n"
        f"<b>Оператор:</b> {op}",
        parse_mode="HTML",
        reply_markup=kb
    )


@dp.callback_query(F.data.startswith("adm:"))
async def cb_admin_edit(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    action = call.data.split(":")[1]
    if action == "usdt":
        await state.set_state(AdminEditState.waiting_usdt)
        await call.message.answer("Отправь новый адрес **USDT (TRC20)**:", parse_mode="Markdown")
    elif action == "ltc":
        await state.set_state(AdminEditState.waiting_ltc)
        await call.message.answer("Отправь новый адрес **LTC (Litecoin)**:", parse_mode="Markdown")
    elif action == "op":
        await state.set_state(AdminEditState.waiting_operator)
        await call.message.answer("Отправь новую ссылку на **оператора** (`https://t.me/...`):", parse_mode="Markdown")
    await call.answer()


@dp.message(AdminEditState.waiting_usdt)
async def save_usdt(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await set_setting("usdt_wallet", message.text.strip())
    await state.clear()
    await message.answer("✅ Адрес USDT TRC20 обновлён!")


@dp.message(AdminEditState.waiting_ltc)
async def save_ltc(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await set_setting("ltc_wallet", message.text.strip())
    await state.clear()
    await message.answer("✅ Адрес LTC обновлён!")


@dp.message(AdminEditState.waiting_operator)
async def save_op(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await set_setting("operator_url", message.text.strip())
    await state.clear()
    await message.answer("✅ Ссылка на оператора обновлена!")


# ================= ВЕБ-СЕРВЕР ДЛЯ RENDER (KEEP-ALIVE) =================
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    polling_task = asyncio.create_task(dp.start_polling(bot))
    yield
    polling_task.cancel()
    await bot.session.close()


app = FastAPI(lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
async def health_check():
    return "<h3>Bot is running OK</h3>"


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
