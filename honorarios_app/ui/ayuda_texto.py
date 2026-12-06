"""Contenido de la pantalla Ayuda: temas con buscador.

Formato del texto de cada tema: una línea ``## Título`` es un subtítulo, ``- `` una viñeta,
``1. `` un paso numerado; el resto son párrafos (separados por línea en blanco).
"""

from honorarios_app.config.version import APP_VERSION

TEMAS = [
    (
        "Qué hace la aplicación",
        """Honorarios Médicos Por Facturado prepara la liquidación de honorarios de las especialidades facturadas a COOSALUD: Ortopedia, Urología, Cardiología y Fonoaudiología.

## Qué entra
Usted carga el Excel que sale del sistema. La primera hoja (Sheet0) trae los servicios facturados y el mismo archivo trae la hoja COOSALUD con el tarifario. Ortopedia y Urología traen además la hoja HOSVIREPORT.

## Qué sale
Un Excel de trabajo para la contadora con las hojas Sheet0 (copia sin cambios), ANULADOS, AMARILLO, DUPLICADOS, PRE y PEDIR FAC, siempre en ese orden.

## Qué no hace
- No modifica el tarifario COOSALUD: lo lee tal cual viene en el archivo.
- No arma la hoja LIQUIDACION ni cambia AMARILLO a PARTICULAR: la contadora termina esos pasos a mano.
- El Excel de salida es un borrador de trabajo, no el documento final.""",
    ),
    (
        "Cómo liquidar paso a paso",
        """## Antes de empezar
Tenga a mano el Excel de entrada de la especialidad y ciérrelo en Excel si lo tiene abierto.

## Pasos
1. En el menú de la izquierda entre a Liquidar.
2. Elija la especialidad con los botones de arriba.
3. Revise el porcentaje base. Si este mes necesita otro, escríbalo en el campo "para esta liquidación"; solo se usa en esta liquidación.
4. Pulse Buscar archivo y escoja el Excel de entrada. La aplicación sugiere sola el nombre del archivo de salida.
5. Lea el aviso de verificación que aparece debajo: verde significa que se puede liquidar.
6. Pulse Procesar archivo. La ventana sigue activa y la barra muestra el avance.
7. Al terminar, la aplicación le cuenta cuántas filas quedaron en cada hoja. Si usó un porcentaje distinto del base, le pregunta si quiere dejarlo como nuevo base.
8. Abra el resultado con Abrir carpeta o Abrir último.

## Después
Cada liquidación queda registrada en el menú Historial, con los porcentajes que usó.""",
    ),
    (
        "Hojas que debe traer el archivo",
        """## Todas las especialidades
- La hoja de datos, que debe ser la primera del archivo (Sheet0).
- La hoja COOSALUD con el tarifario.

## Ortopedia y Urología
Además deben traer siempre la hoja HOSVIREPORT, porque de ahí sale el rol (cirujano o ayudante) y el porcentaje de cada procedimiento. Sin ella la aplicación no deja liquidar.

## Cardiología y Fonoaudiología
No usan HOSVIREPORT.

## Sobre el tarifario
El tarifario COOSALUD no se revisa ni se corrige: si un código se repite, vale el último que aparece. Si falta un código, el valor a autorizar queda en cero.""",
    ),
    (
        "Verificación automática del archivo",
        """Al elegir el archivo, la aplicación lo revisa en segundo plano, sin guardar nada, y muestra el resultado en un recuadro de color debajo de los campos de archivo. También lo vuelve a revisar si usted cambia de especialidad.

## Qué significan los colores
- Verde: el archivo está bien y se puede liquidar.
- Amarillo: se puede liquidar, pero hay avisos que conviene mirar antes.
- Rojo: no se puede liquidar; el recuadro dice por qué y qué falta.
- Azul: mensaje informativo (por ejemplo, "verificando").

## Qué revisa
- Que el archivo se pueda abrir como Excel.
- Que estén las hojas obligatorias de la especialidad.
- En Ortopedia y Urología, que cada procedimiento que se va a liquidar esté en HOSVIREPORT.""",
    ),
    (
        "HOSVIREPORT incompleta (liquidación bloqueada)",
        """En Ortopedia y Urología, si un procedimiento que se liquidaría aparece en Sheet0 pero no está en la hoja HOSVIREPORT, la aplicación bloquea la liquidación: no genera el archivo de salida y muestra la lista de lo que falta, con factura, paciente, código y procedimiento.

## Por qué se bloquea
Sin ese dato el procedimiento saldría con valor cero y la liquidación quedaría mal sin que nadie lo notara.

## Qué hacer
1. Anote las facturas y los códigos que muestra el mensaje.
2. Abra el Excel de entrada y agregue esos procedimientos a la hoja HOSVIREPORT.
3. Guarde el archivo, ciérrelo y vuelva a elegirlo en la aplicación.
4. Cuando el recuadro de verificación esté en verde, procese.""",
    ),
    (
        "Avisos que no bloquean",
        """Hay situaciones que no impiden liquidar, pero conviene revisarlas antes de entregar el archivo. Salen en el recuadro de verificación, en la bitácora y en el mensaje final.

## Los tres avisos
- Registros de HOSVIREPORT que no se usaron: hay filas en esa hoja que no corresponden a ningún procedimiento de Sheet0.
- Roles distintos de Cirujano o Ayudante 2: la aplicación no sabe cuánto pagar a ese rol.
- Porcentajes que no son los esperados: el porcentaje que trae HOSVIREPORT no es uno de los que la aplicación reconoce.

## En la hoja de salida
En esos casos la columna OBS lleva una nota (por ejemplo "Sin porcentaje" o "Porcentaje no esperado") y el valor a autorizar queda en cero.""",
    ),
    (
        "Las hojas de la salida y su orden",
        """El archivo de salida trae siempre las hojas en este orden: Sheet0, ANULADOS, AMARILLO, DUPLICADOS, PRE y PEDIR FAC.

## Sheet0
Copia exacta de la hoja original, sin ningún cambio, para poder comparar.

## ANULADOS
Servicios que se cancelan entre sí: el saldo neto del grupo es cero. Puede ser con la misma factura o con facturas distintas. Es la primera regla que se aplica a cada fila.

## AMARILLO
Casos que no se liquidan a COOSALUD de la forma normal (por ejemplo, datos incompletos del paciente o facturas especiales). La contadora los revisa y, si corresponde, los pasa a PARTICULAR a mano.

## DUPLICADOS
Consulta, interconsulta o cuidado del mismo paciente el mismo día: solo se paga una, la de mayor saldo. Las demás quedan aquí con la razón.

## PRE y PEDIR FAC
El resto de las filas, ya calculadas: PRE con los valores y porcentajes, y PEDIR FAC con las mismas filas para pedir la facturación. Al final de cada hoja hay un cuadro de totales.""",
    ),
    (
        "Porcentajes y \"vigente desde\"",
        """El menú Porcentajes muestra el porcentaje de pago de cada especialidad, desde qué fecha rige y el historial de cambios.

## Cambiar un porcentaje
1. Pulse Cambiar porcentaje.
2. Elija la especialidad y el concepto.
3. Escriba el nuevo valor y la fecha desde la que rige.
4. Confirme. Antes de guardar, la aplicación hace una copia de seguridad.

## Fechas futuras
Si la fecha es posterior a hoy, el cambio queda programado y empieza a regir ese día. Los programados se ven bajo la tabla.

## Qué queda registrado
Cada cambio guarda el valor anterior, el nuevo, desde cuándo rige, la fecha y el usuario de Windows. Además, cada liquidación guarda los porcentajes que usó.

## Porcentaje solo para una liquidación
En Liquidar puede escribir otro porcentaje solo para esa vez. Al terminar, la aplicación pregunta si quiere dejarlo como base; si dice que no, el base no cambia.""",
    ),
    (
        "Historial de liquidaciones",
        """El menú Historial lista las liquidaciones hechas en este equipo, de la más reciente a la más antigua.

## Qué muestra
- Fecha, especialidad y porcentajes usados.
- Cuántas filas quedaron en PRE y PEDIR FAC.
- El nombre del archivo generado.

## Detalle
Al elegir una fila, debajo aparecen el usuario, los conteos de AMARILLO, ANULADOS y DUPLICADOS, y las rutas completas del archivo de entrada y del generado.

## Acciones
Puede filtrar por especialidad y por estado (En edición o Terminadas), y abrir el archivo o su carpeta. Si el archivo ya no existe, la aplicación avisa.

## Total pagado y Terminado
- Total de la app es el TOTAL PEDIR FACT: la suma de VLR. A AUTORIZAR en PEDIR FAC. No se puede cambiar.
- Total pagado empieza igual al de la app. Si el valor realmente pagado es otro, use Editar total pagado.
- Terminado bloquea la liquidación: ya no se puede editar el total.
- Reabrir una terminada exige la clave. La clave se crea en el botón Clave… y no se guarda en texto claro.
- Auditoría muestra cada cambio con usuario, fecha, valor anterior y nuevo, y también los intentos fallidos de clave.""",
    ),
    (
        "Modo claro y oscuro",
        """El botón del pie del menú lateral cambia entre modo claro y modo oscuro. El modo oscuro cansa menos la vista en ambientes con poca luz.

La aplicación recuerda su elección para la próxima vez que la abra.""",
    ),
    (
        "Dónde se guardan los datos",
        """Los datos de cada equipo están en la carpeta %LOCALAPPDATA%\\HONORARIOS (puede pegar esa ruta en la barra del Explorador de archivos).

## Qué hay allí
- porcentajes.db: los porcentajes con su vigencia, el historial de cambios y el registro de liquidaciones.
- La carpeta respaldos: copias de seguridad hechas antes de cada cambio de porcentaje.
- preferencias.json: el modo claro u oscuro.

## Al actualizar el programa
Reemplazar el programa no borra esta carpeta: los porcentajes y el historial se conservan.""",
    ),
    (
        "Problemas frecuentes",
        """## "Falta la hoja ..."
El Excel no trae esa hoja con ese nombre exacto. Revise mayúsculas y espacios.

## "HOSVIREPORT está incompleta"
Vea el tema de liquidación bloqueada: hay que agregar los procedimientos que faltan en esa hoja.

## No se puede guardar el archivo de salida
Casi siempre el archivo está abierto en Excel. Ciérrelo y vuelva a procesar.

## Un valor sale en cero
Revise la columna OBS de esa fila: dice si falta tarifa en la hoja COOSALUD, si falta el porcentaje en HOSVIREPORT o si el porcentaje no es el esperado.

## Algo falló y no sé por qué
La bitácora de la pantalla Liquidar guarda lo que hizo la aplicación paso a paso, incluido el detalle técnico del error.""",
    ),
    (
        "Acerca del sistema",
        f"""Honorarios Médicos Por Facturado — versión {APP_VERSION}

Sistema de automatización para el procesamiento de honorarios médicos facturados por especialidad.

## Especialidades
Ortopedia, Urología, Cardiología y Fonoaudiología.

## Tecnología
Python, Tkinter con ttkbootstrap y OpenPyXL. Los datos de configuración se guardan en una base SQLite local.""",
    ),
]


def analizar(cuerpo):
    """Convierte el texto de un tema en líneas con tipo: h2, p, li (viñeta) o num (paso numerado)."""
    resultado = []
    for linea in cuerpo.splitlines():
        t = linea.strip()
        if not t:
            continue
        if t.startswith("## "):
            resultado.append(("h2", t[3:]))
        elif t.startswith("- "):
            resultado.append(("li", t[2:]))
        elif t[:1].isdigit() and ". " in t[:4]:
            resultado.append(("num", t))
        else:
            resultado.append(("p", t))
    return resultado


def buscar(consulta, temas=None):
    """Temas cuyo título o texto contiene la consulta (sin distinguir mayúsculas ni tildes)."""
    temas = TEMAS if temas is None else temas
    q = _plano(consulta)
    if not q:
        return list(temas)
    return [t for t in temas if q in _plano(t[0]) or q in _plano(t[1])]


def _plano(texto):
    import unicodedata

    base = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn").strip()
