# src/estadistica.py
# Estadística de ensayos de aptitud conforme a ISO 13528: valor asignado y
# desviación robusta (Algoritmo A), sigma de aptitud (criterio SANTE) y
# z-scores. Ver CLAUDE.md, sección "Normas de referencia".

import statistics


class EstadisticaError(Exception):
    """Clase base para errores de cálculo estadístico en este módulo."""


class DatosInsuficientesError(EstadisticaError):
    """Se lanza cuando no hay suficientes valores para un cálculo robusto."""


class SigmaInvalidoError(EstadisticaError):
    """Se lanza cuando sigma es 0 (o negativo) y no puede usarse como divisor."""


MINIMO_VALORES_ALGORITMO_A = 5


def calcular_algoritmo_a(
    valores: list[float],
    max_iteraciones: int = 10,
    tolerancia: float = 1e-6,
) -> tuple[float, float]:
    """Calcula la media y desviación estándar robustas mediante el
    Algoritmo A de ISO 13528 (Anexo C.3).

    El Algoritmo A estima un valor asignado (x*) y una desviación robusta
    (s*) sin descartar valores atípicos, sino "winsorizándolos": los
    acerca al resto de la distribución en cada iteración, con lo cual su
    influencia se reduce pero no se elimina.

    Procedimiento (ISO 13528, C.3):
        1. Valores iniciales:
           x* = mediana(x_i)
           s* = 1.483 * mediana(|x_i - x*|)   (MADe, desviación absoluta
                mediana escalada a una estimación consistente con la
                desviación estándar de una normal)
        2. Winsorización: se calcula el límite φ = 1.5 * s*. Todo valor
           x_i que caiga fuera del intervalo [x* - φ, x* + φ] se reemplaza
           por el límite más cercano (x* - φ o x* + φ); los demás valores
           quedan sin cambio.
        3. Recálculo:
           nuevo x* = media aritmética de los valores winsorizados
           nuevo s* = 1.134 * sqrt(Σ(x_i_winsorizado - nuevo x*)^2 / (p - 1))
           (1.134 corrige el sesgo introducido por la winsorización)
        4. Se repiten los pasos 2 y 3 hasta que el cambio de x* y de s*
           entre iteraciones sea menor que `tolerancia`, o hasta agotar
           `max_iteraciones`.

    Args:
        valores: lista de resultados numéricos de los participantes para
            un mismo analito (todos en las mismas unidades, mg/kg).
        max_iteraciones: número máximo de iteraciones del algoritmo antes
            de detenerse aunque no haya convergido.
        tolerancia: diferencia absoluta máxima entre x* (y entre s*) de
            una iteración a la siguiente para considerar que el algoritmo
            convergió.

    Returns:
        (media_robusta, desviacion_robusta): x* y s* finales.

    Raises:
        DatosInsuficientesError: si `valores` está vacío o tiene menos de
            5 elementos. Con menos datos el Algoritmo A no produce una
            estimación robusta confiable.
    """
    if len(valores) < MINIMO_VALORES_ALGORITMO_A:
        raise DatosInsuficientesError(
            f"Se requieren al menos {MINIMO_VALORES_ALGORITMO_A} valores para "
            f"calcular el Algoritmo A (ISO 13528, Anexo C). Se recibieron {len(valores)}."
        )

    x_estrella = statistics.median(valores)
    mad = statistics.median(abs(x_i - x_estrella) for x_i in valores)
    s_estrella = 1.483 * mad

    for _ in range(max_iteraciones):
        if s_estrella == 0:
            break

        phi = 1.5 * s_estrella
        limite_inferior = x_estrella - phi
        limite_superior = x_estrella + phi
        valores_winsorizados = [
            min(max(x_i, limite_inferior), limite_superior) for x_i in valores
        ]

        nuevo_x_estrella = statistics.mean(valores_winsorizados)
        suma_cuadrados = sum(
            (x_i - nuevo_x_estrella) ** 2 for x_i in valores_winsorizados
        )
        nuevo_s_estrella = 1.134 * (suma_cuadrados / (len(valores) - 1)) ** 0.5

        convergio = (
            abs(nuevo_x_estrella - x_estrella) < tolerancia
            and abs(nuevo_s_estrella - s_estrella) < tolerancia
        )
        x_estrella, s_estrella = nuevo_x_estrella, nuevo_s_estrella
        if convergio:
            break

    return x_estrella, s_estrella


def calcular_sigma_sante(valor_asignado: float, porcentaje: float = 0.25) -> float:
    """Calcula sigma para aptitud (σ_pt) según el criterio SANTE.

    El documento de trabajo SANTE (guía de la UE para residuos de
    plaguicidas) define sigma como un porcentaje fijo del valor asignado,
    en lugar de derivarlo de la dispersión reportada por los
    participantes. Por defecto se usa 25 %, el valor típico de SANTE para
    residuos de plaguicidas.

    Fórmula:
        sigma = porcentaje * valor_asignado

    Args:
        valor_asignado: valor de referencia (mg/kg) contra el cual se
            evalúan los participantes.
        porcentaje: fracción del valor asignado que se usa como sigma
            (0.25 = 25 %, el valor por defecto de SANTE).

    Returns:
        sigma calculado (mg/kg), en las mismas unidades que valor_asignado.
    """
    return porcentaje * valor_asignado


def calcular_z_score(valor_participante: float, valor_asignado: float, sigma: float) -> float:
    """Calcula el z-score de un resultado de participante (ISO 13528).

    Fórmula (ISO 13528):
        z = (x - x_asignado) / sigma

    donde x es el resultado del participante, x_asignado es el valor de
    referencia del EA (obtenido por Algoritmo A o por laboratorio de
    referencia) y sigma es la desviación estándar para evaluación de
    aptitud (σ_pt).

    Args:
        valor_participante: resultado reportado por el participante (mg/kg).
        valor_asignado: valor asignado del EA (mg/kg).
        sigma: desviación estándar para evaluación de aptitud (mg/kg).

    Returns:
        El z-score calculado.

    Raises:
        SigmaInvalidoError: si sigma es 0 (o negativo), ya que no puede
            usarse como divisor ni tiene sentido como medida de dispersión.
    """
    if sigma <= 0:
        raise SigmaInvalidoError(
            f"sigma debe ser mayor que 0 para calcular un z-score; se recibió {sigma}."
        )

    return (valor_participante - valor_asignado) / sigma


def interpretar_z_score(z: float) -> str:
    """Clasifica un z-score según el criterio estándar de ISO 13528.

    Criterio (ISO 13528):
        |z| <= 2          -> "satisfactorio"
        2 < |z| < 3        -> "cuestionable"
        |z| >= 3           -> "insatisfactorio"

    Args:
        z: z-score ya calculado (ver `calcular_z_score`).

    Returns:
        Una de las cadenas: "satisfactorio", "cuestionable" o
        "insatisfactorio".
    """
    z_absoluto = abs(z)
    if z_absoluto <= 2:
        return "satisfactorio"
    if z_absoluto < 3:
        return "cuestionable"
    return "insatisfactorio"


def obtener_valor_y_sigma(
    criterio: str,
    valores_participantes: list[float] | None = None,
    valor_referencia: float | None = None,
) -> tuple[float, float]:
    """Orquesta el cálculo de (valor_asignado, sigma) según el criterio
    elegido para el esquema de EA.

    Dos criterios posibles, ambos contemplados en ISO 13528:
        - "algoritmo_a": el valor asignado y su dispersión se derivan de
          los propios resultados de los participantes, vía
          `calcular_algoritmo_a` (ISO 13528, Anexo C). Se usa cuando no
          hay un material de referencia certificado o laboratorio de
          referencia disponible.
        - "laboratorio_referencia": el valor asignado es el valor
          reportado por un laboratorio de referencia o MRC, y sigma se
          calcula como un porcentaje fijo de ese valor mediante
          `calcular_sigma_sante` (criterio SANTE).

    Args:
        criterio: "algoritmo_a" o "laboratorio_referencia".
        valores_participantes: resultados de los participantes para el
            analito (obligatorio si criterio == "algoritmo_a").
        valor_referencia: valor asignado por laboratorio de referencia o
            MRC (obligatorio si criterio == "laboratorio_referencia").

    Returns:
        (valor_asignado, sigma) según el criterio elegido.

    Raises:
        ValueError: si `criterio` no es "algoritmo_a" ni
            "laboratorio_referencia", o si falta el argumento requerido
            para el criterio elegido.
        DatosInsuficientesError: si criterio == "algoritmo_a" y
            `valores_participantes` no tiene suficientes valores (ver
            `calcular_algoritmo_a`).
    """
    if criterio == "algoritmo_a":
        if valores_participantes is None:
            raise ValueError(
                "Se requiere 'valores_participantes' cuando criterio == 'algoritmo_a'."
            )
        return calcular_algoritmo_a(valores_participantes)

    if criterio == "laboratorio_referencia":
        if valor_referencia is None:
            raise ValueError(
                "Se requiere 'valor_referencia' cuando criterio == 'laboratorio_referencia'."
            )
        sigma = calcular_sigma_sante(valor_referencia)
        return valor_referencia, sigma

    raise ValueError(
        f"Criterio '{criterio}' no reconocido. Debe ser 'algoritmo_a' o 'laboratorio_referencia'."
    )
