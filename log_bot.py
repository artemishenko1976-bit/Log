import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from database import init_db, get_db, get_user_username, is_boss
from datetime import datetime, timedelta
import io
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

TOKEN = "8898459157:AAG4NWos1bUQ0vFl_BM2TKiyM2xaKcjRz9w"
BOSS_ID = 8342362734

def generate_pdf_log(user_id, period_days):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], alignment=1, fontSize=16)
    header_style = ParagraphStyle('HeaderStyle', parent=styles['Heading2'], fontSize=12)

    story.append(Paragraph("APSTBTBOT - ЛОГ", title_style))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Игрок: @{get_user_username(user_id)}", styles['Normal']))
    story.append(Paragraph(f"Период: {period_days} дней", styles['Normal']))
    story.append(Spacer(1, 12))

    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT * FROM punishments WHERE user_id = ? AND issued_at > datetime("now", ?) ORDER BY issued_at DESC',
                (user_id, f'-{period_days} days'))
    punishments = cur.fetchall()
    conn.close()

    if punishments:
        story.append(Paragraph("Наказания:", header_style))
        data = [["Тип", "Срок", "Выдал", "Дата"]]
        for p in punishments:
            data.append([p['type'], p['duration'], get_user_username(p['issued_by']), p['issued_at'][:16]])
        table = Table(data, colWidths=[80, 60, 80, 100])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(table)

    doc.build(story)
    buffer.seek(0)
    return buffer

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_boss(user_id):
        await update.message.reply_text("⛔ Доступ только у BOSS.")
        return
    kb = [
        [InlineKeyboardButton("👤 Лог игрока", callback_data="user_log")],
        [InlineKeyboardButton("📋 Все наказания", callback_data="all_log")],
    ]
    await update.message.reply_text("📄 Лог-бот:", reply_markup=InlineKeyboardMarkup(kb))

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    if not is_boss(user_id):
        await query.edit_message_text("⛔ Доступ запрещен.")
        return
    data = query.data

    if data == "user_log":
        conn = get_db()
        cur = conn.cursor()
        cur.execute('SELECT telegram_id, username FROM users WHERE telegram_id != ?', (BOSS_ID,))
        users = cur.fetchall()
        conn.close()
        kb = []
        for u in users:
            kb.append([InlineKeyboardButton(f"@{u['username']}", callback_data=f"log_{u['telegram_id']}")])
        await query.edit_message_text("Выберите игрока:", reply_markup=InlineKeyboardMarkup(kb))

    elif data.startswith("log_"):
        target = int(data.split('_')[1])
        kb = [
            [InlineKeyboardButton("За неделю", callback_data=f"period_{target}_7")],
            [InlineKeyboardButton("За месяц", callback_data=f"period_{target}_30")],
            [InlineKeyboardButton("Всё время", callback_data=f"period_{target}_0")],
        ]
        await query.edit_message_text("Выберите период:", reply_markup=InlineKeyboardMarkup(kb))

    elif data.startswith("period_"):
        parts = data.split('_')
        target = int(parts[1])
        days = int(parts[2])
        pdf = generate_pdf_log(target, days)
        await query.message.reply_document(
            document=pdf,
            filename=f"log_{get_user_username(target)}_{datetime.now().strftime('%Y%m%d')}.pdf",
            caption=f"📄 Лог @{get_user_username(target)} за {days if days > 0 else 'все'} дней"
        )
        await query.message.delete()

async def main():
    init_db()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(callback))
    print("Лог-бот запущен...")
    await app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())