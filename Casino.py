import json
import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, CallbackQueryHandler, ContextTypes

# Конфигурация логирования
logging.basicConfig(level=logging.INFO)

BOT_TOKEN = '8281942154:AAEdeL7VOFXKqRSMYMe7WgozZkTeQAjzq_c'
MIN_STAKE = 1
USERS_FILE = 'users.json'
COUPONS_FILE = 'coupons.json'

# Загружаем или создаем базу пользователей
if os.path.exists(USERS_FILE):
    with open(USERS_FILE, 'r') as f:
        users_db = json.load(f)
else:
    users_db = {}  # { "username": user_id }

def save_users():
    with open(USERS_FILE, 'w') as f:
        json.dump(users_db, f)

def add_user(user):
    username = user.username
    user_id = user.id
    if username and username not in users_db:
        users_db[username] = user_id
        save_users()

def get_user_id_by_username(username):
    return users_db.get(username)

# Балансы хранятся в памяти
user_balances = {}

def get_balance(user_id):
    return user_balances.get(str(user_id), 0)

def update_balance(user_id, amount):
    user_id_str = str(user_id)
    current = user_balances.get(user_id_str, 0)
    user_balances[user_id_str] = max(0, current + amount)

def is_admin(user):
    return user.username in ['bunxor', 'whsxg', 'haterusers']

# Работа с купонами
if os.path.exists(COUPONS_FILE):
    with open(COUPONS_FILE, 'r') as f:
        coupons = json.load(f)
else:
    coupons = {}  # {'код-чека': количество токенов}

def save_coupons():
    with open(COUPONS_FILE, 'w') as f:
        json.dump(coupons, f)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    add_user(user)
    balance = get_balance(user.id)
    main_keyboard = [
        [InlineKeyboardButton("🎲 Сделать ставку", callback_data='bet')],
        [InlineKeyboardButton("💰 Баланс", callback_data='balance')],
        [InlineKeyboardButton("🚀 Пополнить", callback_data='deposit')],
        [InlineKeyboardButton("🎁 Использовать чек", callback_data='redeem_coupon')]
    ]

    if is_admin(user):
        main_keyboard.append([InlineKeyboardButton("🛠 Админ-панель", callback_data='admin_panel')])

    reply_markup = InlineKeyboardMarkup(main_keyboard)
    await update.message.reply_text(
        f"👋 Привет, {user.first_name}!\n\nДобро пожаловать в Hate Ludka!\nВаш баланс: {balance} токенов.",
        reply_markup=reply_markup
    )

async def deposit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    add_user(user)
    await update.message.reply_text(
        "📥 Для пополнения отправьте токены на кошелёк с вашим username:\n\n"
        "```UQDZjPZJeWVWaaCy9fvp5sboGY83pZ62lb6Uz7-hcXAEcB_e```",
        parse_mode='Markdown'
    )

async def balance_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    add_user(user)
    balance = get_balance(user.id)
    await update.message.reply_text(f"💼 Ваш баланс: {balance} токенов.")

async def create_coupon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    if not is_admin(user):
        await update.message.reply_text("🚫 Эта команда доступна только администратору.")
        return
    if len(context.args) != 2:
        await update.message.reply_text("Используйте /createcoupon код токенов")
        return
    code = context.args[0]
    amount_str = context.args[1]
    if not amount_str.isdigit():
        await update.message.reply_text("Количество токенов должно быть числом.")
        return
    amount = int(amount_str)
    if code in coupons:
        await update.message.reply_text("Этот код уже существует.")
        return
    coupons[code] = amount
    save_coupons()
    await update.message.reply_text(f"✅ Чек {code} на {amount} токенов создан.")

async def setbalance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    if not is_admin(user):
        await update.message.reply_text("🚫 Эта команда доступна только администратору.")
        return
    if len(context.args) != 2:
        await update.message.reply_text("Используйте /setbalance @username сумма")
        return
    username_arg = context.args[0]
    amount_arg = context.args[1]
    if not username_arg.startswith('@'):
        await update.message.reply_text("Укажите username с @")
        return
    username = username_arg[1:]
    if not amount_arg.isdigit():
        await update.message.reply_text("Сумма должна быть числом.")
        return
    amount = int(amount_arg)
    user_id = get_user_id_by_username(username)
    if not user_id:
        await update.message.reply_text("Пользователь не найден.")
        return
    update_balance(user_id, amount)
    balance = get_balance(user_id)
    await update.message.reply_text(f"✅ Баланс {username} обновлён: {balance} токенов.")

# Обработка команд, связанных с админ-панелью
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user = query.from_user

    if data == 'bet':
        await query.edit_message_text(
            "💰 Введите сумму ставки в сообщении."
        )
    elif data == 'balance':
        balance = get_balance(user.id)
        await query.edit_message_text(f"💼 Ваш баланс: {balance} токенов.")
    elif data == 'deposit':
        await query.edit_message_text(
            "📥 Для пополнения отправьте токены на кошелёк с вашим username:\n\n"
            "```UQDZjPZJeWVWaaCy9fvp5sboGY83pZ62lb6Uz7-hcXAEcB_e```",
            parse_mode='Markdown'
        )
    elif data == 'redeem_coupon':
        await query.edit_message_text("🔑 Введите код чека:")
        context.user_data['awaiting_coupon'] = True #состояние ожидания ввода
        return

    elif data == 'admin_panel':
        # отображаем панель администратора
        admin_keyboard = [
            [InlineKeyboardButton("💼 Посмотреть баланс", callback_data='admin_balance')],
            [InlineKeyboardButton("📊 Посмотреть балансы всех", callback_data='admin_all_balances')],
            [InlineKeyboardButton("➕ Начислить токены", callback_data='admin_addtokens')],  # New button
            [InlineKeyboardButton("➖ Убавить токены", callback_data='admin_removetokens')], # New button
            [InlineKeyboardButton("📝 Создать чек", callback_data='admin_createcoupon')],
            [InlineKeyboardButton("⬅️ Назад", callback_data='back')]
        ]
        await query.edit_message_text(
            "🛠 Админ-панель:",
            reply_markup=InlineKeyboardMarkup(admin_keyboard)
        )
    elif data == 'admin_balance':
        # пример: показываем баланс текущего пользователя-администратора
        balance = get_balance(user.id)
        await query.edit_message_text(f"💰 Ваш баланс: {balance} токенов.")
    elif data == 'admin_all_balances':
        # показываем баланс всех пользователей
        if not is_admin(user):
            await query.edit_message_text("🚫 Нет доступа.")
            return
        if not user_balances:
            total = 0
            details = "Нет данных о пользователях."
        else:
            details_lines = []
            total = 0
            for username, uid in users_db.items():
                bal = get_balance(uid)
                total += bal
                details_lines.append(f"@{username}: {bal} токенов")
            details = "\n".join(details_lines)
        await query.edit_message_text(
            f"📊 Балансы пользователей:\n{details}\n\nОбщий баланс: {total} токенов.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Назад", callback_data='admin_panel')]])
        )
    elif data == 'back':
        # возвращаемся в главное меню
        await start(update, context)
    elif data == 'admin_addtokens':
        # здесь можно реализовать команду начисления токенов
        # например, открывать окно или запоминать пользователя для следующего шага
        await query.edit_message_text("📝 Введите пользователя и количество токенов через пробел (например: @username 50).")
        # Установим, что следующая команда/сообщение — это ввод данных (может потребовать некоторого состояния)
        context.user_data['awaiting_addtokens'] = True
    elif data == 'admin_removetokens':
        await query.edit_message_text("📝 Введите пользователя и количество токенов для снятия через пробел (например: @username 50).")
        context.user_data['awaiting_removetokens'] = True
    elif data == 'admin_createcoupon':
                # запрос кода и суммы будет обрабатываться как последовательные текстовые сообщения
        await query.edit_message_text("📝 Введите код купона:")  # Запрашиваем код купона
        context.user_data['awaiting_coupon_code'] = True

# Обработка текстовых сообщений
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    add_user(user)

    # Проверяем, ждем ли мы ввод команд для начисления токенов
    if context.user_data.get('awaiting_addtokens'):
        text = update.message.text.strip()
        parts = text.split()
        if len(parts) != 2:
            await update.message.reply_text("Пожалуйста, введите в формате: @username количество")
            return
        username, amount_str = parts
        if not username.startswith('@'):
            await update.message.reply_text("Укажите username с @")
            return
        if not amount_str.isdigit():
            await update.message.reply_text("Количество должно быть числом.")
            return
        amount = int(amount_str)
        user_id = get_user_id_by_username(username[1:])
        if not user_id:
            await update.message.reply_text("Пользователь не найден.")
            return
        update_balance(user_id, amount)
        await update.message.reply_text(f"📝 Начислено {amount} токенов пользователю {username}")
        # очищаем состояние
        context.user_data['awaiting_addtokens'] = False
        return

    # Проверяем, ждем ли мы ввод команд для снятия токенов
    if context.user_data.get('awaiting_removetokens'):
        text = update.message.text.strip()
        parts = text.split()
        if len(parts) != 2:
            await update.message.reply_text("Пожалуйста, введите в формате: @username количество")
            return
        username, amount_str = parts
        if not username.startswith('@'):
            await update.message.reply_text("Укажите username с @")
            return
        if not amount_str.isdigit():
            await update.message.reply_text("Количество должно быть числом.")
            return
        amount = -int(amount_str)  # Make amount negative for removal
        user_id = get_user_id_by_username(username[1:])
        if not user_id:
            await update.message.reply_text("Пользователь не найден.")
            return
        update_balance(user_id, amount)
        await update.message.reply_text(f"📝 Снято {abs(amount)} токенов у пользователя @{username}")
        # очищаем состояние
        context.user_data['awaiting_removetokens'] = False
        return

    # Проверяем, ждем ли мы ввода кода купона
    if context.user_data.get('awaiting_coupon'):
        coupon_code = update.message.text.strip()
        if coupon_code in coupons:
            amount = coupons[coupon_code]
            user_id = user.id
            update_balance(user_id, amount)
            del coupons[coupon_code]  # Удаляем использованный купон
            save_coupons()

            await update.message.reply_text(f"✅ Вы активировали чек на {amount} токенов.\nБаланс обновлён.")
        else:
            await update.message.reply_text(
                "🚫 Неверный или уже использованный код чека.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("⬅️ Назад", callback_data='back')
                ]])
            )

        context.user_data['awaiting_coupon'] = False   #сбрасываем состояние

    # Обработка ввода кода купона администратором (первый шаг)
    elif context.user_data.get('awaiting_coupon_code'):
        #context.user_data['coupon_code'] = update.message.text.strip()  # Сохраняем код купона
        coupon_code = update.message.text.strip()
        context.user_data['coupon_code'] = coupon_code
        await update.message.reply_text("📝 Введите количество токенов для купона:")
        context.user_data['awaiting_coupon_amount'] = True  # Ожидаем ввод суммы
        context.user_data['awaiting_coupon_code'] = False #сбрасываем состояние

    # Обработка ввода суммы купона администратором (второй шаг)
    elif context.user_data.get('awaiting_coupon_amount'):
        amount_str = update.message.text.strip()
        if not amount_str.isdigit():
            await update.message.reply_text("🚫 Сумма должна быть числом.")
            return
        amount = int(amount_str)
        coupon_code = context.user_data.get('coupon_code')

        if coupon_code in coupons:
            await update.message.reply_text("Этот код уже существует.")
            return

        coupons[coupon_code] = amount  # Сохраняем купон
        save_coupons()
        await update.message.reply_text(f"✅ Купон {coupon_code} на {amount} токенов создан.")
        context.user_data.pop('coupon_code', None)  #  Удаляем временные данные
        context.user_data.pop('awaiting_coupon_amount', None)

    # Если сообщение — это ставка
    else:
        text = update.message.text.strip()
        if not text.isdigit():
            await update.message.reply_text("⚠️ Введите число — сумму ставки.")
            return
        stake = int(text)
        balance = get_balance(user.id)
        if stake > balance:
            await update.message.reply_text(f"🚫 Недостаточно средств. Баланс: {balance}.")
            return
        if stake < MIN_STAKE:
            await update.message.reply_text(f"💡 Минимальная ставка — {MIN_STAKE}.")
            return
        update_balance(user.id, -stake)
        dice = await update.message.reply_dice()
        dice_value = dice.dice.value
        if dice_value >= 4:
            reward = stake * 1.2
            update_balance(user.id, reward)
            new_balance = get_balance(user.id)
            await update.message.reply_text(
                f"🎉 Победа! Вы выиграли {reward} токенов!\nТекущий баланс: {new_balance}"
            )
        else:
            new_balance = get_balance(user.id)
            await update.message.reply_text(
                f"😞 Проигрыш.\nВаш баланс: {new_balance}"
            )

# Основной запуск
def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('balance', balance_cmd))
    app.add_handler(CommandHandler('deposit', deposit))
    app.add_handler(CommandHandler('setbalance', setbalance))
    app.add_handler(CommandHandler('createcoupon', create_coupon))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    app.add_handler(CallbackQueryHandler(handle_callback))

    print("🎮 Бот запущен!")
    app.run_polling()

if __name__ == '__main__':
    main()
