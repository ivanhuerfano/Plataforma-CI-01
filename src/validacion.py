# src/validacion.py
# Reglas de validación de resultados reportados por los participantes.
# Ver CLAUDE.md, sección "Validaciones obligatorias".


def validar_resultado(resultado: dict, catalogos: dict) -> tuple[bool, str | None]:
    """Valida un resultado individual contra los catálogos cerrados del esquema.

    Revisa, en orden: que `analito` exista en `catalogos["analitos"]`, que
    `tecnica` esté en `catalogos["tecnicas"]`, que `metodo_extraccion` esté
    en `catalogos["metodos_extraccion"]`, y la coherencia entre
    `no_detectado` y `concentracion_mg_kg` (null si no detectado; numérico
    y >= 0 si detectado).

    Args:
        resultado: dict con las claves analito, no_detectado,
            concentracion_mg_kg, tecnica y metodo_extraccion.
        catalogos: dict del esquema con las claves analitos, tecnicas y
            metodos_extraccion (listas de valores permitidos).

    Returns:
        (True, None) si el resultado es válido, o (False, mensaje) con un
        mensaje de error claro si no lo es.
    """
    analito = resultado.get("analito")
    if analito not in catalogos["analitos"]:
        return False, f"El analito '{analito}' no existe en el catálogo del esquema."

    tecnica = resultado.get("tecnica")
    if tecnica not in catalogos["tecnicas"]:
        return False, f"La técnica '{tecnica}' no es válida. Debe ser una de: {catalogos['tecnicas']}."

    metodo_extraccion = resultado.get("metodo_extraccion")
    if metodo_extraccion not in catalogos["metodos_extraccion"]:
        return False, (
            f"El método de extracción '{metodo_extraccion}' no es válido. "
            f"Debe ser uno de: {catalogos['metodos_extraccion']}."
        )

    no_detectado = resultado.get("no_detectado")
    concentracion_mg_kg = resultado.get("concentracion_mg_kg")

    if no_detectado:
        if concentracion_mg_kg is not None:
            return False, (
                f"El analito '{analito}' está marcado como no detectado, por lo que "
                "concentracion_mg_kg debe ser null."
            )
    else:
        if concentracion_mg_kg is None:
            return False, (
                f"El analito '{analito}' está marcado como detectado, por lo que "
                "concentracion_mg_kg es obligatorio."
            )
        if isinstance(concentracion_mg_kg, bool) or not isinstance(concentracion_mg_kg, (int, float)):
            return False, f"concentracion_mg_kg debe ser numérico para el analito '{analito}'."
        if concentracion_mg_kg < 0:
            return False, f"concentracion_mg_kg no puede ser negativo para el analito '{analito}'."

    return True, None


def redondear_concentracion(valor: float) -> float:
    """Redondea una concentración a exactamente 3 decimales.

    Args:
        valor: concentración en mg/kg a redondear.

    Returns:
        El valor redondeado a 3 decimales.
    """
    return round(valor, 3)


def validar_no_duplicado(analito: str, resultados_previos: list[dict]) -> tuple[bool, str | None]:
    """Verifica que un analito no esté repetido dentro del mismo envío.

    Args:
        analito: nombre del analito que se quiere agregar al envío.
        resultados_previos: lista de resultados ya incluidos en el envío
            actual del participante, cada uno con la clave `analito`.

    Returns:
        (True, None) si el analito no está duplicado, o (False, mensaje)
        con un mensaje de error claro indicando el analito repetido.
    """
    for resultado in resultados_previos:
        if resultado.get("analito") == analito:
            return False, f"El analito '{analito}' ya fue reportado en este envío. No se permiten duplicados."

    return True, None
