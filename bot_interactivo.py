import os
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from supabase import create_client, Client

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
ADMIN_CHAT_ID = str(os.environ["ADMIN_CHAT_ID"])  # Tu ID numérico de Telegram

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    nombre = update.effective_user.first_name

    # Registrar usuario con 3 días de prueba gratis automática
    existe = supabase.table("suscriptores").select("*").eq("chat_id", chat_id).execute()
    if not existe.data:
        prueba_hasta = (datetime.utcnow() + timedelta(days=3)).isoformat()
        supabase.table("suscriptores").insert({
            "chat_id": chat_id,
            "nombre": nombre,
            "palabras_clave": "software, computadoras",
            "fecha_expiracion": prueba_hasta
        }).execute()
        msg_extra = "🎁 <b>¡Tienes 3 días de prueba GRATIS activados!</b>"
    else:
        msg_extra = "👋 ¡Bienvenido de vuelta!"

    texto = (
        f"Hola <b>{nombre}</b>, soy tu radar inteligente de compras públicas del <b>SERCOP</b>.\n\n"
        f"{msg_extra}\n\n"
        f"<b>Comandos disponibles:</b>\n"
        f"🔹 /filtros <code>palabra1, palabra2</code> — Configura qué procesos quieres recibir.\n"
        f"🔹 /estado — Revisa tus filtros actuales y días restantes de suscripción.\n"
        f"🔹 /suscribir — Planes y métodos de pago para mantener tus alertas activas.\n"
        f"🆔 Tu ID de cliente es: <code>{chat_id}</code>"
    )
    await update.message.reply_text(texto, parse_mode="HTML")

async def configurar_filtros(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    if not context.args:
        await update.message.reply_text(
            "⚠️ Escribe tus palabras clave separadas por coma.\n"
            "Ejemplo: <code>/filtros fibra optica, servidores, cctv, cableado</code>",
            parse_mode="HTML"
        )
        return

    nuevas_kw = " ".join(context.args)
    supabase.table("suscriptores").update({"palabras_clave": nuevas_kw}).eq("chat_id", chat_id).execute()
    await update.message.reply_text(
        f"✅ <b>Filtros actualizados:</b>\n<code>{nuevas_kw}</code>\n\n"
        f"Recibirás alertas automáticas cada vez que el SERCOP publique procesos relacionados.",
        parse_mode="HTML"
    )

async def estado(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    res = supabase.table("suscriptores").select("*").eq("chat_id", chat_id).execute()
    if not res.data:
        await update.message.reply_text("Usa /start primero para registrarte.")
        return

    user = res.data[0]
    exp = datetime.fromisoformat(user["fecha_expiracion"].replace("Z", ""))
    activo = exp > datetime.utcnow()
    estado_txt = f"🟢 ACTIVA hasta {exp.strftime('%Y-%m-%d')}" if activo else "🔴 VENCIDA"

    await update.message.reply_text(
        f"📊 <b>Estado de tu Cuenta</b>\n\n"
        f"• <b>Suscripción:</b> {estado_txt}\n"
        f"• <b>Tus filtros:</b> <code>{user['palabras_clave']}</code>\n"
        f"• <b>ID Cliente:</b> <code>{chat_id}</code>",
        parse_mode="HTML"
    )

async def suscribir(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    texto = (
        f"💎 <b>PLAN PRO — ALERTAS SERCOP IA ($15 / mes)</b>\n\n"
        f"✅ Monitoreo automático cada 30 minutos.\n"
        f"✅ Filtros ilimitados por palabras clave y CPC.\n"
        f"✅ Resumen ejecutivo con Inteligencia Artificial en cada proceso.\n\n"
        f"💳 <b>Formas de Pago (Activación inmediata):</b>\n"
        f"1️⃣ <b>Transferencia / Deuna (Banco Pichincha):</b>\n"
        f"   Cuenta Ahorros: <code>XXXXXXXXXX</code> | C.I.: <code>XXXXXXXXXX</code>\n"
        f"2️⃣ <b>Tarjeta de Crédito / Débito (PayPhone / Stripe):</b>\n"
        f"   👉 https://tu-enlace-de-pago-gratis.com\n\n"
        f"📩 <i>Envía el comprobante a @TuUsuarioAdmin indicando tu ID:</i> <code>{chat_id}</code>"
    )
    await update.message.reply_text(texto, parse_mode="HTML")

async def activar_cliente(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando exclusivo para ti (Admin): /activar 123456789 30"""
    if str(update.effective_chat.id) != ADMIN_CHAT_ID:
        return

    try:
        cliente_id = context.args[0]
        dias = int(context.args[1])
        nueva_fecha = (datetime.utcnow() + timedelta(days=dias)).isoformat()
        
        supabase.table("suscriptores").update({"fecha_expiracion": nueva_fecha}).eq("chat_id", cliente_id).execute()
        
        await update.message.reply_text(f"✅ Cliente <code>{cliente_id}</code> activado por {dias} días.", parse_mode="HTML")
        await context.bot.send_message(
            chat_id=cliente_id,
            text=f"🎉 <b>¡Pago confirmado!</b> Tu suscripción PRO está activa por <b>{dias} días</b>.",
            parse_mode="HTML"
        )
    except Exception as e:
        await update.message.reply_text(f"Uso correcto: <code>/activar ID_CLIENTE DIAS</code>\nError: {e}", parse_mode="HTML")

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("filtros", configurar_filtros))
    app.add_handler(CommandHandler("estado", estado))
    app.add_handler(CommandHandler("suscribir", suscribir))
    app.add_handler(CommandHandler("activar", activar_cliente))
    
    print("Bot escuchando comandos...")
    app.run_polling()

if __name__ == "__main__":
    main()
