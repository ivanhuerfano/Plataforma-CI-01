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

import base64
from datetime import date, time
from pathlib import Path

import streamlit as st

from src.auth import ArchivoParticipantesError, validar_codigo
from src.repositorio_datos import (
    RepositorioDatosError,
    agregar_resultado_borrador,
    confirmar_envio_resultados,
    eliminar_resultado_borrador,
    guardar_confirmacion_muestra,
    obtener_catalogos,
    obtener_cronograma,
    obtener_documentos,
    obtener_registro_participante,
    obtener_ruta_documento,
)
from src.validacion import redondear_concentracion, validar_no_duplicado, validar_resultado

RUTA_ASSETS = Path(__file__).resolve().parent / "assets"

# Color institucional extraído del logo del ICA (verde predominante), usado
# como color del borde de la pantalla de login.
COLOR_BORDE_ICA = "#2e7331"

# Etiquetas legibles para las fechas del cronograma del esquema, en el
# orden en que deben mostrarse.
ETIQUETAS_CRONOGRAMA = [
    ("fecha_envio_muestras", "Envío de muestras"),
    ("fecha_limite_recepcion", "Límite de recepción"),
    ("fecha_limite_resultados", "Límite de resultados"),
    ("fecha_publicacion", "Publicación de resultados"),
]


def aplicar_estilo_borde() -> None:
    """Aplica el borde institucional verde del ICA alrededor de toda la
    pantalla, centra los encabezados HTML (h1, h2, h3) y captions por
    defecto, y recorta el padding superior por defecto del contenedor
    principal de Streamlit (.block-container), que de otro modo deja un
    espacio en blanco grande antes de cualquier contenido.

    Reutilizable en cualquier pantalla de la aplicación (login,
    confirmación de muestra, y las que se agreguen a futuro) para
    mantener una presentación consistente en toda la plataforma.
    """
    st.markdown(
        f"""
        <style>
        [data-testid="stAppViewContainer"] {{
            border: 25px solid {COLOR_BORDE_ICA};
        }}
        .block-container {{
            padding-top: 1rem !important;
        }}
        h1, h2, h3, .stCaption, [data-testid="stCaptionContainer"] {{
            text-align: center;
        }}
        h1 {{
            margin-top: -2rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def mostrar_logo_ica() -> None:
    """Muestra el logo institucional del ICA, centrado y a tamaño fijo
    (140px de alto).

    Reutilizable en cualquier pantalla que deba mostrar el logo (login,
    confirmación de muestra, etc.) — inyecta su propio CSS de tamaño y
    centrado, así que no depende de estilos definidos en otra función.
    """
    st.markdown(
        """
        <style>
        [data-testid="stImage"] {
            display: flex !important;
            justify-content: center;
            align-items: center;
            width: 100% !important;
            height: 140px;
            margin: 0 !important;
            padding: 0 !important;
        }
        [data-testid="stImage"] img {
            height: 140px;
            width: auto;
            object-fit: contain;
        }
        div:has(> [data-testid="stImage"]) {
            margin: 0 !important;
            padding: 0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.image(str(RUTA_ASSETS / "logo_ica.png"), use_container_width=True)


def _logo_ica_base64() -> str:
    """Devuelve el logo institucional del ICA codificado como data URI
    base64, para poder incrustarlo directamente en un bloque de HTML
    consolidado (ej. el encabezado de mostrar_confirmacion_muestra())
    en vez de como un st.image() aparte con su propio contenedor y
    márgenes por defecto de Streamlit.
    """
    datos = (RUTA_ASSETS / "logo_ica.png").read_bytes()
    return f"data:image/png;base64,{base64.b64encode(datos).decode('ascii')}"


def mostrar_login() -> None:
    """Muestra la pantalla de login: logos institucionales, encabezados
    del esquema y de la plataforma, y el formulario de código de acceso.

    Si el código es válido, guarda en st.session_state los datos del
    participante (nombre, código público, código real y su registro en
    el esquema) para que el resto de la app no tenga que pedirlo de
    nuevo en cada interacción.
    """
    aplicar_estilo_borde()

    mostrar_logo_ica()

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


def mostrar_confirmacion_muestra() -> None:
    """Muestra la pantalla de confirmación de llegada de muestra.

    Accesible mientras el estado del participante sea "registrado" o
    "muestra_confirmada" (ver CLAUDE.md, sección "Gating de pantallas por
    estado"): el formulario queda disponible para editar libremente
    mientras el participante no haya enviado resultados.

    Muestra, en orden: el cronograma del esquema (si existe), los
    documentos descargables del esquema (si existen), y el formulario de
    confirmación de muestra en sí. Si el participante ya tiene datos
    previos en confirmacion_muestra (está editando, no llenándola por
    primera vez), el formulario se precarga con esos valores.

    Al guardar exitosamente, refresca st.session_state["registro_participante"]
    con el registro actualizado desde el archivo (incluyendo el avance de
    estado a "muestra_confirmada" si correspondía), para que el resto de
    la sesión refleje el cambio sin necesidad de volver a loguearse.

    Al inicio muestra, en un único bloque HTML consolidado (logo con
    imagen embebida en base64, nombre del participante, estado actual y
    el título de la sección), para que el espaciado entre esos elementos
    quede controlado por un solo contenedor en vez de heredar el margen
    por defecto que Streamlit agrega a cada st.markdown()/st.image() por
    separado.
    """
    codigo = st.session_state["codigo_acceso"]
    nombre = st.session_state["nombre_participante"]
    registro = st.session_state["registro_participante"]
    estado = registro.get("estado", "registrado")
    confirmacion_previa = registro.get("confirmacion_muestra") or {}

    aplicar_estilo_borde()

    try:
        cronograma = obtener_cronograma()
        documentos = obtener_documentos()
        catalogos = obtener_catalogos()
    except RepositorioDatosError as error:
        st.error(
            f"Error de configuración del sistema al cargar el esquema: {error}"
        )
        return

    logo_base64 = _logo_ica_base64()
    st.markdown(
        f"""
        <div style='text-align: center;'>
            <img src='{logo_base64}' style='height: 140px; width: auto; object-fit: contain; margin: 0; display: block; margin-left: auto; margin-right: auto;' />
            <h3 style='margin: 0.25rem 0;'>Bienvenido, {nombre}</h3>
            <p style='font-size: 0.85rem; margin: 0.25rem 0;'>Tu estado actual es: {estado}</p>
            <h2 style='margin: 0.5rem 0 0 0;'>Confirmación de llegada de muestra</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if cronograma:
        st.subheader("Cronograma")
        for clave, etiqueta in ETIQUETAS_CRONOGRAMA:
            if clave in cronograma:
                st.write(f"**{etiqueta}:** {cronograma[clave]}")

    if documentos:
        st.subheader("Documentos del esquema")
        for documento in documentos:
            ruta = obtener_ruta_documento(documento["nombre_archivo"])
            if not ruta.exists():
                # Inconsistencia de configuración (metadato sin archivo
                # físico) — la resuelve el líder del esquema, no debe
                # interrumpir el flujo del participante.
                continue
            st.download_button(
                label=documento["nombre_visible"],
                data=ruta.read_bytes(),
                file_name=documento["nombre_archivo"],
                key=f"descarga_{documento['nombre_archivo']}",
            )

    st.markdown(
        "<h3 style='text-align: center; margin: 0.5rem 0;'>Formulario de confirmación</h3>",
        unsafe_allow_html=True,
    )

    def _fecha_previa(clave: str) -> date | None:
        valor = confirmacion_previa.get(clave)
        if not valor:
            return None
        try:
            return date.fromisoformat(valor)
        except ValueError:
            return None

    def _hora_previa(clave: str) -> time | None:
        valor = confirmacion_previa.get(clave)
        if not valor:
            return None
        try:
            return time.fromisoformat(valor)
        except ValueError:
            return None

    def _indice_previo(opciones: list, valor_previo) -> int | None:
        if valor_previo in opciones:
            return opciones.index(valor_previo)
        return 0 if opciones else None

    opciones_etiqueta = catalogos.get("estados_etiqueta", [])
    opciones_embalaje = catalogos.get("estados_embalaje_externo", [])
    opciones_botella = catalogos.get("estados_botella", [])

    with st.form("form_confirmacion_muestra"):
        fecha_llegada = st.date_input(
            "Fecha de llegada", value=_fecha_previa("fecha_llegada")
        )
        hora_llegada = st.time_input(
            "Hora de llegada", value=_hora_previa("hora_llegada")
        )
        numero_unidad = st.text_input(
            "Número de unidad recibida",
            value=confirmacion_previa.get("numero_unidad", ""),
        )
        temperatura_llegada_c = st.number_input(
            "Temperatura de llegada (°C)",
            value=float(confirmacion_previa.get("temperatura_llegada_c") or 0.0),
        )
        estado_etiqueta = st.selectbox(
            "Estado de la etiqueta",
            opciones_etiqueta,
            index=_indice_previo(opciones_etiqueta, confirmacion_previa.get("estado_etiqueta")),
        )
        estado_embalaje_externo = st.selectbox(
            "Estado del embalaje externo",
            opciones_embalaje,
            index=_indice_previo(opciones_embalaje, confirmacion_previa.get("estado_embalaje_externo")),
        )
        estado_botella = st.selectbox(
            "Estado de la botella",
            opciones_botella,
            index=_indice_previo(opciones_botella, confirmacion_previa.get("estado_botella")),
        )
        sello_seguridad_integro = st.checkbox(
            "Sello de seguridad íntegro",
            value=bool(confirmacion_previa.get("sello_seguridad_integro", False)),
        )
        documentacion_adjunta = st.checkbox(
            "Llegó con documentación adjunta (ficha de seguridad e "
            "instrucciones de uso/almacenamiento)",
            value=bool(confirmacion_previa.get("documentacion_adjunta", False)),
        )
        recepcion_dentro_plazo = st.checkbox(
            "Recepción dentro del plazo informado",
            value=bool(confirmacion_previa.get("recepcion_dentro_plazo", False)),
        )
        observaciones = st.text_area(
            "Observaciones",
            value=confirmacion_previa.get("observaciones", ""),
        )
        enviado = st.form_submit_button("Guardar confirmación de muestra")

    if not enviado:
        return

    datos_confirmacion = {
        "fecha_llegada": fecha_llegada.isoformat(),
        "hora_llegada": hora_llegada.isoformat(),
        "numero_unidad": numero_unidad,
        "temperatura_llegada_c": temperatura_llegada_c,
        "estado_etiqueta": estado_etiqueta,
        "estado_embalaje_externo": estado_embalaje_externo,
        "estado_botella": estado_botella,
        "sello_seguridad_integro": sello_seguridad_integro,
        "documentacion_adjunta": documentacion_adjunta,
        "recepcion_dentro_plazo": recepcion_dentro_plazo,
        "observaciones": observaciones,
    }

    try:
        guardar_confirmacion_muestra(codigo, datos_confirmacion)
        st.session_state["registro_participante"] = obtener_registro_participante(codigo)
    except RepositorioDatosError as error:
        st.error(f"No fue posible guardar la confirmación de muestra: {error}")
        return

    st.success("Confirmación de llegada de muestra guardada correctamente.")


# Anchos relativos de las columnas de la tabla de resultados (Analito |
# No detectado | Concentración | Técnica | Método de extracción | botón
# Eliminar), compartidos entre el encabezado y cada fila para que
# queden alineados, y reutilizados tanto en la tabla editable de
# mostrar_carga_resultados() como en la de solo lectura de
# mostrar_resultados_propios(). Ajustados (sobre el [2, 1, 1.5, 1, 1.7, 1]
# original) para darle más espacio a "No detectado", el encabezado que
# más se cortaba, a costa de reducir un poco "Método de extracción".
ANCHOS_COLUMNAS_TABLA_RESULTADOS = [2, 1.3, 1.5, 1, 1.3, 0.8]

# Key del st.container() que envuelve la tabla de resultados (ver
# _mostrar_tabla_resultados()). Streamlit agrega automáticamente la clase
# CSS "st-key-<key>" al contenedor cuando se le pasa `key`, lo que permite
# apuntarle con CSS (ver aplicar_estilo_tabla_resultados()) sin afectar
# ningún otro st.columns() de la app.
KEY_CONTENEDOR_TABLA_RESULTADOS = "tabla_resultados"


def aplicar_estilo_tabla_resultados() -> None:
    """Da apariencia de tabla real a las filas de resultados construidas
    con st.columns() dentro de _mostrar_tabla_resultados(): borde
    inferior en cada fila para separarlas visualmente, fondo distinto y
    borde inferior más grueso en la fila de encabezados (la primera fila
    del contenedor), y padding consistente en cada celda para que no se
    vea apretado.

    Se apoya en la clase "st-key-{KEY_CONTENEDOR_TABLA_RESULTADOS}" que
    Streamlit agrega al st.container(key=...) que envuelve la tabla, para
    no afectar con estas reglas ningún otro st.columns() de la app.

    El color de texto de las celdas (#1a1a1a) queda fijo y no depende del
    tema claro/oscuro de Streamlit: como el fondo de la tabla (blanco en
    las filas de datos, verde muy claro en el encabezado) también es
    fijo, dejar el texto en el color por defecto del tema causaría texto
    blanco invisible sobre fondo claro en modo oscuro. Se aplica solo
    dentro de [data-testid="stMarkdownContainer"] (el texto de las
    celdas) para no tocar el botón "Eliminar", que sí debe conservar los
    colores propios del tema de Streamlit.
    """
    st.markdown(
        f"""
        <style>
        .st-key-{KEY_CONTENEDOR_TABLA_RESULTADOS} [data-testid="stHorizontalBlock"] {{
            border-bottom: 1px solid #d0d0d0;
            align-items: center;
        }}
        .st-key-{KEY_CONTENEDOR_TABLA_RESULTADOS} [data-testid="stHorizontalBlock"]:first-of-type {{
            background-color: #eef2ee;
            border-bottom: 2px solid {COLOR_BORDE_ICA};
        }}
        .st-key-{KEY_CONTENEDOR_TABLA_RESULTADOS} [data-testid="stColumn"] {{
            padding: 0.5rem 0.6rem;
        }}
        .st-key-{KEY_CONTENEDOR_TABLA_RESULTADOS} [data-testid="stMarkdownContainer"],
        .st-key-{KEY_CONTENEDOR_TABLA_RESULTADOS} [data-testid="stMarkdownContainer"] * {{
            color: #1a1a1a !important;
        }}
        .st-key-{KEY_CONTENEDOR_TABLA_RESULTADOS} [data-testid="stHorizontalBlock"]:first-of-type [data-testid="stMarkdownContainer"] p {{
            white-space: nowrap;
            font-size: 0.85rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _mostrar_tabla_resultados(resultados: list[dict], codigo: str | None = None) -> None:
    """Muestra una lista de resultados como tabla (Analito | No detectado |
    Concentración (mg/kg) | Técnica | Método de extracción | Eliminar),
    construida con st.columns() en vez de st.table()/st.dataframe() para
    poder incluir un botón interactivo por fila, dentro de un
    st.container(key=KEY_CONTENEDOR_TABLA_RESULTADOS) con apariencia de
    tabla real (ver aplicar_estilo_tabla_resultados()).

    Si `codigo` se pasa (no None), la tabla es editable: cada fila
    incluye un botón "Eliminar" que llama a eliminar_resultado_borrador()
    para ese código y esa posición, refresca
    st.session_state["registro_participante"] y fuerza un st.rerun() para
    que la tabla se actualice de inmediato. Si `codigo` es None
    (pantalla de solo lectura, ej. resultados ya enviados), la última
    columna de cada fila queda vacía y no hay forma de edición.

    Args:
        resultados: lista de resultados (analito, no_detectado,
            concentracion_mg_kg, tecnica, metodo_extraccion) a mostrar,
            en el mismo orden en que están en el borrador/envío.
        codigo: código de acceso real del participante, solo necesario
            si la tabla debe ser editable.
    """
    aplicar_estilo_tabla_resultados()

    with st.container(key=KEY_CONTENEDOR_TABLA_RESULTADOS):
        encabezados = [
            "Analito",
            "No detectado",
            "Concentración (mg/kg)",
            "Técnica",
            "Método de extracción",
            "",
        ]
        for columna, texto in zip(
            st.columns(ANCHOS_COLUMNAS_TABLA_RESULTADOS), encabezados
        ):
            with columna:
                st.markdown(f"**{texto}**")

        for indice, resultado in enumerate(resultados):
            no_detectado = bool(resultado.get("no_detectado"))
            concentracion = (
                "No detectado"
                if no_detectado
                else f"{resultado.get('concentracion_mg_kg')}"
            )
            valores_fila = [
                resultado.get("analito"),
                "Sí" if no_detectado else "No",
                concentracion,
                resultado.get("tecnica"),
                resultado.get("metodo_extraccion"),
            ]

            columnas_fila = st.columns(ANCHOS_COLUMNAS_TABLA_RESULTADOS)
            for columna, valor in zip(columnas_fila[:5], valores_fila):
                with columna:
                    st.write(valor)

            with columnas_fila[5]:
                if codigo is not None and st.button(
                    "Eliminar", key=f"eliminar_resultado_{indice}"
                ):
                    try:
                        eliminar_resultado_borrador(codigo, indice)
                        st.session_state["registro_participante"] = (
                            obtener_registro_participante(codigo)
                        )
                    except RepositorioDatosError as error:
                        st.error(f"No fue posible eliminar el resultado: {error}")
                    else:
                        st.rerun()


def mostrar_carga_resultados() -> None:
    """Muestra la pantalla de carga de resultados (borrador editable).

    Accesible mientras el estado del participante sea "muestra_confirmada"
    (ver CLAUDE.md, sección "Gating de pantallas por estado"): agregar y
    eliminar resultados queda disponible libremente hasta que el
    participante confirma el envío final, momento en el que el estado
    avanza a "resultados_enviados" y el borrador queda bloqueado.

    Muestra, en orden: el encabezado consolidado (logo, bienvenida, estado
    y título de la sección, mismo patrón que mostrar_confirmacion_muestra()),
    la lista de resultados ya agregados al borrador (cada uno con un botón
    para eliminarlo), el formulario para agregar un nuevo resultado, y la
    sección de confirmación de envío final.

    Antes de agregar cada resultado nuevo se aplica, en orden,
    validar_no_duplicado() y validar_resultado() (src/validacion.py); solo
    si ambas pasan se redondea la concentración (si aplica) y se persiste
    con agregar_resultado_borrador(). Tras agregar, eliminar o confirmar el
    envío con éxito, se refresca st.session_state["registro_participante"]
    y se fuerza un st.rerun() para que la pantalla refleje el cambio de
    inmediato (sin esto, la lista mostrada quedaría un paso atrás hasta la
    siguiente interacción del usuario, ya que ya se había renderizado con
    los datos previos en esta misma ejecución del script).
    """
    codigo = st.session_state["codigo_acceso"]
    nombre = st.session_state["nombre_participante"]
    registro = st.session_state["registro_participante"]
    estado = registro.get("estado", "registrado")
    resultados = registro.get("resultados") or []

    aplicar_estilo_borde()

    try:
        catalogos = obtener_catalogos()
    except RepositorioDatosError as error:
        st.error(
            f"Error de configuración del sistema al cargar el esquema: {error}"
        )
        return

    logo_base64 = _logo_ica_base64()
    st.markdown(
        f"""
        <div style='text-align: center;'>
            <img src='{logo_base64}' style='height: 140px; width: auto; object-fit: contain; margin: 0; display: block; margin-left: auto; margin-right: auto;' />
            <h3 style='margin: 0.25rem 0;'>Bienvenido, {nombre}</h3>
            <p style='font-size: 0.85rem; margin: 0.25rem 0;'>Tu estado actual es: {estado}</p>
            <h2 style='margin: 0.5rem 0 0 0;'>Carga de resultados</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("Resultados agregados")
    if not resultados:
        st.write("Todavía no has agregado ningún resultado.")
    else:
        _mostrar_tabla_resultados(resultados, codigo=codigo)

    st.subheader("Agregar resultado")

    opciones_analitos = catalogos.get("analitos", [])
    opciones_tecnicas = catalogos.get("tecnicas", [])
    opciones_metodos = catalogos.get("metodos_extraccion", [])

    with st.form("form_agregar_resultado", clear_on_submit=True):
        analito = st.selectbox("Analito", opciones_analitos)
        no_detectado = st.checkbox("No detectado")
        concentracion_mg_kg = st.number_input(
            "Concentración (mg/kg) — solo aplica si no está marcado 'No detectado'",
            min_value=0.0,
            step=0.001,
            format="%.3f",
        )
        tecnica = st.selectbox("Técnica", opciones_tecnicas)
        metodo_extraccion = st.selectbox("Método de extracción", opciones_metodos)
        agregar = st.form_submit_button("Agregar resultado")

    if agregar:
        nuevo_resultado = {
            "analito": analito,
            "no_detectado": no_detectado,
            "concentracion_mg_kg": None if no_detectado else concentracion_mg_kg,
            "tecnica": tecnica,
            "metodo_extraccion": metodo_extraccion,
        }

        valido, mensaje_error = validar_no_duplicado(analito, resultados)
        if valido:
            valido, mensaje_error = validar_resultado(nuevo_resultado, catalogos)

        if not valido:
            st.error(mensaje_error)
        else:
            if not nuevo_resultado["no_detectado"]:
                nuevo_resultado["concentracion_mg_kg"] = redondear_concentracion(
                    nuevo_resultado["concentracion_mg_kg"]
                )
            try:
                agregar_resultado_borrador(codigo, nuevo_resultado)
                st.session_state["registro_participante"] = (
                    obtener_registro_participante(codigo)
                )
            except RepositorioDatosError as error:
                st.error(f"No fue posible agregar el resultado: {error}")
            else:
                st.success(f"Resultado de '{analito}' agregado correctamente.")
                st.rerun()

    st.subheader("Confirmar envío final")
    st.write(
        "Esta acción es irreversible: una vez confirmes el envío, no podrás "
        "editar tus resultados ni tu confirmación de llegada de muestra."
    )
    confirmo = st.checkbox("Confirmo que estos son mis resultados finales")
    if st.button("Confirmar envío final"):
        if not confirmo:
            st.warning("Debes marcar la casilla de confirmación antes de continuar.")
        else:
            try:
                confirmar_envio_resultados(codigo)
                st.session_state["registro_participante"] = (
                    obtener_registro_participante(codigo)
                )
            except RepositorioDatosError as error:
                st.error(f"No fue posible confirmar el envío: {error}")
            else:
                st.success(
                    "Envío de resultados confirmado. Tus resultados y tu "
                    "confirmación de llegada de muestra ya no se pueden editar."
                )
                st.rerun()


def mostrar_resultados_propios() -> None:
    """Muestra la pantalla de resultados propios, de solo lectura.

    Accesible cuando estado == "resultados_enviados" (ver CLAUDE.md,
    sección "Gating de pantallas por estado"): el participante ya
    confirmó su envío final, así que aquí solo puede consultar lo que
    envió — no hay botón de eliminar ni ninguna otra forma de edición.

    Muestra el encabezado consolidado (logo, bienvenida, estado, título),
    mismo patrón que las demás pantallas, la tabla de resultados en el
    mismo formato que mostrar_carga_resultados() (_mostrar_tabla_resultados(),
    pero sin pasar `codigo`, de modo que no se agrega el botón "Eliminar"),
    y un mensaje indicando que ante un error o reclamación el participante
    debe contactar al líder del esquema. El mecanismo de corrección
    puntual por analito (campo analitos_en_correccion, ver CLAUDE.md,
    sección "Etapa de informe preliminar y corrección puntual") se
    implementa en un paso posterior; por ahora esta pantalla no lo
    contempla.
    """
    nombre = st.session_state["nombre_participante"]
    registro = st.session_state["registro_participante"]
    estado = registro.get("estado", "registrado")
    resultados = registro.get("resultados") or []

    aplicar_estilo_borde()

    logo_base64 = _logo_ica_base64()
    st.markdown(
        f"""
        <div style='text-align: center;'>
            <img src='{logo_base64}' style='height: 140px; width: auto; object-fit: contain; margin: 0; display: block; margin-left: auto; margin-right: auto;' />
            <h3 style='margin: 0.25rem 0;'>Bienvenido, {nombre}</h3>
            <p style='font-size: 0.85rem; margin: 0.25rem 0;'>Tu estado actual es: {estado}</p>
            <h2 style='margin: 0.5rem 0 0 0;'>Resultados enviados</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not resultados:
        st.write("No hay resultados registrados.")
    else:
        _mostrar_tabla_resultados(resultados)

    st.info(
        "Estos son tus resultados confirmados. Si detectas un error o "
        "necesitas hacer una reclamación, contacta al líder del esquema."
    )


def main() -> None:
    if "codigo_acceso" not in st.session_state:
        mostrar_login()
        return

    registro = st.session_state["registro_participante"]
    estado = registro.get("estado", "registrado")

    if estado == "registrado":
        mostrar_confirmacion_muestra()
        return

    if estado == "muestra_confirmada":
        # A partir de este estado el participante tiene dos pantallas
        # disponibles (carga de resultados y edición de su confirmación de
        # muestra, ver CLAUDE.md, sección "Gating de pantallas por
        # estado"). Se ofrecen como pestañas de una misma vista en vez de
        # una elección de pantalla completa aparte, para no duplicar la
        # lógica de enrutamiento de main() ni obligar a "salir" de una
        # pantalla para volver a la otra: cada pestaña simplemente invoca
        # la función de pantalla ya existente.
        pestana_resultados, pestana_muestra = st.tabs(
            ["Carga de resultados", "Confirmación de muestra"]
        )
        with pestana_resultados:
            mostrar_carga_resultados()
        with pestana_muestra:
            mostrar_confirmacion_muestra()
        return

    if estado == "resultados_enviados":
        mostrar_resultados_propios()
        return

    nombre = st.session_state["nombre_participante"]
    st.write(f"Bienvenido, {nombre}. Tu estado actual es: {estado}")


if __name__ == "__main__":
    main()
