"""
src/repositorio_datos.py

Acceso al esquema de EA consolidado en data/resultados.json: carga y
validación del archivo, y consultas sobre el registro de un participante
(estado, confirmación de muestra, resultados, etc.).
"""

import json
from pathlib import Path
from typing import Callable

from filelock import FileLock, Timeout

RUTA_RESULTADOS = Path(__file__).resolve().parent.parent / "data" / "resultados.json"
RUTA_DOCUMENTOS = Path(__file__).resolve().parent.parent / "data" / "documentos"
RUTA_LOCK = RUTA_RESULTADOS.with_suffix(RUTA_RESULTADOS.suffix + ".lock")
TIMEOUT_LOCK_SEGUNDOS = 10

# Lock de archivo que serializa las escrituras de data/resultados.json.
# Dos participantes pueden confirmar su muestra o enviar resultados casi
# al mismo tiempo; sin este lock, ambos procesos cargarían el mismo JSON,
# lo modificarían en memoria por separado y el segundo en guardar
# sobrescribiría por completo los cambios del primero. El lock obliga a
# que cada ciclo de carga-modifica-guarda sea atómico entre procesos.
_lock_resultados = FileLock(str(RUTA_LOCK), timeout=TIMEOUT_LOCK_SEGUNDOS)


class RepositorioDatosError(Exception):
    """Error al leer o interpretar data/resultados.json."""


def cargar_esquema() -> dict:
    """
    Carga el esquema de EA consolidado desde data/resultados.json.

    Returns:
        dict: esquema completo (esquema_id, catalogos, participantes, etc.).

    Raises:
        RepositorioDatosError: si el archivo no existe, está vacío, no
            contiene un JSON válido, o su estructura no es un objeto.
    """
    if not RUTA_RESULTADOS.exists():
        raise RepositorioDatosError(
            f"No se encontró el archivo de resultados en {RUTA_RESULTADOS}."
        )

    contenido = RUTA_RESULTADOS.read_text(encoding="utf-8").strip()
    if not contenido:
        raise RepositorioDatosError("El archivo de resultados está vacío.")

    try:
        datos = json.loads(contenido)
    except json.JSONDecodeError as error:
        raise RepositorioDatosError(
            "El archivo de resultados no contiene un JSON válido."
        ) from error

    if not isinstance(datos, dict):
        raise RepositorioDatosError(
            "El archivo de resultados tiene un formato inesperado "
            "(se esperaba un objeto JSON)."
        )

    return datos


def obtener_registro_participante(codigo: str) -> dict | None:
    """
    Busca el registro de un participante dentro del esquema por su código
    de acceso.

    Args:
        codigo: código de acceso real del participante (ej. "P7X29K").

    Returns:
        dict | None: el registro completo del participante (estado,
        confirmacion_muestra, resultados, analitos_en_correccion, etc.)
        tal como está en esquema["participantes"], o None si el código no
        tiene registro en el esquema.

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, no es un JSON válido, o no tiene la clave
            "participantes" como objeto.
    """
    esquema = cargar_esquema()

    participantes = esquema.get("participantes")
    if not isinstance(participantes, dict):
        raise RepositorioDatosError(
            "El archivo de resultados tiene un formato inesperado "
            "(se esperaba un objeto en 'participantes')."
        )

    return participantes.get(codigo)


def _actualizar_esquema(funcion_modificadora: Callable[[dict], None]) -> None:
    """
    Aplica una modificación al esquema consolidado de forma segura frente
    a escrituras concurrentes, y la persiste en data/resultados.json.

    Adquiere primero el lock de archivo _lock_resultados (con timeout
    TIMEOUT_LOCK_SEGUNDOS) para que, si dos procesos intentan modificar el
    esquema casi al mismo tiempo, el segundo espere a que el primero
    termine su ciclo completo de carga-modifica-guarda en vez de leer un
    esquema desactualizado y sobrescribir los cambios del primero al
    guardar. Una vez adquirido el lock: carga el esquema fresco desde
    disco con cargar_esquema(), invoca funcion_modificadora(esquema) (que
    debe modificar el esquema en el sitio) y guarda el resultado con la
    misma indentación y codificación que usa cargar_esquema() para leer
    (indent=2, UTF-8, sin escapar tildes/eñes). El lock se libera
    automáticamente al salir del bloque "with", incluso si
    funcion_modificadora lanza una excepción.

    Args:
        funcion_modificadora: función que recibe el esquema (dict) y lo
            modifica en el sitio. No debe retornar el esquema modificado;
            los cambios se hacen sobre el mismo objeto.

    Raises:
        RepositorioDatosError: si no se logra adquirir el lock dentro de
            TIMEOUT_LOCK_SEGUNDOS (otra escritura está en curso y no
            terminó a tiempo), o si cargar_esquema()/funcion_modificadora
            fallan (ver sus propias condiciones de error).
    """
    try:
        with _lock_resultados:
            esquema = cargar_esquema()
            funcion_modificadora(esquema)
            RUTA_RESULTADOS.write_text(
                json.dumps(esquema, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
    except Timeout as error:
        raise RepositorioDatosError(
            "No se pudo acceder al archivo de resultados: otra escritura "
            f"está en curso y no terminó dentro de {TIMEOUT_LOCK_SEGUNDOS} "
            "segundos. Intenta de nuevo."
        ) from error


def guardar_confirmacion_muestra(codigo: str, datos_confirmacion: dict) -> None:
    """
    Guarda la confirmación de llegada de muestra de un participante en
    data/resultados.json.

    Actualiza el campo "confirmacion_muestra" del participante con
    datos_confirmacion. Si el estado actual del participante es
    "registrado", lo avanza a "muestra_confirmada" (primer envío de la
    confirmación). Si el estado ya es "muestra_confirmada" o uno posterior
    (p. ej. "resultados_enviados"), el estado se deja tal como está: la
    confirmación es editable libremente mientras no se hayan enviado
    resultados, pero eso no debe hacer retroceder ni volver a "avanzar" un
    estado que ya superó "registrado".

    La carga, modificación y guardado ocurren dentro de _actualizar_esquema(),
    que protege el ciclo completo con un lock de archivo para que dos
    confirmaciones simultáneas (de distintos participantes o procesos) no
    se sobrescriban entre sí.

    Args:
        codigo: código de acceso real del participante (ej. "P7X29K").
        datos_confirmacion: valores a guardar en "confirmacion_muestra"
            (fecha_llegada, hora_llegada, numero_unidad,
            temperatura_llegada_c, estado_etiqueta,
            estado_embalaje_externo, estado_botella,
            sello_seguridad_integro, documentacion_adjunta,
            recepcion_dentro_plazo, observaciones).

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, no es un JSON válido, no tiene la clave "participantes"
            como objeto, si el código no corresponde a ningún participante
            registrado (inconsistencia grave: se intenta guardar algo para
            un participante que no está en el archivo), o si no se logra
            adquirir el lock de escritura a tiempo.
    """

    def _modificar(esquema: dict) -> None:
        participantes = esquema.get("participantes")
        if not isinstance(participantes, dict):
            raise RepositorioDatosError(
                "El archivo de resultados tiene un formato inesperado "
                "(se esperaba un objeto en 'participantes')."
            )

        participante = participantes.get(codigo)
        if participante is None:
            raise RepositorioDatosError(
                f"No existe un participante registrado con el código '{codigo}'."
            )

        participante["confirmacion_muestra"] = dict(datos_confirmacion)

        if participante.get("estado") == "registrado":
            participante["estado"] = "muestra_confirmada"

    _actualizar_esquema(_modificar)


def agregar_resultado_borrador(codigo: str, resultado: dict) -> None:
    """
    Agrega un resultado al borrador (lista "resultados") de un
    participante en data/resultados.json.

    El resultado debe llegar ya validado por quien llama (app.py debe
    haber aplicado, en orden, validar_no_duplicado(), validar_resultado()
    y redondear_concentracion() de src/validacion.py antes de invocar esta
    función) — esta función no vuelve a validar su contenido, solo lo
    agrega a la lista.

    Solo se permite agregar resultados mientras el estado del participante
    sea "muestra_confirmada": fuera de ese estado (todavía no confirmó
    muestra, o ya confirmó el envío final) agregar un resultado sería una
    inconsistencia, aunque la pantalla ya debería impedirlo antes de
    llegar aquí.

    La carga, modificación y guardado ocurren dentro de
    _actualizar_esquema(), que protege el ciclo completo con un lock de
    archivo para que dos escrituras simultáneas no se sobrescriban entre
    sí.

    Args:
        codigo: código de acceso real del participante (ej. "P7X29K").
        resultado: diccionario con los campos del resultado (analito,
            no_detectado, concentracion_mg_kg, tecnica,
            metodo_extraccion), ya validado y redondeado.

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, no es un JSON válido, no tiene la clave "participantes"
            como objeto, si el código no corresponde a ningún participante
            registrado, si el estado del participante no es
            "muestra_confirmada", o si no se logra adquirir el lock de
            escritura a tiempo.
    """

    def _modificar(esquema: dict) -> None:
        participantes = esquema.get("participantes")
        if not isinstance(participantes, dict):
            raise RepositorioDatosError(
                "El archivo de resultados tiene un formato inesperado "
                "(se esperaba un objeto en 'participantes')."
            )

        participante = participantes.get(codigo)
        if participante is None:
            raise RepositorioDatosError(
                f"No existe un participante registrado con el código '{codigo}'."
            )

        if participante.get("estado") != "muestra_confirmada":
            raise RepositorioDatosError(
                f"No se puede agregar un resultado: el participante '{codigo}' "
                f"tiene estado '{participante.get('estado')}', se esperaba "
                "'muestra_confirmada'."
            )

        participante.setdefault("resultados", []).append(dict(resultado))

    _actualizar_esquema(_modificar)


def eliminar_resultado_borrador(codigo: str, indice: int) -> None:
    """
    Elimina un resultado del borrador (lista "resultados") de un
    participante en data/resultados.json, por su posición en la lista.

    Solo se permite eliminar resultados mientras el estado del
    participante sea "muestra_confirmada", por la misma razón que
    agregar_resultado_borrador().

    La carga, modificación y guardado ocurren dentro de
    _actualizar_esquema(), que protege el ciclo completo con un lock de
    archivo para que dos escrituras simultáneas no se sobrescriban entre
    sí.

    Args:
        codigo: código de acceso real del participante (ej. "P7X29K").
        indice: posición (0-based) del resultado a eliminar dentro de la
            lista "resultados" del participante.

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, no es un JSON válido, no tiene la clave "participantes"
            como objeto, si el código no corresponde a ningún participante
            registrado, si el estado del participante no es
            "muestra_confirmada", si indice está fuera de rango de la
            lista "resultados" del participante, o si no se logra
            adquirir el lock de escritura a tiempo.
    """

    def _modificar(esquema: dict) -> None:
        participantes = esquema.get("participantes")
        if not isinstance(participantes, dict):
            raise RepositorioDatosError(
                "El archivo de resultados tiene un formato inesperado "
                "(se esperaba un objeto en 'participantes')."
            )

        participante = participantes.get(codigo)
        if participante is None:
            raise RepositorioDatosError(
                f"No existe un participante registrado con el código '{codigo}'."
            )

        if participante.get("estado") != "muestra_confirmada":
            raise RepositorioDatosError(
                f"No se puede eliminar un resultado: el participante '{codigo}' "
                f"tiene estado '{participante.get('estado')}', se esperaba "
                "'muestra_confirmada'."
            )

        resultados = participante.get("resultados") or []
        if indice < 0 or indice >= len(resultados):
            raise RepositorioDatosError(
                f"No existe un resultado en la posición {indice} para el "
                f"participante '{codigo}' (el borrador tiene {len(resultados)} "
                "resultado(s))."
            )

        del resultados[indice]

    _actualizar_esquema(_modificar)


def confirmar_envio_resultados(codigo: str) -> None:
    """
    Confirma el envío final de resultados de un participante: cambia su
    estado de "muestra_confirmada" a "resultados_enviados".

    Es una acción irreversible desde la vista del participante (ver
    CLAUDE.md, sección "Gating de pantallas por estado"): a partir de
    "resultados_enviados" el borrador de resultados y la confirmación de
    muestra quedan bloqueados para edición.

    Solo se permite confirmar el envío si el estado actual del
    participante es exactamente "muestra_confirmada" — no tiene sentido
    confirmar sin haber confirmado antes la llegada de la muestra, ni
    "reconfirmar" un envío que ya se hizo.

    La carga, modificación y guardado ocurren dentro de
    _actualizar_esquema(), que protege el ciclo completo con un lock de
    archivo para que dos escrituras simultáneas no se sobrescriban entre
    sí.

    Args:
        codigo: código de acceso real del participante (ej. "P7X29K").

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, no es un JSON válido, no tiene la clave "participantes"
            como objeto, si el código no corresponde a ningún participante
            registrado, si el estado del participante no es exactamente
            "muestra_confirmada", o si no se logra adquirir el lock de
            escritura a tiempo.
    """

    def _modificar(esquema: dict) -> None:
        participantes = esquema.get("participantes")
        if not isinstance(participantes, dict):
            raise RepositorioDatosError(
                "El archivo de resultados tiene un formato inesperado "
                "(se esperaba un objeto en 'participantes')."
            )

        participante = participantes.get(codigo)
        if participante is None:
            raise RepositorioDatosError(
                f"No existe un participante registrado con el código '{codigo}'."
            )

        if participante.get("estado") != "muestra_confirmada":
            raise RepositorioDatosError(
                f"No se puede confirmar el envío: el participante '{codigo}' "
                f"tiene estado '{participante.get('estado')}', se esperaba "
                "'muestra_confirmada'."
            )

        participante["estado"] = "resultados_enviados"

    _actualizar_esquema(_modificar)


def obtener_catalogos() -> dict:
    """
    Obtiene los catálogos del esquema (analitos, tecnicas,
    metodos_extraccion, estados_etiqueta, estados_embalaje_externo,
    estados_botella).

    Returns:
        dict: el contenido del campo "catalogos" del esquema, tal como
        está en data/resultados.json. Si el esquema todavía no tiene ese
        campo, devuelve un diccionario vacío en vez de fallar.

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, o no es un JSON válido (ver cargar_esquema()).
    """
    esquema = cargar_esquema()
    return esquema.get("catalogos") or {}


def obtener_cronograma() -> dict:
    """
    Obtiene el cronograma del esquema (fechas de envío de muestras, límite
    de recepción, límite de resultados y publicación).

    Returns:
        dict: el contenido del campo "cronograma" del esquema, tal como
        está en data/resultados.json. Si el esquema todavía no tiene ese
        campo (esquema creado antes de agregarlo al diseño), devuelve un
        diccionario vacío en vez de fallar.

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, o no es un JSON válido (ver cargar_esquema()).
    """
    esquema = cargar_esquema()
    return esquema.get("cronograma") or {}


def obtener_documentos() -> list[dict]:
    """
    Obtiene la lista de documentos descargables del esquema (protocolo del
    ensayo y otros), con sus metadatos (nombre_visible, nombre_archivo,
    fecha_subida).

    Returns:
        list[dict]: el contenido del campo "documentos" del esquema, tal
        como está en data/resultados.json. Si el esquema todavía no tiene
        ese campo (esquema creado antes de agregarlo al diseño), devuelve
        una lista vacía en vez de fallar.

    Raises:
        RepositorioDatosError: si data/resultados.json no existe, está
            vacío, o no es un JSON válido (ver cargar_esquema()).
    """
    esquema = cargar_esquema()
    return esquema.get("documentos") or []


def obtener_ruta_documento(nombre_archivo: str) -> Path:
    """
    Construye la ruta completa de un documento descargable dentro de
    data/documentos/, a partir del nombre de archivo guardado en sus
    metadatos (campo "nombre_archivo" en obtener_documentos()).

    No verifica que el archivo exista físicamente en disco — eso queda a
    cargo de quien llame a esta función (p. ej. app.py, al momento de leer
    los bytes del archivo para servirlo en un st.download_button).

    Args:
        nombre_archivo: nombre del archivo tal como está guardado en los
            metadatos del documento (ej. "protocolo_ea_2026_01.pdf").

    Returns:
        Path: ruta completa al archivo dentro de data/documentos/.
    """
    return RUTA_DOCUMENTOS / nombre_archivo
