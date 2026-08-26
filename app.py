import streamlit as st
import requests
import json
import os
import re
import urllib3
from urllib.parse import urljoin

# 1. IMPORTAR MÓDULO DE AUTENTICACIÓN
from auth import requerir_autenticacion

# Desactivar advertencias SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(page_title="REversion", page_icon="🛡️", layout="wide")

# 2. PROTEGER LA APLICACIÓN
requerir_autenticacion()

# ==========================================
# DASHBOARD PRINCIPAL
# ==========================================

st.title("🛡️ REversion - Monitor de Versiones")
st.write("Comparador automático en tiempo real: Versión Local vs. GitHub / Producción Oficial.")

# --- CARGAR CONFIGURACIÓN ---
def cargar_configuracion():
    if not os.path.exists("config.json"):
        st.error("🚨 No se encontró el archivo 'config.json'.")
        st.stop()
    with open("config.json", "r", encoding="utf-8") as f:
        return json.load(f)

# --- CONSULTA HTTP UNIFICADA ---
@st.cache_data(ttl=600)
def obtener_version_http(url, prefijos_validos):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
        'osd-xsrf': 'true',
        'kbn-xsrf': 'true'
    }
    base_url = url.rstrip('/')
    prefijos_tuple = tuple(prefijos_validos) if prefijos_validos else ('1.', '2.', '3.', '4.', '5.')
    ignore_list = {'1.10.0', '2.3.1', '3.8.3', '9.2.2', '1.18.0', '1.0.0', '0.0.0'}

    def extraer_version_de_texto(texto):
        if not texto:
            return None
        matches_key = re.findall(r'["\']?version["\']?\s*[:=]\s*["\']?v?(\d+\.\d+\.\d+)["\']?', texto, re.IGNORECASE)
        for m in matches_key:
            if m.startswith(prefijos_tuple) and m not in ignore_list:
                return m

        matches_general = re.findall(r'\b(\d+\.\d+\.\d+)\b', texto)
        for m in matches_general:
            if m.startswith(prefijos_tuple) and m not in ignore_list:
                return m
        return None

    endpoints = ['', '/api/status', '/status', '/manifest.json', '/site.webmanifest', '/api/version', '/info']
    
    for ep in endpoints:
        try:
            res = requests.get(base_url + ep, timeout=4, headers=headers, verify=False, allow_redirects=True)
            for hk, hv in res.headers.items():
                if any(x in hk.lower() for x in ['version', 'osd', 'kbn']):
                    v = extraer_version_de_texto(str(hv))
                    if v:
                        return v

            if res.status_code == 200:
                try:
                    data = res.json()
                    if isinstance(data, dict) and isinstance(data.get('version'), dict):
                        v_num = data['version'].get('number')
                        if v_num and str(v_num).startswith(prefijos_tuple) and str(v_num) not in ignore_list:
                            return str(v_num).lstrip('v')
                    v_str = extraer_version_de_texto(json.dumps(data))
                    if v_str:
                        return v_str
                except Exception:
                    pass

                v_html = extraer_version_de_texto(res.text)
                if v_html:
                    return v_html
        except Exception:
            pass

    try:
        res_main = requests.get(base_url, timeout=5, headers=headers, verify=False, allow_redirects=True)
        if res_main.status_code == 200:
            scripts = re.findall(r'src=["\']([^"\']+\.js)["\']', res_main.text)
            for script_path in scripts:
                if any(lib in script_path.lower() for lib in ['vendor', 'chart', 'fontawesome', 'bootstrap', 'jquery', 'katex']):
                    continue
                script_url = urljoin(base_url, script_path)
                try:
                    js_res = requests.get(script_url, timeout=3, headers=headers, verify=False)
                    if js_res.status_code == 200:
                        v_js = extraer_version_de_texto(js_res.text)
                        if v_js:
                            return v_js
                except Exception:
                    continue
    except requests.exceptions.ConnectTimeout:
        return "Timeout (Sin respuesta)"
    except requests.exceptions.ConnectionError:
        return "Conexión rechazada (Verifica IP/Puerto)"
    except Exception as e:
        return f"Error: {type(e).__name__}"

    return "No detectada"

# --- CONSULTA GITHUB ---
@st.cache_data(ttl=3600)
def obtener_version_github(repo):
    if not repo:
        return "N/A"
    headers = {'User-Agent': 'Mozilla/5.0'}
    
    try:
        url_release = f"https://github.com/{repo}/releases/latest"
        res_rel = requests.get(url_release, timeout=5, headers=headers, allow_redirects=True)
        
        if res_rel.status_code == 200:
            tag = res_rel.url.split('/')[-1]
            if tag not in ["releases", "tags", repo.split('/')[-1]]:
                return tag.lstrip('v')

        url_tags = f"https://github.com/{repo}/tags"
        res_tags = requests.get(url_tags, timeout=5, headers=headers)
        if res_tags.status_code == 200:
            tags = re.findall(r'/releases/tag/v?(\d+\.\d+\.\d+)', res_tags.text) or re.findall(r'/tag/v?(\d+\.\d+\.\d+)', res_tags.text)
            if tags:
                return tags[0]

        return "No detectada"
    except Exception:
        return "Error Conexión"

# --- PROCESAMIENTO Y RENDERIZADO ---
sistemas = cargar_configuracion()

if st.button("🔄 Recargar Versiones"):
    st.cache_data.clear()

# Recopilar datos
resultados = []
cant_al_dia = 0
cant_desactualizados = 0
cant_alertas = 0
cant_prod = 0

for sys in sistemas:
    metodo = sys.get("metodo", "http")
    prefijos = sys.get("prefijos", ["1.", "2.", "3.", "4.", "5."])
    nombre_sys = sys.get("nombre", "")
    url_sys = sys.get("url", "")
    
    if metodo == "http" and url_sys:
        version_local = obtener_version_http(url_sys, prefijos)
        ip_o_url = url_sys
    else:
        version_local = "-"
        ip_o_url = "Manual / Desarrollo"

    if sys.get("version_prod"):
        version_prod = sys["version_prod"]
    elif sys.get("repo"):
        version_prod = obtener_version_github(sys["repo"])
    else:
        version_prod = "N/A"

    # Clasificación de Estado
    if version_local == "-":
        estado_tipo = "prod"
        cant_prod += 1
    elif any(err in version_local for err in ["Error", "No detectada", "HTTP", "Timeout", "rechazada"]):
        estado_tipo = "alerta"
        cant_alertas += 1
    elif version_local == version_prod:
        estado_tipo = "aldia"
        cant_al_dia += 1
    else:
        estado_tipo = "desactualizado"
        cant_desactualizados += 1

    resultados.append({
        "nombre": nombre_sys,
        "url": url_sys,
        "ip_o_url": ip_o_url,
        "v_local": version_local,
        "v_prod": version_prod,
        "estado": estado_tipo
    })

st.divider()

# --- TARJETAS DE MÉTRICAS (KPIs) ---
m1, m2, m3, m4 = st.columns(4)
m1.metric("📦 Total Sistemas", len(sistemas))
m2.metric("✅ Al Día", cant_al_dia)
m3.metric("🚨 Desactualizados", cant_desactualizados)
m4.metric("ℹ️ Registro Prod / ⚠️ Alertas", f"{cant_prod} / {cant_alertas}")

st.divider()

# --- TABLA DE SERVICIOS ---
c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
c1.subheader("Servicio")
c2.subheader("Versión Local")
c3.subheader("Versión Productiva")
c4.subheader("Estado")

st.divider()

for res in resultados:
    col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
    
    # Enlace clickeable si tiene URL de acceso
    if res["url"]:
        col1.markdown(f"**[{res['nombre']}]({res['url']})** (`{res['ip_o_url']}`)")
    else:
        col1.write(f"**{res['nombre']}** (`{res['ip_o_url']}`)")
        
    col2.write(f"`{res['v_local']}`")
    col3.write(f"`{res['v_prod']}`")
    
    # Renderizado del Badge
    if res["estado"] == "prod":
        col4.info("ℹ️ Registro Prod")
    elif res["estado"] == "alerta":
        col4.warning(f"⚠️ {res['v_local']}")
    elif res["estado"] == "aldia":
        col4.success("✅ Al día")
    else:
        col4.error("🚨 Desactualizado")