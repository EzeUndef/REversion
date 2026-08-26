import io
import pandas as pd
from datetime import datetime
import streamlit as st

def generar_reporte_csv(resultados):
    mapeo_estados = {
        "aldia": "Al Día",
        "desactualizado": "Desactualizado",
        "alerta": "Alerta / Error",
        "prod": "Registro Prod"
    }
    
    filas = []
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for r in resultados:
        filas.append({
            "Servicio": r["nombre"],
            "IP / URL": r["ip_o_url"],
            "Versión Local": r["v_local"],
            "Versión Productiva": r["v_prod"],
            "Estado": mapeo_estados.get(r["estado"], r["estado"]),
            "Fecha Reporte": fecha
        })
    
    df = pd.DataFrame(filas)
    return df.to_csv(index=False).encode('utf-8')


def generar_reporte_excel(resultados):
    mapeo_estados = {
        "aldia": "Al Día",
        "desactualizado": "Desactualizado",
        "alerta": "Alerta / Error",
        "prod": "Registro Prod"
    }
    
    filas = []
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for r in resultados:
        filas.append({
            "Servicio": r["nombre"],
            "IP / URL": r["ip_o_url"],
            "Versión Local": r["v_local"],
            "Versión Productiva": r["v_prod"],
            "Estado": mapeo_estados.get(r["estado"], r["estado"]),
            "Fecha Reporte": fecha
        })
    
    df = pd.DataFrame(filas)
    
    output = io.BytesIO()
    try:
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Estado de Servicios')
        output.seek(0)
        return output.getvalue()
    except ModuleNotFoundError:
        st.error("🚨 Falta la librería 'openpyxl'. Ejecuta: pip install openpyxl")
        return None