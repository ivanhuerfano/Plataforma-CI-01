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
- Solo la vista de administrador (`admin/panel_admin.py`) tiene acceso al mapeo completo código↔identidad.

## Estructura de carpetas

```
ea-plataforma-resultados/
├── app.py                    # App principal Streamlit (vista participante)
├── data/
│   └── resultados.json       # JSON consolidado de resultados
├── src/
│   ├── auth.py                # Validación de código de participante
│   ├── validacion.py          # Reglas de validación de resultados
│   └── estadistica.py         # Z-scores, Algoritmo A (ISO 13528)
├── admin/
│   └── panel_admin.py         # Vista admin (mapeo código↔identidad, gestión de esquemas)
├── config/
│   └── participantes.json     # Mapeo código→participante — SENSIBLE, no exponer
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
- No hardcodear códigos de participantes ni datos reales de ejemplo en el código fuente — usar fixtures/mocks genéricos para pruebas.

## Pendientes de diseño (no asumir, preguntar a Iván si aplica)

- Definición exacta de la lista maestra de analitos por esquema (varía según matriz/ronda).
- Manejo de concurrencia al escribir el JSON consolidado (dos participantes enviando al mismo tiempo).
- Flujo de generación y distribución de códigos de acceso a participantes.
