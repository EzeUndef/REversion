import importlib
import scanner
importlib.reload(scanner)
import streamlit as st

from auth import requerir_autenticacion
from scanner import (
    cargar_configuracion,
    guardar_configuracion,
    obtener_version_http,
    obtener_version_github,
    comparar_versiones,
    obtener_dias_ssl,
    cargar_notificaciones,
    guardar_notificaciones
)
from reporter import generar_reporte_csv, generar_reporte_excel
from database import (
    agregar_usuario,
    listar_usuarios,
    resetear_password_admin,
    registrar_log,
    obtener_logs,
    registrar_historial_escaneo,
    obtener_historial_escaneos
)
from notifier import enviar_reporte_alertas

st.set_page_config(page_title="REversion", page_icon="🛡️", layout="wide")

requerir_autenticacion()

es_admin = st.session_state.get("rol") == "admin"
usuario_actual = st.session_state.get("usuario", "anonimo")

if es_admin:
    tab_tablero, tab_admin, tab_users, tab_notif, tab_audit = st.tabs([
        "📊 Tablero de Control", 
        "⚙️ Gestión de Servicios", 
        "👥 Usuarios",
        "🔔 Notificaciones",
        "📜 Historial y Auditoría"
    ])
else:
    tab_tablero = st.container()

sistemas = cargar_configuracion()
config_notif = cargar_notificaciones()

# ==========================================
# PESTAÑA 1: TABLERO DE CONTROL
# ==========================================
with tab_tablero:
    st.title("🛡️ REversion - Monitor de Versiones & SSL")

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
            dias_ssl = obtener_dias_ssl(url_sys)
        else:
            version_local = "-"
            ip_o_url = "Manual / Desarrollo"
            dias_ssl = "-"

        if sys.get("version_prod"):
            version_prod = sys["version_prod"]
        elif sys.get("repo"):
            version_prod = obtener_version_github(sys["repo"])
        else:
            version_prod = "N/A"

        estado_tipo = comparar_versiones(version_local, version_prod)
        
        if estado_tipo == "prod":
            cant_prod += 1
        elif estado_tipo == "alerta":
            cant_alertas += 1
        elif estado_tipo == "aldia":
            cant_al_dia += 1
        else:
            cant_desactualizados += 1

        # Registrar escaneo en DB
        registrar_historial_escaneo(nombre_sys, version_local, version_prod, estado_tipo, dias_ssl)

        resultados.append({
            "nombre": nombre_sys,
            "url": url_sys,
            "ip_o_url": ip_o_url,
            "v_local": version_local,
            "v_prod": version_prod,
            "estado": estado_tipo,
            "dias_ssl": dias_ssl
        })

    col_reload, col_csv, col_excel, col_alert = st.columns([1.5, 1.5, 1.5, 2])
    
    with col_reload:
        if st.button("🔄 Recargar", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    with col_csv:
        csv_bytes = generar_reporte_csv(resultados)
        st.download_button("📄 CSV", data=csv_bytes, file_name="reporte_sistemas.csv", mime="text/csv", use_container_width=True)

    with col_excel:
        excel_bytes = generar_reporte_excel(resultados)
        if excel_bytes:
            st.download_button("📊 Excel", data=excel_bytes, file_name="reporte_sistemas.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)

    with col_alert:
        if st.button("🔔 Enviar Alerta Webhook", use_container_width=True):
            exito, msg = enviar_reporte_alertas(resultados, config_notif)
            if exito:
                st.success(msg)
                registrar_log(usuario_actual, "ENVIAR_ALERTA", "Notificación manual disparada a webhook")
            else:
                st.warning(msg)

    st.divider()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("📦 Total Sistemas", len(sistemas))
    m2.metric("✅ Al Día", cant_al_dia)
    m3.metric("🚨 Desactualizados", cant_desactualizados)
    m4.metric("ℹ️ Registro Prod / ⚠️ Alertas", f"{cant_prod} / {cant_alertas}")

    st.divider()

    col_busqueda, col_filtro = st.columns([2, 1])
    with col_busqueda:
        termino_busqueda = st.text_input("🔍 Buscar por nombre o URL/IP:", placeholder="Ej: Portainer, 172.25...")
    with col_filtro:
        filtro_estado = st.selectbox(
            "🎯 Filtrar por Estado:",
            ["Todos", "✅ Al Día", "🚨 Desactualizados", "⚠️ Alertas / Errores", "ℹ️ Registro Prod"]
        )

    resultados_filtrados = []
    for r in resultados:
        match_texto = (
            termino_busqueda.lower() in r["nombre"].lower() or 
            termino_busqueda.lower() in r["ip_o_url"].lower()
        )

        match_estado = False
        if filtro_estado == "Todos":
            match_estado = True
        elif filtro_estado == "✅ Al Día" and r["estado"] == "aldia":
            match_estado = True
        elif filtro_estado == "🚨 Desactualizados" and r["estado"] == "desactualizado":
            match_estado = True
        elif filtro_estado == "⚠️ Alertas / Errores" and r["estado"] == "alerta":
            match_estado = True
        elif filtro_estado == "ℹ️ Registro Prod" and r["estado"] == "prod":
            match_estado = True

        if match_texto and match_estado:
            resultados_filtrados.append(r)

    st.divider()

    c1, c2, c3, c4, c5 = st.columns([3, 2, 2, 2, 2])
    c1.subheader("Servicio")
    c2.subheader("Versión Local")
    c3.subheader("Versión Productiva")
    c4.subheader("Estado")
    c5.subheader("Cert. SSL")

    st.divider()

    if not resultados_filtrados:
        st.info("ℹ️ No se encontraron servicios que coincidan con la búsqueda o filtro.")
    else:
        for res in resultados_filtrados:
            col1, col2, col3, col4, col5 = st.columns([3, 2, 2, 2, 2])
            if res["url"]:
                col1.markdown(f"**[{res['nombre']}]({res['url']})** (`{res['ip_o_url']}`)")
            else:
                col1.write(f"**{res['nombre']}** (`{res['ip_o_url']}`)")
                
            col2.write(f"`{res['v_local']}`")
            col3.write(f"`{res['v_prod']}`")
            
            if res["estado"] == "prod":
                col4.info("ℹ️ Registro Prod")
            elif res["estado"] == "alerta":
                col4.warning(f"⚠️ {res['v_local']}")
            elif res["estado"] == "aldia":
                col4.success("✅ Al día")
            else:
                col4.error("🚨 Desactualizado")

            # Formateo de columna SSL
            ssl_val = res["dias_ssl"]
            if isinstance(ssl_val, int):
                if ssl_val < 15:
                    col5.error(f"🚨 {ssl_val} días")
                elif ssl_val < 30:
                    col5.warning(f"⚠️ {ssl_val} días")
                else:
                    col5.success(f"🟢 {ssl_val} días")
            else:
                col5.write(f"`{ssl_val}`")

# ==========================================
# PESTAÑAS SOLO PARA ADMINISTRADORES
# ==========================================
if es_admin:
    # --- PESTAÑA 2: GESTIÓN DE SERVICIOS ---
    with tab_admin:
        st.title("⚙️ Administración de Servicios")

        st.subheader("➕ Agregar Nuevo Servicio")
        with st.form("form_nuevo_servicio", clear_on_submit=True):
            col_n1, col_n2 = st.columns(2)
            nuevo_nombre = col_n1.text_input("Nombre del Servicio*", placeholder="Ej: Portainer")
            nuevo_metodo = col_n2.selectbox("Método de Escaneo*", ["http", "manual"])

            col_n3, col_n4 = st.columns(2)
            nueva_url = col_n3.text_input("URL / IP:Puerto", placeholder="https://172.25.30.XXX:9000")
            nuevo_repo = col_n4.text_input("Repositorio GitHub (Opcional)", placeholder="portainer/portainer")

            col_n5, col_n6 = st.columns(2)
            nuevos_prefijos = col_n5.text_input("Prefijos de versión válidos", value="1., 2., 3., 4., 5.")
            nueva_v_prod = col_n6.text_input("Versión Prod Manual (Opcional)", placeholder="Ej: 2.19.4")

            btn_agregar = st.form_submit_button("💾 Guardar Nuevo Servicio")

            if btn_agregar:
                if not nuevo_nombre:
                    st.error("🚨 El nombre es obligatorio.")
                else:
                    lista_prefijos = [p.strip() for p in nuevos_prefijos.split(",") if p.strip()]
                    nuevo_item = {"nombre": nuevo_nombre, "metodo": nuevo_metodo}
                    if nueva_url: nuevo_item["url"] = nueva_url
                    if nuevo_repo: nuevo_item["repo"] = nuevo_repo
                    if nuevo_metodo == "http" and lista_prefijos: nuevo_item["prefijos"] = lista_prefijos
                    if nueva_v_prod: nuevo_item["version_prod"] = nueva_v_prod

                    sistemas.append(nuevo_item)
                    guardar_configuracion(sistemas)
                    registrar_log(usuario_actual, "CREAR_SERVICIO", f"Servicio creado: {nuevo_nombre}")
                    st.success(f"✅ Servicio '{nuevo_nombre}' agregado correctamente.")
                    st.rerun()

        st.divider()

        st.subheader("📋 Lista de Servicios Configurados")
        for i, sys in enumerate(sistemas):
            with st.expander(f"📌 {sys.get('nombre', 'Sin nombre')}"):
                col_e1, col_e2 = st.columns([4, 1])
                with col_e1:
                    st.json(sys)
                with col_e2:
                    if st.button("🗑️ Eliminar", key=f"btn_del_{i}"):
                        nombre_eliminado = sistemas[i].get("nombre")
                        sistemas.pop(i)
                        guardar_configuracion(sistemas)
                        registrar_log(usuario_actual, "ELIMINAR_SERVICIO", f"Servicio eliminado: {nombre_eliminado}")
                        st.warning(f"Servicio eliminado.")
                        st.rerun()

    # --- PESTAÑA 3: GESTIÓN DE USUARIOS ---
    with tab_users:
        st.title("👥 Gestión de Usuarios")

        col_u_crear, col_u_reset = st.columns(2)

        with col_u_crear:
            st.subheader("➕ Crear Nuevo Usuario")
            with st.form("form_nuevo_usuario", clear_on_submit=True):
                u_nombre = st.text_input("Nombre Completo*")
                u_user = st.text_input("Nombre de Usuario*")
                u_pass = st.text_input("Contraseña*", type="password")
                u_rol = st.selectbox("Rol*", ["lector", "admin"])

                btn_crear_u = st.form_submit_button("💾 Crear Usuario", use_container_width=True)

                if btn_crear_u:
                    if not u_nombre or not u_user or not u_pass:
                        st.error("🚨 Todos los campos son obligatorios.")
                    else:
                        exito, msg = agregar_usuario(u_user, u_pass, u_nombre, u_rol)
                        if exito:
                            registrar_log(usuario_actual, "CREAR_USUARIO", f"Usuario creado: {u_user} (Rol: {u_rol})")
                            st.success(f"✅ {msg}")
                            st.rerun()
                        else:
                            st.error(f"🚨 {msg}")

        with col_u_reset:
            st.subheader("🔄 Restablecer Contraseña")
            lista_u = listar_usuarios()
            opciones_usuarios = [u["username"] for u in lista_u]

            with st.form("form_reset_pass_admin", clear_on_submit=True):
                user_a_resetear = st.selectbox("Seleccionar Usuario", opciones_usuarios)
                pass_nueva_admin = st.text_input("Nueva Contraseña Temporal*", type="password")
                btn_reset = st.form_submit_button("🔑 Resetear Contraseña", use_container_width=True)

                if btn_reset:
                    if not pass_nueva_admin:
                        st.error("🚨 Ingresa la nueva contraseña.")
                    else:
                        exito, msg = resetear_password_admin(user_a_resetear, pass_nueva_admin)
                        if exito:
                            registrar_log(usuario_actual, "RESET_PASSWORD", f"Clave restablecida para: {user_a_resetear}")
                            st.success(msg)
                        else:
                            st.error(msg)

        st.divider()

        st.subheader("📋 Usuarios Registrados")
        st.dataframe(lista_u, use_container_width=True)

    # --- PESTAÑA 4: NOTIFICACIONES ---
    with tab_notif:
        st.title("🔔 Configuración de Notificaciones Automáticas")

        with st.form("form_notificaciones"):
            notif_activo = st.checkbox("Activar Notificaciones Automáticas", value=config_notif.get("activo", False))
            notif_tipo = st.selectbox("Canal de Destino", ["slack", "telegram"], index=0 if config_notif.get("tipo") == "slack" else 1)

            st.subheader("⚙️ Credenciales del Canal")
            if notif_tipo == "slack":
                webhook_url = st.text_input("Webhook URL", value=config_notif.get("webhook_url", ""))
                bot_token = ""
                chat_id = ""
            else:
                webhook_url = ""
                bot_token = st.text_input("Telegram Bot Token", value=config_notif.get("bot_token", ""))
                chat_id = st.text_input("Telegram Chat ID", value=config_notif.get("chat_id", ""))

            btn_guardar_n = st.form_submit_button("💾 Guardar Configuración")

            if btn_guardar_n:
                nueva_config = {
                    "activo": notif_activo,
                    "tipo": notif_tipo,
                    "webhook_url": webhook_url,
                    "bot_token": bot_token,
                    "chat_id": chat_id
                }
                guardar_notificaciones(nueva_config)
                registrar_log(usuario_actual, "UPDATE_NOTIF", f"Ajustes de notificación guardados ({notif_tipo})")
                st.success("✅ Configuración guardada.")
                st.rerun()

    # --- PESTAÑA 5: HISTORIAL Y AUDITORÍA ---
    with tab_audit:
        st.title("📜 Historial de Escaneos y Logs de Auditoría")

        subtab_hist, subtab_log = st.tabs(["📊 Capturas de Escaneos", "📋 Logs de Auditoría de Usuarios"])

        with subtab_hist:
            st.subheader("Últimos Escaneos Registrados")
            datos_hist = obtener_historial_escaneos(limit=100)
            st.dataframe(datos_hist, use_container_width=True)

        with subtab_log:
            st.subheader("Registro de Acciones de Administradores")
            datos_logs = obtener_logs(limit=100)
            st.dataframe(datos_logs, use_container_width=True)