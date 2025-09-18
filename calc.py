import re
from datetime import datetime
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters

# Используется токен из запроса
TOKEN = "8038526771:AAFf3fMMKthIlLYP8M8331UOL6F7N-sriww"

# Общая сумма по чату: chat_id -> сумма
group_totals = {}

# Кол-во добавлений по чату: chat_id -> число
group_counts = {}

# История операций: chat_id -> список операций
group_history = {}

# Обработка сообщений с "+" и "-"
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    if not message:
        return

    chat_id = message.chat_id
    user = message.from_user.first_name or "Пользователь"
    text = message.text.strip()

    # Найти все суммы с "+" и "-"
    matches = re.findall(r'([+-])\s*([\d,.]+)', text)
    if not matches:
        return

    if chat_id not in group_history:
        group_history[chat_id] = []

    net_total = 0
    operations = []

    for sign, value_str in matches:
        try:
            value = float(value_str.replace(',', '.'))
            if sign == '-':
                value = -value
            net_total += value
            operations.append(value)
        except ValueError:
            continue

    if net_total == 0:
        return

    # Обновляем сумму и счётчик
    current_total = group_totals.get(chat_id, 0)
    group_counts[chat_id] = group_counts.get(chat_id, 0) + len(operations)

    # Добавляем каждую операцию в историю с итоговой суммой после неё
    timestamp = datetime.now().strftime('%d.%m.%Y %H:%M:%S')
    for change in operations:
        current_total += change
        group_history[chat_id].append({
            "time": timestamp,
            "user": user,
            "change": change,
            "total": current_total
        })

    group_totals[chat_id] = current_total

    # Ответ
    await message.reply_text(f"{'Добавлено' if net_total > 0 else 'Вычтено'}: {abs(net_total):.2f} ₽")

# Команда /итог
async def handle_total(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    total = group_totals.get(chat_id, 0)
    count = group_counts.get(chat_id, 0)

    now = datetime.now().strftime('%d.%m.%Y %H:%M:%S')

    response = (
        f"📅 *Дата и время:* {now}\n"
        f"🔢 *Количество операций:* {count}\n"
        f"💰 *Итоговая сумма:* {total:.2f}₽"
    )

    await update.message.reply_text(response, parse_mode='Markdown')

# Команда /сброс
async def handle_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    group_totals[chat_id] = 0
    group_counts[chat_id] = 0
    group_history[chat_id] = []
    await update.message.reply_text("🔄 Общая сумма, счётчик и история сброшены.")

# Команда /история (старая)
async def handle_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    history = group_history.get(chat_id, [])

    if not history:
        await update.message.reply_text("📭 История пуста.")
        return

    max_entries = 15
    lines = []
    for record in history[-max_entries:]:
        sign = "+" if record["change"] > 0 else "-"
        lines.append(
            f"{record['time']} — {record['user']}: {sign}{abs(record['change']):.2f}₽ → 💰 {record['total']:.2f}₽"
        )

    await update.message.reply_text("📜 Последние операции:\n\n" + "\n".join(lines))

# Команда /story (полная история)
async def handle_full_story(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    history = group_history.get(chat_id, [])

    if not history:
        await update.message.reply_text("📭 История пуста.")
        return

    lines = []
    for record in history:
        sign = "+" if record["change"] > 0 else "-"
        lines.append(
            f"{record['time']} — {record['user']}: {sign}{abs(record['change']):.2f}₽ → 💰 {record['total']:.2f}₽"
        )

    # Сообщение может быть слишком длинным — разобьём на части по 30 строк
    chunk_size = 30
    for i in range(0, len(lines), chunk_size):
        chunk = "\n".join(lines[i:i + chunk_size])
        await update.message.reply_text(f"📜 История операций:\n\n{chunk}")

# Запуск бота
def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    app.add_handler(CommandHandler("balance", handle_total))
    app.add_handler(CommandHandler("null", handle_reset))
    app.add_handler(CommandHandler("istoriya", handle_history))
    app.add_handler(CommandHandler("story", handle_full_story))  # <-- Новая команда

    print("🤖 Бот запущен. Нажми Ctrl+C для остановки.")
    app.run_polling()

if __name__ == "__main__":
    main()
