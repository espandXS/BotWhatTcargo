import streamlit as st
import google.generativeai as genai
import gspread
import json
import hashlib
from oauth2client.service_account import ServiceAccountCredentials
from PIL import Image
import io

# --- CONFIGURACIÓN ---
st.set_page_config(page_title="Control de Transferencias - MEGA", layout="wide")

# Cargar Secretos (Gemini y Google Auth)
try:
    genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
    google_secrets = dict(st.secrets["google_auth"])
    model = genai.GenerativeModel('gemini-1.5-flash')
except Exception as e:
    st.error("Error al cargar secretos. Verifica la configuración en Streamlit Cloud.")

# --- FUNCIONES ---
def generar_hash(datos_binarios):
    return hashlib.sha256(datos_binarios).hexdigest()

def conectar_sheet():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_dict(google_secrets, scope)
    client = gspread.authorize(creds)
    return client.open_by_url("https://docs.google.com/spreadsheets/d/1igtWE_6vJONeVTXux9CT3N0fMIkTF4x88DPgbE5Yd8k/edit").sheet1

def procesar_comprobante(archivo_binario, texto_mensaje):
    # Convertir a imagen para Gemini
    img = Image.open(io.BytesIO(archivo_binario))
    
    prompt = f"""
    Analiza este comprobante y el texto del chat: "{texto_mensaje}".
    Extrae los datos en este formato JSON:
    {{
        "fecha": "DD/MM/AAAA",
        "monto": numero,
        "vendedor": "nombre",
        "sucursal": "Salta/Jujuy/Cordoba",
        "operacion": "id o numero de control"
    }}
    Si la sucursal no está clara, dedúcela por el vendedor o contexto regional.
    """
    
    response = model.generate_content([prompt, img])
    # Limpiar respuesta para obtener solo el JSON
    json_text = response.text.replace('```json', '').replace('```', '').strip()
    return json.loads(json_text)

# --- INTERFAZ ---
st.title("📱 iSwitch - Procesador de Transferencias")
st.write("Subí el archivo de chat o las imágenes directamente.")

uploaded_files = st.file_uploader("Arrastrá los comprobantes aquí", accept_multiple_files=True)

if st.button("Procesar Todo") and uploaded_files:
    sheet = conectar_sheet()
    
    for uploaded_file in uploaded_files:
        bytes_data = uploaded_file.read()
        file_hash = generar_hash(bytes_data)
        
        # Verificar duplicado en la columna E (suponiendo que ahí guardamos el hash)
        existing_hashes = sheet.col_values(6) # Columna F para hashes
        
        if file_hash in existing_hashes:
            st.warning(f"Archivo {uploaded_file.name} ya procesado anteriormente. Omitiendo...")
            continue
            
        with st.spinner(f"Analizando {uploaded_file.name}..."):
            try:
                datos = procesar_comprobante(bytes_data, "Mensaje de WhatsApp") # Aquí iría el texto si lo escaneamos
                # Escribir en Sheet: Fecha, Monto, Vendedor, Sucursal, Operación, Hash
                nueva_fila = [datos['fecha'], datos['monto'], datos['vendedor'], datos['sucursal'], datos['operacion'], file_hash]
                sheet.append_row(nueva_fila)
                st.success(f"✅ {uploaded_file.name} cargado correctamente.")
            except Exception as e:
                st.error(f"Error procesando {uploaded_file.name}: {e}")
