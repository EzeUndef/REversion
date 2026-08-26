import streamlit as st
import json
import os
import hashlib

USERS_FILE = "users.json"

def cargar_usuarios():
    if not os.path.exists(USERS_FILE):
        st.error(f"🚨 No se encontró el archivo de usuarios '{USERS_FILE}'.")
        st.stop()
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def generar_hash(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def requerir_autenticacion():
    if "autenticado" not in st.session_state:
        st.session_state["autenticado"] = False

    if not st.session_state["autenticado"]:
        st.title("🛡️ REversion - Control de Acceso")
        st.subheader("Inicia sesión para acceder al panel")
        
        col_login, _ = st.columns([1, 2])
        with col_login:
            with st.form("form_login"):
                usuario_raw = st.text_input("Usuario")
                password_raw = st.text_input("Contraseña", type="password")
                btn_login = st.form_submit_button("🔑 Iniciar Sesión", use_container_width=True)

                if btn_login:
                    usuarios = cargar_usuarios()
                    
                    # Limpiar espacios y normalizar usuario a minúsculas
                    user = usuario_raw.strip().lower()
                    pwd = password_raw.strip()
                    hash_ingresado = generar_hash(pwd)

                    if user in usuarios:
                        data_user = usuarios[user]
                        pwd_guardada = data_user.get("password") or data_user.get("hash_password")
                        
                        # Validar tanto si está en Hash como si está en texto plano
                        if pwd_guardada == hash_ingresado or pwd_guardada == pwd:
                            st.session_state["autenticado"] = True
                            st.session_state["usuario_actual"] = data_user.get("nombre", user)
                            st.success("✅ Acceso concedido")
                            st.rerun()
                        else:
                            st.error("🚨 Contraseña incorrecta")
                    else:
                        st.error("🚨 Usuario no encontrado")
        
        st.stop()

    # Barra lateral con usuario activo
    with st.sidebar:
        st.markdown("### 👤 Usuario Activo")
        st.write(f"**`{st.session_state.get('usuario_actual', 'Usuario')}`**")
        st.divider()
        if st.button("🚪 Cerrar Sesión", use_container_width=True):
            st.session_state["autenticado"] = False
            st.rerun()