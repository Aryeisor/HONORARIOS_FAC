# Honorarios Médicos Por Facturado

Aplicación de escritorio para Windows que automatiza la liquidación de honorarios médicos de las especialidades facturadas a COOSALUD. Lee el Excel que se exporta del sistema de facturación, aplica las reglas de cada especialidad y genera un archivo de trabajo listo para la revisión contable.

## Contenido

1. [Características](#características)
2. [Especialidades soportadas](#especialidades-soportadas)
3. [Requisitos](#requisitos)
4. [Instalación para desarrollo](#instalación-para-desarrollo)
5. [Uso de la aplicación](#uso-de-la-aplicación)
6. [Archivo de entrada](#archivo-de-entrada)
7. [Archivo de salida](#archivo-de-salida)
8. [Reglas de liquidación](#reglas-de-liquidación)
9. [Datos que guarda la aplicación](#datos-que-guarda-la-aplicación)
10. [Arquitectura](#arquitectura)
11. [Cómo agregar una especialidad](#cómo-agregar-una-especialidad)
12. [Pruebas](#pruebas)
13. [Empaquetado y distribución](#empaquetado-y-distribución)
14. [Solución de problemas](#solución-de-problemas)

## Características

- Liquidación por especialidad a partir de un Excel de entrada, sin modificar el archivo original.
- Verificación automática del archivo antes de procesarlo: hojas requeridas, datos faltantes y avisos.
- Bloqueo de la liquidación (sin generar archivo) cuando, en Ortopedia y Urología, un procedimiento a liquidar no aparece en la hoja HOSVIREPORT.
- Detección de servicios anulados, casos especiales (AMARILLO) y duplicados.
- Porcentajes de pago por especialidad con fecha de vigencia, historial de cambios y respaldo previo a cada cambio.
- Historial de liquidaciones con filtros por especialidad, estado y mes, total de la aplicación frente al total pagado, cierre de la liquidación (Terminado) protegido con clave y registro de auditoría.
- Panel de observaciones al terminar: filas sin tarifa, sin porcentaje o con porcentaje no esperado.
- Interfaz con menú lateral, modo claro y oscuro, y ayuda integrada con buscador.
- Empaquetado en una carpeta distribuible, sin datos de pacientes ni historial.

## Especialidades soportadas

| Especialidad | Porcentaje de pago | Hoja HOSVIREPORT |
|---|---|---|
| Ortopedia | Uno solo (base 70 %) | Obligatoria |
| Urología | Uno solo (base 90 %) | Obligatoria |
| Cardiología | Dos: consultas (base 90 %) y procedimientos (base 36 %) | No se usa |
| Fonoaudiología | Uno solo (base 70 %) | No se usa |

Los porcentajes base son los valores iniciales; cada uno se puede cambiar desde la pantalla Porcentajes.

## Requisitos

- Windows 10 u 11 para usar la aplicación empaquetada (no requiere Python ni Excel instalados).
- Para desarrollo: Python 3.10 o superior.
- Dependencias de ejecución: `openpyxl` y `ttkbootstrap` (opcional, mejora el aspecto; sin él la aplicación usa los estilos estándar de Tkinter).
- Dependencias de desarrollo (`requirements-dev.txt`): `pytest` y `pyinstaller`.

## Instalación para desarrollo

```bash
git clone https://github.com/Aryeisor/HONORARIOS_FAC.git
cd HONORARIOS_FAC
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
python main.py
```

## Uso de la aplicación

El menú lateral tiene cuatro pantallas.

### Liquidar

1. Elegir la especialidad.
2. Revisar el porcentaje base. Si en esa liquidación se necesita otro, escribirlo en *Para esta liquidación*; solo se usa esa vez. Al terminar, la aplicación pregunta si se quiere dejar como nuevo porcentaje base.
3. Elegir el archivo de entrada. La aplicación sugiere el nombre del archivo de salida y verifica el contenido de inmediato; el recuadro de color indica si se puede liquidar (verde), si hay avisos (amarillo) o si hay algo que impide liquidar (rojo).
4. Pulsar *Procesar archivo*. El avance se muestra en la barra y en la bitácora.
5. Al terminar, el aviso indica si quedaron filas por revisar. *Ver observaciones* abre la lista con factura, paciente, código y observación.

Botones auxiliares: *Limpiar*, *Abrir carpeta*, *Abrir último* y *Copiar resumen*.

### Porcentajes

Muestra el porcentaje vigente de cada especialidad, la fecha desde la que rige, los cambios programados y el historial. Cada cambio pide confirmación, tiene fecha *vigente desde* y genera un respaldo de la base antes de guardarse.

### Historial

Lista las liquidaciones hechas en el equipo, de la más reciente a la más antigua.

- **Filtros:** especialidad, estado (En edición o Terminadas) y mes en que se liquidó.
- **Total de la app:** suma de `VLR. A AUTORIZAR` de la hoja PEDIR FAC (el total que muestra el Excel). No se edita.
- **Total pagado:** arranca igual al total de la app y puede editarse mientras la liquidación esté en edición.
- **Terminado:** bloquea el total pagado. Para reabrirla se necesita la clave.
- **Clave:** se crea desde el botón *Clave…* (mínimo 6 caracteres). Se guarda cifrada con PBKDF2 y no se puede recuperar.
- **Auditoría:** registra cada cambio con usuario de Windows, fecha, valor anterior y nuevo, y también los intentos fallidos de clave.

### Ayuda

Guía por temas con buscador. Explica cada pantalla, el formato de los archivos, los avisos y el significado de cada hoja de salida.

## Archivo de entrada

Un libro de Excel (`.xlsx`) exportado del sistema de facturación, con estas hojas:

| Hoja | Especialidades | Contenido |
|---|---|---|
| `Sheet0` (primera hoja) | Todas | Datos de facturación. Los encabezados están en la fila 5. |
| `COOSALUD` | Todas | Tarifario por código de procedimiento. No se valida ni se modifica; si un código se repite, vale el último; si falta, el valor a autorizar queda en cero. |
| `HOSVIREPORT` | Ortopedia y Urología | Rol (cirujano o ayudante) y porcentaje de cada procedimiento. |

## Archivo de salida

El archivo generado tiene siempre las hojas en este orden:

| Hoja | Contenido |
|---|---|
| `Sheet0` | Copia exacta de la hoja original, sin cambios, para comparar. |
| `ANULADOS` | Servicios que se cancelan entre sí (saldo neto cero). Es la primera regla que se aplica a cada fila. |
| `AMARILLO` | Casos que no se liquidan de la forma normal; la contadora los revisa y los pasa a particular a mano. |
| `DUPLICADOS` | Consulta, interconsulta o cuidado del mismo paciente el mismo día: solo se paga una, la de mayor saldo. |
| `PRE` | Filas calculadas con tarifas, porcentajes, totales y la columna `OBS`. |
| `PEDIR FAC` | Las mismas filas para pedir la facturación, con su cuadro de totales. |

La hoja `PRE` incluye un cuadro resumen: *TOTAL BAJAR HOSV* (suma de `SALDO`), *TOTAL COOSALUD* (suma de `VLR. A AUTORIZAR`) y la diferencia entre ambos.

## Reglas de liquidación

- **Prioridad de clasificación:** primero ANULADOS, luego AMARILLO y luego DUPLICADOS.
- **Valor a autorizar:** sale del tarifario COOSALUD. Sin tarifa, el valor queda en cero y la fila se marca en `OBS`.
- **Distribución por rol (Ortopedia y Urología):** el porcentaje que trae HOSVIREPORT (100, 75, 70, 60 o 50 %) define cuánto se paga por procedimiento. Un porcentaje distinto se marca como *Porcentaje no esperado* y queda en cero.
- **Porcentaje de pago:** se aplica el porcentaje vigente de la especialidad (o el escrito para esa liquidación).
- **Bloqueo por HOSVIREPORT incompleta:** en Ortopedia y Urología, si un procedimiento que se liquidaría no está en HOSVIREPORT, no se genera el archivo y se lista lo que falta.
- **Avisos que no bloquean:** registros de HOSVIREPORT sin usar, roles distintos de Cirujano o Ayudante 2 y porcentajes no esperados.

El comportamiento de cada especialidad está protegido por pruebas de referencia (ver [Pruebas](#pruebas)).

## Datos que guarda la aplicación

La aplicación crea sus datos en `%LOCALAPPDATA%\HONORARIOS` la primera vez que se abre:

| Archivo | Contenido |
|---|---|
| `porcentajes.db` | Base SQLite con los porcentajes y su vigencia, el historial de cambios, las liquidaciones, la clave (cifrada) y la auditoría. |
| `preferencias.json` | Preferencia de modo claro u oscuro. |
| `respaldos/` | Copias de la base creadas antes de cada cambio de porcentajes. |

Si existe un `settings.json` de versiones anteriores, sus porcentajes se migran una sola vez. La variable de entorno `HONORARIOS_DB` permite apuntar a otra base (útil en pruebas).

Los archivos de pacientes (Excel de entrada y salida) no se guardan dentro de la aplicación ni deben subirse al repositorio.

## Arquitectura

```
main.py                      Punto de entrada
honorarios_app/
  config/                    Configuración, rutas de datos y versión
  core/
    processor.py             Flujo de liquidación común a todas las especialidades
    reglas_comunes.py        Anulados, duplicados y cruce con HOSVIREPORT
    porcentajes.py           Base SQLite: porcentajes, vigencias e historial
    liquidaciones.py         Historial, total pagado, Terminado, clave y auditoría
    verificacion.py          Revisión del archivo antes de liquidar
    observaciones.py         Filas con observación para el panel de resultados
    excel_utils.py, output_writer.py, hoja_original.py
  specialties/
    registro.py              Registro único de especialidades
    base.py                  Reglas comunes
    ortopedia.py, urologia.py, cardiologia.py, fonoaudiologia.py
  services/                  Fábrica de especialidades
  ui/                        Ventana principal, páginas, componentes y temas
  resources/                 Ícono
tools/                       Empaquetado y generación de referencias
tests/                       Pruebas automáticas
```

Principios de diseño:

- **Un único procesador** (`core/processor.py`) ejecuta el flujo; cada especialidad aporta solo sus reglas.
- **Un único registro** (`specialties/registro.py`) describe cada especialidad: nombre, clase de reglas, si exige HOSVIREPORT y su modo de porcentaje.
- **La interfaz no contiene reglas de negocio:** el procesamiento corre en un hilo aparte y la ventana solo muestra el resultado.

## Cómo agregar una especialidad

1. Crear `honorarios_app/specialties/<nombre>.py` con su clase de reglas, heredando de la base.
2. Agregar una entrada `Especialidad(...)` en `ESPECIALIDADES` dentro de `specialties/registro.py`, con sus porcentajes base.
3. Agregar un Excel de ejemplo en `tests/datos/<Nombre>/` y generar su referencia con `tools/generar_referencia.py`.
4. Ejecutar las pruebas.

El procesador, la ventana, la configuración y la fábrica leen del registro, por lo que no requieren cambios.

## Pruebas

```bash
pytest
```

- **Pruebas de referencia ("golden"):** corren la aplicación sobre un Excel real de cada especialidad y comparan la salida celda por celda, con estilos y totales, contra una referencia aprobada. Los archivos reales están en `tests/datos/`, que no se versiona porque contiene datos de pacientes; sin esos archivos, estas pruebas se omiten.
- **Pruebas unitarias:** porcentajes y vigencias, historial y clave, verificación, observaciones, registro de especialidades, ayuda, temas y empaquetado.

Si cambia una regla de negocio de forma intencional, regenere la referencia con `tools/generar_referencia.py` y revise la diferencia antes de aprobarla.

## Empaquetado y distribución

Desde Windows, con el entorno de desarrollo instalado:

```bash
python tools/empaquetar.py
```

El script:

1. Ejecuta las pruebas.
2. Compila con PyInstaller usando `HONORARIOS_FACTURADOS.spec`.
3. Revisa con `tools/verificar_paquete.py` que el paquete no incluya bases de datos, historial, claves, Excel ni registros.
4. Genera `dist/HONORARIOS_FACTURADOS_v<versión>.zip` con `LEEME_INSTALACION.txt`.

La versión se define en `honorarios_app/config/version.py`; súbala antes de empaquetar una versión nueva. Opción `--sin-pruebas` para omitir las pruebas (no recomendado).

### Instalación en el equipo de trabajo

1. Descomprimir el zip en una carpeta fija, por ejemplo `C:\HONORARIOS_FACTURADOS`.
2. Abrir `HONORARIOS_FACTURADOS.exe`. Si Windows muestra "Windows protegió su PC", elegir *Más información* y luego *Ejecutar de todas formas*.
3. Crear la clave del historial en *Historial > Clave…*.

Para actualizar, cierre la aplicación y reemplace solo la carpeta del programa. El historial y los porcentajes se conservan porque viven en `%LOCALAPPDATA%\HONORARIOS`.

## Solución de problemas

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| "No se puede liquidar" con un procedimiento listado | Falta ese procedimiento en la hoja HOSVIREPORT (Ortopedia y Urología) | Completar HOSVIREPORT en el Excel y volver a elegir el archivo |
| Falta una hoja requerida | El archivo no trae `COOSALUD` o `HOSVIREPORT` | Exportar de nuevo o agregar la hoja |
| Filas con valor a autorizar en cero | Código sin tarifa en COOSALUD, o porcentaje no esperado | Abrir *Ver observaciones* y revisar cada fila |
| No se puede reabrir una liquidación Terminada | Clave no creada o incorrecta | Crear la clave en *Historial > Clave…*; los intentos fallidos quedan en la auditoría |
| El historial no aparece tras actualizar | Se reemplazó una carpeta equivocada | Los datos viven en `%LOCALAPPDATA%\HONORARIOS`; no los borre al actualizar |
| Error inesperado | — | La bitácora de la pantalla Liquidar guarda el detalle técnico |
