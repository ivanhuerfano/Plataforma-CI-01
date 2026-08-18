# src/validacion.py
# Reglas de validación de resultados reportados por los participantes.
#
# Pendiente de implementar (ver CLAUDE.md, sección "Validaciones obligatorias"):
# 1. `analito` debe estar en el catálogo del esquema — rechazar si no.
# 2. Si `no_detectado = true` -> forzar `concentracion_mg_kg = null`.
# 3. Si `no_detectado = false` -> `concentracion_mg_kg` obligatorio, numérico,
#    >= 0, redondeado a 3 decimales exactos.
# 4. `tecnica` y `metodo_extraccion` son obligatorios siempre.
# 5. No se permiten analitos duplicados en el mismo envío de un participante.
