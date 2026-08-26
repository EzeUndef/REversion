import streamlit as st
from database import verificar_credenciales, cambiar_password

def requerir_autenticacion():
    if "autenticado" not in st.session_state:
        st.session_state["autenticado"] = False
        st.session_state["usuario"] = None
        st.session_state["rol"] = None
        st.session_state["nombre"] = None

    if not st.session_state["autenticado"]:
        st.markdown("<h2 style='text-align: center;'>🛡️ REversion - Iniciar Sesión</h2>", unsafe_allow_html=True)
        
        _, col_center, _ = st.columns([1, 1.5, 1])
        with col_center:
            with st.form("form_login"):
                user_input = st.text_input("Usuario")
                pass_input = st.text_input("Contraseña", type="password")
                submit = st.form_submit_button("🔑 Entrar", use_container_width=True)

                if submit:
                    datos_user = verificar_credenciales(user_input, pass_input)
                    if datos_user:
                        st.session_state["autenticado"] = True
                        st.session_state["usuario"] = datos_user["username"]
                        st.session_state["rol"] = datos_user["rol"]
                        st.session_state["nombre"] = datos_user["nombre_completo"]
                        st.success(f"Bienvenido {datos_user['nombre_completo']}")
                        st.rerun()
                    else:
                        st.error("🚨 Usuario o contraseña incorrectos.")
        st.stop()
    else:
        with st.sidebar:
            st.markdown(f"👤 **{st.session_state['nombre']}**")
            st.caption(f"Rol: `{st.session_state['rol'].upper()}`")
            
            # --- AUTOSERVICIO DE PERFIL ---
            with st.expander("🔐 Cambiar Contraseña"):
                with st.form("form_change_pass", clear_on_submit=True):
                    p_actual = st.text_input("Contraseña Actual", type="password")
                    p_nueva = st.text_input("Nueva Contraseña", type="password")
                    p_nueva2 = st.text_input("Confirmar Nueva", type="password")
                    btn_change = st.form_submit_button("💾 Guardar", use_container_width=True)

                    if btn_change:
                        if not p_actual or not p_nueva:
                            st.error("Completa todos los campos.")
                        elif p_nueva != p_nueva2:
                            st.error("Las nuevas contraseñas no coinciden.")
                        else:
                            ok, msg = cambiar_password(st.session_state["usuario"], p_actual, p_nueva)
                            if ok:
                                st.success(msg)
                            else:
                                st.error(msg)

            if st.button("🚪 Cerrar Sesión", use_container_width=True):
                st.session_state["autenticado"] = False
                st.session_state["usuario"] = None
                st.session_state["rol"] = None
                st.session_state["nombre"] = None
                st.rerun()
            st.divider()