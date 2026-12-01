import os
import requests
from datetime import datetime
from supabase import create_client, Client
from google import genai

# --- CONFIGURACIÓN DESDE SECRETS DE GITHUB ---
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
ai_client = genai.Client(api_key=GEMINI_API_KEY)

SERCOP_API_URL = "https://datosabiertos.compraspublicas.gob.ec/PLATAFORMA/api/search_ocds"

def enviar_telegram(chat_id: str, texto: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    requests.post(url, json=payload, timeout=15)

def resumir_con_gemini(titulo: str, entidad: str, monto: str) -> str:
    """Usa tu cuota gratuita de Google AI Studio para hacer la alerta irresistible."""
    try:
        prompt = (
            f"Resume en máximo 2 líneas directas y comerciales qué busca comprar el Estado ecuatoriano "
            f"y qué tipo de proveedor puede ganar esto. Sin saludos.\n"
            f"Entidad: {entidad}\nObjeto: {titulo}\nPresupuesto: {monto}"
        )
        response = ai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return response.text.strip()
    except Exception:
        return "Oportunidad detectada en el portal oficial del SERCOP."

def buscar_procesos_sercop(palabra_clave: str):
    anio_actual = datetime.now().year
    params = {
        "year": anio_actual,
        "search": palabra_clave,
        "page": 1
    }
    try:
        res = requests.get(SERCOP_API_URL, params=params, timeout=30)
        if res.status_code == 200:
            return res.json().get("data", [])
    except Exception as e:
        print(f"Error consultando SERCOP para '{palabra_clave}': {e}")
    return []

def ejecutar_rastreo():
    hoy = datetime.utcnow().isoformat()
    
    # 1. Obtener suscriptores con membresía vigente
    resp = supabase.table("suscriptores").select("*").gt("fecha_expiracion", hoy).execute()
    suscriptores = resp.data

    if not suscriptores:
        print("No hay suscriptores activos en este momento.")
        return

    # 2. Agrupar palabras clave únicas para no saturar la API del SERCOP
    palabras_unicas = set()
    for sub in suscriptores:
        if sub.get("palabras_clave"):
            for kw in sub["palabras_clave"].split(","):
                palabras_unicas.add(kw.strip().lower())

    # 3. Consultar SERCOP y notificar
    for kw in palabras_unicas:
        if not kw:
            continue
        procesos = buscar_procesos_sercop(kw)
        
        for proc in procesos[:5]:  # Evaluar los 5 más recientes por palabra clave
            ocid = proc.get("ocid")
            titulo = proc.get("title", "Sin título")
            entidad = proc.get("buyer", "Entidad Pública")
            monto = proc.get("amount", "No especificado")
            fecha_pub = proc.get("date", "")[:10]

            for sub in suscriptores:
                chat_id = str(sub["chat_id"])
                kws_usuario = [k.strip().lower() for k in (sub.get("palabras_clave") or "").split(",")]
                
                if kw in kws_usuario:
                    # Verificar si ya se le envió este proceso a este usuario
                    enviado = supabase.table("historial_envios")\
                        .select("id")\
                        .eq("chat_id", chat_id)\
                        .eq("ocid", ocid)\
                        .execute()
                    
                    if not enviado.data:
                        analisis_ia = resumir_con_gemini(titulo, entidad, str(monto))
                        enlace = f"https://datosabiertos.compraspublicas.gob.ec/PLATAFORMA/ocds/{ocid}"
                        
                        mensaje = (
                            f"🚨 <b>NUEVA LICITACIÓN SERCOP</b>\n"
                            f"🔎 <b>Filtro:</b> #{kw.replace(' ', '_')}\n\n"
                            f"🏛 <b>Entidad:</b> {entidad}\n"
                            f"📋 <b>Objeto:</b> {titulo}\n"
                            f"💰 <b>Monto ref.:</b> ${monto}\n"
                            f"📅 <b>Fecha:</b> {fecha_pub}\n\n"
                            f"🤖 <b>Análisis IA:</b> <i>{analisis_ia}</i>\n\n"
                            f"🔗 <a href='{enlace}'>Ver ficha técnica oficial</a>"
                        )
                        enviar_telegram(chat_id, mensaje)
                        
                        # Registrar envío para no duplicar
                        supabase.table("historial_envios").insert({
                            "chat_id": chat_id,
                            "ocid": ocid
                        }).execute()

if __name__ == "__main__":
    ejecutar_rastreo()
