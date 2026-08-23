# app.py
# App principal de Streamlit — vista del participante.
# Aquí irá el flujo de: login por código de acceso, formulario de carga de
# resultados por analito, y visualización de resultados propios / anonimizados
# de otros participantes.
#
# Estructura pendiente de implementar (ver CLAUDE.md):
# - Confirmación de llegada de muestra
# - Carga de resultados (borrador + envío final)
# - Resultados propios y comparación anonimizada
# - Corrección puntual (informe preliminar)

from pathlib import Path

import streamlit as st

from src.auth import ArchivoParticipantesError, validar_codigo
from src.repositorio_datos import RepositorioDatosError, obtener_registro_participante

RUTA_ASSETS = Path(__file__).resolve().parent / "assets"

# Color institucional extraído del logo del ICA (verde predominante), usado
# como color del borde de la pantalla de login.
COLOR_BORDE_ICA = "#2e7331"


def mostrar_login() -> None:
    """Muestra la pantalla de login: logos institucionales, encabezados
    del esquema y de la plataforma, y el formulario de código de acceso.

    Si el código es válido, guarda en st.session_state los datos del
    participante (nombre, código público, código real y su registro en
    el esquema) para que el resto de la app no tenga que pedirlo de
    nuevo en cada interacción.
    """
    st.markdown(
        f"""
        <style>
        [data-testid="stAppViewContainer"] {{
            border: 25px solid {COLOR_BORDE_ICA};
        }}
        h1, h2, h3, .stCaption, [data-testid="stCaptionContainer"] {{
            text-align: center;
        }}
        h1 {{
            margin-top: -2rem;
        }}
        [data-testid="stImage"] {{
            display: flex !important;
            justify-content: center;
            align-items: center;
            width: 100% !important;
            height: 220px;
        }}
        [data-testid="stImage"] img {{
            height: 220px;
            width: auto;
            object-fit: contain;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.image(str(RUTA_ASSETS / "logo_ica.png"), use_container_width=True)

    st.title("Comparación interlaboratorio")
    st.markdown(
        "<h3 style='text-align: center;'>ICA-2026-CI-01</h3>",
        unsafe_allow_html=True,
    )
    st.subheader("Plataforma de gestión de comparación interlaboratorio")
    st.markdown(
        "<p style='text-align: center; font-size: 0.75rem; margin: 0;'>"
        "Dirección Técnica de Análisis y Diagnóstico Agrícola<br>"
        "Laboratorio Nacional de Insumos Agrícolas - LANIA</p>",
        unsafe_allow_html=True,
    )
    st.divider()
    st.markdown(
        "<p style='text-align: center; font-size: 1.1rem; font-weight: bold; "
        "margin: 0 0 2rem 0;'>Registro de participantes</p>",
        unsafe_allow_html=True,
    )

    with st.form("form_login"):
        codigo_ingresado = st.text_input("Código de acceso", type="password")
        enviado = st.form_submit_button("Ingresar")

    st.markdown(
        "<p style='text-align: center; font-size: 0.75rem;'>"
        "Km 14 vía Mosquera, Cundinamarca, Colombia | lania@ica.gov.co</p>",
        unsafe_allow_html=True,
    )

    if not enviado:
        return

    try:
        datos_participante = validar_codigo(codigo_ingresado)
    except ArchivoParticipantesError:
        st.error(
            "Error de configuración del sistema. No fue posible validar el "
            "código de acceso. Contacta al líder del esquema."
        )
        return

    if datos_participante is None:
        st.error("Código de acceso no válido.")
        return

    try:
        registro_participante = obtener_registro_participante(codigo_ingresado)
    except RepositorioDatosError:
        st.error(
            "Error de configuración del sistema. No fue posible cargar los "
            "datos del participante. Contacta al líder del esquema."
        )
        return

    if registro_participante is None:
        st.error(
            "Tu código de acceso es válido, pero no se encontró tu registro "
            "en el esquema activo. Contacta al líder del esquema."
        )
        return

    st.session_state["codigo_acceso"] = codigo_ingresado
    st.session_state["nombre_participante"] = datos_participante["nombre"]
    st.session_state["codigo_publico"] = datos_participante["codigo_publico"]
    st.session_state["registro_participante"] = registro_participante


def main() -> None:
    if "codigo_acceso" not in st.session_state:
        mostrar_login()
        return

    nombre = st.session_state["nombre_participante"]
    registro = st.session_state["registro_participante"]
    estado = registro.get("estado", "registrado")

    st.write(f"Bienvenido, {nombre}. Tu estado actual es: {estado}")


if __name__ == "__main__":
    main()
