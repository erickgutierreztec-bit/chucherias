import telebot
import json
import os
import base64
import requests
from pathlib import Path

# ══════════════════════════════════════════
#  CONFIGURA AQUÍ TU TOKEN DEL BOT
# ══════════════════════════════════════════
TOKEN = "8635082399:AAFePMaoffWl3NAVeCpkLWXb8wKrD76TtOA"
ADMIN_IDS = [1217454172]

bot = telebot.TeleBot(TOKEN)

PRODUCTOS_FILE = "productos.json"
FOTOS_DIR = "fotos"
Path(FOTOS_DIR).mkdir(exist_ok=True)

# ── Helpers ──────────────────────────────
def cargar():
    if not os.path.exists(PRODUCTOS_FILE):
        json.dump([], open(PRODUCTOS_FILE, "w"), ensure_ascii=False)
    return json.load(open(PRODUCTOS_FILE, encoding="utf-8"))

def guardar(data):
    json.dump(data, open(PRODUCTOS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def es_admin(uid):
    return uid in ADMIN_IDS

# ── Estado temporal por usuario ──────────
estado = {}   # {user_id: {paso, nombre, precio, categoria, foto_path}}

CATEGORIAS = ["mujer", "hombre", "accesorios", "oferta"]

# ══════════════════════════════════════════
#  COMANDOS
# ══════════════════════════════════════════

@bot.message_handler(commands=["start", "ayuda"])
def cmd_start(msg):
    if not es_admin(msg.from_user.id):
        return bot.reply_to(msg, "⛔ No tienes permiso.")
    bot.reply_to(msg, (
        "👋 *Bienvenido al panel CHUCHERÍAS* 🛍️\n\n"
        "Comandos disponibles:\n"
        "➕ /nuevo — Agregar producto\n"
        "📋 /lista — Ver productos\n"
        "❌ /eliminar — Eliminar producto\n"
        "💰 /precio — Actualizar precio\n"
        "ℹ️ /ayuda — Ver este menú"
    ), parse_mode="Markdown")


# ── NUEVO PRODUCTO ────────────────────────
@bot.message_handler(commands=["nuevo"])
def cmd_nuevo(msg):
    if not es_admin(msg.from_user.id): return
    estado[msg.from_user.id] = {"paso": "nombre"}
    bot.reply_to(msg, "📝 *Paso 1/4* — Escribe el *nombre* del producto:", parse_mode="Markdown")

@bot.message_handler(func=lambda m: estado.get(m.from_user.id, {}).get("paso") == "nombre")
def paso_nombre(msg):
    uid = msg.from_user.id
    estado[uid]["nombre"] = msg.text
    estado[uid]["paso"] = "precio"
    bot.reply_to(msg, "💰 *Paso 2/4* — Escribe el *precio* (solo números, ej: 35000):", parse_mode="Markdown")

@bot.message_handler(func=lambda m: estado.get(m.from_user.id, {}).get("paso") == "precio")
def paso_precio(msg):
    uid = msg.from_user.id
    if not msg.text.isdigit():
        return bot.reply_to(msg, "⚠️ Solo escribe números, sin puntos ni símbolos.")
    estado[uid]["precio"] = int(msg.text)
    estado[uid]["paso"] = "categoria"
    teclado = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    for c in CATEGORIAS:
        teclado.add(c)
    bot.reply_to(msg, "🗂️ *Paso 3/4* — Elige la *categoría*:", reply_markup=teclado, parse_mode="Markdown")

@bot.message_handler(func=lambda m: estado.get(m.from_user.id, {}).get("paso") == "categoria")
def paso_categoria(msg):
    uid = msg.from_user.id
    if msg.text.lower() not in CATEGORIAS:
        return bot.reply_to(msg, f"⚠️ Elige una de: {', '.join(CATEGORIAS)}")
    estado[uid]["categoria"] = msg.text.lower()
    estado[uid]["paso"] = "foto"
    bot.reply_to(msg, "📸 *Paso 4/4* — Envía la *foto* del producto:", parse_mode="Markdown",
                 reply_markup=telebot.types.ReplyKeyboardRemove())

@bot.message_handler(content_types=["photo"],
                     func=lambda m: estado.get(m.from_user.id, {}).get("paso") == "foto")
def paso_foto(msg):
    uid = msg.from_user.id
    e = estado[uid]

    # Descargar foto
    file_id = msg.photo[-1].file_id
    file_info = bot.get_file(file_id)
    foto_bytes = bot.download_file(file_info.file_path)
    foto_b64 = base64.b64encode(foto_bytes).decode()

    productos = cargar()
    nuevo_id = max((p["id"] for p in productos), default=0) + 1
    productos.append({
        "id": nuevo_id,
        "nombre": e["nombre"],
        "precio": e["precio"],
        "categoria": e["categoria"],
        "foto": foto_b64,   # guardamos base64
        "badge": "Nuevo"
    })
    guardar(productos)
    del estado[uid]

    bot.reply_to(msg, (
        f"✅ *¡Producto agregado exitosamente!*\n\n"
        f"🏷️ Nombre: {e['nombre']}\n"
        f"💰 Precio: ${e['precio']:,}\n"
        f"🗂️ Categoría: {e['categoria']}\n"
        f"🆔 ID: {nuevo_id}\n\n"
        f"Ya aparece en la tienda 🛍️"
    ), parse_mode="Markdown")


# ── LISTA DE PRODUCTOS ────────────────────
@bot.message_handler(commands=["lista"])
def cmd_lista(msg):
    if not es_admin(msg.from_user.id): return
    prods = cargar()
    if not prods:
        return bot.reply_to(msg, "📭 No hay productos aún. Usa /nuevo para agregar.")
    texto = "📋 *Lista de productos CHUCHERÍAS:*\n\n"
    for p in prods:
        texto += f"🆔 {p['id']} | *{p['nombre']}* | ${p['precio']:,} | {p['categoria']}\n"
    bot.reply_to(msg, texto, parse_mode="Markdown")


# ── ELIMINAR ──────────────────────────────
@bot.message_handler(commands=["eliminar"])
def cmd_eliminar(msg):
    if not es_admin(msg.from_user.id): return
    estado[msg.from_user.id] = {"paso": "eliminar"}
    bot.reply_to(msg, "🗑️ Escribe el *ID* del producto que quieres eliminar.\n(Usa /lista para ver los IDs)", parse_mode="Markdown")

@bot.message_handler(func=lambda m: estado.get(m.from_user.id, {}).get("paso") == "eliminar")
def paso_eliminar(msg):
    uid = msg.from_user.id
    if not msg.text.isdigit():
        return bot.reply_to(msg, "⚠️ Solo escribe el número del ID.")
    pid = int(msg.text)
    prods = cargar()
    nueva = [p for p in prods if p["id"] != pid]
    if len(nueva) == len(prods):
        return bot.reply_to(msg, f"⚠️ No encontré producto con ID {pid}.")
    guardar(nueva)
    del estado[uid]
    bot.reply_to(msg, f"✅ Producto ID {pid} eliminado correctamente.")


# ── ACTUALIZAR PRECIO ─────────────────────
@bot.message_handler(commands=["precio"])
def cmd_precio(msg):
    if not es_admin(msg.from_user.id): return
    estado[msg.from_user.id] = {"paso": "precio_id"}
    bot.reply_to(msg, "💰 Escribe el *ID* del producto a actualizar:", parse_mode="Markdown")

@bot.message_handler(func=lambda m: estado.get(m.from_user.id, {}).get("paso") == "precio_id")
def paso_precio_id(msg):
    uid = msg.from_user.id
    if not msg.text.isdigit(): return bot.reply_to(msg, "⚠️ Solo números.")
    estado[uid]["pid"] = int(msg.text)
    estado[uid]["paso"] = "precio_nuevo"
    bot.reply_to(msg, "💵 Escribe el *nuevo precio*:", parse_mode="Markdown")

@bot.message_handler(func=lambda m: estado.get(m.from_user.id, {}).get("paso") == "precio_nuevo")
def paso_precio_nuevo(msg):
    uid = msg.from_user.id
    if not msg.text.isdigit(): return bot.reply_to(msg, "⚠️ Solo números.")
    pid = estado[uid]["pid"]
    nuevo_precio = int(msg.text)
    prods = cargar()
    found = False
    for p in prods:
        if p["id"] == pid:
            p["precio"] = nuevo_precio
            found = True
            nombre = p["nombre"]
            break
    if not found:
        return bot.reply_to(msg, f"⚠️ No encontré producto con ID {pid}.")
    guardar(prods)
    del estado[uid]
    bot.reply_to(msg, f"✅ Precio de *{nombre}* actualizado a ${nuevo_precio:,}", parse_mode="Markdown")


# ══════════════════════════════════════════
print("🤖 Bot CHUCHERÍAS corriendo...")
bot.infinity_polling()