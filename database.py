import sqlite3
import hashlib
import os

DB_FILE = "database.db"

def obtener_conexion():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password):
    return hashlib.sha256(password.strip().encode('utf-8')).hexdigest()

def inicializar_db():
    conn = obtener_conexion()
    cursor = conn.cursor()
    
    # Tabla Usuarios
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            nombre_completo TEXT NOT NULL,
            rol TEXT NOT NULL CHECK(rol IN ('admin', 'lector')),
            creado_el DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Tabla Historial de Escaneos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS historial_escaneos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            servicio TEXT NOT NULL,
            version_local TEXT,
            version_prod TEXT,
            estado TEXT,
            dias_ssl TEXT,
            fecha DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Tabla Auditoría de Usuarios
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS auditoria_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL,
            accion TEXT NOT NULL,
            detalle TEXT,
            fecha DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Usuarios base
    cursor.execute("SELECT id FROM usuarios WHERE LOWER(username) = 'admin'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO usuarios (username, password_hash, nombre_completo, rol) VALUES (?, ?, ?, ?)",
            ("admin", hash_password("admin123"), "Administrador del Sistema", "admin")
        )

    cursor.execute("SELECT id FROM usuarios WHERE LOWER(username) = 'lector'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO usuarios (username, password_hash, nombre_completo, rol) VALUES (?, ?, ?, ?)",
            ("lector", hash_password("lector123"), "Usuario Lector / Auditor", "lector")
        )

    conn.commit()
    conn.close()

def verificar_credenciales(username, password):
    inicializar_db()
    user_clean = username.strip().lower()
    pass_clean = password.strip()
    
    conn = obtener_conexion()
    cursor = conn.cursor()
    pass_hash = hash_password(pass_clean)
    
    cursor.execute(
        "SELECT username, nombre_completo, rol FROM usuarios WHERE LOWER(username) = ? AND password_hash = ?",
        (user_clean, pass_hash)
    )
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    return None

def cambiar_password(username, pass_actual, pass_nueva):
    inicializar_db()
    if not pass_nueva.strip():
        return False, "La nueva contraseña no puede estar vacía."
        
    user_clean = username.strip().lower()
    conn = obtener_conexion()
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT id FROM usuarios WHERE LOWER(username) = ? AND password_hash = ?",
        (user_clean, hash_password(pass_actual))
    )
    if not cursor.fetchone():
        conn.close()
        return False, "La contraseña actual es incorrecta."
    
    cursor.execute(
        "UPDATE usuarios SET password_hash = ? WHERE LOWER(username) = ?",
        (hash_password(pass_nueva), user_clean)
    )
    conn.commit()
    conn.close()
    return True, "🔑 Contraseña actualizada correctamente."

def resetear_password_admin(username_target, nueva_password):
    inicializar_db()
    if not nueva_password.strip():
        return False, "La nueva contraseña no puede estar vacía."
        
    user_clean = username_target.strip().lower()
    conn = obtener_conexion()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM usuarios WHERE LOWER(username) = ?", (user_clean,))
    if not cursor.fetchone():
        conn.close()
        return False, "El usuario no existe."
        
    cursor.execute(
        "UPDATE usuarios SET password_hash = ? WHERE LOWER(username) = ?",
        (hash_password(nueva_password), user_clean)
    )
    conn.commit()
    conn.close()
    return True, f"🔑 Contraseña para '{user_clean}' restablecida correctamente."

def agregar_usuario(username, password, nombre_completo, rol):
    inicializar_db()
    user_clean = username.strip().lower()
    pass_clean = password.strip()
    
    conn = obtener_conexion()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO usuarios (username, password_hash, nombre_completo, rol) VALUES (?, ?, ?, ?)",
            (user_clean, hash_password(pass_clean), nombre_completo.strip(), rol)
        )
        conn.commit()
        conn.close()
        return True, "Usuario creado exitosamente."
    except sqlite3.IntegrityError:
        conn.close()
        return False, "El nombre de usuario ya existe."

def listar_usuarios():
    inicializar_db()
    conn = obtener_conexion()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, nombre_completo, rol, creado_el FROM usuarios")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# --- FUNCIONES DE AUDITORÍA E HISTORIAL ---

def registrar_log(usuario, accion, detalle=""):
    inicializar_db()
    conn = obtener_conexion()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO auditoria_logs (usuario, accion, detalle) VALUES (?, ?, ?)",
        (usuario, accion, detalle)
    )
    conn.commit()
    conn.close()

def obtener_logs(limit=100):
    inicializar_db()
    conn = obtener_conexion()
    cursor = conn.cursor()
    cursor.execute("SELECT usuario, accion, detalle, fecha FROM auditoria_logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def registrar_historial_escaneo(servicio, v_local, v_prod, estado, dias_ssl="-"):
    inicializar_db()
    conn = obtener_conexion()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO historial_escaneos (servicio, version_local, version_prod, estado, dias_ssl) VALUES (?, ?, ?, ?, ?)",
        (servicio, str(v_local), str(v_prod), estado, str(dias_ssl))
    )
    conn.commit()
    conn.close()

def obtener_historial_escaneos(limit=100):
    inicializar_db()
    conn = obtener_conexion()
    cursor = conn.cursor()
    cursor.execute("SELECT servicio, version_local, version_prod, estado, dias_ssl, fecha FROM historial_escaneos ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

inicializar_db()