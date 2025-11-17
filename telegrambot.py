import logging
import json
import os
import asyncio
from typing import Optional, List
from datetime import datetime, timedelta  # для статистики
from aiogram import Bot, Dispatcher, types, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from datetime import datetime
from aiogram.fsm.state import StatesGroup, State
from aiogram.utils.keyboard import InlineKeyboardBuilder

# --- CONFIGURATION ---
from config import TOKEN
from datetime import datetime
try:
    from security import ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_IDS
except ImportError:
    logging.error("⛔️ ОШИБКА: Не удалось импортировать модуль security.py. Используются заглушки.")
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD = "admin123"
    ADMIN_IDS = []



bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()
dp.include_router(router)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

USERS_FILE = "users.json"
USERS = {}  # теперь это словарь {id: username}

REFERRALS_FILE = "referrals.json"
try:
    with open(REFERRALS_FILE, "r", encoding="utf-8") as f:
        REFERRALS = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    REFERRALS = {}

def save_referrals():
    with open(REFERRALS_FILE, "w", encoding="utf-8") as f:
        json.dump(REFERRALS, f, ensure_ascii=False, indent=4)
        logging.warning(f"✅ REFERRALS после добавления: {REFERRALS}")


def get_user_discount(user_id: str):
    user_data = REFERRALS.get(user_id, {})
    invited = user_data.get("invited", [])
    base_discount = len(invited) * 1
    bonus_discount = user_data.get("bonus_discount", 0)
    total = base_discount + bonus_discount
    return round(total, 2)




ADMIN_ID = [8172693975]

# === Хранилище корзин пользователей ===
CART_FILE = "carts.json"
CARTS = {}


def load_carts():
    """Загрузка корзин из файла"""
    global CARTS
    try:
        with open(CART_FILE, "r", encoding="utf-8") as f:
            CARTS = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        CARTS = {}


def save_carts():
    """Сохранение корзин в файл"""
    with open(CART_FILE, "w", encoding="utf-8") as f:
        json.dump(CARTS, f, ensure_ascii=False, indent=2)


def add_to_cart(user_id: str, category: str, product_index: int):
    """Добавляет товар в корзину пользователя"""
    if user_id not in CARTS:
        CARTS[user_id] = []

    product = get_product_details_by_index(category, product_index)
    if not product:
        return False

    # Проверяем, есть ли уже этот товар в корзине
    for item in CARTS[user_id]:
        if item["category"] == category and item["index"] == product_index:
            item["qty"] += 1
            save_carts()
            return True

    # Добавляем новый товар
    CARTS[user_id].append({
        "category": category,
        "index": product_index,
        "name": product["name"],
        "price": product["price"],
        "qty": 1
    })

    save_carts()
    return True


def get_user_cart(user_id: str):
    """Возвращает корзину пользователя"""
    return CARTS.get(user_id, [])


def clear_user_cart(user_id: str):
    """Очищает корзину пользователя"""
    CARTS[user_id] = []
    save_carts()


ORDERS_FILE = "orders.json"
ORDERS = []

def load_orders():
    global ORDERS
    if os.path.exists(ORDERS_FILE):
        try:
            with open(ORDERS_FILE, "r", encoding="utf-8") as f:
                ORDERS = json.load(f)
        except json.JSONDecodeError:
            ORDERS = []


def save_orders():
    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(ORDERS, f, ensure_ascii=False, indent=2)


# --- Загрузка пользователей ---
try:
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        USERS = json.load(f)
        if not isinstance(USERS, dict):
            USERS = {}
    logging.info(f"Users loaded: {len(USERS)}")
except (FileNotFoundError, json.JSONDecodeError):
    USERS = {}
    logging.warning("Users file not found or corrupted. Starting empty.")


# --- Сохранение пользователей ---
async def save_users_async():
    try:
        await asyncio.to_thread(
            lambda: json.dump(
                USERS,
                open(USERS_FILE, "w", encoding="utf-8"),
                ensure_ascii=False,
                indent=4
            )
        )
        logging.info("Users saved successfully.")
    except Exception as e:
        logging.error(f"Error saving users: {e}")


# --- Добавление пользователя ---
async def add_user(user: types.User):
    user_id = str(user.id)
    username = user.username or "Без_ника"
    USERS[user_id] = username
    await save_users_async()
    logging.info(f"Added user {user_id} @{username}")


# ---------- File Storage Configuration ----------
REVIEWS_FILE = "reviews.json"
PRODUCTS_FILE = "products.json"
PRODUCTS = {}

def save_products():
    with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
        json.dump(PRODUCTS, f, ensure_ascii=False, indent=2)

ADMIN_SESSIONS_FILE = "admin_sessions.json"
# НОВЫЙ ФАЙЛ
SALES_LOG_FILE = "sales_log.json"


try:
    with open(SALES_LOG_FILE, "r", encoding="utf-8") as f:
        SALES_LOG = json.load(f)
        # если файл вдруг словарь — превращаем в список значений
        if isinstance(SALES_LOG, dict):
            SALES_LOG = list(SALES_LOG.values())
    logging.info(f"Sales log loaded from {SALES_LOG_FILE}. Total: {len(SALES_LOG)}")
except (FileNotFoundError, json.JSONDecodeError):
    SALES_LOG = []
    logging.warning("Sales log file not found or corrupted. Starting empty.")

CARTS = {}
SNUS_BRANDS = ["KASTA", "LYFT", "DLTA", "DELUXE", "VELLO", "ICEBERG", "CORVUS", "HUSKY", "ТАБАК","FEDRS","PABLO"]
DISPOSABLE_BRANDS = ["Waka", "Masking", "Elfbar", "Kokin", "Laiska", "Roulette","Puffmi"]

# --- Initial Data (UPDATED STRUCTURE FOR DISPOSABLES) ---
DEFAULT_PRODUCTS = {
    "Одноразки": [
        # ИЗМЕНЕНО: Добавлена "cost" (себестоимость)
        {"name": "Вишня", "price": 1100, "cost": 700, "brand": "Waka", "capacity": 6000, "stock": 10},
        {"name": "Арбуз", "price": 1100, "cost": 700, "brand": "Waka", "capacity": 6000, "stock": 10},
        {"name": "Лед", "price": 2000, "cost": 1400, "brand": "Waka", "capacity": 10000, "stock": 5},
        {"name": "Тутти-Фрутти", "price": 1500, "cost": 1000, "brand": "Elfbar", "capacity": 5000, "stock": 8},
    ],
    "Жидкости": [
        {"name": "Juice 5%", "price": 700, "cost": 400, "stock": 15}
    ],
    "Картриджи": [
        {"name": "Vaporesso", "price": 450, "cost": 250, "stock": 20}
    ],
    "Снюс": []
}

REVIEWS = []
DELIVERY_FILE = "delivery_settings.json"

try:
    with open(DELIVERY_FILE, "r", encoding="utf-8") as f:
        DELIVERY_SETTINGS = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    DELIVERY_SETTINGS = {
        "yandex": {"title": "🚗 Yandex Доставка", "description": "Предоплата", "price": 250},
        "courier": {"title": "🚶 Личный Курьер", "description": "Оплата при получении", "price": 350},
        "regions": {"title": "✈️ В Регионы", "description": "Предоплата", "price": 300}
    }
    with open(DELIVERY_FILE, "w", encoding="utf-8") as f:
        json.dump(DELIVERY_SETTINGS, f, ensure_ascii=False, indent=4)

async def save_delivery_settings():
    await asyncio.to_thread(
        lambda: json.dump(DELIVERY_SETTINGS, open(DELIVERY_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
    )

PRODUCTS = DEFAULT_PRODUCTS.copy()
ADMIN_SESSIONS = []
# НОВЫЙ ЛОГ
SALES_LOG = []

# Load Reviews (existing logic)
try:
    with open(REVIEWS_FILE, "r", encoding="utf-8") as f:
        REVIEWS = json.load(f)
    logging.info(f"Reviews loaded from {REVIEWS_FILE}.")
except (FileNotFoundError, json.JSONDecodeError):
    logging.warning(f"Reviews file {REVIEWS_FILE} not found or corrupted. Starting with empty reviews.")

# Load Products (existing logic)
try:
    with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
        PRODUCTS = json.load(f)
    logging.info(f"Products loaded from {PRODUCTS_FILE}. Total categories: {len(PRODUCTS)}")
except (FileNotFoundError, json.JSONDecodeError):
    PRODUCTS = DEFAULT_PRODUCTS.copy()
    try:
        with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
            json.dump(PRODUCTS, f, ensure_ascii=False, indent=4)
        logging.info(f"Products file not found or corrupted. Using default list and creating {PRODUCTS_FILE}.")
    except Exception as e:
        logging.error(f"FATAL: Could not write initial {PRODUCTS_FILE}: {e}")

# Load Admin Sessions (NEW LOGIC)
try:
    with open(ADMIN_SESSIONS_FILE, "r", encoding="utf-8") as f:
        loaded_sessions = json.load(f)
        if isinstance(loaded_sessions, list):
            # Храним ID как строки
            ADMIN_SESSIONS.extend([str(s) for s in loaded_sessions])
    logging.info(f"Admin sessions loaded from {ADMIN_SESSIONS_FILE}. Total: {len(ADMIN_SESSIONS)}")
except (FileNotFoundError, json.JSONDecodeError):
    logging.warning(f"Admin sessions file {ADMIN_SESSIONS_FILE} not found or corrupted. Starting with empty list.")

# Load Sales Log (NEW)
try:
    with open(SALES_LOG_FILE, "r", encoding="utf-8") as f:
        SALES_LOG = json.load(f)
    logging.info(f"Sales log loaded from {SALES_LOG_FILE}. Total sales: {len(SALES_LOG)}")
except (FileNotFoundError, json.JSONDecodeError):
    SALES_LOG = []
    logging.warning(f"Sales log file {SALES_LOG_FILE} not found or corrupted. Starting with empty list.")

def save_sales_log():
    try:
        with open(SALES_LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(SALES_LOG, f, ensure_ascii=False, indent=4)
        logging.info("✅ Sales log saved successfully.")
    except Exception as e:
        logging.error(f"❌ Error saving sales log: {e}")


# --- Asynchronous File Helpers ---
async def save_reviews_async():
    try:
        await asyncio.to_thread(
            lambda: json.dump(REVIEWS, open(REVIEWS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
        )
        logging.info("Reviews successfully saved to file.")
    except Exception as e:
        logging.error(f"!!! CRITICAL ERROR: Error saving reviews to {REVIEWS_FILE}: {e}")


async def save_products_async():
    try:
        await asyncio.to_thread(
            lambda: json.dump(PRODUCTS, open(PRODUCTS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
        )
        logging.info("Products successfully saved to file.")
    except Exception as e:
        logging.error(f"!!! CRITICAL ERROR: Error saving products to {PRODUCTS_FILE}: {e}")


async def save_sessions_async():
    try:
        await asyncio.to_thread(
            lambda: json.dump(ADMIN_SESSIONS, open(ADMIN_SESSIONS_FILE, "w", encoding="utf-8"), ensure_ascii=False,
                              indent=4)
        )
        logging.info("Admin sessions successfully saved to file.")
    except Exception as e:
        logging.error(f"!!! CRITICAL ERROR: Error saving sessions to {ADMIN_SESSIONS_FILE}: {e}")


# НОВАЯ ФУНКЦИЯ СОХРАНЕНИЯ ЛОГА
async def save_sales_log_async():
    try:
        await asyncio.to_thread(
            lambda: json.dump(SALES_LOG, open(SALES_LOG_FILE, "w", encoding="utf-8"), ensure_ascii=False,
                              indent=4)
        )
        logging.info("Sales log successfully saved to file.")
    except Exception as e:
        logging.error(f"!!! CRITICAL ERROR: Error saving sales log to {SALES_LOG_FILE}: {e}")


# --- Authentication Helper ---
async def check_admin_auth(state: FSMContext, call_or_message: types.CallbackQuery | types.Message) -> bool:
    user_id = str(call_or_message.from_user.id)

    # 1. Проверяем FSM контекст (временная сессия)
    data = await state.get_data()
    is_auth_fsm = data.get("is_authenticated", False)

    # 2. Проверяем постоянную сессию (сохраненный ID в файле)
    is_auth_persistent = user_id in ADMIN_SESSIONS

    is_auth = is_auth_fsm or is_auth_persistent

    if not is_auth:
        if isinstance(call_or_message, types.CallbackQuery):
            await call_or_message.answer("⛔️ Доступ запрещен. Войдите с помощью /admin.", show_alert=True)
        else:
            await call_or_message.answer("⛔️ Доступ запрещен. Войдите с помощью /admin.")
        return False

    # Если вход произошел через постоянную сессию, убеждаемся, что FSM контекст тоже обновлен
    if is_auth_persistent and not is_auth_fsm:
        await state.update_data(is_authenticated=True)

    return True


# --- Data Helpers ---
def get_product_details_by_index(category: str, index: int) -> dict | None:
    category_products = PRODUCTS.get(category)
    if category_products and 0 <= index < len(category_products):
        return category_products[index]
    return None


async def safe_edit(
        call: types.CallbackQuery,
        text: str = None,
        photo: FSInputFile | None = None,
        reply_markup=None,
        parse_mode=None
):
    try:
        if photo:
            from aiogram.types import InputMediaPhoto
            media = InputMediaPhoto(media=photo, caption=text or "", parse_mode=parse_mode)
            return await call.message.edit_media(media=media, reply_markup=reply_markup)

        if call.message.photo:
            return await call.message.edit_caption(
                caption=text or "", reply_markup=reply_markup, parse_mode=parse_mode
            )
        else:
            return await call.message.edit_text(
                text=text or "", reply_markup=reply_markup, parse_mode=parse_mode
            )


    except Exception as e:

        # Игнорируем ошибки, чтобы не дублировать сообщения

        logging.warning(f"safe_edit: {e}")

        try:

            if "message is not modified" not in str(e):
                await call.answer("⚠️ Не удалось обновить сообщение.", show_alert=False)

        except:

            pass


# Унифицированная функция для подсчета товаров по бренду (и опционально по capacity)
def get_product_count(category: str, brand: str = None, capacity: Optional[int] = None) -> int:
    category_products = PRODUCTS.get(category)
    if not category_products:
        return 0

    count = 0
    for product in category_products:
        # ИЗМЕНЕНО: Проверяем остаток, а не "available"
        if product.get('stock', 0) <= 0:
            continue

        brand_match = True
        if brand and product.get('brand', '').upper() != brand.upper():
            brand_match = False

        capacity_match = True
        if capacity is not None and product.get('capacity') != capacity:
            capacity_match = False

        if brand_match and capacity_match:
            count += 1
    return count


def trim_product_name(product_name: str, category_name: str) -> str:
    # Оставляем оригинальный trim для снюса/жидкостей, где название может содержать категорию
    cat_lower = category_name.lower()
    name_lower = product_name.lower()

    if name_lower.startswith(cat_lower):
        trim_len = len(cat_lower)
        if len(product_name) == trim_len:
            return product_name
        if len(product_name) > trim_len and product_name[trim_len].isspace():
            trimmed = product_name[trim_len:].lstrip()
            return trimmed if trimmed else product_name
    return product_name


def get_normalized_cat_id(category: str) -> str:
    return category.lower().replace(' ', '_').replace('-', '_').replace('(', '').replace(')', '')


def get_original_cat_name(normalized_id: str) -> str | None:
    for cat in PRODUCTS.keys():
        if get_normalized_cat_id(cat) == normalized_id:
            return cat
    return None


# --- Callback Data Factories ---
class MenuCallback(CallbackData, prefix="menu"):
    action: str

class StatsCallback(CallbackData, prefix="stats"):
    period: str

class CategoryCallback(CallbackData, prefix="cat"):
    action: str
    category_id: str




class SnusBrandCallback(CallbackData, prefix="sbrand"):
    brand: str


class DisposableBrandCallback(CallbackData, prefix="dbrand"):
    brand: str


# NEW: Для выбора количества затяжек
class PuffCallback(CallbackData, prefix="puff"):
    brand: str
    capacity: int


class ProductCallback(CallbackData, prefix="prod"):
    action: str
    category_id: str
    product_index: int


class ReviewCallback(CallbackData, prefix="review"):
    action: str
    value: Optional[int] = None


class AdminAuthCallback(CallbackData, prefix="admin_auth"):
    action: str





# ---------- FSM (States) ----------
class ReviewStates(StatesGroup):
    waiting_rating = State()
    waiting_text = State()


class AdminStates(StatesGroup):
    waiting_new_category = State()
    waiting_new_name = State()  # Для всех товаров, это либо полное имя, либо ВКУС для одноразок
    waiting_new_strength = State()  # Только для Снюса
    waiting_new_brand = State()  # Для Снюса и Одноразок
    waiting_new_capacity = State()  # Только для Одноразок
    waiting_new_price = State()
    # НОВЫЙ STATE для себестоимости
    waiting_new_cost = State()
    # НОВЫЙ STATE для остатков
    waiting_new_stock = State()
    waiting_broadcast_message = State()
    # НОВЫЙ STATE для управления остатками
    waiting_stock_update = State()

class EditPriceStates(StatesGroup):
    waiting_category = State()
    waiting_product = State()
    waiting_new_price = State()



class AdminLoginStates(StatesGroup):
    waiting_username = State()
    waiting_password = State()


class CheckoutStates(StatesGroup):
    waiting_delivery_method = State()
    waiting_address_phone = State()
    waiting_payment = State()
    waiting_courier_action = State()

    class PaymentStates(StatesGroup):
        waiting_payment = State()  # клиент оплатил — ждёт проверки менеджера


class DeliveryStates(StatesGroup):
    waiting_select_method = State()
    waiting_new_price = State()
    waiting_new_description = State()

@router.callback_query(MenuCallback.filter(F.action == "admin_delivery_settings"))
async def admin_delivery_settings_menu(call: types.CallbackQuery, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    text_lines = ["🚚 <b>Текущие настройки доставки:</b>\n"]
    for key, info in DELIVERY_SETTINGS.items():
        text_lines.append(f"{info['title']}\n💰 {info['price']} сом\n📝 {info['description']}\n")
    text_lines.append("\nВыберите способ доставки для редактирования:")

    kb = InlineKeyboardBuilder()
    for key, info in DELIVERY_SETTINGS.items():
        kb.button(text=info["title"], callback_data=MenuCallback(action=f"admin_edit_delivery_{key}").pack())
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=MenuCallback(action="admin_menu").pack()))
    kb.adjust(1)

    await safe_edit(call, "\n".join(text_lines), reply_markup=kb.as_markup(), parse_mode="HTML")
    await state.set_state(DeliveryStates.waiting_select_method)


@router.callback_query(DeliveryStates.waiting_select_method, MenuCallback.filter(F.action.startswith("admin_edit_delivery_")))
async def admin_edit_delivery_handler(call: types.CallbackQuery, callback_data: MenuCallback, state: FSMContext):
    key = callback_data.action.replace("admin_edit_delivery_", "")
    if key not in DELIVERY_SETTINGS:
        await call.answer("Ошибка: доставка не найдена.", show_alert=True)
        return

    await state.update_data(delivery_key=key)
    delivery = DELIVERY_SETTINGS[key]
    status = "✅ Активна" if delivery.get("active", True) else "❌ Отключена"

    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✏️ Изменить цену", callback_data=MenuCallback(action=f"admin_edit_price_{key}").pack()))
    kb.row(InlineKeyboardButton(text="📝 Изменить описание", callback_data=MenuCallback(action=f"admin_edit_description_{key}").pack()))
    toggle_text = "❌ Выключить" if delivery.get("active", True) else "✅ Включить"
    kb.row(InlineKeyboardButton(text=toggle_text, callback_data=MenuCallback(action=f"admin_toggle_delivery_{key}").pack()))
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=MenuCallback(action='admin_delivery_settings').pack()))

    await safe_edit(call,
                    f"⚙️ <b>{delivery['title']}</b>\n"
                    f"💰 Цена: {delivery['price']} сом\n"
                    f"📝 {delivery['description']}\n"
                    f"📦 Статус: {status}",
                    parse_mode="HTML",
                    reply_markup=kb.as_markup())

    @router.callback_query(MenuCallback.filter(F.action.startswith("admin_toggle_delivery_")))
    async def admin_toggle_delivery_handler(call: types.CallbackQuery, callback_data: MenuCallback):
        key = callback_data.action.replace("admin_toggle_delivery_", "")
        if key not in DELIVERY_SETTINGS:
            await call.answer("Ошибка: доставка не найдена.", show_alert=True)
            return

        DELIVERY_SETTINGS[key]["active"] = not DELIVERY_SETTINGS[key].get("active", True)
        await save_delivery_settings()

        new_status = "✅ включена" if DELIVERY_SETTINGS[key]["active"] else "❌ выключена"
        await call.answer(f"Доставка {DELIVERY_SETTINGS[key]['title']} теперь {new_status}.", show_alert=True)

        # Обновляем экран
        await admin_edit_delivery_handler(call, callback_data, state)


@router.message(DeliveryStates.waiting_new_price, F.text)
async def admin_edit_delivery_price(message: types.Message, state: FSMContext):
    try:
        price = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите число (например: 300).")
        return

    data = await state.get_data()
    key = data.get("delivery_key")
    DELIVERY_SETTINGS[key]["price"] = price
    await state.update_data(price=price)

    await message.answer("Теперь введите новое описание доставки:")
    await state.set_state(DeliveryStates.waiting_new_description)


@router.message(DeliveryStates.waiting_new_description, F.text)
async def admin_edit_delivery_description(message: types.Message, state: FSMContext):
    desc = message.text.strip()
    if not desc:
        await message.answer("⚠️ Описание не может быть пустым.")
        return

    data = await state.get_data()
    key = data.get("delivery_key")
    DELIVERY_SETTINGS[key]["description"] = desc

    await save_delivery_settings()

    await message.answer(
        f"✅ Настройки доставки <b>{DELIVERY_SETTINGS[key]['title']}</b> обновлены!\n\n"
        f"💰 Цена: {DELIVERY_SETTINGS[key]['price']} сом\n📝 {DELIVERY_SETTINGS[key]['description']}",
        parse_mode="HTML",
        reply_markup=admin_menu_kb()
    )
    await state.clear()




# ---------- Keyboards ----------
def main_menu():
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="📦 Каталог товаров", callback_data=MenuCallback(action='catalog').pack()),
        InlineKeyboardButton(text="🛒 Корзина", callback_data=MenuCallback(action='view_cart').pack())
    )
    kb.row(
        InlineKeyboardButton(text="📲 Связь", url="https://t.me/egogogl"),
        InlineKeyboardButton(text="📝 Отзывы", callback_data=MenuCallback(action='reviews_menu').pack())
    )

    kb.row(InlineKeyboardButton(text="👥 Рефералы", callback_data=MenuCallback(action='referral_menu').pack()))
    # НОВОЕ: Кнопка "Наш канал"
    kb.row(
        InlineKeyboardButton(text="🚀 Наш канал @lor3xvapes", url="https://t.me/lor3xvapes"),
    )
    return kb.as_markup()


def admin_menu_kb():
    kb = InlineKeyboardBuilder()

    kb.row(InlineKeyboardButton(text="💰 Изменить цены",
                                callback_data=MenuCallback(action='admin_edit_prices').pack()))

    # Настройки доставки
    kb.row(InlineKeyboardButton(text="⚙️ Настройки доставки",
                                callback_data=MenuCallback(action='admin_delivery_settings').pack()))

    # Добавление и управление товарами
    kb.row(InlineKeyboardButton(text="➕ Добавить товар",
                                callback_data=MenuCallback(action='admin_add_product_start').pack()))
    kb.row(InlineKeyboardButton(text="🔧 Управлять остатками",
                                callback_data=MenuCallback(action='admin_manage_availability_start').pack()))
    kb.row(InlineKeyboardButton(text="🗑️ Удалить товар",
                                callback_data=MenuCallback(action='admin_delete_start').pack()))

    # Прочие функции
    kb.row(InlineKeyboardButton(
        text="📈 Статистика",
        callback_data=MenuCallback(action='admin_stats').pack()
    ))

    kb.row(InlineKeyboardButton(text="📢 Рассылка пользователям",
                                callback_data=MenuCallback(action='admin_broadcast_start').pack()))

    # Навигация
    kb.row(InlineKeyboardButton(text="🚪 Выйти из админки",
                                callback_data=AdminAuthCallback(action='logout').pack()))
    kb.row(InlineKeyboardButton(text="⬅️ Главное меню",
                                callback_data=MenuCallback(action='back_main').pack()))

    kb.adjust(1)
    return kb.as_markup()


def catalog_menu():
    kb = InlineKeyboardBuilder()
    for cat in PRODUCTS.keys():
        normalized_id = get_normalized_cat_id(cat)
        kb.button(text=cat, callback_data=CategoryCallback(action='view', category_id=normalized_id).pack())
    kb.adjust(2)
    kb.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data=MenuCallback(action='back_main').pack()))
    return kb.as_markup()


def snus_brands_menu():
    kb = InlineKeyboardBuilder()
    category = "Снюс"
    for brand in SNUS_BRANDS:
        count = get_product_count(category, brand=brand)  # Используем новую унифицированную функцию
        status_text = f"✅ ({count} шт.)" if count > 0 else "❌"
        kb.button(
            text=f"🔥 {brand} {status_text}",
            callback_data=SnusBrandCallback(brand=brand).pack()
        )
    kb.adjust(2)
    kb.row(InlineKeyboardButton(text="⬅️ Назад к категориям", callback_data=MenuCallback(action='catalog').pack()))
    return kb.as_markup()


def disposable_brands_menu():
    kb = InlineKeyboardBuilder()
    category = "Одноразки"
    for brand in DISPOSABLE_BRANDS:
        count = get_product_count(category, brand=brand)  # Используем новую унифицированную функцию
        status_text = f"✅ ({count} шт.)" if count > 0 else "❌"
        kb.button(
            text=f"💨 {brand} {status_text}",
            callback_data=DisposableBrandCallback(brand=brand).pack()
        )
    kb.adjust(2)
    kb.row(InlineKeyboardButton(text="⬅️ Назад к категориям", callback_data=MenuCallback(action='catalog').pack()))
    return kb.as_markup()


# NEW: Для выбора количества затяжек
def disposable_capacity_menu(brand: str, capacities: List[int]):
    kb = InlineKeyboardBuilder()
    category = "Одноразки"

    for capacity in sorted(capacities, reverse=True):
        count = get_product_count(category, brand=brand, capacity=capacity)
        status_text = f"✅ ({count} вкусов)" if count > 0 else "❌"
        kb.button(
            text=f"💨 {capacity} затяжек {status_text}",
            callback_data=PuffCallback(brand=brand, capacity=capacity).pack()
        )

    kb.adjust(1)

    # Кнопка назад возвращает к выбору бренда
    back_data = CategoryCallback(action='view', category_id=get_normalized_cat_id(category)).pack()
    kb.row(InlineKeyboardButton(text="⬅️ Назад к брендам", callback_data=back_data))
    return kb.as_markup()


def products_menu(category: str, brand_filter: str = None, capacity_filter: Optional[int] = None,
                  back_callback_data: str = None):
    kb = InlineKeyboardBuilder()
    normalized_cat_id = get_normalized_cat_id(category)
    filtered_products = []

    for item in PRODUCTS.get(category, []):

        # 1. Фильтр по бренду
        if brand_filter:
            if item.get('brand', '').upper() != brand_filter.upper():
                continue

        # 2. Фильтр по затяжкам (только для одноразок)
        if capacity_filter is not None:
            if item.get('capacity') != capacity_filter:
                continue

        # Собираем только отфильтрованные товары
        filtered_products.append(item)

    # После фильтрации нужно найти индекс, чтобы правильно добавить в корзину
    # NOTE: Это потенциально медленно, но необходимо для сохранения структуры корзины
    for item in filtered_products:
        # Находим оригинальный индекс товара в общем списке категории
        try:
            product_index = PRODUCTS.get(category).index(item)
        except ValueError:
            logging.error(f"Product {item} not found in original list for {category}")
            continue

        # 3. Форматирование отображаемого имени
        # Если есть фильтр по capacity, значит это финальный список вкусов, и имя = name (вкус)
        if capacity_filter is not None:
            # name для одноразок - это только вкус
            display_name = item['name']
        else:
            # Для Снюса или других категорий, где нет capacity-фильтра
            base_name = trim_product_name(item['name'], category)
            display_name = base_name

            if category == "Снюс":
                # ИСПРАВЛЕНО: Для Снюса убрано повторное отображение бренда
                if 'strength' in item:
                    display_name = f"{base_name} ({item['strength']})"

        # 4. Добавление кнопки
        # ИЗМЕНЕНО: Логика отображения остатка
        stock = item.get('stock', 0)
        status_emoji = "✅" if stock > 0 else "❌"
        stock_text = f"({stock} шт.)" if stock > 0 else ""

        kb.button(
            text=f"{status_emoji} {display_name} — {item['price']} сом {stock_text}",
            callback_data=ProductCallback(action='add', category_id=normalized_cat_id,
                                          product_index=product_index).pack()  # Используем оригинальный индекс
        )

    kb.adjust(1)
    if back_callback_data:
        kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=back_callback_data))
    kb.row(InlineKeyboardButton(text="🛒 Корзина", callback_data=MenuCallback(action='view_cart').pack()))
    return kb.as_markup()


def admin_categories_kb(action_type: str):
    kb = InlineKeyboardBuilder()
    for cat in PRODUCTS.keys():
        normalized_id = get_normalized_cat_id(cat)
        kb.button(text=cat, callback_data=CategoryCallback(action=action_type, category_id=normalized_id).pack())
    kb.adjust(2)
    kb.row(InlineKeyboardButton(text="⬅️ Назад в Админ-меню", callback_data=MenuCallback(action='admin_menu').pack()))
    return kb.as_markup()


def admin_product_list_kb(category: str):
    kb = InlineKeyboardBuilder()
    normalized_cat_id = get_normalized_cat_id(category)

    for i, item in enumerate(PRODUCTS.get(category, [])):
        # ИЗМЕНЕНО: Показываем остаток
        stock = item.get('stock', 0)
        display_name = item['name']

        # Унифицированная логика отображения для админки
        if category == "Снюс":
            brand_part = f" [{item.get('brand', 'БЕЗ БРЕНДА')}]"
            strength_part = f" ({item.get('strength', 'Н/Д')})"
            display_name = f"{item['name']}{brand_part}{strength_part}"
        elif category == "Одноразки":
            # Для одноразок отображаем Бренд + Затяжки + Вкус (name)
            brand_part = item.get('brand', 'БЕЗ БРЕНДА')
            capacity_part = item.get('capacity', 'Н/Д')
            display_name = f"{brand_part} {capacity_part} | Вкус: {item['name']}"
        elif 'strength' in item:
            display_name = f"{item['name']} ({item['strength']})"

        kb.button(
            text=f"[{stock} шт.] | {display_name} ({item['price']} сом)",
            callback_data=ProductCallback(action='set_stock', category_id=normalized_cat_id, product_index=i).pack()
        )

    kb.adjust(1)
    kb.row(InlineKeyboardButton(text="⬅️ Назад к категориям",
                                callback_data=MenuCallback(action='admin_manage_availability_start').pack()))
    return kb.as_markup()


def admin_product_list_kb_delete(category: str):
    kb = InlineKeyboardBuilder()
    normalized_cat_id = get_normalized_cat_id(category)

    for i, item in enumerate(PRODUCTS.get(category, [])):
        display_name = item['name']

        # Унифицированная логика отображения для админки (для удаления)
        if category == "Снюс":
            brand_part = f" [{item.get('brand', 'БЕЗ БРЕНДА')}]"
            strength_part = f" ({item.get('strength', 'Н/Д')})"
            display_name = f"{item['name']}{brand_part}{strength_part}"
        elif category == "Одноразки":
            # Для одноразок отображаем Бренд + Затяжки + Вкус (name)
            brand_part = item.get('brand', 'БЕЗ БРЕНДА')
            capacity_part = item.get('capacity', 'Н/Д')
            display_name = f"{brand_part} {capacity_part} | Вкус: {item['name']}"
        elif 'strength' in item:
            display_name = f"{item['name']} ({item['strength']})"

        kb.button(
            text=f"❌ УДАЛИТЬ: {display_name} ({item['price']} сом)",
            callback_data=ProductCallback(action='delete', category_id=normalized_cat_id, product_index=i).pack()
        )

    kb.adjust(1)
    kb.row(InlineKeyboardButton(text="⬅️ Назад к категориям",
                                callback_data=MenuCallback(action='admin_delete_start').pack()))
    return kb.as_markup()


def admin_snus_brands_kb():
    kb = InlineKeyboardBuilder()
    for brand in SNUS_BRANDS:
        kb.button(text=brand, callback_data=SnusBrandCallback(brand=brand).pack())
    kb.adjust(3)
    kb.row(InlineKeyboardButton(text="⬅️ Отмена", callback_data=MenuCallback(action='admin_menu').pack()))
    return kb.as_markup()


def admin_disposable_brands_kb():
    kb = InlineKeyboardBuilder()
    for brand in DISPOSABLE_BRANDS:
        kb.button(text=brand, callback_data=DisposableBrandCallback(brand=brand).pack())
    kb.adjust(3)
    kb.row(InlineKeyboardButton(text="⬅️ Отмена", callback_data=MenuCallback(action='admin_menu').pack()))
    return kb.as_markup()


def reviews_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="🌟 Оставить отзыв", callback_data=ReviewCallback(action='leave').pack()),
        InlineKeyboardButton(text="📄 Посмотреть все отзывы", callback_data=ReviewCallback(action='view').pack())
    )
    kb.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data=MenuCallback(action='back_main').pack()))
    return kb.as_markup()

# --- КЛАВИАТУРА ДЛЯ СТАТИСТИКИ ---
def admin_stats_kb():
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(
            text="📆 За 24 часа",
            callback_data=StatsCallback(period="day").pack()
        )
    )
    kb.row(
        InlineKeyboardButton(
            text="🗓 За 7 дней (Неделя)",
            callback_data=StatsCallback(period="week").pack()
        )
    )
    kb.row(
        InlineKeyboardButton(
            text="📅 За 30 дней (Месяц)",
            callback_data=StatsCallback(period="month").pack()
        )
    )
    kb.row(
        InlineKeyboardButton(
            text="⬅️ Назад в Админ-меню",
            callback_data=MenuCallback(action="admin_menu").pack()
        )
    )
    kb.adjust(1)
    return kb.as_markup()



def reviews_filter_kb():
    kb = InlineKeyboardBuilder()
    for rating in range(5, 0, -1):
        stars = '⭐' * rating
        kb.row(InlineKeyboardButton(
            text=f"Показать {stars} отзывы",
            callback_data=ReviewCallback(action='filter', value=rating).pack()
        ))
    kb.row(
        InlineKeyboardButton(text="⬅️ Назад в меню отзывов", callback_data=MenuCallback(action='reviews_menu').pack()))
    return kb.as_markup()


def rating_menu():
    kb = InlineKeyboardBuilder()
    for rating in range(1, 6):
        stars = '⭐' * rating
        kb.row(InlineKeyboardButton(text=f"{stars} ({rating} из 5)",
                                    callback_data=ReviewCallback(action='rate', value=rating).pack()))
    kb.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data=MenuCallback(action='back_main').pack()))
    return kb.as_markup()


def view_cart_kb(user_id: str):
    kb = InlineKeyboardBuilder()
    cart = CARTS.get(user_id, [])

    grouped_cart = {}
    for item in cart:
        key = (item['name'], item['category'], item['index'])
        grouped_cart.setdefault(key, {'qty': 0, 'category': item['category']})
        grouped_cart[key]['qty'] += item['qty']

    for (name, cat_id, prod_idx), data in grouped_cart.items():
        kb.button(
            text=f"❌ Удалить {name} (1 шт.)",
            callback_data=ProductCallback(action='remove_by_id', category_id=cat_id, product_index=prod_idx).pack()
        )


    if cart:
        kb.row(InlineKeyboardButton(text="✅ Оформить заказ", callback_data=MenuCallback(action='checkout').pack()))
        kb.row(InlineKeyboardButton(text="🗑️ Очистить корзину", callback_data=MenuCallback(action='clear_cart').pack()))

    kb.row(
        InlineKeyboardButton(text="⬅️ Каталог", callback_data=MenuCallback(action='catalog').pack()),
        InlineKeyboardButton(text="🏠 Главное меню", callback_data=MenuCallback(action='back_main').pack())
    )
    kb.adjust(1)
    return kb.as_markup()


# NEW: Клавиатура для выбора доставки
def delivery_options_kb():
    kb = InlineKeyboardBuilder()
    for key, data in DELIVERY_SETTINGS.items():
        if not data.get("active", True):
            continue  # не показываем выключенные способы
        kb.row(InlineKeyboardButton(
            text=f"{data['title']} ({data['price']} сом)",
            callback_data=MenuCallback(action=f"delivery_{key}").pack()
        ))
    kb.row(InlineKeyboardButton(text="⬅️ Назад в корзину",
                                callback_data=MenuCallback(action='view_cart').pack()))
    kb.adjust(1)
    return kb.as_markup()


# --- Основные хендлеры ---
@router.message(Command("start"))
async def start_cmd(message: types.Message, state: FSMContext):
    try:
        await state.clear()
        user_id = str(message.from_user.id)
        username = message.from_user.username or "Без_ника"
        args = message.text.split()
        referrer_id = None
        came_by_ref = False

        logging.warning(f"Текущее состояние REFERRALS перед проверкой: {REFERRALS}")

        # --- Проверяем реферальную ссылку ---
        if len(args) > 1 and args[1].startswith("ref_"):
            referrer_id = args[1].replace("ref_", "")
            logging.warning(f"Обнаружен реферальный параметр: {args[1]}")

            if referrer_id != user_id:  # нельзя пригласить себя
                if user_id not in REFERRALS:
                    # добавляем нового пользователя
                    REFERRALS[user_id] = {"referrer": referrer_id}
                    # добавляем его в список приглашённых
                    REFERRALS.setdefault(referrer_id, {}).setdefault("invited", []).append(user_id)

                    # ✅ Активируем скидку заново для пригласившего
                    REFERRALS[referrer_id]["active_discount"] = True
                    save_referrals()

                    came_by_ref = True
                    logging.info(f"✅ Новый реферал: {user_id} приглашён пользователем {referrer_id}")

                    # 💌 уведомляем пригласившего
                    try:
                        await message.bot.send_message(
                            chat_id=int(referrer_id),
                            text=f"🎉 Твой друг @{username} зарегистрировался по твоей ссылке!\n"
                                 f"🎁 Твоя скидка снова активирована!"
                        )
                    except Exception as notify_err:
                        logging.warning(f"⚠️ Не удалось уведомить реферера: {notify_err}")

        # --- Сохраняем пользователя ---
        if isinstance(USERS, dict):
            if user_id not in USERS:
                USERS[user_id] = username
                await save_users_async()
        elif isinstance(USERS, set):
            if user_id not in USERS:
                USERS.add(user_id)
                await save_users_async()

        # --- Проверяем, админ ли это ---
        if user_id in ADMIN_SESSIONS:
            await state.update_data(is_authenticated=True)
            user_name = message.from_user.first_name or "Администратор"
            await message.answer(
                f"👋 С возвращением, {user_name}! ✨\n"
                "Ваша сессия активна. Выберите действие в Админ-меню.",
                reply_markup=admin_menu_kb()
            )
            return

        # --- Отправляем приветствие ---
        user_name = message.from_user.first_name or "друг"
        try:
            welcome_photo = FSInputFile("images/main.JPEG")
            caption = (
                f"👋 Привет, {user_name}! ✨\n"
                "Я твой помощник по заказу товаров. 🛍️\n"
                "Выбирай, что хочешь сделать ниже 👇"
            )

            if came_by_ref and referrer_id:
                caption += f"\n\n🎉 Вы пришли по ссылке пользователя <b>@{REFERRALS.get(referrer_id, {}).get('username', referrer_id)}</b>!"

            await message.answer_photo(
                photo=welcome_photo,
                caption=caption,
                parse_mode="HTML",
                reply_markup=main_menu()
            )
        except Exception as photo_err:
            logging.warning(f"Не удалось отправить фото: {photo_err}")
            text = (
                f"👋 Привет, {user_name}! ✨\n"
                "Я твой помощник по заказу товаров. 🛍️\n"
                "Выбирай, что хочешь сделать ниже 👇"
            )
            if came_by_ref and referrer_id:
                text += f"\n\n🎉 Вы пришли по ссылке пользователя <b>@{REFERRALS.get(referrer_id, {}).get('username', referrer_id)}</b>!"
            await message.answer(text, parse_mode="HTML", reply_markup=main_menu())

    except Exception as e:
        logging.error(f"Error in start_cmd: {e}")
        await message.answer("❌ Произошла ошибка при загрузке меню. Попробуйте позже.")


@router.message(Command("admin"))
async def admin_login_start(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)

    # 1. Проверка FSM контекста
    if (await state.get_data()).get("is_authenticated", False):
        await message.answer("🔑 Вы уже вошли в админ-панель:", reply_markup=admin_menu_kb())
        return

    # 2. NEW: Проверка постоянной сессии
    if user_id in ADMIN_SESSIONS:
        await state.update_data(is_authenticated=True)
        await state.set_state(None)
        await message.answer(
            "🔑 Сессия найдена. Добро пожаловать в Админ-панель.",
            reply_markup=admin_menu_kb()
        )
        return

        # Если сессии нет, начинаем стандартный процесс входа
    await message.answer(
        "🔐 Вход в панель администратора\n"
        f"Введите логин (Username). Подсказка: `{ADMIN_USERNAME}`"
    )
    await state.set_state(AdminLoginStates.waiting_username)

# --- ХЕНДЛЕР: МЕНЮ РЕФЕРАЛОВ ---
@router.callback_query(MenuCallback.filter(F.action == "referral_menu"))
async def referral_menu_handler(call: types.CallbackQuery, state: FSMContext):
    user_id = str(call.from_user.id)
    username = call.from_user.username or "пользователь"

    # получаем реферальную ссылку
    bot_info = await call.bot.get_me()
    referral_link = f"https://t.me/{bot_info.username}?start=ref_{user_id}"

    # достаём рефералов из базы
    user_data = REFERRALS.get(user_id, {})
    invited = user_data.get("invited", [])

    # считаем скидку
    discount_percent = get_user_discount(user_id)

    # формируем текст
    text = (
        f"👥 <b>Реферальная система</b>\n\n"
        f"🔗 Ваша ссылка для приглашений:\n"
        f"<code>{referral_link}</code>\n\n"
        f"📩 Приглашено: <b>{len(invited)}</b> человек(а)\n"
        f"🎁 Ваша скидка: <b>{discount_percent}%</b>\n"
        f"Каждый приглашённый даёт вам +1% скидки!\n\n"
        f"🛒 Скидку можно применить при оплате заказа кнопкой «🎁 Включить скидку».\n"
        f"Скидка действует на один заказ до 10000 сом, после использования она сбрасывается.\n"
        f"Максимальная скидка — 20%!"
    )

    # клавиатура
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Назад в меню", callback_data=MenuCallback(action="back_main").pack()))

    await safe_edit(call, text, parse_mode="HTML", reply_markup=kb.as_markup())



@router.message(AdminLoginStates.waiting_username)
async def admin_login_username(message: types.Message, state: FSMContext):
    username_input = message.text.strip()

    if username_input == ADMIN_USERNAME:
        await state.update_data(login_attempt=username_input)
        await message.answer("✅ Логин принят. Введите пароль (Password):")
        await state.set_state(AdminLoginStates.waiting_password)
    else:
        await message.answer("❌ Неверный логин. Попробуйте снова или нажмите /start для выхода.")


@router.message(AdminLoginStates.waiting_password)
async def admin_login_password(message: types.Message, state: FSMContext):
    password_input = message.text.strip()
    data = await state.get_data()
    username_attempt = data.get("login_attempt")
    user_id = str(message.from_user.id)

    if password_input == ADMIN_PASSWORD and username_attempt == ADMIN_USERNAME:
        await state.update_data(is_authenticated=True)
        await state.set_state(None)

        # NEW: Сохраняем ID пользователя в список постоянных сессий и записываем файл
        if user_id not in ADMIN_SESSIONS:
            ADMIN_SESSIONS.append(user_id)
            await save_sessions_async()

        await message.answer(
            f"🎉 Вход успешен! Добро пожаловать в Админ-панель. Сессия сохранена.",
            reply_markup=admin_menu_kb()
        )
    else:
        await state.clear()
        await message.answer("❌ Неверный пароль. Доступ запрещен.")


@router.callback_query(AdminAuthCallback.filter(F.action == "logout"))
async def admin_logout_handler(call: types.CallbackQuery, state: FSMContext):
    user_id = str(call.from_user.id)

    # NEW: Удаляем ID пользователя из списка постоянных сессий и записываем файл
    if user_id in ADMIN_SESSIONS:
        ADMIN_SESSIONS.remove(user_id)
        await save_sessions_async()

    await call.answer("Вы вышли из админ-панели. Сессия сброшена.")
    await state.update_data(is_authenticated=False)
    await state.clear()

    await safe_edit(call, "🔒 Вы вышли из админ-панели. Главное меню:", reply_markup=main_menu())


@router.callback_query(MenuCallback.filter(F.action == "back_main"))
async def back_to_main_menu(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    await state.clear()

    user_id = str(call.from_user.id)

    if user_id in ADMIN_SESSIONS:
        await state.update_data(is_authenticated=True)
        await safe_edit(
            call,
            "🏠 Вы в главном меню. Перенаправление в Админ-панель:",
            reply_markup=admin_menu_kb()
        )
        return

    # Для обычных пользователей – показываем фото
    photo = FSInputFile("images/main.JPEG")
    caption = (
        f"👋Здравствуйте!\n\n"
        f"Добро пожаловать в наш магазин Lor3xVape. Здесь вы можете выбрать продукцию, оформить заказ и получить доставку максимально удобно.\n\n"
        f"Выберите интересующий раздел ниже ⬇️"
    )

    await safe_edit(
        call,
        text=caption,
        photo=photo,
        reply_markup=main_menu()
    )

# --- Изменение цен на товары ---
@router.callback_query(MenuCallback.filter(F.action == "admin_edit_prices"))
async def admin_edit_prices_start(call: types.CallbackQuery, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    # выбираем категорию
    kb = InlineKeyboardBuilder()
    for category in PRODUCTS.keys():
        kb.row(InlineKeyboardButton(
            text=category,
            callback_data=CategoryCallback(action="edit_price", category_id=get_normalized_cat_id(category)).pack()
        ))
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=MenuCallback(action='admin_menu').pack()))

    await safe_edit(call, "💰 Выберите категорию для изменения цены:", reply_markup=kb.as_markup())
    await state.set_state(EditPriceStates.waiting_category)


@router.callback_query(EditPriceStates.waiting_category, CategoryCallback.filter(F.action == "edit_price"))
async def admin_edit_price_category_selected(call: types.CallbackQuery, callback_data: CategoryCallback, state: FSMContext):
    category_id = callback_data.category_id
    category = get_original_cat_name(category_id)
    if not category or category not in PRODUCTS:
        await call.answer("Ошибка: категория не найдена.", show_alert=True)
        return

    await state.update_data(category=category)

    # показываем список товаров
    kb = InlineKeyboardBuilder()
    sorted_products = sorted(
        PRODUCTS[category],
        key=lambda p: (p.get("stock", 0) <= 0, p.get("name", "").lower())
    )

    for i, product in enumerate(sorted_products):
        kb.button(
            text=f"{product['name']} — {product['price']} сом",
            callback_data=ProductCallback(category_id=cat_id, product_index=i, action='view').pack()
        )

    kb.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=MenuCallback(action='admin_edit_prices').pack()
        )
    )

    await safe_edit(call, f"📦 Категория: {category}\nВыберите товар для изменения цены:", reply_markup=kb.as_markup())
    await state.set_state(EditPriceStates.waiting_product)


@router.callback_query(EditPriceStates.waiting_product, MenuCallback.filter(F.action.startswith("admin_edit_price_item_")))
async def admin_edit_price_item_selected(call: types.CallbackQuery, callback_data: MenuCallback, state: FSMContext):
    data = await state.get_data()
    category = data.get("category")
    if not category:
        await call.answer("Ошибка: категория не найдена.", show_alert=True)
        return

    index = int(callback_data.action.replace("admin_edit_price_item_", ""))
    if index >= len(PRODUCTS[category]):
        await call.answer("Ошибка: товар не найден.", show_alert=True)
        return

    await state.update_data(category=category, product_index=index)
    product = PRODUCTS[category][index]

    await safe_edit(call, f"✏️ Изменение цены для <b>{product['name']}</b>\n\n"
                          f"💰 Текущая цена: {product['price']} сом\n"
                          f"Введите новую цену:",
                    parse_mode="HTML")
    await state.set_state(EditPriceStates.waiting_new_price)


@router.message(EditPriceStates.waiting_new_price, F.text)
async def admin_edit_price_input(message: types.Message, state: FSMContext):
    try:
        new_price = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите число, например 950.")
        return

    data = await state.get_data()
    category = data.get("category")
    index = data.get("product_index")

    PRODUCTS[category][index]["price"] = new_price
    await save_products_async()

    product_name = PRODUCTS[category][index]["name"]
    await message.answer(f"✅ Цена для товара <b>{product_name}</b> обновлена!\nНовая цена: {new_price} сом",
                         parse_mode="HTML",
                         reply_markup=admin_menu_kb())
    await state.clear()

# --- Каталог и корзина ---
@router.callback_query(MenuCallback.filter(F.action == "catalog"))
async def catalog_handler(call: types.CallbackQuery):
    await call.answer()
    photo = FSInputFile("images/catalog.png")
    await safe_edit(call, "Выберите категорию:", photo=photo, reply_markup=catalog_menu())


@router.callback_query(CategoryCallback.filter(F.action == "view"))
async def category_handler(call: types.CallbackQuery, callback_data: CategoryCallback):
    await call.answer()
    category = get_original_cat_name(callback_data.category_id)

    if not category:
        await call.answer("Неизвестная категория.", show_alert=True)
        return

    # ==== СЮДА ДОБАВЛЯЕМ КАРТИНКИ ====
    photo = None
    if category == "Снюс":
        photo = FSInputFile("images/snus.JPEG")
        await safe_edit(call, f"💪 {category}\nВыберите бренд:", photo=photo, reply_markup=snus_brands_menu())
        return

    elif category == "Одноразки":
        photo = FSInputFile("images/odnorazki.png")
        await safe_edit(call, f"💨 {category}\nВыберите бренд:", photo=photo, reply_markup=disposable_brands_menu())
        return

    elif category == "Жидкости":
        photo = FSInputFile("images/liquid.png")

    elif category == "Картриджи":
        photo = FSInputFile("images/kartdji.png")

    elif category == "Рандом - Паки":
        photo = FSInputFile("images/random.png")

    # теперь, для любых других (включая жидкости и картриджи)
    await safe_edit(
        call,
        f"📦 Товары категории: {category}",
        photo=photo,
        reply_markup=products_menu(
            category=category,
            brand_filter=None,
            back_callback_data=MenuCallback(action='catalog').pack()
        )
    )


# 🔥 ИСПРАВЛЕНИЕ: Добавлен StateFilter(None).
@router.callback_query(StateFilter(None), SnusBrandCallback.filter())
async def snus_brand_products_handler(call: types.CallbackQuery, callback_data: SnusBrandCallback):
    await call.answer()
    photo = FSInputFile("images/snus.JPEG")
    brand = callback_data.brand
    category = "Снюс"

    available_count = get_product_count(category, brand=brand)  # Используем новую унифицированную функцию

    if not available_count:
        text = f"❌ Нет доступных товаров бренда {brand}."
        back_data = CategoryCallback(action='view', category_id=get_normalized_cat_id(category)).pack()
        await safe_edit(call,
                        text,
                        reply_markup=InlineKeyboardBuilder().row(
                            InlineKeyboardButton(text="⬅️ Назад", callback_data=back_data)).as_markup()
                        )
        return

    text = f"🔥 Товары бренда {brand}"

    back_data = CategoryCallback(action='view', category_id=get_normalized_cat_id(category)).pack()
    await safe_edit(call,
                    text, photo=photo,
                    # Передаем только бренд-фильтр
                    reply_markup=products_menu(category=category, brand_filter=brand, back_callback_data=back_data)
                    )


# 🔥 ИСПРАВЛЕНИЕ: Добавлен StateFilter(None). Теперь ведет на выбор затяжек.
@router.callback_query(StateFilter(None), DisposableBrandCallback.filter())
async def disposable_brand_products_handler(call: types.CallbackQuery, callback_data: DisposableBrandCallback):
    await call.answer()
    photo = FSInputFile("images/odnorazki.png")
    brand = callback_data.brand
    category = "Одноразки"

    # 1. Собираем все уникальные значения capacity для этого бренда
    all_brand_items = PRODUCTS.get(category, [])

    # Фильтруем по бренду, доступности и убеждаемся, что capacity существует и является числом
    capacities = set(
        item['capacity']
        for item in all_brand_items
        if item.get('brand', '').upper() == brand.upper()
        and item.get('available', True)
        and isinstance(item.get('capacity'), int)  # <- ДОБАВЛЕНО: Защита от отсутствия ключа 'capacity'
    )

    if not capacities:
        text = f"❌ Нет доступных товаров бренда {brand}."
        back_data = CategoryCallback(action='view', category_id=get_normalized_cat_id(category)).pack()
        await safe_edit(call,
                        text,
                        reply_markup=InlineKeyboardBuilder().row(
                            InlineKeyboardButton(text="⬅️ Назад", callback_data=back_data)).as_markup()
                        )
        return

    text = f"💨 Выбран бренд {brand}. Выберите количество затяжек:"

    await safe_edit(call,
                    text, photo=photo,
                    reply_markup=disposable_capacity_menu(brand, list(capacities))
                    )


# NEW: Хендлер для выбора количества затяжек (Capacity)
@router.callback_query(StateFilter(None), PuffCallback.filter())
async def puff_capacity_products_handler(call: types.CallbackQuery, callback_data: PuffCallback):
    await call.answer()
    brand = callback_data.brand
    capacity = callback_data.capacity
    category = "Одноразки"

    available_count = get_product_count(category, brand=brand, capacity=capacity)

    if not available_count:
        await call.answer(f"❌ Нет доступных вкусов для {brand} {capacity}.", show_alert=True)
        # Возвращаем на меню выбора затяжек (повторно)
        back_data = DisposableBrandCallback(brand=brand).pack()
        # Для возврата на предыдущее меню, нужно повторно вызвать хендлер, который его строит:
        # NOTE: В данном случае, нужно вызвать функцию, которая строит меню capacity,
        # но так как это сложно, я просто возвращаю на меню выбора бренда.
        await disposable_brand_products_handler(call, DisposableBrandCallback(brand=brand))
        return

    # Back button goes to the capacity selection menu
    back_data = DisposableBrandCallback(brand=brand).pack()

    # Теперь вызываем products_menu с двумя фильтрами: brand и capacity
    await safe_edit(call,
                    f"💨 {brand} {capacity} затяжек.\n\nВыберите вкус:",
                    reply_markup=products_menu(
                        category=category,
                        brand_filter=brand,
                        capacity_filter=capacity,
                        back_callback_data=back_data
                    )
                    )


@router.callback_query(ProductCallback.filter(F.action == "add"))
async def add_to_cart_handler(call: types.CallbackQuery, callback_data: ProductCallback):
    user_id = str(call.from_user.id)
    category = get_original_cat_name(callback_data.category_id)
    product_index = callback_data.product_index

    if not category:
        await call.answer("Ошибка: не удалось найти категорию.", show_alert=True)
        return

    details = get_product_details_by_index(category, product_index)
    if not details:
        await call.answer("Продукт не найден.", show_alert=True)
        return

    # Гарантируем наличие ключа "stock" даже если его нет
    stock = details.get("stock")
    if stock is None:
        stock = 0  # если в товаре нет этого поля, считаем его нулевым

    # Если товара нет
    if stock <= 0:
        await call.answer(
            "❌ Этого товара нет в наличии.\n\n"
            "🛒 Попробуйте выбрать другую модель или подождите следующего завоза.",
            show_alert=True
        )
        return

    # Формируем имя товара
    display_name = details['name']
    if category == "Снюс":
        brand_part = f" [{details.get('brand', '')}]"
        strength_part = f" ({details.get('strength', 'Н/Д')})"
        display_name = f"{details['name']}{brand_part}{strength_part}"
    elif category == "Одноразки":
        brand_part = details.get('brand', '')
        capacity_part = details.get('capacity', 'Н/Д')
        display_name = f"{brand_part} {capacity_part} | Вкус: {details['name']}"
    elif 'strength' in details:
        display_name = f"{details['name']} ({details['strength']})"

    # Добавляем товар в корзину
    add_to_cart(user_id, category, product_index)

    # Alert окно
    await call.answer(
        f"✅ Товар «{display_name}» добавлен в корзину!\n\n"
        "🛒 Вы можете перейти в корзину, чтобы оформить заказ, или продолжить просмотр каталога.",
        show_alert=True
    )


    # Проверим, сколько уже в корзине

@router.callback_query(MenuCallback.filter(F.action == "view_cart"))
async def view_cart_handler(call: types.CallbackQuery):
    await call.answer()
    user_id = str(call.from_user.id)
    cart = CARTS.get(user_id, [])

    photo = FSInputFile("images/korzina.JPG")

    if not cart:
        text = "🛒 Ваша корзина пуста."
    else:
        total_price = sum(item['price'] * item['qty'] for item in cart)
        grouped_cart = {}
        for item in cart:
            # Группируем по имени, цене, cat_id и prod_idx
            key = (item['name'], item['price'], item.get('cat_id'), item.get('prod_idx'))
            grouped_cart.setdefault(key, {'qty': 0, 'category': item['category']})
            grouped_cart[key]['qty'] += item['qty']

        items_list = []
        for (name, price, _, _), data in grouped_cart.items():
            qty = data['qty']
            items_list.append(f"🔸 {name} (x{qty}) - {price * qty} сом")

        text = (
            "🛒 Ваша корзина:\n"
            f"{'—' * 20}\n"
            f"{'\n'.join(items_list)}\n"
            f"{'—' * 20}\n"
            f"ИТОГО: {total_price} сом (без доставки)"
        )

    await safe_edit(call, text, photo=photo, reply_markup=view_cart_kb(user_id))


@router.callback_query(ProductCallback.filter(F.action == "remove_by_id"))
async def remove_from_cart_by_id_handler(call: types.CallbackQuery, callback_data: ProductCallback):
    user_id = str(call.from_user.id)
    target_category = callback_data.category_id
    target_index = int(callback_data.product_index)

    if user_id not in CARTS or not CARTS[user_id]:
        await call.answer("Корзина пуста.", show_alert=True)
        return

    cart_list = CARTS[user_id]
    removed_item = None

    # Ищем по совпадению категории и индекса (по твоей структуре)
    for i in reversed(range(len(cart_list))):
        item = cart_list[i]
        if item.get("category") == target_category and item.get("index") == target_index:
            removed_item = cart_list.pop(i)
            break

    if removed_item:
        product_name = removed_item.get("name", "товар")
        await call.answer(f"➖ {product_name} удалён из корзины.")
        await view_cart_handler(call)  # обновляем корзину
    else:
        await call.answer("⚠️ Товар не найден в корзине.", show_alert=True)

@router.callback_query(MenuCallback.filter(F.action == "clear_cart"))
async def clear_cart_handler(call: types.CallbackQuery):
    user_id = str(call.from_user.id)
    if user_id in CARTS:
        del CARTS[user_id]
        await call.answer("🗑️ Корзина очищена.", show_alert=False)
    await view_cart_handler(call)


# --- НОВЫЙ ХЕНДЛЕР: НАЧАЛО ОФОРМЛЕНИЯ ЗАКАЗА И ВЫБОР ДОСТАВКИ ---
@router.callback_query(MenuCallback.filter(F.action == "checkout"))
async def checkout_start_handler(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    user_id = str(call.from_user.id)
    cart = CARTS.get(user_id, [])

    if not cart:
        await safe_edit(call, "Ваша корзина пуста. Нечего оформлять.", reply_markup=main_menu())
        return

    # Calculate and prepare cart summary for storage
    total_price = sum(item['price'] * item['qty'] for item in cart)

    grouped_cart_summary = []
    grouped_cart = {}
    for item in cart:
        # Grouping by name and price for display purposes
        key = (item['name'], item['price'])
        grouped_cart.setdefault(key, 0)
        grouped_cart[key] += item['qty']

    for (name, price), qty in grouped_cart.items():
        grouped_cart_summary.append(f" - {name} (x{qty}) - {price * qty} сом")

    cart_summary_text = '\n'.join(grouped_cart_summary)

    # Store cart summary and total price in state
    # ИЗМЕНЕНО: Сохраняем полную корзину для списания остатков
    await state.update_data(
        checkout_cart_summary=cart_summary_text,
        checkout_total_price=total_price,
        checkout_cart=cart
    )

    text = (
        "🚚 **Выберите способ доставки:**\n\n"
        "1. **Yandex Доставка**: Намного быстрее и дешевле, но требуется оплата заранее.\n"
        "2. **Личный Курьер**: Ожидание побольше, цена фиксированная (300-400 сом). Оплата возможна при получении.\n"
        "3. **В Регионы**: Цена фиксированная (300 сом). Требуется оплата заранее."
    )

    photo = FSInputFile("images/order.JPEG")
    await safe_edit(call, text, photo=photo, reply_markup=delivery_options_kb(), parse_mode="Markdown")
    await state.set_state(CheckoutStates.waiting_delivery_method)


# --- НОВЫЙ ХЕНДЛЕР: ВЫБОР СПОСОБА ДОСТАВКИ ---
@router.callback_query(CheckoutStates.waiting_delivery_method, MenuCallback.filter(F.action.startswith("delivery_")))
async def delivery_method_handler(call: types.CallbackQuery, state: FSMContext, callback_data: MenuCallback):
    await call.answer()

    delivery_method = ""
    if callback_data.action == 'delivery_yandex':
        delivery_method = "Yandex Доставка (Предоплата)"
    elif callback_data.action == 'delivery_courier':
        delivery_method = "Личный Курьер (300-400 сом, Оплата при получении)"
    elif callback_data.action == 'delivery_regions':
        delivery_method = "В Регионы (300 сом, Предоплата)"

    if not delivery_method:
        await call.answer("Произошла ошибка выбора.", show_alert=True)
        return

    await state.update_data(delivery_method=delivery_method)

    prompt = (
        f"✅ Вы выбрали: **{delivery_method}**\n\n"
        "➡️ **Пожалуйста, введите ваш полный адрес и номер телефона.**\n\n"
        "**Пример формата:**\n"
        "`ул. Пушкина, дом 5, кв. 12, подъезд 3`\n"
        "`+996 555 123456`\n"
    )

    # --- Добавляем кнопку "Назад" ---
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=MenuCallback(action="back_main").pack()
        )
    )

    # --- Отправляем пользователю сообщение с кнопкой ---
    await safe_edit(
        call,
        prompt,
        parse_mode="Markdown",
        reply_markup=kb.as_markup()
    )

    # --- Устанавливаем состояние ---
    await state.set_state(CheckoutStates.waiting_address_phone)


# --- НОВЫЙ ХЕНДЛЕР: ВВОД АДРЕСА И ТЕЛЕФОНА И ФИНАЛЬНАЯ ОТПРАВКА ---
@router.message(CheckoutStates.waiting_address_phone, F.text)
async def address_phone_handler(message: types.Message, state: FSMContext):
    text_input = message.text.strip()


    # --- Проверка на пустой ввод ---
    if not text_input:
        await message.answer("⚠️ Ввод не может быть пустым. Пожалуйста, введите адрес и номер телефона.")
        return

    # --- Определяем формат ввода ---
    parts = text_input.split("\n")

    # Если введена только одна строка — значит, человек не разделил адрес и номер
    if len(parts) < 2:
        await message.answer(
            "📞 Пожалуйста, введите <b>адрес и номер телефона</b> в двух строках!\n\n"
            "✅ Пример правильного ввода:\n"
            "<code>ул. Ленина, дом 10, кв. 5\n+996 555 123 456</code>\n\n"
            "⚠️ Первая строка — адрес доставки\n"
            "⚠️ Вторая строка — ваш номер телефона",
            parse_mode="HTML"
        )

        return

    # --- Извлекаем данные ---
    address = parts[0].strip()
    phone = parts[1].strip() if len(parts) > 1 else "Не указан"


    # --- Проверяем номер телефона ---
    if not phone or not any(ch.isdigit() for ch in phone):
        await message.answer(
            "⚠️ Похоже, вы не указали корректный номер телефона.\n"
            "Введите адрес и номер телефона в формате:\n"
            "<code>ул. Ленина, дом 10, кв. 5\n+996 555 123 456</code>",
            parse_mode="HTML"
        )
        return

    # --- Получаем данные из FSM ---
    data = await  state.get_data()
    delivery_method = data.get("delivery_method", "Без доставки")
    total = data.get("checkout_total_price", 0)
    cart = data.get("checkout_cart", [])

    # --- Сохраняем в FSM ---
    logging.warning(f"FSM перед оплатой: {await state.get_data()}")
    await state.update_data(address=address, phone=phone)
    check = await state.get_data()
    logging.info(f"📱 Проверка FSM: phone = {check.get('phone')}")
    # Если выбран способ "Личный курьер", пропускаем оплату
    # --- Если выбран способ "Личный курьер" ---
    # --- Если выбран способ "Личный курьер" ---
    if delivery_method.lower().startswith("личный") or "курьер" in delivery_method.lower():
        user_id = str(message.from_user.id)
        discount_percent = get_user_discount(user_id)

        await state.update_data(
            original_total=total,
            checkout_total_price=total,
            discount_percent=discount_percent,
            discount_applied=False
        )

        # --- Формируем кнопки ---
        kb = InlineKeyboardBuilder()

        # Если есть скидка — показываем кнопку
        if discount_percent > 0:
            kb.row(
                InlineKeyboardButton(
                    text=f"🎁 Применить скидку ({discount_percent}%)",
                    callback_data=MenuCallback(action="apply_discount_courier").pack()
                )
            )

        # Кнопка подтверждения
        kb.row(
            InlineKeyboardButton(
                text="✅ Подтвердить заказ (без скидки)",
                callback_data=MenuCallback(action="finish_courier_order").pack()
            )
        )

        # 🔴 Новая кнопка: Отменить заказ
        kb.row(
            InlineKeyboardButton(
                text="❌ Отменить заказ",
                callback_data=MenuCallback(action="cancel_courier_order").pack()
            )
        )

        await message.answer(
            f"🚶 <b>Вы выбрали доставку личным курьером.</b>\n"
            "💵 Оплата будет при получении.\n\n"
            f"🎁 Ваша скидка: <b>{discount_percent}%</b>\n\n"
            f"💰 Сумма заказа: <b>{total} сом</b>\n"
            "Вы можете применить скидку или подтвердить заказ 👇",
            parse_mode="HTML",
            reply_markup=kb.as_markup()
        )

        await state.set_state(CheckoutStates.waiting_courier_action)
        return


    text = (
        f"💳 <b>Оплата заказа</b>\n\n"
        f"📦 Способ доставки: {delivery_method}\n"
        f"📍 Адрес: {address}\n"
         f"📞 Телефон: {phone or 'Не указан'}\n\n"
        f"💰 Сумма к оплате (без доставки): <b>{total} сом</b>\n\n"
        f"🚚 Стоимость доставки зависит от расстояния и оплачивается отдельно при получении.\n"
        f"❗ График работы: 12:00 - 1:00\n\n"
        f"📸 Отсканируйте QR-код ниже и оплатите.\n"
        f"⚠️ <i>Все оплаты проверяются вручную менеджером.</i>\n"
        f"После оплаты нажмите «✅ Я оплатил»."
    )
    # --- Кнопки оплаты и скидки ---

    # --- Получаем скидку и статус ---
    user_id = str(message.from_user.id)
    discount_percent = get_user_discount(user_id)
    await state.update_data(
        original_total=total,
        checkout_total_price=total,
        discount_percent=discount_percent,
        discount_applied=False
    )

    # --- Создаём динамические кнопки ---
    kb = InlineKeyboardBuilder()

    # Если скидка есть — добавляем кнопку
    if discount_percent > 0:
        kb.row(
            InlineKeyboardButton(
                text=f"🎁 Применить скидку ({discount_percent}%)",
                callback_data=MenuCallback(action="apply_discount").pack()
            )
        )

    kb.row(
        InlineKeyboardButton(
            text="✅ Я оплатил",
            callback_data=MenuCallback(action="user_paid").pack()
        ),
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=MenuCallback(action="back_main").pack()
        )
)
    # --- Отправляем QR ---
    try:
        await message.answer_photo(
            types.FSInputFile("qr.jpg"),  # файл qr.jpg должен лежать рядом с telegrambot.py
            caption=text,
            reply_markup=kb.as_markup(),
            parse_mode="HTML"
        )
    except Exception:
        await message.answer(
            text + "\n\n(⚠️ Файл qr.jpg не найден — добавь его рядом с ботом.)",
            reply_markup=kb.as_markup(),
            parse_mode="HTML"
        )

    # --- Переходим к следующему состоянию ---
    await state.set_state(CheckoutStates.waiting_payment)


@router.callback_query(MenuCallback.filter(F.action == "questions"))
async def questions_handler(call: types.CallbackQuery):
    await call.answer()
    await safe_edit(call, FAQ_TEXT, reply_markup=main_menu())

# --- НОВЫЙ ХЕНДЛЕР: ПОДТВЕРЖДЕНИЕ ОПЛАТЫ (Я ОПЛАТИЛ) --

@router.callback_query(
    CheckoutStates.waiting_courier_action,
    MenuCallback.filter(F.action == "apply_discount_courier")
)
async def apply_discount_courier_handler(call: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user_id = str(call.from_user.id)

    # --- Извлекаем данные ---
    original_total = float(data.get("original_total", data.get("checkout_total_price", 0)))  # сумма товаров без скидки
    delivery_cost = float(data.get("delivery_cost", 350))
    discount_percent = get_user_discount(user_id)

    # --- Проверка доступности скидки ---
    if discount_percent <= 0:
        await call.answer("😕 У вас пока нет доступной скидки.", show_alert=True)
        return

    if original_total > 10000:
        await call.answer("⚠️ Скидка не действует на заказы свыше 10000 сом.", show_alert=True)
        return

    # --- Расчёт ---
    discount_amount = round(original_total * (discount_percent / 100), 2)
    discounted_goods_total = round(original_total - discount_amount, 2)
    final_total = round(discounted_goods_total + delivery_cost, 2)

    # --- Обновляем состояние ---
    await state.update_data({
        "original_total": original_total,
        "checkout_total_price": final_total,  # итоговая сумма (со скидкой + доставка)
        "discount_applied": True,
        "discount_percent": discount_percent,
        "discount_amount": discount_amount,
        "delivery_cost": delivery_cost
    })

    # --- Формируем клавиатуру ---
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(
            text="❌ Отменить скидку",
            callback_data=MenuCallback(action="cancel_discount_courier").pack()
        ),
        InlineKeyboardButton(
            text="✅ Подтвердить заказ со скидкой",
            callback_data=MenuCallback(action="finish_courier_order").pack()
        )
    )

    # --- Сообщение пользователю ---
    await safe_edit(
        call,
        f"🎁 <b>Скидка {discount_percent}% применена!</b>\n\n"
        f"💰 Сумма товаров: <b>{original_total:.2f} сом</b>\n"
        f"🎁 Скидка: <b>-{discount_amount:.2f} сом</b>\n"
        f"🚚 Доставка: <b>{delivery_cost:.2f} сом</b>\n\n"
        f"💵 <b>Итого к оплате: {final_total:.2f} сом</b>\n\n"
        "Вы можете отменить скидку или подтвердить заказ 👇",
        parse_mode="HTML",
        reply_markup=kb.as_markup()
    )

    await call.answer(f"✅ Скидка {discount_percent}% применена!")

@router.callback_query(CheckoutStates.waiting_courier_action, MenuCallback.filter(F.action == "finish_courier_order"))
async def finish_courier_order_handler(call: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user = call.from_user

    # --- Получаем данные из состояния ---
    original_total = float(data.get("original_total", 0))  # сумма товаров без доставки и без скидки
    checkout_total = float(data.get("checkout_total_price", 0))  # уже финальная сумма (со скидкой и доставкой)
    delivery_cost = float(data.get("delivery_cost", 350))
    discount_applied = data.get("discount_applied", False)
    discount_percent = float(data.get("discount_percent", 0))
    discount_amount = float(data.get("discount_amount", 0))
    cart = data.get("checkout_cart", [])
    address = data.get("address", "—")
    phone = data.get("phone", "Не указан")
    delivery_method = data.get("delivery_method", "Личный Курьер")

    # --- Итоговая сумма ---

    # --- Проверяем, была ли включена доставка ---
    if not data.get("discount_applied", False):
        # Если скидка не применена, значит доставка ещё не прибавлялась
        checkout_total += delivery_cost

    final_total = round(checkout_total, 2)
    await state.update_data(final_total=final_total)

    # --- Формируем текст товаров ---
    product_lines = []
    for item in cart:
        category = item.get("category", "Без категории")
        brand = item.get("brand", "").strip()
        name = item.get("name", "Без названия").strip()
        qty = item.get("qty", 1)
        price = item.get("price", 0)
        capacity = item.get("capacity", "").strip()
        strength = item.get("strength", "").strip()

        # --- Определяем корректный бренд ---
        brand_label = brand if brand else category  # если бренд пустой — подставляем категорию

        # --- Формируем отображаемое название ---
        if category.lower() == "одноразки":
            display = f"{brand_label} {capacity} — {name}"
        elif category.lower() == "снюс":
            # если бренд есть — не дублируем
            display = f"{brand_label} {name} {strength}".strip()
        else:
            display = f"{brand_label} {name}".strip()

        # --- Добавляем строку ---
        product_lines.append(f"•  {display} × {qty} шт ({price} сом/шт)")

    products_text = "\n".join(product_lines)

    # --- Берём бренд первого товара для заголовка ---
    first_brand = cart[0].get("brand", "Заказ") if cart else "Заказ"

    # --- Создаём заказ ---
    order_id = str(int(datetime.now().timestamp()))
    ORDERS.append({
        "id": order_id,
        "user_id": user.id,
        "username": user.username,
        "phone": phone,
        "total": final_total,
        "address": address,
        "delivery": delivery_method,
        "items": cart,
        "status": "waiting",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "discount_applied": discount_applied,
        "discount_percent": discount_percent,
        "discount_amount": discount_amount
    })
    save_orders()

    # --- Уведомление админам ---
    kb_admin = InlineKeyboardBuilder()
    kb_admin.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_order_{order_id}"),
        InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancel_order_{order_id}")
    )

    text_admin = (
        f"📦 <b>Новый заказ {first_brand} ({delivery_method})</b>\n\n"
        f"👤 @{user.username or 'Без ника'}\n"
        f"💰 Сумма товаров: {original_total:.2f} сом\n"
        f"🚚 Доставка: {delivery_cost:.2f} сом\n"
        f"🎁 Скидка применена: {'Да' if discount_applied else 'Нет'}"
        + (f" (-{discount_percent}% / {discount_amount:.2f} сом)" if discount_applied else "")
        + f"\n\n💵 <b>Итого к оплате: {final_total:.2f} сом</b>\n"
        f"📍 {address}\n📞 {phone}\n\n"
        f"📦 <b>Товары:</b>\n{products_text}"
    )

    for admin_id in ADMIN_IDS:
        try:
            await call.bot.send_message(admin_id, text_admin, parse_mode="HTML", reply_markup=kb_admin.as_markup())
        except Exception as e:
            logging.warning(f"Не удалось уведомить админа {admin_id}: {e}")

    # --- Сообщение пользователю ---
    user_message = (
        f"✅ <b>Ваш заказ принят!</b>\n\n"
        f"🚶 Доставка: <b>{delivery_method}</b>\n"
        f"📍 Адрес: {address}\n📞 Телефон: {phone}\n\n"
        f"🎁 Скидка: {'Да' if discount_applied else 'Нет'}"
        + (f" (-{discount_percent}% / {discount_amount:.2f} сом)" if discount_applied else "")
        + f"\n💵 Стоимость доставки: <b>{delivery_cost:.2f} сом</b>\n"
        f"💰 <b>Итого к оплате: {final_total:.2f} сом</b>\n\n"
        f"📦 <b>Ваши товары:</b>\n{products_text}\n\n"
        "Менеджер скоро свяжется с вами 📞"
    )

    await safe_edit(call, user_message, parse_mode="HTML")

    # --- Сброс скидки ---
    if discount_applied and str(user.id) in REFERRALS:
        REFERRALS[str(user.id)]["active_discount"] = False
        save_referrals()
        logging.info(f"🎁 Скидка пользователя {user.id} сброшена после использования при курьере.")

    # --- Сохраняем продажу ---
    sale_entry = {
        "order_id": order_id,
        "user_id": user.id,
        "username": user.username,
        "phone": phone,
        "total": final_total,
        "items": [],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    for item in cart:
        category = item.get("category")
        product_index = item.get("index", 0)
        qty = item.get("qty", 1)
        cost_price = 0
        if category in PRODUCTS and len(PRODUCTS[category]) > product_index:
            product_info = PRODUCTS[category][product_index]
            cost_price = product_info.get("cost", 0)

        sale_entry["items"].append({
            "category": category,
            "index": product_index,
            "name": item.get("name"),
            "price": item.get("price"),
            "cost_price": cost_price,
            "qty": qty
        })


    await state.clear()

@router.callback_query(F.data.startswith("confirm_order_"))
async def confirm_order_handler(call: types.CallbackQuery):
    try:
        order_id = call.data.replace("confirm_order_", "")
        order = next((o for o in ORDERS if str(o.get("id")) == order_id), None)

        if not order:
            await call.answer("❌ Заказ не найден.", show_alert=True)
            return

        # --- Меняем статус ---
        order["status"] = "confirmed"
        save_orders()

        # --- Добавляем продажу в лог ---
        sale_entry = {
            "order_id": order_id,
            "user_id": order.get("user_id"),
            "username": order.get("username"),
            "phone": order.get("phone"),
            "total": order.get("total"),
            "items": order.get("items", []),
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        SALES_LOG.append(sale_entry)
        save_sales_log()
        logging.info(f"💾 Продажа подтверждена и добавлена в лог: {order_id}")

        # --- Вычитаем товары из склада ---
        global PRODUCTS
        updated_items = []
        deleted_fully = []

        for item in order.get("items", []):
            category = item.get("category")
            index = item.get("index", 0)
            qty = item.get("qty", 1)

            if category not in PRODUCTS or index >= len(PRODUCTS[category]):
                logging.warning(f"⚠️ Товар не найден: {category} [{index}]")
                continue

            product = PRODUCTS[category][index]
            name = product.get("name", "Без названия")
            brand = product.get("brand", "")
            stock_key = "stock" if "stock" in product else "quantity" if "quantity" in product else None

            if stock_key:
                old_stock = product.get(stock_key, 0)
                new_stock = max(0, old_stock - qty)
                product[stock_key] = new_stock

                if new_stock == 0:
                    deleted_fully.append(f"{brand} {name} (закончился — удалён)")
                    PRODUCTS[category].pop(index)
                else:
                    updated_items.append(f"{brand} {name}: {old_stock} → {new_stock}")
            else:
                # Если нет поля stock — просто удаляем
                PRODUCTS[category].pop(index)
                deleted_fully.append(f"{brand} {name} (нет stock — удалён)")

        # --- Сохраняем изменения в товарах ---
        with open("products.json", "w", encoding="utf-8") as f:
            json.dump(PRODUCTS, f, ensure_ascii=False, indent=4)
        logging.info(f"📦 Остатки обновлены после подтверждения заказа {order_id}")

        # --- Уведомляем покупателя ---
        user_id = order.get("user_id")
        discount_percent = order.get("discount_percent", 0)

        kb_user = InlineKeyboardBuilder()
        kb_user.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data=MenuCallback(action="back_main").pack()))

        await call.bot.send_message(
            chat_id=user_id,
            text=(
                "✅ <b>Ваш заказ подтверждён!</b>\n\n"
                "Менеджер уже готовит товар к отправке 🚚\n"
                f"🎁 Ваша скидка на следующий заказ: <b>{discount_percent}%</b>\n\n"
                "Спасибо, что выбрали нас ❤️"
            ),
            parse_mode="HTML",
            reply_markup=kb_user.as_markup()
        )

        # --- Ответ админу ---
        result_text = ""
        if updated_items:
            result_text += "📦 Обновлены остатки:\n" + "\n".join(f"• {x}" for x in updated_items) + "\n\n"
        if deleted_fully:
            result_text += "❌ Удалено:\n" + "\n".join(f"• {x}" for x in deleted_fully)
        if not result_text:
            result_text = "⚠️ Не удалось обновить остатки (возможно, товары уже удалены)."

        await call.answer("✅ Продажа подтверждена!", show_alert=True)
        await call.message.reply(result_text, parse_mode="HTML")

    except Exception as e:
        logging.exception(f"Ошибка при подтверждении заказа: {e}")
        await call.answer("⚠️ Ошибка при подтверждении заказа.", show_alert=True)

@router.callback_query(MenuCallback.filter(F.action == "cancel_courier_order"))
async def cancel_courier_order(call: types.CallbackQuery, state: FSMContext):
    await call.answer("❌ Заказ отменён.")

    # Отправляем сообщение пользователю
    await safe_edit(
        call,
        "❌ <b>Ваш заказ отменён.</b>\n\n"
        "Если вы передумали — можете оформить новый заказ в любое время 🙂",
        parse_mode="HTML",
        reply_markup=main_menu()  # ← главное меню
    )

    # Очищаем состояние, чтобы бот не думал, что пользователь всё ещё вводит адрес
    await state.clear()

    logging.info(f"🚫 Пользователь {call.from_user.id} отменил заказ с личным курьером.")


@router.callback_query(CheckoutStates.waiting_courier_action, MenuCallback.filter(F.action == "cancel_discount_courier"))
async def cancel_discount_courier_handler(call: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()

    # Извлекаем необходимые данные из состояния
    original_total = float(data.get("original_total", data.get("checkout_total_price", 0)))
    discount_applied = data.get("discount_applied", False)
    discount_percent = float(data.get("discount_percent", 0))
    delivery_cost = 350

    # --- Пересчёт суммы без скидки ---
    if discount_applied and discount_percent > 0:
        discount_amount = round(original_total * (discount_percent / 100), 2)
        final_total = round(original_total - discount_amount + delivery_cost, 2)
    else:
        discount_amount = 0
        final_total = original_total + delivery_cost

    # Обновляем данные состояния — скидка отменена
    await state.update_data({
        "discount_applied": False,
        "discount_amount": 0,
        "checkout_total_price": final_total
    })

    # --- Клавиатура выбора ---
    kb = InlineKeyboardBuilder()

    if discount_percent > 0:
        kb.row(InlineKeyboardButton(
            text=f"🎁 Применить скидку ({discount_percent}%)",
            callback_data=MenuCallback(action="apply_discount_courier").pack()
        ))

    kb.row(InlineKeyboardButton(
        text="✅ Подтвердить заказ (без скидки)",
        callback_data=MenuCallback(action="finish_courier_order").pack()
    ))

    # --- Отправка обновлённого сообщения ---
    await safe_edit(
        call,
        f"❌ <b>Скидка отменена.</b>\n\n"
        f"💰 Сумма заказа возвращена: <b>{original_total:.2f} сом</b>\n"
        f"🚚 Доставка: <b>{delivery_cost} сом</b>\n\n"
        f"Итого к оплате: <b>{final_total:.2f} сом</b>\n\n"
        "Теперь вы можете снова применить скидку или подтвердить заказ 👇",
        parse_mode="HTML",
        reply_markup=kb.as_markup()
    )

@router.callback_query(CheckoutStates.waiting_payment, MenuCallback.filter(F.action == "user_paid"))
async def user_paid_handler(call: types.CallbackQuery, state: FSMContext):
    await call.answer("⏳ Отправляем заказ менеджеру...")

    data = await state.get_data()
    user = call.from_user
    total = data.get("checkout_total_price", 0)
    address = data.get("address", "—")
    delivery = data.get("delivery_method", "Без доставки")
    cart = data.get("checkout_cart", [])
    phone = data.get("phone") if "phone" in data else "Не указан"

    order_id = str(int(datetime.now().timestamp()))
    order = {
        "id": order_id,
        "user_id": user.id,
        "username": user.username,
        "phone": phone,
        "total": total,
        "address": address,
        "delivery": delivery,
        "items": cart,
        "status": "waiting",  # ← только статус ожидания
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    ORDERS.append(order)
    save_orders()

    # ⚠️❌ Убираем вычитание stock — теперь это делает админ при подтверждении заказа
    # --- НИЧЕГО НЕ МЕНЯЕМ В PRODUCTS здесь ---

    # --- Сохраняем продажу (как запись, но без изменения остатков) ---
    sale_entry = {
        "order_id": str(order_id),
        "user_id": user.id,
        "username": user.username,
        "phone": phone,
        "total": total,
        "items": [],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    for item in cart:
        category = item.get("category")
        product_index = item.get("index")

        # Найдём товар для получения себестоимости
        actual_product = None
        if category in PRODUCTS:
            category_products = PRODUCTS.get(category, [])
            if isinstance(category_products, list) and len(category_products) > product_index:
                actual_product = category_products[product_index]

        cost_price = 0
        if actual_product and isinstance(actual_product, dict):
            cost_price = actual_product.get("cost", 0)

        sale_entry["items"].append({
            "category": category,
            "index": product_index,
            "name": item.get("name"),
            "price": item.get("price"),
            "cost_price": cost_price,
            "qty": item.get("qty", 1)
        })

    SALES_LOG.append(sale_entry)
    save_sales_log()
    logging.info(f"💾 Продажа записана (без вычета stock): {sale_entry['created_at']} | {total} сом")

    # --- Сообщаем пользователю ---
    await safe_edit(
        call,
        "✅ <b>Ваш заказ отправлен на проверку!</b>\n\n"
        "Менеджер проверит оплату вручную и подтвердит заказ.\n"
        "📦 После подтверждения вы получите уведомление.\n\n"
        "🕐 График работы: 12:00 - 1:00.",
        parse_mode="HTML"
    )

    # --- Кнопки для администратора ---
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_order_{order_id}"),
        InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancel_order_{order_id}")
    )
    await state.clear()

    # --- рассчитываем скидку пользователя ---
    user_id = str(user.id)
    discount_percent = get_user_discount(user_id)
    discount_text = f"{discount_percent}%" if discount_percent > 0 else "нет"    # --- формируем сообщение админу ---

    # --- Формируем текст списка товаров полностью ---
    # --- Формируем текст списка товаров полностью (с обновлением из PRODUCTS.json) ---
    product_lines = []
    for i in cart:
        category = i.get("category", "Без категории")
        product_index = i.get("index", 0)
        name = i.get("name", "Без названия")
        qty = i.get("qty", 1)
        price = i.get("price", 0)

        # 🔍 Пытаемся достать бренд, ёмкость и силу из PRODUCTS.json
        brand = i.get("brand", "")
        capacity = i.get("capacity", "")
        strength = i.get("strength", "")

        if category in PRODUCTS and len(PRODUCTS[category]) > product_index:
            product_info = PRODUCTS[category][product_index]
            brand = product_info.get("brand", brand)
            capacity = product_info.get("capacity", capacity)
            strength = product_info.get("strength", strength)

        # 💨 Форматируем название товара
        if category.lower() == "одноразки":
            display_name = f"{brand} {capacity} — {name}" if brand or capacity else name
        elif category.lower() == "снюс":
            display_name = f"{brand} {name} {strength}".strip()
        else:
            display_name = f"{brand} {name}".strip()

        product_line = f"• [{category}] {display_name} × {qty} шт ({price} сом/шт)"
        product_lines.append(product_line)

    # Соединяем всё в текст
    products_text = "\n".join(product_lines)

    # Соединяем всё в текст
    products_text = "\n".join(product_lines)

    text = (
            f"🧾 <b>Новый заказ ожидает проверки!</b>\n\n"
            f"👤 @{user.username or 'Без ника'}\n"
            f"🆔 ID: <code>{user.id}</code>\n"
            f"📞 Телефон: {phone or 'Не указан'}\n"
            f"💰 Сумма: {total} сом\n"
            f"🎁 Скидка клиента: <b>{discount_text}</b>\n"  # ✅ добавили скидку
            f"🚚 {delivery}\n"
            f"📍 {address}\n\n"
            f"📦 <b>Товары:</b>\n{products_text}"
    )

    # Отправляем сообщение всем администраторам
    for admin_id in ADMIN_IDS:
        try:
            await call.bot.send_message(admin_id, text, parse_mode="HTML", reply_markup=kb.as_markup())
        except Exception as e:
            print(f"⚠️ Не удалось отправить заказ админу {admin_id}: {e}")

        # --- Сброс скидки после оплаты ---
        user_id = str(user.id)
        if user_id in REFERRALS:
            if "discount_used" not in REFERRALS[user_id]:
                REFERRALS[user_id]["discount_used"] = True  # для возможного учёта в будущем
            # просто не меняем invited, но скидка теперь 0
            logging.info(f"🎁 Скидка пользователя {user_id} сброшена после покупки.")
            save_referrals()

    await state.clear()

# --- ХЕНДЛЕР: ПРИМЕНЕНИЕ СКИДКИ ---
@router.callback_query(MenuCallback.filter(F.action == "apply_discount"))
async def apply_discount_handler(call: types.CallbackQuery, state: FSMContext):
    user_id = str(call.from_user.id)
    data = await state.get_data()

    # 🛑 ФИКС 1: Блокируем повторное применение, если скидка уже активна.
    if data.get("discount_applied"):
        await call.answer("⚠️ Скидка уже была применена к этому заказу. Нажмите 'Отменить скидку', чтобы сбросить.",
                          show_alert=True)
        return

    # 🛑 ФИКС 2: Проверяем наличие оригинальной суммы. Если ее нет, это критическая ошибка в flow.
    if "original_total" not in data:
        await call.answer("⚠️ Ошибка: Исходная сумма заказа не определена. Начните оформление заново.", show_alert=True)
        return

    # Теперь мы гарантированно получаем нетронутую сумму 1150.00
    original_total = float(data.get("original_total"))
    delivery_cost = float(data.get("delivery_cost", 350))  # Используем 350 по умолчанию
    discount_percent = get_user_discount(user_id)  # Сейчас вернет 2

    # --- Проверки ---
    if original_total <= 0:
        await call.answer("⚠️ Сумма заказа не определена. Начните заново.", show_alert=True)
        return

    if original_total > 10000:
        await call.answer("⚠️ Скидка не действует на заказы свыше 10000 сом.", show_alert=True)
        return

    if discount_percent <= 0:
        await call.answer("😕 У вас пока нет приглашённых, скидка недоступна.", show_alert=True)
        return

    # --- Расчёт (ВСЕГДА базируется на original_total: 1150.00) ---
    # 1. Вычисляем чистую стоимость товаров (полная_сумма - доставка).
    total_goods = original_total - delivery_cost  # 1150 - 350 = 800.00
    if total_goods < 0:
        # Защита, если total_goods оказался отрицательным, что означает ошибку в исходном расчете.
        total_goods = original_total
        logging.warning(f"⚠️ total_goods < 0. original_total: {original_total}, delivery_cost: {delivery_cost}")

    # 2. Скидка применяется только к стоимости товаров.
    discount_amount = round(total_goods * (discount_percent / 100), 2)  # 800 * 0.02 = 16.00

    # 3. Новая общая сумма = (Исходная полная сумма) - (Сумма скидки)
    discounted_total = round(original_total - discount_amount, 2)  # 1150 - 16.00 = 1134.00

    # --- Обновляем данные состояния ---
    await state.update_data({
        "checkout_total_price": discounted_total,  # Обновляем сумму для оплаты (1134.00)
        "discount_applied": True,  # Устанавливаем флаг, что скидка применена
        "discount_percent": discount_percent,
        "discount_amount": discount_amount,
        "total_goods_base": total_goods  # Добавляем для отладки
    })

    # --- Формируем текст ---
    text = (
        f"💳 <b>Оплата заказа со скидкой</b>\n\n"
        f"💰 Исходная сумма: <b>{original_total} сом</b>\n"
        f"🎁 Применена скидка: <b>{discount_percent}%</b>\n"
        f"💰 Сумма скидки: <b>{discount_amount} сом</b>\n"
        f"📦 <b>ИТОГ К ОПЛАТЕ: <b>{discounted_total} сом</b></b>\n\n"
        f"Теперь вы можете отменить скидку или оплатить заказ 👇"
    )

    # --- Кнопки ---
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="❌ Отменить скидку", callback_data=MenuCallback(action="cancel_discount").pack()),
        InlineKeyboardButton(text="✅ Я оплатил", callback_data=MenuCallback(action="user_paid").pack())
    )
    # kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=MenuCallback(action="back_main").pack()))
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=MenuCallback(action="back_to_payment_method").pack()))

    await safe_edit(call, text, parse_mode="HTML", reply_markup=kb.as_markup())
    await call.answer(f"✅ Скидка {discount_percent}% применена!")


# --- ХЕНДЛЕР: Отмена скидки пользователем (ОБНОВЛЁН) ---
@router.callback_query(MenuCallback.filter(F.action == "cancel_discount"))
async def cancel_discount_handler(call: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()

    # КЛЮЧЕВОЙ МОМЕНТ: Восстанавливаем оригинальную сумму из 'original_total'.
    original_total = float(data.get("original_total", 0))

    if original_total == 0:
        await call.answer("⚠️ Ошибка: Не удалось получить исходную сумму заказа. Перезагрузите меню.", show_alert=True)
        return

    # Сброс скидки
    await state.update_data({
        "checkout_total_price": original_total,  # Восстанавливаем 1150.00
        "discount_applied": False,
        "discount_percent": 0,
        "discount_amount": 0
    })

    text = (
        f"💳 <b>Оплата заказа без скидки</b>\n\n"
        f"💰 Сумма к оплате: <b>{original_total} сом</b>\n\n"
        "Вы можете снова применить скидку или оплатить заказ 👇"
    )

    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="🎁 Применить скидку", callback_data=MenuCallback(action="apply_discount").pack()),
        InlineKeyboardButton(text="✅ Я оплатил", callback_data=MenuCallback(action="user_paid").pack())
    )
    # kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=MenuCallback(action="back_main").pack()))
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=MenuCallback(action="back_to_payment_method").pack()))

    await safe_edit(call, text, parse_mode="HTML", reply_markup=kb.as_markup())
    await call.answer("❌ Скидка отменена.")


# --- ХЕНДЛЕР ДЛЯ АДМИНА: ПОДТВЕРЖДЕНИЕ ЗАКАЗА ---

@router.callback_query(MenuCallback.filter(F.action == "back_to_payment_method"))
async def back_to_payment_method_handler(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()

    # Достаём данные
    delivery_method = (data.get("delivery_method") or "").lower()
    original_total = data.get("original_total") or data.get("checkout_total_price")
    discount_percent = data.get("discount_percent", 0) or get_user_discount(str(call.from_user.id))

    # Если по какой-то причине нет суммы — сбрасываем заказ
    if not original_total:
        await safe_edit(
            call,
            "⚠️ Ошибка оформления: сумма заказа потеряна.\n\n"
            "Пожалуйста, начните оформление заново.",
            parse_mode="HTML",
        )
        await state.clear()
        return

    # =====================================================
    # 🟦 1. ВОЗВРАТ ДЛЯ ЛИЧНОГО КУРЬЕРА (ОПЛАТА ПРИ ПОЛУЧЕНИИ)
    # =====================================================
    if "курьер" in delivery_method or delivery_method.startswith("личн"):
        kb = InlineKeyboardBuilder()

        # Кнопка скидки (если доступна и еще не применена)
        if discount_percent > 0 and not data.get("discount_applied"):
            kb.row(
                InlineKeyboardButton(
                    text=f"🎁 Применить скидку ({discount_percent}%)",
                    callback_data=MenuCallback(action="apply_discount_courier").pack()
                )
            )

        # Кнопки подтверждения и отмены
        kb.row(
            InlineKeyboardButton(
                text="✅ Подтвердить заказ",
                callback_data=MenuCallback(action="finish_courier_order").pack()
            ),
            InlineKeyboardButton(
                text="❌ Отменить заказ",
                callback_data=MenuCallback(action="cancel_courier_order").pack()
            )
        )

        text = (
            f"🚶 <b>Вы выбрали доставку личным курьером.</b>\n\n"
            f"💰 Сумма к оплате: <b>{float(original_total):.2f} сом</b>\n"
            f"🎁 Ваша скидка: <b>{discount_percent}%</b>\n\n"
            f"Курьер привезёт заказ и вы сможете оплатить наличными.\n"
            f"Выберите действие 👇"
        )

        await safe_edit(call, text, parse_mode="HTML", reply_markup=kb.as_markup())
        await state.set_state(CheckoutStates.waiting_courier_action)
        return

    # =====================================================
    # 🟩 2. ВОЗВРАТ ДЛЯ ПРЕДОПЛАТЫ (YANDEX, ОПЛАТА СРАЗУ)
    # =====================================================
    total = float(data.get("checkout_total_price", original_total))

    kb = InlineKeyboardBuilder()

    if discount_percent > 0 and not data.get("discount_applied"):
        kb.row(
            InlineKeyboardButton(
                text=f"🎁 Применить скидку ({discount_percent}%)",
                callback_data=MenuCallback(action="apply_discount").pack()
            )
        )

    kb.row(
        InlineKeyboardButton(
            text="✅ Я оплатил",
            callback_data=MenuCallback(action="user_paid").pack()
        ),
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=MenuCallback(action="back_main").pack()
        )
    )

    text = (
        f"💳 <b>Оплата заказа</b>\n\n"
        f"💰 Сумма к оплате: <b>{total:.2f} сом</b>\n\n"
        f"📸 Оплатите по QR-коду ниже,\n"
        f"после оплаты нажмите «Я оплатил»."
    )

    try:
        await safe_edit(
            call,
            text,
            parse_mode="HTML",
            reply_markup=kb.as_markup(),
            photo=FSInputFile("qr.jpg")
        )
    except:
        await safe_edit(
            call,
            text + "\n\n⚠️ Файл qr.jpg не найден.",
            parse_mode="HTML",
            reply_markup=kb.as_markup()
        )

    await state.set_state(CheckoutStates.waiting_payment)

@router.callback_query(F.data.startswith("confirm_order_"))
async def confirm_order_handler(call: types.CallbackQuery):
    try:
        order_id = call.data.replace("confirm_order_", "")
        order = next((o for o in ORDERS if str(o.get("id")) == order_id), None)

        if not order:
            await call.answer("❌ Заказ не найден.", show_alert=True)
            return

        # --- Обновляем статус заказа ---
        order["status"] = "confirmed"
        save_orders()

        user_id = str(order.get("user_id"))

        # --- Если у пользователя была скидка — помечаем, что она использована ---
        if order.get("discount_applied") and user_id in REFERRALS:
            REFERRALS[user_id]["discount_used"] = True
            REFERRALS[user_id]["active_discount"] = False
            logging.info(f"🎁 Скидка пользователя {user_id} сброшена после подтверждения заказа.")
            save_referrals()

        # --- Обновляем остатки товаров ---
        global PRODUCTS
        updated_items = []
        deleted_fully = []

        for item in order.get("items", []):
            category = item.get("category")
            index = item.get("index")
            qty = item.get("qty", 1)

            if index is None or not (category in PRODUCTS and 0 <= index < len(PRODUCTS[category])):
                logging.warning(f"⚠️ Товар не найден или индекс неверен: {category} [{index}]")
                continue

            product = PRODUCTS[category][index]
            name = product.get("name", "Без названия")
            brand = product.get("brand", "")
            stock_key = "stock" if "stock" in product else "quantity" if "quantity" in product else None

            if stock_key:
                old_stock = product.get(stock_key, 0)
                new_stock = max(0, old_stock - qty)
                product[stock_key] = new_stock

                if new_stock == 0:
                    deleted_fully.append(f"{brand} {name} (закончился — удалён)")
                    # Внимание: удаление элемента здесь СМЕЩАЕТ индексы для оставшихся товаров в цикле!
                    # Это может привести к пропускам товаров или ошибкам.
                    PRODUCTS[category].pop(index)
                else:
                    updated_items.append(f"{brand} {name}: {old_stock} → {new_stock}")
            else:
                PRODUCTS[category].pop(index)
                deleted_fully.append(f"{brand} {name} (нет stock — удалён полностью)")

        # --- Сохраняем обновлённый каталог ---
        with open("products.json", "w", encoding="utf-8") as f:
            json.dump(PRODUCTS, f, ensure_ascii=False, indent=4)

        logging.info(f"📦 Остатки обновлены после подтверждения заказа {order_id}")

        # --- Уведомляем покупателя ---
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data=MenuCallback(action="back_main").pack()))

        discount_percent = order.get("discount_percent", 0)

        await call.bot.send_message(
            chat_id=user_id,
            text=(
                "✅ <b>Ваш заказ подтверждён!</b>\n\n"
                "Наш менеджер уже готовит товар к отправке 🚚\n"
                f"🎁 Ваша скидка на следующий заказ: <b>{discount_percent}%</b>\n\n"
                "Спасибо, что выбрали нас ❤️"
            ),
            parse_mode="HTML",
            reply_markup=kb.as_markup()
        )
        logging.info(f"📩 Уведомление отправлено пользователю {user_id}")

        # --- Информация для админа ---
        result_text = ""
        if updated_items:
            result_text += "📦 Обновлены остатки:\n" + "\n".join(f"• {x}" for x in updated_items) + "\n\n"
        if deleted_fully:
            result_text += "❌ Удалено:\n" + "\n".join(f"• {x}" for x in deleted_fully)
        if not result_text:
            result_text = "⚠️ Не удалось обновить остатки (возможно, товары уже удалены)."

        await call.answer("✅ Заказ подтверждён!", show_alert=True)
        await call.message.reply(result_text, parse_mode="HTML")

    except Exception as e:
        logging.exception(f"Ошибка при подтверждении заказа: {e}")
        await call.answer("⚠️ Ошибка при подтверждении заказа.", show_alert=True)


# ... ваш остальной код (например, unhandled_callback, unhandled_message, main) должен идти здесь.
# --- ХЕНДЛЕР ДЛЯ АДМИНА: ОТМЕНА ЗАКАЗА ---

@router.callback_query(F.data.startswith("delete_items_"))
async def delete_items_handler(call: types.CallbackQuery):
    order_id = call.data.replace("delete_items_", "")

    try:
        with open("orders.json", "r", encoding="utf-8") as f:
            orders = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        await call.answer("❌ Не удалось найти файл заказов.", show_alert=True)
        return

    # Найдём заказ
    order = next((o for o in orders if str(o.get("id")) == str(order_id)), None)
    if not order:
        await call.answer("⚠️ Заказ не найден.", show_alert=True)
        return

    deleted_items = []
    for item in order.get("items", []):
        category = item.get("category")
        index = item.get("index")

        if category in PRODUCTS and len(PRODUCTS[category]) > index:
            product = PRODUCTS[category].pop(index)
            deleted_items.append(product.get("name", "Без названия"))

    # Сохраняем изменения
    with open("products.json", "w", encoding="utf-8") as f:
        json.dump(PRODUCTS, f, ensure_ascii=False, indent=4)

    if deleted_items:
        await call.answer(f"🗑️ Удалено: {', '.join(deleted_items)}", show_alert=True)
        await call.message.edit_text(
            f"✅ <b>Товары удалены из каталога:</b>\n" + "\n".join(deleted_items),
            parse_mode="HTML"
        )
    else:
        await call.answer("❌ Не удалось удалить товары.", show_alert=True)


@router.callback_query(F.data.startswith("cancel_order_"))
async def cancel_order_handler(call: types.CallbackQuery):
    order_id = call.data.replace("cancel_order_", "")
    order = next((o for o in ORDERS if o["id"] == order_id), None)
    if not order:
        await call.answer("❌ Заказ не найден.", show_alert=True)
        return

    order["status"] = "cancelled"
    save_orders()

    await call.answer("❌ Заказ отменён.", show_alert=True)
    await call.message.edit_text(f"❌ Заказ #{order_id} отменён менеджером.")
    await call.bot.send_message(
        order["user_id"],
        "❌ Ваш заказ был отменён менеджером. Если произошла ошибка — напишите @egogogl",
        parse_mode="HTML"
    )



# --- Отзывы ---
@router.callback_query(MenuCallback.filter(F.action == "reviews_menu"))
async def reviews_menu_handler(call: types.CallbackQuery):
    await call.answer()
    photo = FSInputFile("images/rewiwers.JPG")
    await safe_edit(
        call,
        (
            "📝 <b>Отзывы магазина</b>\n\n"
            "Поделитесь своим мнением о заказе — это помогает нам становиться лучше ❤️\n\n"
            "💰 За каждый оставленный отзыв вы получаете <b>+1%</b> к вашей персональной скидке!\n"
            "📊 Свой текущий процент скидки можно посмотреть в разделе <b>«Рефералы»</b> 👥"
        ),
        photo=photo,
        parse_mode="HTML",
        reply_markup=reviews_menu_kb()
    )


@router.callback_query(ReviewCallback.filter(F.action == "leave"))
async def leave_review_start(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    await safe_edit(call, "🌟 Выберите рейтинг:", reply_markup=rating_menu())
    await state.set_state(ReviewStates.waiting_rating)


@router.callback_query(ReviewStates.waiting_rating, ReviewCallback.filter(F.action == "rate"))
async def handle_rating_selection(call: types.CallbackQuery, state: FSMContext, callback_data: ReviewCallback):
    await call.answer()
    rating = callback_data.value
    await state.update_data(rating=rating)
    stars = '⭐' * rating

    await safe_edit(call,
                    f"✅ Ваш рейтинг: {stars}\n\nТеперь напишите свой отзыв:\n"
                    "❕Ваш ник увидят другие пользователи",
                    reply_markup=InlineKeyboardBuilder().row(
                        InlineKeyboardButton(text="⬅️ Отмена", callback_data=MenuCallback(action='back_main').pack())
                    ).as_markup()
                    )
    await state.set_state(ReviewStates.waiting_text)


@router.message(ReviewStates.waiting_text, F.text)
async def review_text_handler(message: types.Message, state: FSMContext):
    data = await state.get_data()
    rating = data.get("rating", 5)
    user_id = str(message.from_user.id)
    user_display = message.from_user.username or message.from_user.full_name or user_id

    # --- Проверка текста ---
    if not message.text.strip():
        await message.answer("⚠️ Текст отзыва не может быть пустым. Пожалуйста, напишите ваш отзыв.")
        return

    text_review = message.text.strip()
    now = datetime.now()
    review_date = (datetime.now() + timedelta(hours=6)).strftime("%d.%m.%Y %H:%M")

    # --- Проверка: оставлял ли отзыв за последние 7 дней ---
    recent_review = None
    for r in REVIEWS:
        if r["user"] == user_display:
            try:
                last_date = datetime.strptime(r["date"], "%d.%m.%Y %H:%M")
                if (now - last_date).days < 7:
                    recent_review = last_date
                    break
            except Exception:
                pass

    if recent_review:
        next_allowed = (recent_review + timedelta(days=7)).strftime("%d.%m.%Y %H:%M")
        await message.answer(
            f"⚠️ Вы уже оставляли отзыв недавно ({recent_review.strftime('%d.%m.%Y %H:%M')}).\n"
            f"🕓 Новый отзыв можно будет оставить после: <b>{next_allowed}</b>.",
            parse_mode="HTML",
            reply_markup=main_menu()
        )
        await state.clear()
        return

    # --- Добавляем отзыв ---
    REVIEWS.append({
        "user": user_display,
        "rating": rating,
        "text": text_review,
        "date": review_date
    })

    # --- Сортировка по дате (новые первыми) ---
    REVIEWS.sort(
        key=lambda x: datetime.strptime(
            x.get("date", "01.01.2000 00:00"), "%d.%m.%Y %H:%M"
        ),
        reverse=True
    )

    await save_reviews_async()

    # --- Скидка за отзыв ---
    if user_id not in REFERRALS:
        REFERRALS[user_id] = {"referrer": None, "invited": [], "bonus_discount": 1.0}
    else:
        current_bonus = REFERRALS[user_id].get("bonus_discount", 0)
        if current_bonus == 0:
            REFERRALS[user_id]["bonus_discount"] = 1.0
            logging.info(f"🎁 Пользователю {user_id} добавлена скидка 1% за отзыв.")
        else:
            logging.info(f"⚙️ Пользователь {user_id} уже имеет бонус, новый не добавлен.")

    save_referrals()

    # --- Ответ пользователю ---
    user_name = message.from_user.first_name or "друг"
    bonus_now = REFERRALS[user_id].get("bonus_discount", 0)
    await message.answer(
        f"🎉 Спасибо за отзыв, {user_name}! 🤩\n"
        f"Ваш отзыв ({'⭐' * rating}) сохранён {review_date} ❤️\n\n"
        f"🎁 За отзыв вы получили <b>+1%</b> скидки!\n"
        f"Теперь ваша персональная скидка: <b>{bonus_now}%</b> 🛍️",
        parse_mode="HTML",
        reply_markup=main_menu()
    )

    await state.clear()

import math

@router.callback_query(ReviewCallback.filter(F.action == "view"))
async def view_reviews_handler(call: types.CallbackQuery):
    await call.answer()

    if not REVIEWS:
        await safe_edit(call, "Отзывы еще не оставлены.", reply_markup=reviews_menu_kb())
        return

    # --- Параметры постраничного вывода ---
    page = 1
    reviews_per_page = 5
    total_reviews = len(REVIEWS)
    total_pages = math.ceil(total_reviews / reviews_per_page)

    # --- Подсчёт статистики ---
    total_rating = sum(int(r['rating']) for r in REVIEWS)
    avg_rating = total_rating / total_reviews if total_reviews > 0 else 0
    stars_avg = '⭐' * round(avg_rating)

    rating_counts = {i: 0 for i in range(1, 6)}
    for r in REVIEWS:
        rating_counts[int(r.get('rating', 5))] += 1

    rating_stats = []
    for rating in range(5, 0, -1):
        count = rating_counts[rating]
        percent = (count / total_reviews) * 100 if total_reviews > 0 else 0
        stars = '⭐' * rating
        rating_stats.append(f"{stars}: {count} ({percent:.1f}%)")

    # --- Формируем отзывы для первой страницы ---
    start = (page - 1) * reviews_per_page
    end = start + reviews_per_page
    reviews_display = []
    # --- Сортировка отзывов по дате (новые — первыми) ---
    sorted_reviews = sorted(
        REVIEWS,
        key=lambda x: datetime.strptime(x.get("date", "01.01.1970 00:00"), "%d.%m.%Y %H:%M"),
        reverse=True
    )

    # --- Постраничный вывод (по 5 отзывов на страницу) ---
    page_size = 5
    total_pages = (len(sorted_reviews) + page_size - 1) // page_size
    current_page = data.get("review_page", 1) if "data" in locals() else 1

    # Проверка диапазона
    start = (current_page - 1) * page_size
    end = start + page_size
    page_reviews = sorted_reviews[start:end]
    reviews_display = []
    for r in page_reviews:
        user_display = r.get("user", "Неизвестный")
        rating_stars = "⭐" * int(r.get("rating", 5))
        text = r.get("text", "")
        date = r.get("date", "Не указано")

        reviews_display.append(
            f"<b>{user_display}</b>\n"
            f"{rating_stars}\n"
            f"<i>{date}</i>\n"
            f"{text}\n"
        )

    # --- Формируем текст для показа ---
    text = (
        f"📊 <b>Отзывы ({len(sorted_reviews)} шт.)</b>\n"
        f"📅 Страница {current_page}/{total_pages}\n"
        f"{'-' * 25}\n\n"
        f"{'\n\n'.join(reviews_display)}"
    )

    # --- Кнопки навигации ---
    kb = InlineKeyboardBuilder()
    if current_page > 1:
        kb.add(InlineKeyboardButton(
            text="⏪ Назад", callback_data=f"reviews_page_{current_page - 1}"
        ))
    if current_page < total_pages:
        kb.add(InlineKeyboardButton(
            text="⏩ Далее", callback_data=f"reviews_page_{current_page + 1}"
        ))
    kb.row(InlineKeyboardButton(text="🏠 Главное меню", callback_data=MenuCallback(action="back_main").pack()))

    await safe_edit(call, text, parse_mode="HTML", reply_markup=kb.as_markup())


# --- Хендлер для перелистывания страниц ---
@router.callback_query(F.data.startswith("reviews_page_"))
async def paginate_reviews_handler(call: types.CallbackQuery):
    await call.answer()

    page = int(call.data.replace("reviews_page_", ""))
    page_size = 5

    sorted_reviews = sorted(
        REVIEWS,
        key=lambda x: datetime.strptime(x.get("date", "01.01.1970 00:00"), "%d.%m.%Y %H:%M"),
        reverse=True
    )

    total_pages = (len(sorted_reviews) + page_size - 1) // page_size
    start = (page - 1) * page_size
    end = start + page_size
    page_reviews = sorted_reviews[start:end]

    reviews_display = []
    for r in page_reviews:
        user_display = r.get("user", "Неизвестный")
        rating_stars = "⭐" * int(r.get("rating", 5))
        text = r.get("text", "")
        date = r.get("date", "Не указано")
        reviews_display.append(f"<b>{user_display}</b> ({rating_stars}) — <i>{date}</i>\n{text}")

    text = (
        f"📊 <b>Отзывы ({len(sorted_reviews)} шт.)</b>\n"
        f"📅 Страница {page}/{total_pages}\n"
        f"{'-'*25}\n\n"
        f"{'\n\n'.join(reviews_display)}"
    )

    kb = InlineKeyboardBuilder()
    if page > 1:
        kb.add(InlineKeyboardButton(text="⏪ Назад", callback_data=f"reviews_page_{page - 1}"))
    if page < total_pages:
        kb.add(InlineKeyboardButton(text="⏩ Далее", callback_data=f"reviews_page_{page + 1}"))
    kb.row(InlineKeyboardButton(text="🏠 Главное меню", callback_data=MenuCallback(action="back_main").pack()))

    await safe_edit(call, text, parse_mode="HTML", reply_markup=kb.as_markup())


@router.callback_query(ReviewCallback.filter(F.action == "filter_reviews_menu"))
async def filter_reviews_menu_handler(call: types.CallbackQuery):
    await call.answer()
    await safe_edit(call, "🔎 Выберите рейтинг для фильтрации:", reply_markup=reviews_filter_kb())


@router.callback_query(ReviewCallback.filter(F.action == "filter"))
async def filter_reviews_by_rating_handler(call: types.CallbackQuery, callback_data: ReviewCallback):
    await call.answer()
    target_rating = callback_data.value

    filtered_reviews = [r for r in REVIEWS if int(r.get('rating', 0)) == target_rating]
    stars = '⭐' * target_rating

    if not filtered_reviews:
        text = f"❌ Нет отзывов с рейтингом {stars}."
    else:
        reviews_display = []
        for r in reversed(filtered_reviews):
            user_display = r['user']
            reviews_display.append(f"{user_display}:\n{r['text']}")

        text = (
            f"📄 Отзывы с рейтингом {stars} ({len(filtered_reviews)} шт.):\n"
            f"{'-' * 20}\n"
            f"{'\n\n'.join(reviews_display)}"
        )

    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Назад к фильтрам",
                                callback_data=ReviewCallback(action='filter_reviews_menu').pack()))
    kb.row(InlineKeyboardButton(text="📝 Меню отзывов", callback_data=MenuCallback(action='reviews_menu').pack()))

    await safe_edit(call, text, parse_mode="HTML", reply_markup=kb.as_markup())


# --- Админ панель ---
@router.callback_query(MenuCallback.filter(F.action == "admin_menu"))
async def admin_menu_handler(call: types.CallbackQuery, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()
    await safe_edit(call, "🔑 Панель Администратора\nВыберите действие:", reply_markup=admin_menu_kb())


# --- НОВЫЕ ХЕНДЛЕРЫ СТАТИСТИКИ ---

# Клавиатура для статистики



# Хендлер для меню статистики

# --- ХЕНДЛЕР: ПОКАЗ СТАТИСТИКИ ---
@router.callback_query(lambda call: call.data == "menu:admin_stats")
async def admin_open_stats_menu(call: types.CallbackQuery, state: FSMContext):
    """
    Обрабатывает callback "menu:admin_stats", открывая меню выбора периода.
    """
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    logging.info(f"🔹 Открытие меню статистики: {call.data}")

    text = "📊 Выберите период, за который вы хотите посмотреть статистику продаж:"

    await safe_edit(
        call,
        text,
        reply_markup=admin_stats_kb()
    )


# --- ХЕНДЛЕР: ПОКАЗ СТАТИСТИКИ ЗА ПЕРИОД (ОБНОВЛЕН) ---
@router.callback_query(StatsCallback.filter())
async def admin_show_stats_handler(call: types.CallbackQuery, callback_data: StatsCallback, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    logging.info(f"🔹 Получен callback: {call.data}")

    period = callback_data.period
    now = datetime.now()

    # 1. Определение периода
    if period == "day":
        start_time = now - timedelta(days=1)
        period_name = "24 часа"
    elif period == "week":
        start_time = now - timedelta(weeks=1)
        period_name = "7 дней (Неделя)"
    else:
        start_time = now - timedelta(days=30)
        period_name = "30 дней (Месяц)"

    # 2. Загрузка и фильтрация продаж
    try:
        with open("sales_log.json", "r", encoding="utf-8") as f:
            sales_log = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        sales_log = []

    filtered_sales = []
    for sale in sales_log:
        try:
            # поддержка обоих форматов (created_at и timestamp)
            date_str = sale.get("created_at") or sale.get("timestamp")
            if not date_str:
                continue
            created_at = datetime.fromisoformat(date_str.replace("T", " ").split(".")[0])
            if created_at > start_time:
                filtered_sales.append(sale)
        except Exception as e:
            logging.warning(f"⛔ Ошибка при разборе даты: {e} | {sale}")

    # 3. Если продаж нет
    if not filtered_sales:
        await safe_edit(
            call,
            f"📊 Статистика за {period_name}\n\n🤷‍♂️ Продаж за этот период нет.",
            reply_markup=admin_stats_kb()
        )
        return

    # 4. Подсчёт общей суммы, прибыли и количества
    total_sales = len(filtered_sales)
    total_revenue = sum(s.get("total", s.get("sale_price", 0)) for s in filtered_sales)

    total_profit = 0
    for sale in filtered_sales:
        if "profit" in sale:
            total_profit += sale.get("profit", 0)
        elif "items" in sale and isinstance(sale["items"], list):
            for item in sale["items"]:
                if isinstance(item, dict):
                    qty = item.get("qty", 1)
                    price = item.get("price", 0)
                    cost = item.get("cost_price", 0)
                    total_profit += (price - cost) * qty
                else:
                    logging.warning(f"⚠️ Пропущен некорректный item: {item}")

    # 5. РАСЧЕТ СТАТИСТИЧЕСКИХ МЕТРИК (AOV и Ср. Прибыль)
    total_revenue = round(total_revenue)
    total_profit = round(total_profit)

    if total_sales > 0:
        avg_revenue_per_order = round(total_revenue / total_sales)
        avg_profit_per_order = round(total_profit / total_sales)
    else:
        avg_revenue_per_order = 0
        avg_profit_per_order = 0

    # 6. Топ товаров
    product_sales = {}
    for sale in filtered_sales:
        if "items" in sale and isinstance(sale["items"], list):
            for item in sale["items"]:
                if isinstance(item, dict):
                    name = item.get("name", "Без названия")
                    qty = item.get("qty", 1)
                    product_sales[name] = product_sales.get(name, 0) + qty
                else:
                    logging.warning(f"⚠️ Пропущен некорректный item в products: {item}")

    top_products = sorted(product_sales.items(), key=lambda x: x[1], reverse=True)[:5]
    top_products_text = "\n".join(f"• {n} — {q} шт." for n, q in top_products) or "Нет данных"

    # 7. Формирование текста
    text = (
        f"📊 <b>Статистика за {period_name}</b>\n\n"
        f"💰 Общая выручка: <b>{total_revenue:,} сом</b>\n"
        f"✅ Чистая прибыль: <b>{total_profit:,} сом</b>\n"
        f"📦 Кол-во заказов: <b>{total_sales}</b>\n\n"
        f"💸 **Средний чек (AOV):** <b>{avg_revenue_per_order:,} сом</b>\n"
        f"📈 **Ср. прибыль с заказа:** <b>{avg_profit_per_order:,} сом</b>\n\n"
        f"🔥 <b>Топ 5 товаров:</b>\n{top_products_text}"
    )

    await safe_edit(call, text, parse_mode="HTML", reply_markup=admin_stats_kb())


# ----------------------------------------------------------


# --- ХЕНДЛЕР: РАССЫЛКА ---
# --- ХЕНДЛЕР ДЛЯ ОТКРЫТИЯ МЕНЮ РАССЫЛКИ ---
# --- РАССЫЛКА ДЛЯ АДМИНА ---

# Открываем меню рассылки
@router.callback_query(MenuCallback.filter(F.action == "admin_broadcast_start"))
async def admin_broadcast_start(call: types.CallbackQuery, state: FSMContext):
    if not await check_admin_auth(state, call):
        return

    await call.answer()

    # Сообщение админу с инструкцией
    await safe_edit(
        call,
        "📢 Введите текст рассылки, который будет отправлен всем пользователям.\n\n"
        "_Вы можете использовать Markdown._",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardBuilder()
            .row(
                InlineKeyboardButton(
                    text="⬅️ Назад",
                    callback_data=MenuCallback(action="admin_menu").pack()
                )
            )
            .as_markup()
    )

    # Устанавливаем состояние FSM
    await state.set_state(AdminStates.waiting_broadcast_message)
    print("📩 FSM set to:", await state.get_state())  # отладка — покажет, что состояние установлено


# Хендлер, принимающий текст рассылки
@router.message(AdminStates.waiting_broadcast_message, F.text)
async def admin_broadcast_send(message: types.Message, state: FSMContext):
    print("✅ Broadcast handler triggered!")  # отладка — показывает, что хендлер сработал

    text = message.text.strip()
    if not text:
        await message.answer("⚠️ Текст не может быть пустым.")
        return

    # Проверяем, есть ли пользователи
    if not USERS:
        await message.answer("⚠️ Нет пользователей для рассылки.")
        await state.clear()
        return

    await message.answer("🚀 Рассылка началась, пожалуйста подождите...")

    success = 0
    failed = 0

    # Отправляем каждому пользователю
    for uid, username in USERS.items() if isinstance(USERS, dict) else [(u, None) for u in USERS]:
        try:
            await bot.send_message(chat_id=uid, text=text, parse_mode="Markdown")
            success += 1
            await asyncio.sleep(0.05)  # небольшая задержка, чтобы не словить flood limit
        except Exception as e:
            failed += 1
            logging.warning(f"⚠️ Ошибка при рассылке пользователю {uid}: {e}")

    await message.answer(
        f"📢 Рассылка завершена!\n✅ Успешно: {success}\n❌ Ошибки: {failed}",
        reply_markup=admin_menu_kb()
    )

    await state.clear()


# --- Добавление товара (ПОЛНОСТЬЮ ИСПРАВЛЕННЫЙ FSM) ---
@router.callback_query(MenuCallback.filter(F.action == "admin_add_product_start"))
async def admin_add_product_start_handler(call: types.CallbackQuery, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    kb = InlineKeyboardBuilder()
    for cat in PRODUCTS.keys():
        normalized_id = get_normalized_cat_id(cat)
        kb.button(text=cat, callback_data=CategoryCallback(action='admin_add', category_id=normalized_id).pack())
    kb.row(InlineKeyboardButton(text="➕ Новая категория",
                                callback_data=CategoryCallback(action='admin_add', category_id='other').pack()))
    kb.row(InlineKeyboardButton(text="⬅️ Отмена", callback_data=MenuCallback(action='admin_menu').pack()))
    kb.adjust(2)

    await safe_edit(call,
                    "➕ Добавление товара\nВыберите существующую категорию или создайте новую:",
                    reply_markup=kb.as_markup()
                    )
    await state.set_state(AdminStates.waiting_new_category)


@router.callback_query(AdminStates.waiting_new_category, CategoryCallback.filter(F.action == "admin_add"))
async def admin_add_category_handler(call: types.CallbackQuery, state: FSMContext, callback_data: CategoryCallback):
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    normalized_id = callback_data.category_id

    # Создание новой категории
    if normalized_id == "other":
        await safe_edit(call,
                        "📝 Введите название новой категории:",
                        reply_markup=InlineKeyboardBuilder().row(
                            InlineKeyboardButton(text="⬅️ Отмена",
                                                 callback_data=MenuCallback(action='admin_menu').pack())
                        ).as_markup()
                        )
        await state.set_state(AdminStates.waiting_new_category)
        await state.update_data(new_category=True)
        return

    # Работа с существующей категорией
    category = get_original_cat_name(normalized_id)
    if not category:
        await call.answer("Ошибка: не удалось найти категорию.", show_alert=True)
        return

    await state.update_data(category=category)
    await call.message.answer(f"📝 Введите название нового товара в категории «{category}»:")
    await state.set_state(AdminStates.waiting_new_name)


@router.message(AdminStates.waiting_new_name, F.text)
async def admin_new_name_input(message: types.Message, state: FSMContext):
    if not await check_admin_auth(state, message):
        return

    product_name = message.text.strip()
    if not product_name:
        await message.answer("⚠️ Название не может быть пустым. Введите ещё раз.")
        return

    data = await state.get_data()
    category = data.get("category")

    await state.update_data(name=product_name)

    # Ветвление по категории
    if category == "Снюс":
        await message.answer(
            f"✅ Название: {product_name}\n\nВведите мощность (например: 5%):"
        )
        await state.set_state(AdminStates.waiting_new_strength)

    elif category == "Одноразки":
        await message.answer(
            f"✅ Вкус: {product_name}\n\n🎯 Выберите бренд:",
            reply_markup=admin_disposable_brands_kb()
        )
        await state.set_state(AdminStates.waiting_new_brand)

    else:
        await message.answer(
            f"✅ Название: {product_name}\n\n💰 Введите цену (например: 950):"
        )
        await state.set_state(AdminStates.waiting_new_price)


@router.message(AdminStates.waiting_new_strength, F.text)
async def admin_new_strength_input(message: types.Message, state: FSMContext):
    if not await check_admin_auth(state, message):
        return

    strength = message.text.strip()
    if not strength:
        await message.answer("⚠️ Мощность не может быть пустой.")
        return

    await state.update_data(strength=strength)
    data = await state.get_data()
    product_name = data.get("name")

    await message.answer(
        f"✅ Название: {product_name}\n✅ Мощность: {strength}\n\n🎯 Теперь выберите бренд:",
        reply_markup=admin_snus_brands_kb()
    )
    await state.set_state(AdminStates.waiting_new_brand)


@router.callback_query(AdminStates.waiting_new_brand, SnusBrandCallback.filter())
async def admin_snus_brand_selected(call: types.CallbackQuery, state: FSMContext, callback_data: SnusBrandCallback):
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    brand = callback_data.brand
    await state.update_data(brand=brand)
    data = await state.get_data()
    name = data.get("name")
    strength = data.get("strength")

    await safe_edit(call,
                    f"✅ Название: {name}\n✅ Мощность: {strength}\n✅ Бренд: {brand}\n\n💰 Теперь введите цену:",
                    reply_markup=InlineKeyboardBuilder().row(
                        InlineKeyboardButton(text="⬅️ Отмена", callback_data=MenuCallback(action='admin_menu').pack())
                    ).as_markup()
                    )
    await state.set_state(AdminStates.waiting_new_price)


@router.callback_query(AdminStates.waiting_new_brand, DisposableBrandCallback.filter())
async def admin_disposable_brand_selected(call: types.CallbackQuery, state: FSMContext, callback_data: DisposableBrandCallback):
    if not await check_admin_auth(state, call):
        return
    await call.answer()

    brand = callback_data.brand
    await state.update_data(brand=brand)
    await safe_edit(call,
                    f"✅ Бренд: {brand}\n\nВведите количество затяжек (например: 6000):")
    await state.set_state(AdminStates.waiting_new_capacity)


@router.message(AdminStates.waiting_new_capacity, F.text)
async def admin_new_capacity_input(message: types.Message, state: FSMContext):
    if not await check_admin_auth(state, message):
        return

    try:
        capacity = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите число (например: 6000).")
        return

    await state.update_data(capacity=capacity)
    await message.answer(f"✅ Затяжки: {capacity}\n\n💰 Теперь введите цену (например: 1100):")
    await state.set_state(AdminStates.waiting_new_price)


@router.message(AdminStates.waiting_new_price, F.text)
async def admin_new_price_input(message: types.Message, state: FSMContext):
    if not await check_admin_auth(state, message):
        return

    try:
        price = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите число без пробелов (например: 950).")
        return

    await state.update_data(price=price)
    await message.answer("💸 Теперь введите себестоимость (например: 600):")
    await state.set_state(AdminStates.waiting_new_cost)


@router.message(AdminStates.waiting_new_cost, F.text)
async def admin_new_cost_input(message: types.Message, state: FSMContext):
    if not await check_admin_auth(state, message):
        return

    try:
        cost = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите число без пробелов (например: 600).")
        return

    await state.update_data(cost=cost)
    await message.answer("📦 Введите остаток товара на складе (например: 10):")
    await state.set_state(AdminStates.waiting_new_stock)


@router.message(AdminStates.waiting_new_stock, F.text)
async def admin_new_stock_input(message: types.Message, state: FSMContext):
    if not await check_admin_auth(state, message):
        return

    try:
        stock = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите число (например: 5).")
        return

    data = await state.get_data()
    category = data.get("category")
    name = data.get("name")
    price = data.get("price")
    cost = data.get("cost")
    stock = stock

    new_product = {"name": name, "price": price, "cost": cost, "stock": stock}

    if category == "Снюс":
        new_product["brand"] = data.get("brand", "Без бренда")
        new_product["strength"] = data.get("strength", "Н/Д")

    elif category == "Одноразки":
        new_product["brand"] = data.get("brand", "Без бренда")
        new_product["capacity"] = data.get("capacity", 0)

    PRODUCTS.setdefault(category, []).append(new_product)
    await save_products_async()

    await message.answer(
        f"✅ Товар успешно добавлен в категорию «{category}»!\n\n"
        f"📦 Название: {name}\n💰 Цена: {price} сом\n💸 Себестоимость: {cost}\n"
        f"📈 Остаток: {stock} шт.",
        reply_markup=admin_menu_kb()
    )
    await state.clear()

# --- Остальные админ хендлеры ---
@router.callback_query(MenuCallback.filter(F.action == "admin_manage_availability_start"))
async def admin_manage_availability_start_handler(call: types.CallbackQuery, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()
    await safe_edit(call, "Выберите категорию для управления остатками:",
                    reply_markup=admin_categories_kb("admin_manage"))


@router.callback_query(MenuCallback.filter(F.action == "admin_delete_start"))
async def admin_delete_start_handler(call: types.CallbackQuery, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()
    await safe_edit(call, "Выберите категорию для удаления товара:",
                    reply_markup=admin_categories_kb("admin_delete"))


@router.callback_query(CategoryCallback.filter(F.action == "admin_manage"))
async def admin_manage_category_handler(call: types.CallbackQuery, callback_data: CategoryCallback, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()
    category = get_original_cat_name(callback_data.category_id)
    if category in PRODUCTS:
        await safe_edit(call,
                        f"🔧 Управление остатками: {category}",
                        reply_markup=admin_product_list_kb(category)
                        )


@router.callback_query(CategoryCallback.filter(F.action == "admin_delete"))
async def admin_delete_category_handler(call: types.CallbackQuery, callback_data: CategoryCallback, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()
    category = get_original_cat_name(callback_data.category_id)
    if category in PRODUCTS:
        await safe_edit(call,
                        f"🗑️ Удаление товаров: {category}",
                        reply_markup=admin_product_list_kb_delete(category)
                        )


# ИЗМЕНЕНО: Этот хендлер теперь не переключает, а запускает FSM для установки остатка
@router.callback_query(ProductCallback.filter(F.action == "set_stock"))
async def admin_set_stock_start_handler(call: types.CallbackQuery, callback_data: ProductCallback, state: FSMContext):
    if not await check_admin_auth(state, call):
        return

    category = get_original_cat_name(callback_data.category_id)
    product_index = callback_data.product_index

    if not (category and 0 <= product_index < len(PRODUCTS.get(category, []))):
        await call.answer("❌ Ошибка: Товар не найден.", show_alert=True)
        return

    product = PRODUCTS[category][product_index]
    current_stock = product.get('stock', 0)

    # Сохраняем в FSM, какой товар мы редактируем
    await state.update_data(
        stock_update_cat_id=callback_data.category_id,
        stock_update_prod_idx=product_index
    )

    await safe_edit(call,
                    f"📦 Редактирование остатка:\n"
                    f"Товар: {product.get('name')}\n"
                    f"Текущий остаток: {current_stock} шт.\n\n"
                    f"➡️ Введите НОВОЕ количество (например: 15).",
                    reply_markup=InlineKeyboardBuilder().row(
                        InlineKeyboardButton(text="⬅️ Отмена", callback_data=MenuCallback(
                            action='admin_manage_availability_start').pack())
                    ).as_markup()
                    )
    # Устанавливаем новый state
    await state.set_state(AdminStates.waiting_stock_update)


# НОВЫЙ ХЕНДЛЕР: Получает новое количество остатка от админа
@router.message(AdminStates.waiting_stock_update, F.text)
async def admin_set_stock_amount_handler(message: types.Message, state: FSMContext):
    if not await check_admin_auth(state, message):
        return

    try:
        new_stock = int(message.text.strip())
        if new_stock < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Неверный формат. Введите целое положительное число (или 0):")
        return

    data = await state.get_data()
    category_id = data.get('stock_update_cat_id')
    product_index = data.get('stock_update_prod_idx')
    category = get_original_cat_name(category_id)

    if not (category and category in PRODUCTS and 0 <= product_index < len(PRODUCTS[category])):
        await message.answer("❌ Ошибка: Товар не найден. Повторите с /admin.")
        await state.clear()
        return

    product = PRODUCTS[category][product_index]
    old_stock = product.get('stock', 0)
    product['stock'] = new_stock
    await save_products_async()

    await message.answer(
        f"✅ Остаток обновлен!\n"
        f"Товар: {product['name']}\n"
        f"Было: {old_stock} шт.\n"
        f"Стало: {new_stock} шт.",
        reply_markup=admin_menu_kb()
    )
    await state.clear()

@router.message(Command("ref"))
async def ref_info(message: types.Message):
        user_id = str(message.from_user.id)
        bot_username = (await bot.get_me()).username

        # Формируем ссылку
        ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"

        # Получаем список приглашённых
        invited = REFERRALS.get(user_id, {}).get("invited", [])
        count = len(invited)

        # Текст
        text = (
            f"👥 <b>Ваша реферальная ссылка:</b>\n"
            f"<code>{ref_link}</code>\n\n"
            f"📊 Приглашено друзей: <b>{count}</b>\n\n"
        )

        if count > 0:
            for uid in invited:
                uname = USERS.get(str(uid), "Без ника")
                text += f"• @{uname} (<code>{uid}</code>)\n"

        text += "\n💰 Приглашайте друзей и получайте бонусы!"

        await message.answer(text, parse_mode="HTML")


@router.callback_query(ProductCallback.filter(F.action == "delete"))
async def admin_delete_product_handler(call: types.CallbackQuery, callback_data: ProductCallback, state: FSMContext):
    if not await check_admin_auth(state, call):
        return
    await call.answer()
    category = get_original_cat_name(callback_data.category_id)
    product_index = callback_data.product_index

    if category and 0 <= product_index < len(PRODUCTS.get(category, [])):
        deleted_product = PRODUCTS[category].pop(product_index)
        if not PRODUCTS[category]:
            del PRODUCTS[category]
        await save_products_async()
        await call.answer(f"Товар '{deleted_product['name']}' удален", show_alert=True)

        if category in PRODUCTS:
            await safe_edit(call,
                            f"🗑️ Удаление товаров: {category}",
                            reply_markup=admin_product_list_kb_delete(category)
                            )
        else:
            await safe_edit(call, "Категория удалена. Выберите другую:",
                            reply_markup=admin_categories_kb("admin_delete"))


@router.message(F.text)
async def handle_non_command_text(message: types.Message, state: FSMContext):
    current_state = await state.get_state()
    # Разрешаем ввод только в определенных состояниях, которые ожидают текст
    if current_state and current_state not in [
        AdminLoginStates.waiting_username,
        AdminLoginStates.waiting_password,
        ReviewStates.waiting_text,
        AdminStates.waiting_new_category,
        AdminStates.waiting_new_name,
        AdminStates.waiting_new_strength,
        AdminStates.waiting_new_capacity,
        AdminStates.waiting_new_price,
        AdminStates.waiting_new_cost,
        AdminStates.waiting_new_stock,
        AdminStates.waiting_stock_update,
        CheckoutStates.waiting_address_phone,
        AdminStates.waiting_broadcast_message  # ✅ добавили рассылку
    ]:
        await message.answer(
            "⚠️ Вы находитесь в процессе ввода данных. Воспользуйтесь кнопками отмены или завершите ввод.")
        return



    # Обычная обработка текста, если не находимся ни в одном FSM-состоянии или в ожидании отзыва
    if not current_state or current_state == ReviewStates.waiting_text:
        # Если в ReviewStates.waiting_text, то хендлер review_text_handler уже отработает.
        # Если не в FSM-состоянии, то показываем главное меню.
        if not current_state:
            await message.answer("Используйте кнопки меню или команду /start.", reply_markup=main_menu())

@router.callback_query()
async def unhandled_callback(call: types.CallbackQuery):
    # Отвечаем, чтобы убрать "часики" с кнопки
    await call.answer("❌ Эта кнопка устарела или недоступна.", show_alert=True)
    logging.info(f"🔹 Обработан игнорируемый callback: {call.data}")

@router.message()
async def unhandled_message(message: types.Message):
    # Отправляем вежливый ответ
    await message.answer("Я не знаю, что делать с этим сообщением. Попробуйте использовать меню или команду /start.")
    logging.info(f"🔹 Обработано игнорируемое сообщение: {message.text}")

# --- ХЕНДЛЕР: ПРИМЕНЕНИЕ СКИДКИ ---

# ---------- STARTUP ----------
async def main():
    logging.info("Запускаюсь")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
        load_products()
        load_carts()
    except KeyboardInterrupt:
        logging.info("Bot stopped by KeyboardInterrupt.")
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")


