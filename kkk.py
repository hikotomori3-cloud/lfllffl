import asyncio
import logging
import random
import os
import sqlite3
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder

# Настройки
TOKEN = "8917183862:AAHCyMtSgN9vIaP94j2aRJK24XIg82lluSU"
ADMIN_ID = 8913815694

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()
DB_NAME = 'bot_database.db'

# Инициализация базы данных
def init_db():
    if os.path.exists(DB_NAME):
        try:
            conn = sqlite3.connect(DB_NAME)
            cursor = conn.cursor()
            cursor.execute("SELECT size, last_grow, last_rob, last_wheel, last_fish, last_thimbles, title, referrals, quiz_wins FROM users LIMIT 1")
            conn.close()
        except sqlite3.OperationalError:
            conn.close()
            os.remove(DB_NAME)
            logging.info("База данных обновлена.")

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            size INTEGER DEFAULT 10,
            last_grow TEXT,
            last_rob TEXT,
            last_wheel TEXT,
            last_fish TEXT,
            last_thimbles TEXT,
            title TEXT DEFAULT 'Новичок',
            referrals INTEGER DEFAULT 0,
            quiz_wins INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

# Функции работы с пользователями
def get_user(user_id, username=None):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT size, last_grow, last_rob, last_wheel, last_fish, last_thimbles, title, referrals, quiz_wins FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    
    if not row:
        username_str = f"@{username}" if username else f"Игрок {user_id}"
        cursor.execute(
            'INSERT INTO users (user_id, username, size, last_grow, last_rob, last_wheel, last_fish, last_thimbles, title, referrals, quiz_wins) VALUES (?, ?, 10, NULL, NULL, NULL, NULL, NULL, "Новичок", 0, 0)', 
            (user_id, username_str)
        )
        conn.commit()
        res = (10, None, None, None, None, None, "Новичок", 0, 0)
    else:
        res = row
        if username:
            cursor.execute('UPDATE users SET username = ? WHERE user_id = ?', (f"@{username}", user_id))
            conn.commit()
            
    conn.close()
    return res

def update_user_field(user_id, field, value):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(f'UPDATE users SET {field} = ? WHERE user_id = ?', (value, user_id))
    conn.commit()
    conn.close()
# Меню кнопок
def get_main_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="📏 Вырастить (1 в день)", callback_data="grow_size")
    builder.button(text="🎡 Колесо Фортуны", callback_data="wheel_game")
    builder.button(text="🎣 Рыбалка", callback_data="fishing_game")
    builder.button(text="🎲 Напёрстки", callback_data="thimbles_game")
    builder.button(text="🛍️ Магазин титулов", callback_data="shop_menu")
    builder.button(text="🏆 Топ игроков", callback_data="show_top")
    builder.button(text="👤 Мой профиль", callback_data="show_profile")
    builder.adjust(2)
    return builder.as_markup()

# Слэш-команда: /bot
@dp.message(Command("bot", "menu", "start"))
async def cmd_bot(message: types.Message):
    user_id = message.from_user.id
    args = message.text.split()
    
    size, _, _, _, _, _, _, _, _ = get_user(user_id, message.from_user.username)
    if len(args) > 1 and args[1].startswith("ref_"):
        try:
            referrer_id = int(args[1].split("_")[1])
            if referrer_id != user_id:
                ref_size, _, _, _, _, _, _, refs, _ = get_user(referrer_id)
                update_user_field(referrer_id, 'referrals', refs + 1)
                update_user_field(referrer_id, 'size', ref_size + 10)
                update_user_field(user_id, 'size', size + 5)
                await bot.send_message(referrer_id, f"🎉 По твоей ссылке зашел новый игрок! Тебе начислено +10 см!")
        except Exception:
            pass

    await message.reply(
        "🍌 Добро пожаловать в мега-бот Писькомер!\nУправляй размерами, играй во все мини-игры и забирай топы через кнопки:",
        reply_markup=get_main_menu()
    )

# Слэш-команда: /ref
@dp.message(Command("ref"))
async def cmd_ref(message: types.Message):
    bot_info = await bot.get_me()
    ref_link = f"https://t.me{bot_info.username}?start=ref_{message.from_user.id}"
    await message.reply(
        f"🔗 Твоя реферальная ссылка:\n`{ref_link}`\n\nОтправь её другу. Если друг перейдет по ней, ты получишь +10 см, а он +5 см!",
        parse_mode="Markdown"
    )

# АДМИН-КОМАНДЫ ДЛЯ ВЫДАЧИ СЕБЕ И ДРУГИМ (СЛЭШ И ТЕКСТ)
@dp.message(Command("add_cm", "sub_cm"))
async def cmd_admin_edit(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.reply("❌ Ты не админ бота!")
        return
        
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit():
        await message.reply("❌ Формат команды: /add_cm 5 или /sub_cm 5")
        return
        
    amount = int(args[1])
    
    # Если команда отправлена ответом на сообщение, меняем баланс цели
    if message.reply_to_message:
        tgt_id = message.reply_to_message.from_user.id
        name = message.reply_to_message.from_user.first_name
    else:
        # Если ответа на сообщение нет, админ меняет баланс самому себе
        tgt_id = message.from_user.id
        name = "самому себе"
        
    t_size, _, _, _, _, _, _, _, _ = get_user(tgt_id, message.from_user.username)

    if message.text.startswith("/add_cm"):
        new_size = t_size + amount
        msg = f"👑 Админ выдал +{amount} см для {name}!"
    else:
        new_size = max(0, t_size - amount)
        msg = f"👑 Админ забрал -{amount} см у {name}!"

    update_user_field(tgt_id, 'size', new_size)
    await message.reply(msg)
# Слэш-команда: /grow
@dp.message(Command("grow"))
async def cmd_grow_slash(message: types.Message):
    user_id = message.from_user.id
    size, last_grow, _, _, _, _, _, _, _ = get_user(user_id, message.from_user.username)
    today = datetime.now().strftime('%Y-%m-%d')
    if last_grow == today:
        await message.reply("⏳ Ты уже делал замер сегодня!")
        return
    change = random.randint(-5, 10)
    if change == 0: change = 1
    update_user_field(user_id, 'size', max(0, size + change))
    update_user_field(user_id, 'last_grow', today)
    status = "Рост" if change > 0 else "Усадка"
    await message.reply(f"📏 {status} на {change} см! Итог: {max(0, size + change)} см.")

# Слэш-команда: /duel
@dp.message(Command("duel"))
async def cmd_duel_slash(message: types.Message):
    if not message.reply_to_message:
        await message.reply("❌ Ответь этой командой на СМС соперника!")
        return
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit():
        await message.reply("❌ Укажи ставку! Пример: /duel 5")
        return
    bet = int(args[1])
    atk_id, def_id = message.from_user.id, message.reply_to_message.from_user.id
    if atk_id == def_id: return
    
    atk_s, _, _, _, _, _, _, _, _ = get_user(atk_id, message.from_user.username)
    def_s, _, _, _, _, _, _, _, _ = get_user(def_id, message.reply_to_message.from_user.username)
    if atk_s < bet or def_s < bet:
        await message.reply("❌ У кого-то из вас маловато см для такой ставки!")
        return

    builder = InlineKeyboardBuilder()
    builder.button(text="⚔️ ПРИНЯТЬ", callback_data=f"ac_{atk_id}_{def_id}_{bet}")
    builder.button(text="🏳️ ОТКЛОНИТЬ", callback_data=f"dc_{def_id}")
    await message.reply(f"⚔️ Вызов на дуэль на {bet} см!", reply_markup=builder.as_markup())

# Слэш-команда: /rob (Ограбление)
@dp.message(Command("rob"))
async def cmd_rob_slash(message: types.Message):
    if not message.reply_to_message:
        await message.reply("❌ Ответь этой командой на СМС жертвы!")
        return
    user_id = message.from_user.id
    target_id = message.reply_to_message.from_user.id
    if user_id == target_id: return

    _, _, last_rob, _, _, _, _, _, _ = get_user(user_id, message.from_user.username)
    now = datetime.now()
    if last_rob:
        last_rob_dt = datetime.strptime(last_rob, '%Y-%m-%d %H:%M:%S')
        if now - last_rob_dt < timedelta(hours=6):
            rem = timedelta(hours=6) - (now - last_rob_dt)
            await message.reply(f"⏳ Грабить можно раз в 6 часов! Осталось: {rem.seconds // 60} мин.")
            return

    u_size, _, _, _, _, _, _, _, _ = get_user(user_id, message.from_user.username)
    t_size, _, _, _, _, _, _, _, _ = get_user(target_id, message.reply_to_message.from_user.username)
    if t_size < 5:
        await message.reply("❌ У жертвы слишком маленький размер, оставь её в покое!")
        return

    update_user_field(user_id, 'last_rob', now.strftime('%Y-%m-%d %H:%M:%S'))
    if random.random() < 0.5:
        stolen = random.randint(2, 6)
        update_user_field(user_id, 'size', u_size + stolen)
        update_user_field(target_id, 'size', max(0, t_size - stolen))
        await message.reply(f"🥷 Успешный гоп-стоп! Ты украл +{stolen} см у {message.reply_to_message.from_user.first_name}!")
    else:
        update_user_field(user_id, 'size', max(0, u_size - 3))
        await message.reply("🚓 Вас поймали за руку во время кражи. Штраф: -3 см.")

# Слэш-команда: /auction
@dp.message(Command("auction"))
async def cmd_auction(message: types.Message):
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit():
        await message.reply("❌ Укажи ставку за тайную коробку! Пример: /auction 5")
        return
    bet = int(args[1])
    user_id = message.from_user.id
    size, _, _, _, _, _, _, _, _ = get_user(user_id, message.from_user.username)
    if size < bet:
        await message.reply("❌ У тебя нет столько сантиметров для ставки!")
        return
    
    loot = random.randint(-15, 25)
    if loot == 0: loot = 5
    update_user_field(user_id, 'size', max(0, size - bet + loot))
    
    if loot > 0:
        await message.reply(f"📦 Ты купил тайную коробку за {bet} см, а внутри оказалось... +{loot} см! Огромный профит!")
    else:
        await message.reply(f"📦 Ты купил тайную коробку за {bet} см, а там была ловушка: {loot} см.")
# КНОПКИ МИНИ-ИГР
@dp.callback_query(F.data == "wheel_game")
async def clk_wheel(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    size, _, _, last_wheel, _, _, _, _, _ = get_user(user_id, callback.from_user.username)
    today = datetime.now().strftime('%Y-%m-%d')
    if last_wheel == today:
        await callback.answer("⏳ Колесо доступно раз в день!", show_alert=True)
        return
    prize = random.choice([5, 8, -3, -6, 12])
    update_user_field(user_id, 'size', max(0, size + prize))
    update_user_field(user_id, 'last_wheel', today)
    await callback.message.edit_text(f"🎡 Колесо фортуны прокручено! Твой приз: {'+' if prize > 0 else ''}{prize} см!", reply_markup=get_main_menu())

@dp.callback_query(F.data == "fishing_game")
async def clk_fish(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    size, _, _, _, last_fish, _, _, _, _ = get_user(user_id, callback.from_user.username)
    now = datetime.now()
    if last_fish and (now - datetime.strptime(last_fish, '%Y-%m-%d %H:%M:%S')) < timedelta(hours=2):
        await callback.answer("⏳ Рыбачить можно раз в 2 часа!", show_alert=True)
        return
    fish, bonus = random.choice([("Сапог", -2), ("Плотва", 2), ("Акула", 5), ("Золотая рыбка", 10)])
    update_user_field(user_id, 'size', max(0, size + bonus))
    update_user_field(user_id, 'last_fish', now.strftime('%Y-%m-%d %H:%M:%S'))
    await callback.message.edit_text(f"🎣 Ты закинул удочку и поймал: {fish} ({'+' if bonus > 0 else ''}{bonus} см)!", reply_markup=get_main_menu())

@dp.callback_query(F.data == "thimbles_game")
async def clk_thim_start(callback: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="🥛 1", callback_data="thim_1")
    builder.button(text="🥛 2", callback_data="thim_2")
    builder.button(text="🥛 3", callback_data="thim_3")
    await callback.message.edit_text("🎲 Под одним из трех напёрстков спрятано +6 см, под остальными — пусто. Выбирай:", reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("thim_"))
async def clk_thim_ans(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    size, _, _, _, _, _, _, _, _ = get_user(user_id, callback.from_user.username)
    win_cup = f"thim_{random.randint(1, 3)}"
    if callback.data == win_cup:
        update_user_field(user_id, 'size', size + 6)
        txt = "🎉 Угадал! Ты нашел бонус +6 см!"
    else:
        txt = f"❌ Мимо! Шарик был под другим напёрстком."
    await callback.message.edit_text(txt, reply_markup=get_main_menu())

# МАГАЗИН И ПРОФИЛЬ
@dp.callback_query(F.data == "shop_menu")
async def clk_shop(callback: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="🔥 Купить титул Гангстер (30 см)", callback_data="buy_gangster")
    builder.button(text="👑 Купить титул Киборг (70 см)", callback_data="buy_cyborg")
    builder.button(text="🔙 Назад", callback_data="back_menu")
    builder.adjust(1)
    await callback.message.edit_text("🛍️ Магазин уникальных титулов для профиля:", reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("buy_"))
async def clk_buy(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    title = "Гангстер" if "gangster" in callback.data else "Киборг"
    cost = 30 if "gangster" in callback.data else 70
    size, _, _, _, _, _, _, _, _ = get_user(user_id, callback.from_user.username)
    if size < cost:
        await callback.answer("❌ Недостаточно см для покупки!", show_alert=True)
        return
    update_user_field(user_id, 'size', size - cost)
    update_user_field(user_id, 'title', title)
    await callback.message.edit_text(f"🎉 Успешно куплен и установлен титул [{title}]!", reply_markup=get_main_menu())

@dp.callback_query(F.data == "show_profile")
async def clk_profile(callback: types.CallbackQuery):
    size, _, _, _, _, _, title, refs, q_wins = get_user(callback.from_user.id, callback.from_user.username)
    ach = "🏅 Начинающий"
    if size > 50: ach = "🦖 Великан"
    if q_wins > 5: ach = "🧠 Профессор"
    
    txt = f"👤 Твой профиль:\n📏 Размер: {size} см\n🏷️ Титул: [{title}]\n👥 Приглашено друзей: {refs}\n🏆 Ачивка: {ach}"
    await callback.message.edit_text(txt, reply_markup=get_main_menu())

@dp.callback_query(F.data == "show_top")
async def clk_top(callback: types.CallbackQuery):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT username, size, title FROM users ORDER BY size DESC LIMIT 10')
    rows = cursor.fetchall()
    conn.close()
    txt = "👑 ТОП-10 ИГРОКОВ ЧАТА:\n\n" + "\n".join([f"{i}. {r} [{r}] — {r} см" for i, r in enumerate(rows, 1)])
    await callback.message.edit_text(txt, reply_markup=get_main_menu())

@dp.callback_query(F.data == "back_menu")
async def clk_back(callback: types.CallbackQuery):
    await callback.message.edit_text("🍌 Вы вернулись в главное меню бота:", reply_markup=get_main_menu())

@dp.callback_query(F.data.startswith("ac_"))
async def ac_duel(callback: types.CallbackQuery):
    _, atk_id, def_id, bet = callback.data.split("_")
    atk_id, def_id, bet = int(atk_id), int(def_id), int(bet)
    if callback.from_user.id != def_id: return
    atk_s, _, _, _, _, _, _, _, _ = get_user(atk_id)
    def_s, _, _, _, _, _, _, _, _ = get_user(def_id)
    if atk_s < bet or def_s < bet: return
    winner = random.choice([atk_id, def_id])
    if winner == atk_id:
        update_user_field(atk_id, 'size', atk_s + bet)
        update_user_field(def_id, 'size', def_s - bet)
        await callback.message.edit_text(f"👑 Атакующий выиграл дуэль и забрал +{bet} см!")
    else:
        update_user_field(atk_id, 'size', atk_s - bet)
        update_user_field(def_id, 'size', def_s + bet)
        await callback.message.edit_text(f"👑 Защитник выиграл дуэль и забрал +{bet} см!")

@dp.callback_query(F.data.startswith("dc_"))
async def dc_duel(callback: types.CallbackQuery):
    if callback.from_user.id == int(callback.data.split("_")[1]):
        await callback.message.edit_text("🏳️ Дуэль отклонена!")

# НАСТРОЙКА ВИДИМОСТИ КОМАНД ДЛЯ АДМИНА И ЮЗЕРОВ В СЛЭШ
async def main():
    init_db()
    
    # 1. Команды для всех обычных игроков
    await bot.set_my_commands(commands=[
        types.BotCommand(command="bot", description="🍌 Главное меню"),
        types.BotCommand(command="grow", description="📏 Ежедневный замер"),
        types.BotCommand(command="duel", description="⚔️ Дуэль (ответ на СМС + ставка)"),
        types.BotCommand(command="rob", description="🥷 Ограбление (ответ на СМС)"),
        types.BotCommand(command="auction", description="📦 Слепой аукцион ящиков"),
        types.BotCommand(command="ref", description="🔗 Реферальная ссылка")
    ], scope=types.BotCommandScopeDefault()) # Для всех по умолчанию

    # 2. Персональное слэш-меню специально для администратора по его ID
    await bot.set_my_commands(commands=[
        types.BotCommand(command="bot", description="🍌 Главное меню"),
        types.BotCommand(command="grow", description="📏 Ежедневный замер"),
        types.BotCommand(command="duel", description="⚔️ Дуэль (ответ на СМС + ставка)"),
        types.BotCommand(command="rob", description="🥷 Ограбление (ответ на СМС)"),
        types.BotCommand(command="auction", description="📦 Слепой аукцион ящиков"),
        types.BotCommand(command="ref", description="🔗 Реферальная ссылка"),
        types.BotCommand(command="add_cm", description="👑 АДМИН: Выдать см (себе или ответом на СМС)"),
        types.BotCommand(command="sub_cm", description="👑 АДМИН: Забрать см (у себя или ответом на СМС)")
    ], scope=types.BotCommandScopeChat(chat_id=ADMIN_ID)) # Только для админ-чата

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
