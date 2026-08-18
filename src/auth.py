"""
src/auth.py

Validación del código de acceso de participante contra el mapeo
código_real -> identidad almacenado en config/participantes.json.
"""

import json
from pathlib import Path

RUTA_PARTICIPANTES = Path(__file__).resolve().parent.parent / "config" / "participantes.json"


class ArchivoParticipantesError(Exception):
    """Error al leer o interpretar config/participantes.json."""


def _cargar_participantes() -> dict:
    """
    Carga el mapeo completo código_real -> datos del participante desde
    config/participantes.json.

    Returns:
        dict: mapeo código_real -> {"nombre": str, "codigo_publico": str}.

    Raises:
        ArchivoParticipantesError: si el archivo no existe, está vacío,
            no contiene un JSON válido, o su estructura no es un objeto.
    """
    if not RUTA_PARTICIPANTES.exists():
        raise ArchivoParticipantesError(
            f"No se encontró el archivo de participantes en {RUTA_PARTICIPANTES}."
        )

    contenido = RUTA_PARTICIPANTES.read_text(encoding="utf-8").strip()
    if not contenido:
        raise ArchivoParticipantesError("El archivo de participantes está vacío.")

    try:
        datos = json.loads(contenido)
    except json.JSONDecodeError as error:
        raise ArchivoParticipantesError(
            "El archivo de participantes no contiene un JSON válido."
        ) from error

    if not isinstance(datos, dict):
        raise ArchivoParticipantesError(
            "El archivo de participantes tiene un formato inesperado "
            "(se esperaba un objeto JSON)."
        )

    return datos


def validar_codigo(codigo_ingresado: str) -> dict | None:
    """
    Valida un código de acceso de participante.

    Busca `codigo_ingresado` como clave en el mapeo código_real -> identidad
    de config/participantes.json. No expone el mapeo completo: solo devuelve
    los datos del participante encontrado (si lo hay).

    Args:
        codigo_ingresado: código de acceso real ingresado por el
            participante (ej. "P7X29K").

    Returns:
        dict | None: {"nombre": str, "codigo_publico": str} si el código
        existe en el mapeo; None si no existe (la vista decide cómo
        informar al usuario, sin lanzar excepción por código inválido).

    Raises:
        ArchivoParticipantesError: si config/participantes.json no existe,
            está vacío o no es un JSON válido. Este sí es un error de
            configuración del sistema, no de código inválido.
    """
    participantes = _cargar_participantes()

    datos_participante = participantes.get(codigo_ingresado)
    if datos_participante is None:
        return None

    return {
        "nombre": datos_participante.get("nombre"),
        "codigo_publico": datos_participante.get("codigo_publico"),
    }
