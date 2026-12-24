"""Registro diario del tipo de cambio SUNAT en la tabla a_tc.

Se ejecuta en la primera petición del día. Si ya existe una fila para la fecha de hoy
no vuelve a consultar SUNAT. El archivo tiene el formato: dd/mm/yyyy|compra|venta|
Se guarda la fecha (yyyy-mm-dd) y el primer monto (compra) en el campo valor.
"""
import datetime
import ssl
import urllib.request
from decimal import Decimal, InvalidOperation

URL_SUNAT = 'https://www.sunat.gob.pe/a/txt/tipoCambio.txt'
USUARIO_REGISTRO = 'app'
REINTENTO_MINUTOS = 10

_ultimo_chequeo = None   # fecha de hoy ya verificada en este proceso
_ultimo_intento = None   # momento del último intento fallido o exitoso


def leer_tipo_cambio_sunat(timeout=5):
    """Descarga el archivo de SUNAT y devuelve (fecha, valor) de la primera línea válida."""
    req = urllib.request.Request(URL_SUNAT, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        import certifi
        contexto = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        contexto = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=contexto) as resp:
        texto = resp.read().decode('utf-8', errors='ignore')
    for linea in texto.splitlines():
        partes = linea.strip().split('|')
        if len(partes) < 2 or not partes[0].strip():
            continue
        try:
            fecha = datetime.datetime.strptime(partes[0].strip(), '%d/%m/%Y').date()
            valor = Decimal(partes[1].strip()).quantize(Decimal('0.0001'))
        except (ValueError, InvalidOperation):
            continue
        return fecha, valor
    raise ValueError('El archivo de SUNAT no tiene un tipo de cambio válido')


def asegurar_tipo_cambio(conexion_factory, ahora=None):
    """Registra el tipo de cambio de hoy si todavía no existe en a_tc."""
    global _ultimo_chequeo, _ultimo_intento
    ahora = ahora or datetime.datetime.now()
    hoy = ahora.date()

    if _ultimo_chequeo == hoy:
        return
    if _ultimo_intento and (ahora - _ultimo_intento) < datetime.timedelta(minutes=REINTENTO_MINUTOS):
        return
    _ultimo_intento = ahora

    conn = conexion_factory()
    if not conn:
        return
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM a_tc WHERE fecha = %s", (hoy,))
        if cur.fetchone()[0] > 0:
            _ultimo_chequeo = hoy
            cur.close()
            return

        fecha, valor = leer_tipo_cambio_sunat()
        # Inserta solo si esa fecha todavía no existe (evita duplicados entre procesos)
        cur.execute(
            "INSERT INTO a_tc (fecha, valor, modified, webuser) "
            "SELECT %s, %s, NOW(), %s FROM DUAL "
            "WHERE NOT EXISTS (SELECT 1 FROM a_tc WHERE fecha = %s)",
            (fecha, valor, USUARIO_REGISTRO, fecha),
        )
        conn.commit()
        cur.close()
        if fecha == hoy:
            _ultimo_chequeo = hoy
    except Exception as e:
        conn.rollback()
        print(f"[tipo_cambio] No se pudo registrar el tipo de cambio de hoy: {e}")
    finally:
        conn.close()
