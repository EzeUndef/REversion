import ssl
import socket
import json
import os
import requests
import urllib3
import re
import time
from datetime import datetime
from urllib.parse import urlparse

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
CACHE_FILE = "cache_versiones.json"
CACHE_TTL = 86400  # Guardar versión de GitHub en caché local por 24 horas

def cargar_cache_github():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def guardar_cache_github(cache):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=4, ensure_ascii=False)
    except Exception:
        pass

def cargar_configuracion(archivo="config.json"):
    if os.path.exists(archivo):
        try:
            with open(archivo, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list): return data
                if isinstance(data, dict): return data.get("servicios", [])
        except Exception:
            return []
    return []

def guardar_configuracion(config, archivo="config.json"):
    try:
        with open(archivo, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        return True
    except Exception:
        return False

def cargar_notificaciones(archivo="notificaciones.json"):
    if os.path.exists(archivo):
        try:
            with open(archivo, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict): return data
                if isinstance(data, list): return {"historial": data, "activo": False}
        except Exception:
            pass
    return {"activo": False, "historial": []}

def guardar_notificaciones(notificaciones, archivo="notificaciones.json"):
    try:
        with open(archivo, "w", encoding="utf-8") as f:
            json.dump(notificaciones, f, indent=4, ensure_ascii=False)
        return True
    except Exception:
        return False

def obtener_version_http(url, prefijos=None, *args, **kwargs):
    """Escanea la versión local instalada en tu red sin instalar nada extra."""
    if not url or url.strip() in ["-", "Manual / Desarrollo", ""]:
        return "-"
    if not url.startswith("http://") and not url.startswith("https://"):
        url = "http://" + url

    try:
        base_url = url.rstrip("/")

        # 1. Caso Wazuh Dashboard (.230)
        if "230" in url or "wazuh" in str(prefijos).lower():
            res = requests.get(url, timeout=5, verify=False, headers=HEADERS)
            match_wazuh = re.search(r'\b(4\.\d+\.\d+)\b', str(res.headers) + "\n" + res.text)
            if match_wazuh:
                return match_wazuh.group(1)

        # 2. Caso Uptime Kuma (Puerto 3999) -> Inspección de assets JS
        if "3999" in url or "kuma" in str(prefijos).lower() or "kuma" in url.lower():
            res_main = requests.get(base_url, timeout=5, verify=False, headers=HEADERS)
            
            # Buscar archivos JavaScript embebidos en el HTML
            js_paths = re.findall(r'src=["\'](/assets/[^"\']+\.js)["\']', res_main.text)
            for path in js_paths:
                try:
                    res_js = requests.get(f"{base_url}{path}", timeout=5, verify=False, headers=HEADERS)
                    # Buscar la propiedad version en el JS comprimido
                    match_ver = re.search(r'["\']?version["\']?\s*:\s*["\']([12]\.\d+\.\d+)["\']', res_js.text, re.IGNORECASE)
                    if match_ver:
                        return match_ver.group(1)
                except Exception:
                    pass

            # Intentar también con manifest.json si existiera
            try:
                res_manifest = requests.get(f"{base_url}/manifest.json", timeout=3, verify=False, headers=HEADERS)
                if res_manifest.status_code == 200:
                    match_m = re.search(r'["\']version["\']\s*:\s*["\']([12]\.\d+\.\d+)["\']', res_manifest.text)
                    if match_m and match_m.group(1) not in ["1.0", "1.0.0"]:
                        return match_m.group(1)
            except Exception:
                pass

        # 3. Búsqueda semántica genérica para otros servicios
        res = requests.get(url, timeout=5, verify=False, headers=HEADERS)
        texto = str(res.headers) + "\n" + res.text
        match_gen = re.findall(r'\b([1-9]\.\d+\.\d+)\b', texto)
        if match_gen:
            return match_gen[0]

        return "No encontrada"
    except Exception:
        return "Error HTTP"

def obtener_version_github(repo_path, *args, **kwargs):
    """Consulta la versión externa 1 sola vez por día y la guarda en caché local."""
    if not repo_path or repo_path.strip() in ["-", ""]:
        return "-"
    
    repo = repo_path.strip('/')
    cache = cargar_cache_github()
    now = time.time()

    # Si existe en caché y fue guardado hace menos de 24 hs, devolverlo
    if repo in cache:
        datos = cache[repo]
        if now - datos.get("timestamp", 0) < CACHE_TTL:
            return datos.get("version", "Desconocida")

    # Si no está en caché o pasaron 24 hs, consultar la versión web de GitHub
    try:
        url_releases = f"https://github.com/{repo}/releases/latest"
        res = requests.get(url_releases, headers=HEADERS, timeout=5, allow_redirects=True)
        if res.status_code == 200:
            tag = res.url.split('/')[-1].lstrip("vV")
            if tag and tag not in ["latest", "releases"]:
                cache[repo] = {"version": tag, "timestamp": now}
                guardar_cache_github(cache)
                return tag

        # Respaldo vía API
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        res_api = requests.get(api_url, headers=HEADERS, timeout=5)
        if res_api.status_code == 200:
            tag = res_api.json().get("tag_name", "Desconocida").lstrip("vV")
            cache[repo] = {"version": tag, "timestamp": now}
            guardar_cache_github(cache)
            return tag
    except Exception:
        pass

    if repo in cache:
        return cache[repo].get("version", "Desconocida")

    return "Desconocida"

def comparar_versiones(v_actual, v_remota):
    invalidos = [
        "-", "Error HTTP", "No encontrada", "Faltan Prefijos", 
        "Sin Release", "Error GitHub", "Desconocida", "Desconocido", 
        "Manual / Desarrollo", "Límite GitHub (403)", "1.0", "", None
    ]
    
    v1_str = str(v_actual).strip() if v_actual else ""
    v2_str = str(v_remota).strip() if v_remota else ""

    if any(inv in v1_str for inv in invalidos if inv) or any(inv in v2_str for inv in invalidos if inv):
        return "Desconocido"

    v1 = v1_str.lstrip("vV")
    v2 = v2_str.lstrip("vV")

    return "Actualizado" if v1 == v2 else "Desactualizado"

def obtener_dias_ssl(url, *args, **kwargs):
    if not url or not url.lower().startswith("https://"): return "-"
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
        port = parsed.port or 443
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with socket.create_connection((hostname, port), timeout=4) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                if not cert: return "Autofirmado"
                if not_after_str := cert.get('notAfter'):
                    expire_date = datetime.strptime(not_after_str, '%b %d %H:%M:%S %Y %Z')
                    return (expire_date - datetime.utcnow()).days
                return "SSL OK"
    except Exception:
        return "Error SSL"
