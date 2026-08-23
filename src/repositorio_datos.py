"""
src/repositorio_datos.py

Acceso al esquema de EA consolidado en data/resultados.json: carga y
validación del archivo, y consultas sobre el registro de un participante
(estado, confirmación de muestra, resultados, etc.).
"""

import json
from pathlib import Path

RUTA_RESULTADOS = Path(__file__).resolve().parent.parent / "data" / "resultados.json"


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
