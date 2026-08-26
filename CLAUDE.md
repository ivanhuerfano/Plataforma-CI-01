# CLAUDE.md

Este archivo da contexto persistente a Claude Code para trabajar en este repositorio. Léelo completo antes de proponer cambios de arquitectura.

## Qué es este proyecto

Plataforma web para que los participantes de un **Ensayo de Aptitud (EA)** de residuos de plaguicidas carguen sus resultados analíticos, y para analizar estadísticamente esos resultados conforme a ISO 13528.

Es un proyecto del **Instituto Colombiano Agropecuario (ICA)**, específicamente del **Laboratorio Nacional de Insumos Agrícolas (LANIA)**, dentro de la Subgerencia de Análisis y Diagnóstico (SAD), área de Investigación e Innovación (IIAD).

## Stack técnico

- **Frontend/backend**: Streamlit (Python)
- **Almacenamiento**: JSON (sin base de datos relacional por ahora)
- **Análisis estadístico**: ISO 13528 — puntuaciones Z, Algoritmo A (robust statistics), prueba de Cochran

## Terminología de dominio (usar siempre estos términos, no traducir ni inventar sinónimos)

- **EA**: Ensayo de Aptitud
- **MR / MRC**: Material de Referencia / Material de Referencia Certificado
- **IEA**: Ítem de Ensayo de Aptitud
- **PEA**: Proveedor de Ensayo de Aptitud
- **PMR**: Productor de Material de Referencia
- **GGCA**: (sigla institucional de gestión de calidad — confirmar alcance con Iván si aparece en requerimientos nuevos)
- **ONAC**: Organismo Nacional de Acreditación de Colombia (entidad acreditadora)
- **Analito**: sustancia (plaguicida) que se determina en cada muestra
- **Matriz**: tipo de alimento/producto analizado (ej. tomate)

## Normas de referencia

- **ISO/IEC 17043:2023**: requisitos generales para EA
- **ISO 17034:2016**: requisitos para productores de materiales de referencia
- **ISO 13528**: métodos estadísticos para EA (Z-scores, Algoritmo A, Cochran)
- Documento interno base: Manual Técnico GSA-MC-SAD-003 V3 (diciembre 2025)

## Reglas de negocio — carga de resultados

### Autenticación
- Cada participante ingresa con un **código único** (sin contraseña).
- El código de acceso real (ej. `P7X29K`) es distinto del **código público** (ej. `P-01`) que se muestra en reportes anonimizados.
- El mapeo código real ↔ identidad del participante vive en `config/participantes.json` y **nunca** se expone al participante ni en reportes.

### Estructura de datos (JSON consolidado)
- Un archivo consolidado por esquema de EA (`esquema_id`).
- Cada participante tiene una lista de `resultados`, uno por analito reportado.
- Ejemplo de estructura — ver `data/resultados.json` para el esquema vivo.

### Campos de cada resultado (todos obligatorios salvo lo indicado)
| Campo | Tipo | Reglas |
|---|---|---|
| `analito` | string | Debe existir en `catalogos.analitos` (lista cerrada, desplegable — nunca texto libre) |
| `no_detectado` | boolean | Si `true`, `concentracion_mg_kg` debe ser `null` |
| `concentracion_mg_kg` | number \| null | Obligatorio si `no_detectado = false`. Siempre en mg/kg, exactamente 3 decimales |
| `tecnica` | string | Uno de: `GC-MS`, `LC-MS` (desplegable cerrado) |
| `metodo_extraccion` | string | Uno de: `QuEChERS CEN`, `AOAC` (desplegable cerrado) |

### Validaciones obligatorias (`src/validacion.py`)
1. `analito` debe estar en el catálogo del esquema — rechazar si no.
2. Si `no_detectado = true` → forzar `concentracion_mg_kg = null`, ignorar cualquier valor recibido.
3. Si `no_detectado = false` → `concentracion_mg_kg` es obligatorio, numérico, ≥ 0, redondeado a 3 decimales exactos.
4. `tecnica` y `metodo_extraccion` son obligatorios siempre (incluso si no detectado).
5. **No se permiten analitos duplicados** en el mismo envío de un participante — rechazar con mensaje claro indicando cuál analito está repetido.

### Anonimización
- Los participantes solo ven su propia identidad real; a los demás los ven por `codigo_publico` (ej. `P-01`) en gráficas y comparaciones.
- Dentro de la vista de administrador (`admin/panel_admin.py`), solo el rol de líder del esquema tiene acceso al mapeo completo código↔identidad. El rol de profesional de análisis de datos, aunque comparte el mismo archivo, nunca debe ver este mapeo (ver sección "Roles de administración").

## Estados del participante

Cada participante avanza por esta secuencia de estados, almacenada en el campo `estado` dentro de su registro en data/resultados.json:

registrado → muestra_confirmada → resultados_enviados

- `registrado`: código válido, aún no ha confirmado llegada de muestra.
- `muestra_confirmada`: diligenció fecha de llegada, número de unidad recibida y observaciones (editable libremente mientras no haya enviado resultados).
- `resultados_enviados`: confirmó el envío final de resultados (bloquea edición del borrador y de la confirmación de muestra).

## Gating de pantallas por estado

- Confirmación de llegada de muestra: accesible en estado `registrado` o `muestra_confirmada`. Campos:
  - `fecha_llegada` (fecha)
  - `hora_llegada` (hora)
  - `numero_unidad` (texto libre, sin validación automática — solo trazabilidad documental)
  - `temperatura_llegada_c` (numérico, °C)
  - `estado_etiqueta` (desplegable cerrado: `catalogos.estados_etiqueta` — "legible", "borrada", "dañada")
  - `estado_embalaje_externo` (desplegable cerrado: `catalogos.estados_embalaje_externo` — "bien", "dañado") — se refiere al empaque/caja de envío, distinto del frasco/botella interno
  - `estado_botella` (desplegable cerrado: `catalogos.estados_botella` — "bien", "golpeada", "rota") — se refiere al envase/frasco que contiene el ítem de ensayo
  - `sello_seguridad_integro` (booleano sí/no)
  - `documentacion_adjunta` (booleano sí/no — indica si llegó con ficha de seguridad e instrucciones de uso/almacenamiento)
  - `recepcion_dentro_plazo` (booleano sí/no, marcado manualmente por el participante según lo que se le haya informado, no calculado automáticamente contra ninguna fecha límite)
  - `observaciones` (texto libre)

  Todos editables libremente mientras estado != `resultados_enviados`.
- Carga de resultados: accesible solo si estado es `muestra_confirmada` o posterior. Funciona como borrador editable (agregar/editar/eliminar resultados libremente) hasta que el participante confirma el envío final mediante una acción explícita ("Confirmar envío final", con checkbox de confirmación por ser irreversible desde la vista del participante). Al confirmar, estado pasa a `resultados_enviados` y el borrador queda bloqueado.

  Flujo de carga:
  - El participante agrega resultados de a uno mediante un formulario: `analito` (desplegable desde `catalogos.analitos`), checkbox "no detectado", `concentracion_mg_kg` (si corresponde), `tecnica` (desplegable desde `catalogos.tecnicas`) y `metodo_extraccion` (desplegable desde `catalogos.metodos_extraccion`).
  - Antes de agregar cada resultado al borrador, se valida en este orden: `validar_no_duplicado()` (`src/validacion.py`) contra los resultados ya en el borrador, y luego `validar_resultado()` (`src/validacion.py`) contra los catálogos y reglas de coherencia. Si ambas pasan, se aplica `redondear_concentracion()` (solo si no fue marcado "no detectado") antes de guardar.
  - El borrador es completamente editable: se pueden agregar y eliminar resultados libremente mientras estado == `muestra_confirmada`.
  - No existe un mínimo de resultados requeridos para poder confirmar el envío — el participante puede confirmar con cualquier cantidad, incluso cero.
  - La confirmación de envío final requiere una acción explícita: un checkbox "confirmo que estos son mis resultados finales" + botón, dado que es irreversible desde la vista del participante (cambia estado a `resultados_enviados` y bloquea toda edición posterior del borrador y de la confirmación de muestra).
- Resultados propios: accesible solo si estado == `resultados_enviados`.
- Comparación anonimizada: accesible solo si el esquema tiene `publicacion_resultados_habilitada == true` Y el participante tiene estado == `resultados_enviados`.

## Etapa de informe preliminar y corrección puntual

Después de `resultados_enviados`, el líder del esquema puede habilitar corrección puntual para un participante específico, marcando en su registro qué analito(s) exactos puede corregir (no todos los resultados, solo los marcados). Esto se controla con el campo `analitos_en_correccion` (lista de nombres de analitos) en el registro del participante en data/resultados.json — vacía ([]) en condiciones normales.

Cuando `analitos_en_correccion` no está vacía, la app debe mostrar al participante una pantalla de corrección puntual: solo los analitos listados ahí son editables, el resto de sus resultados se muestran de solo lectura. Al guardar la corrección, `analitos_en_correccion` se vacía automáticamente ([]), cerrando la ventana de edición.

## Cronograma del esquema

A nivel de esquema (`data/resultados.json`), se agrega el campo `"cronograma"`:

```json
{
  "cronograma": {
    "fecha_envio_muestras": "2026-08-10",
    "fecha_limite_recepcion": "2026-08-20",
    "fecha_limite_resultados": "2026-09-15",
    "fecha_publicacion": "2026-10-01"
  }
}
```

Son fechas estructuradas (no texto libre), gestionadas por el líder del esquema desde el panel admin. Se muestran a los participantes en la pantalla de confirmación de llegada de muestra. Quedan disponibles para lógica automática futura (ej. comparar contra `fecha_llegada`), aunque por ahora el campo `recepcion_dentro_plazo` sigue siendo de marcado manual por el participante.

## Documentos descargables del esquema

A nivel de esquema (`data/resultados.json`), se agrega el campo `"documentos"`: lista de objetos con `nombre_visible`, `nombre_archivo` y `fecha_subida`:

```json
{
  "documentos": [
    {
      "nombre_visible": "Protocolo del ensayo",
      "nombre_archivo": "protocolo_ea_2026_01.pdf",
      "fecha_subida": "2026-08-01"
    }
  ]
}
```

Los archivos físicos (PDFs) se almacenan en `data/documentos/` (no en `assets/`, que se reserva para recursos de diseño fijos como el logo institucional). Esta carpeta está excluida de Git (`.gitignore`) porque su contenido se sube dinámicamente desde el panel admin y no debe versionarse (evita bloat del repositorio con binarios). Gestión (subir/reemplazar) exclusiva del líder del esquema. Se muestran como botones de descarga (`st.download_button`) en la pantalla de confirmación de llegada de muestra, junto al cronograma.

## Roles de administración

Existen dos roles con acceso diferenciado a los datos, cada uno con su propia contraseña (hasheada) en config/admin_config.json (protegido en .gitignore):

- **Líder del esquema**: acceso completo — identidad real de participantes, código de acceso real, código público, estados, resultados y z-scores. Puede: gestionar catálogos (analitos, técnicas, métodos de extracción — los 3 editables), registrar nuevos participantes (genera código real aleatorio único + código público secuencial automáticamente), activar/desactivar publicacion_resultados_habilitada, habilitar corrección puntual de analitos específicos por participante, y gestionar el cronograma del esquema y los documentos descargables (subir/reemplazar).

- **Profesional de análisis de datos**: acceso restringido — solo código público, estados, resultados y z-scores calculados. NUNCA ve nombre ni código de acceso real del participante (para evitar sesgo de confirmación en el análisis estadístico). Puede ejecutar el cálculo estadístico (Algoritmo A / z-scores vía src/estadistica.py) sobre los datos anonimizados. Sin acceso a gestión de catálogos, registro de participantes, ni a los interruptores de publicación/corrección.

Regla de implementación: cualquier función que exponga datos de participantes al rol de analista de datos debe devolver una copia filtrada de la información (sin campos `nombre` ni el código de acceso real usado como clave), nunca el diccionario completo de config/participantes.json ni el mapeo código real→identidad.

Nota sobre la interfaz: la vista de administración vive en un único archivo `admin/panel_admin.py`, con lógica condicional por rol (`if rol == "lider"` / `"analista_datos"`). La separación de datos entre roles se garantiza a nivel de función, no de interfaz: cualquier función que arme datos para el rol de analista de datos debe devolver una copia ya filtrada (sin `nombre` ni código de acceso real), sin importar cómo esté organizado el archivo de la vista.

## Esquema de datos actualizado (data/resultados.json)

Nuevos campos agregados al esquema original:
- A nivel de esquema: `publicacion_resultados_habilitada` (boolean, controlado solo por el líder).
- A nivel de esquema, `catalogos` incluye ahora tres listas nuevas, editables desde el panel admin (mismo tratamiento que `analitos`, `tecnicas` y `metodos_extraccion` — gestionables por el líder del esquema, ver sección "Roles de administración"): `estados_etiqueta`, `estados_embalaje_externo`, `estados_botella`.
- A nivel de esquema: `cronograma` (objeto con las fechas del esquema, ver sección "Cronograma del esquema") y `documentos` (lista de documentos descargables, ver sección "Documentos descargables del esquema"), ambos gestionados solo por el líder del esquema.
- A nivel de cada participante: `estado` (ver "Estados del participante"), `confirmacion_muestra` (objeto con fecha_llegada, hora_llegada, numero_unidad, temperatura_llegada_c, estado_etiqueta, estado_embalaje_externo, estado_botella, sello_seguridad_integro, documentacion_adjunta, recepcion_dentro_plazo, observaciones — ver "Gating de pantallas por estado"), `analitos_en_correccion` (lista, ver "Etapa de informe preliminar y corrección puntual").

## Estructura de carpetas

```
ea-plataforma-resultados/
├── app.py                    # App principal Streamlit (vista participante)
├── data/
│   ├── resultados.json       # JSON consolidado de resultados
│   └── documentos/           # Archivos subidos por el líder — excluido de Git, no versionar
├── src/
│   ├── auth.py                # Validación de código de participante
│   ├── validacion.py          # Reglas de validación de resultados
│   └── estadistica.py         # Z-scores, Algoritmo A (ISO 13528)
├── admin/
│   └── panel_admin.py         # Vista admin (mapeo código↔identidad, gestión de esquemas)
├── config/
│   ├── participantes.json     # Mapeo código→participante — SENSIBLE, no exponer
│   └── admin_config.json      # Credenciales hasheadas de roles admin — SENSIBLE, no exponer, protegido en .gitignore
├── .gitignore
├── requirements.txt
└── CLAUDE.md
```

## Convenciones de código

- Nombres de variables y funciones en español, consistente con el resto del proyecto (`analito`, `concentracion_mg_kg`, no mezclar con inglés).
- Comentarios y docstrings en español.
- Cualquier cambio al esquema de `resultados.json` debe reflejarse también en este archivo.

## Seguridad y privacidad

- `config/participantes.json` nunca debe subirse expuesto si el repo llega a ser público — mantenerlo en `.gitignore` o cifrado.
- `config/admin_config.json` nunca debe subirse expuesto si el repo llega a ser público — mantenerlo en `.gitignore` o cifrado.
- `data/documentos/` se excluye de Git por tamaño de binarios (PDFs subidos dinámicamente desde el panel admin), no por sensibilidad de contenido — a diferencia de `config/participantes.json` y `config/admin_config.json`, que se excluyen por sensibilidad.
- No hardcodear códigos de participantes ni datos reales de ejemplo en el código fuente — usar fixtures/mocks genéricos para pruebas.

## Pendientes de diseño (no asumir, preguntar a Iván si aplica)

- Definición exacta de la lista maestra de analitos por esquema (varía según matriz/ronda).
- Manejo de concurrencia al escribir el JSON consolidado (dos participantes enviando al mismo tiempo).
- Flujo de generación y distribución de códigos de acceso a participantes.
