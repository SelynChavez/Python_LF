from flask import render_template, request, redirect, url_for, flash, session, jsonify, make_response, Blueprint, current_app
from functools import wraps
from mysql.connector import Error
from io import BytesIO
import datetime
from decimal import Decimal
import base64
import os
from xml.sax.saxutils import escape

from fpdf import FPDF
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

import sqlconstants

from .reportes import bp as reportes_bp


def get_db_connection():
    try:
        from mysql import connector
        connection = connector.connect(
            host=current_app.config['MYSQL_HOST'],
            user=current_app.config['MYSQL_USER'],
            password=current_app.config['MYSQL_PASSWORD'],
            database=current_app.config['MYSQL_DATABASE'],
            port=current_app.config['MYSQL_PORT']
        )
        return connection
    except Error as e:
        print(f"Error al conectar a MySQL: {e}")
        return None


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Por favor, inicie sesión para acceder a esta página.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_rol' not in session or session['user_rol'] != 'ADMIN':
            flash('Acceso denegado. Se requieren privilegios de administrador.', 'danger')
            return redirect(url_for('dashboard.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


@reportes_bp.route('/reportes')
@login_required
def reportes():
    if session.get('user_rol') not in ('ADMIN', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))
    return render_template('reportes.html')


@reportes_bp.route('/rep_saldos_comb')
@login_required
def rep_saldos_comb():
    """Formulario para reporte de saldos de deuda de combustible por padrón."""
    if session.get('user_rol') not in ('ADMIN', 'GRIFERO', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))
    return render_template('rep_saldos_comb.html')


@reportes_bp.route('/rep1recibos')
def rep1recibos():
    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    if request.method == 'POST':
        p1 = request.form.get('p1', datetime.datetime.now().strftime('%Y-%m-%d'))
        p2 = request.form.get('p2', datetime.datetime.now().strftime('%Y-%m-%d'))
        p3 = request.form.get('p3')
    return render_template('rep1recibos.html', p1=p1, p2=p2, p3=p3)


@reportes_bp.route('/rep2recibos')
def rep2recibos():
    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    if request.method == 'POST':
        p1 = request.form.get('p1', datetime.datetime.now().strftime('%Y-%m-%d'))
        p2 = request.form.get('p2', datetime.datetime.now().strftime('%Y-%m-%d'))
        p3 = request.form.get('p3')
    tipos = []
    query = sqlconstants.DROPLIST_APORTES
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query)
        tipos = cursor.fetchall()
        cursor.close()
        connection.close()
    else:
        return jsonify({'error': 'Error de conexión'}), 500
    return render_template('rep2recibos.html', tipos=tipos, p1=p1, p2=p2, p3=p3)


@reportes_bp.route('/rep_recibos_padron')
@login_required
def rep_recibos_padron():
    is_caja = session.get('user_rol') == 'CAJA'
    current_user = session.get('user_username', '')
    current_user_fullname = session.get('user_fullname', current_user)

    if session.get('user_rol') not in ('ADMIN', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p5 = current_user if is_caja else "0"
    serie = "1"
    tipo_fecha = "fecha"
    usuarios = []

    if not is_caja:
        connection = get_db_connection()
        if connection:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(sqlconstants.LISTA_USUARIOS_ACTIVOS)
            usuarios = cursor.fetchall()
            cursor.close()
            connection.close()

    if request.method == 'POST':
        p1 = request.form.get('p1', datetime.datetime.now().strftime('%Y-%m-%d'))
        p2 = request.form.get('p2', datetime.datetime.now().strftime('%Y-%m-%d'))
        p3 = request.form.get('p3', "0")
        p5 = request.form.get('p5', "0")
        serie = request.form.get('serie', "1")
        tipo_fecha = request.form.get('tipo_fecha', 'fecha')

        if is_caja:
            p5 = current_user

    return render_template('rep_recibos_padron.html', p1=p1, p2=p2, p3=p3, p5=p5, serie=serie, tipo_fecha=tipo_fecha, usuarios=usuarios, is_caja=is_caja, current_user=current_user, current_user_fullname=current_user_fullname)


@reportes_bp.route('/rep_recibos_aportes')
@login_required
def rep_recibos_aportes():
    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    serie = "1"
    tipo_fecha = "fecha"
    tipos = []
    query = sqlconstants.DROPLIST_APORTES
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query)
        tipos = cursor.fetchall()
        cursor.close()
        connection.close()
    if request.method == 'POST':
        p1 = request.form.get('p1', datetime.datetime.now().strftime('%Y-%m-%d'))
        p2 = request.form.get('p2', datetime.datetime.now().strftime('%Y-%m-%d'))
        p3 = request.form.get('p3', "0")
        serie = request.form.get('serie', "1")
        tipo_fecha = request.form.get('tipo_fecha', 'fecha')
    return render_template('rep_recibos_aportes.html', tipos=tipos, p1=p1, p2=p2, p3=p3, serie=serie, tipo_fecha=tipo_fecha)


@reportes_bp.route('/rep_salidas_entre_fechas')
@login_required
def rep_salidas_entre_fechas():
    if session.get('user_rol') != 'ADMIN':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p4 = "0"
    p5 = ""
    p6 = ""
    p7 = ""
    p8 = "todos"

    usuarios = get_usuarios_caja_grifero()
    connection = get_db_connection()
    tipos_salida = []
    tipos_beneficiario = [
        {'codigo': 'PADRON', 'descripcion': '1. Padrón'},
        {'codigo': 'SOCIO', 'descripcion': '2. Socio'},
        {'codigo': 'EMPLEADO', 'descripcion': '3. Empleado'},
        {'codigo': 'PROVEEDOR', 'descripcion': '4. Proveedor'},
        {'codigo': 'TERCERO_DEF', 'descripcion': '5. Tercero Definido'},
        {'codigo': 'TERCERO_ABIERTO', 'descripcion': '6. Tercero Abierto'}
    ]

    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.LISTA_TIPO_SALIDAS)
        tipos_salida = cursor.fetchall()
        cursor.close()
        connection.close()

    return render_template('rep_salidas_entre_fechas.html',
                         p1=p1, p2=p2, p3=p3, p4=p4, p5=p5, p6=p6, p7=p7, p8=p8,
                         tipos_salida=tipos_salida, tipos_beneficiario=tipos_beneficiario, usuarios=usuarios)


# ---------------------------------------------------------------------------
# Reporte de movimientos y saldos en TEXTO
#   Ingresos : aportes AP.ESPECIAL y CCH.JICAM (a_recibos_detalle + a_recibos.active='S')
#   Egresos  : salidas CONFIRMADAS con check_rep1 = 'S' (a_salidas)
#   El saldo siempre se calcula desde FECHA_BASE_SALDO; el filtro solo
#   decide desde qué fecha se muestran las líneas del texto.
# ---------------------------------------------------------------------------
FECHA_BASE_SALDO = datetime.date(2026, 9, 22)
APORTES_INGRESO_SALDO = {'AP.ESPECIAL': 'Aporte Especial', 'CCH.JICAM': 'Cochera Jicamarca'}


def _fmt_monto(valor):
    return f"{float(valor):,.2f}"


def generar_texto_saldo(fecha_mostrar_ini, fecha_calculo_fin):
    connection = get_db_connection()
    if not connection:
        raise RuntimeError('No se pudo conectar a la base de datos')
    cursor = connection.cursor(dictionary=True)
    try:
        marcas = ','.join(['%s'] * len(APORTES_INGRESO_SALDO))
        cursor.execute(
            f"""SELECT DATE(r.fecha) AS fecha, rd.aporte, COUNT(*) AS n, SUM(rd.monto) AS total
                  FROM a_recibos_detalle rd
                  JOIN a_recibos r ON r.id = rd.recibo AND r.active = 'S'
                 WHERE r.fecha BETWEEN %s AND %s AND rd.aporte IN ({marcas})
                 GROUP BY DATE(r.fecha), rd.aporte""",
            [FECHA_BASE_SALDO, fecha_calculo_fin, *APORTES_INGRESO_SALDO.keys()],
        )
        ingresos = cursor.fetchall()

        cursor.execute(
            """SELECT s.fecha_solicitud AS fecha, s.id, s.beneficiario_nombre, s.tipo_salida, s.numero_doc, s.monto,
                      (SELECT t.descripcion FROM a_tipos t
                        WHERE t.tipo = 'SALIDA' AND t.codigo = s.tipo_salida LIMIT 1) AS tipo_desc
                 FROM a_salidas s
                WHERE s.estado = 'CONFIRMADO' AND s.check_rep1 = 'S'
                  AND s.fecha_solicitud BETWEEN %s AND %s
                ORDER BY s.fecha_solicitud, s.id""",
            [FECHA_BASE_SALDO, fecha_calculo_fin],
        )
        salidas = cursor.fetchall()

        # Préstamos marcados en Rep.1 (check_rep1 = 'S') se consideran ingresos
        cursor.execute(
            """SELECT p.id, p.fecha_solicitud AS fecha, p.monto_aprobado, p.monto_solicitado,
                      s.nombre AS socio_nombre,
                      (SELECT t.descripcion FROM a_tipos t
                        WHERE t.tipo = 'DEUDA' AND t.codigo = p.tipo_prestamo LIMIT 1) AS tipo_desc
                 FROM a_prestamos p
                 JOIN a_padrones pr ON pr.id = p.padron
                 JOIN a_socios s ON s.id = pr.socio
                WHERE p.check_rep1 = 'S' AND p.fecha_solicitud BETWEEN %s AND %s
                ORDER BY p.fecha_solicitud, p.id""",
            [FECHA_BASE_SALDO, fecha_calculo_fin],
        )
        prestamos = cursor.fetchall()

        # Pagos de esos préstamos (recibos activos, aporte PRESTAMO) -> ingresos
        cursor.execute(
            """SELECT r.fecha AS fecha, rd.prestamo AS prestamo_id, rd.monto,
                      r.serie AS recibo_serie, r.numero AS recibo_numero,
                      s.nombre AS socio_nombre,
                      (SELECT t.descripcion FROM a_tipos t
                        WHERE t.tipo = 'DEUDA' AND t.codigo = p.tipo_prestamo LIMIT 1) AS tipo_desc
                 FROM a_recibos_detalle rd
                 JOIN a_recibos r ON r.id = rd.recibo AND r.active = 'S'
                 JOIN a_prestamos p ON p.id = rd.prestamo AND p.check_rep1 = 'S'
                 JOIN a_padrones pr ON pr.id = p.padron
                 JOIN a_socios s ON s.id = pr.socio
                WHERE rd.aporte = 'PRESTAMO' AND r.fecha BETWEEN %s AND %s
                ORDER BY r.fecha, rd.id""",
            [FECHA_BASE_SALDO, fecha_calculo_fin],
        )
        pagos_prestamos = cursor.fetchall()
    finally:
        cursor.close()
        connection.close()

    # Movimientos: (fecha, orden, glosa, ingreso, egreso)
    movimientos = []
    for r in ingresos:
        glosa = f"{APORTES_INGRESO_SALDO[r['aporte']]} ({r['n']} recibos)"
        movimientos.append((r['fecha'], 0, glosa, float(r['total']), 0.0))
    # Préstamo seleccionado (check_rep1 = 'S') -> egreso por el monto
    for p in prestamos:
        monto = p['monto_aprobado'] if p['monto_aprobado'] is not None else p['monto_solicitado']
        nombre = (p['socio_nombre'] or '').strip()
        if nombre and nombre == nombre.upper():
            nombre = ' '.join(w.capitalize() for w in nombre.split())
        tipo = (p['tipo_desc'] or 'Préstamo').strip()
        glosa = f"{nombre or 'Sin socio'} / {tipo} / #{p['id']}"
        movimientos.append((p['fecha'], 1, glosa, 0.0, float(monto or 0)))

    # Pagos de esos préstamos en recibos (aporte PRESTAMO) -> ingreso
    for pg in pagos_prestamos:
        nombre = (pg['socio_nombre'] or '').strip()
        if nombre and nombre == nombre.upper():
            nombre = ' '.join(w.capitalize() for w in nombre.split())
        recibo = f"{(pg['recibo_serie'] or '').strip()}-{(pg['recibo_numero'] or '').strip()}"
        glosa = f"{nombre or 'Sin socio'} / Pago Préstamo / #{pg['prestamo_id']} / Rec: {recibo}"
        movimientos.append((pg['fecha'], 0, glosa, float(pg['monto'] or 0), 0.0))
    for s in salidas:
        nombre = (s['beneficiario_nombre'] or '').strip()
        if nombre and nombre == nombre.upper():
            nombre = ' '.join(w.capitalize() for w in nombre.split())
        numero = (s['numero_doc'] or '').strip()
        referencia = numero if numero else (s['tipo_salida'] or '')
        descripcion_tipo = (s['tipo_desc'] or s['tipo_salida'] or '').strip()
        glosa = f"{nombre or 'Sin beneficiario'} / {descripcion_tipo} / {referencia}"
        movimientos.append((s['fecha'], 1, glosa, 0.0, float(s['monto'])))
    movimientos.sort(key=lambda m: (m[0], m[1], m[2]))

    saldo = 0.0
    saldo_inicio_mostrar = None
    lineas = []
    tot_ing = tot_egr = 0.0
    for fecha, _, glosa, ing, egr in movimientos:
        if fecha < fecha_mostrar_ini:
            saldo += ing - egr
            continue
        if saldo_inicio_mostrar is None:
            saldo_inicio_mostrar = saldo
        saldo += ing - egr
        tot_ing += ing
        tot_egr += egr
        lineas.append((fecha, glosa, ing, egr, saldo))
    if saldo_inicio_mostrar is None:
        saldo_inicio_mostrar = saldo

    # Saldo de apertura del periodo mostrado = saldo acumulado antes de fecha_mostrar_ini
    saldo_apertura = saldo_inicio_mostrar
    return {
        'lineas': lineas,
        'saldo_apertura': saldo_apertura,
        'total_ingresos': tot_ing,
        'total_egresos': tot_egr,
        'saldo_final': saldo,
    }


def formatear_texto_saldo(resultado, fecha_mostrar_ini, fecha_calculo_fin):
    ancho_glosa = 80
    cab = f"{'Fecha':<11}{'Glosa':<{ancho_glosa}}{'Ingresos':>13}{'Egresos':>13}{'Saldo':>15}"
    linea_sep = '-' * len(cab)
    out = [
        'REPORTE DE MOVIMIENTOS Y SALDOS - E.T. LAS FLORES',
        f"Mostrar desde: {fecha_mostrar_ini:%d/%m/%Y}   Calculo hasta: {fecha_calculo_fin:%d/%m/%Y}",
        f"(El saldo se calcula desde {FECHA_BASE_SALDO:%d/%m/%Y})",
        '',
        cab,
        linea_sep,
        f"{'':<11}{'Saldo al inicio del periodo':<{ancho_glosa}}{'':>13}{'':>13}{_fmt_monto(resultado['saldo_apertura']):>15}",
    ]
    for fecha, glosa, ing, egr, saldo in resultado['lineas']:
        glosa_corta = glosa if len(glosa) <= ancho_glosa else glosa[:ancho_glosa - 3] + '...'
        out.append(
            f"{fecha:%d/%m/%Y} {glosa_corta:<{ancho_glosa}}"
            f"{_fmt_monto(ing):>13}"
            f"{_fmt_monto(egr):>13}"
            f"{_fmt_monto(saldo):>15}"
        )
    out.append(linea_sep)
    out.append(
        f"{'TOTAL':<11}{'':<{ancho_glosa}}"
        f"{_fmt_monto(resultado['total_ingresos']):>13}"
        f"{_fmt_monto(resultado['total_egresos']):>13}"
        f"{_fmt_monto(resultado['saldo_final']):>15}"
    )
    return '\n'.join(out)


@reportes_bp.route('/rep_saldo_texto')
@login_required
def rep_saldo_texto():
    if session.get('user_rol') != 'ADMIN':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    hoy = datetime.date.today()
    try:
        f_ini = datetime.datetime.strptime(request.args.get('fecha_mostrar_inicial') or FECHA_BASE_SALDO.isoformat(), '%Y-%m-%d').date()
        f_fin = datetime.datetime.strptime(request.args.get('fecha_calculo_final') or hoy.isoformat(), '%Y-%m-%d').date()
    except ValueError:
        flash('Fechas no válidas.', 'danger')
        f_ini, f_fin = FECHA_BASE_SALDO, hoy

    texto = None
    if request.args.get('generar'):
        if f_fin < f_ini:
            flash('La fecha final de cálculo no puede ser menor que la fecha inicial.', 'danger')
        else:
            try:
                resultado = generar_texto_saldo(max(f_ini, FECHA_BASE_SALDO), f_fin)
                texto = formatear_texto_saldo(resultado, max(f_ini, FECHA_BASE_SALDO), f_fin)
            except Exception as e:
                current_app.logger.error(f"Error en reporte de saldo texto: {e}")
                flash(f'Error al generar el reporte: {e}', 'danger')

    return render_template('rep_saldo_texto.html',
                           fecha_mostrar_inicial=f_ini.isoformat(),
                           fecha_calculo_final=f_fin.isoformat(),
                           fecha_base=FECHA_BASE_SALDO.isoformat(),
                           texto=texto)


@reportes_bp.route('/rep_saldo_texto/pdf')
@login_required
def rep_saldo_texto_pdf():
    if session.get('user_rol') != 'ADMIN':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    from reportlab.pdfgen import canvas as rl_canvas

    hoy = datetime.date.today()
    try:
        f_ini = datetime.datetime.strptime(request.args.get('fecha_mostrar_inicial') or FECHA_BASE_SALDO.isoformat(), '%Y-%m-%d').date()
        f_fin = datetime.datetime.strptime(request.args.get('fecha_calculo_final') or hoy.isoformat(), '%Y-%m-%d').date()
    except ValueError:
        flash('Fechas no válidas.', 'danger')
        return redirect(url_for('reportes.rep_saldo_texto'))
    if f_fin < f_ini:
        flash('La fecha final de cálculo no puede ser menor que la fecha inicial.', 'danger')
        return redirect(url_for('reportes.rep_saldo_texto'))

    f_ini = max(f_ini, FECHA_BASE_SALDO)
    try:
        resultado = generar_texto_saldo(f_ini, f_fin)
        texto = formatear_texto_saldo(resultado, f_ini, f_fin)
    except Exception as e:
        current_app.logger.error(f"Error en PDF de saldo texto: {e}")
        flash(f'Error al generar el PDF: {e}', 'danger')
        return redirect(url_for('reportes.rep_saldo_texto'))

    buffer = BytesIO()
    c = rl_canvas.Canvas(buffer, pagesize=landscape(A4))
    ancho, alto = landscape(A4)
    margen = 30
    fuente, tamano = 'Courier', 8.5
    alto_linea = 11
    c.setFont(fuente, tamano)
    y = alto - margen
    for linea in texto.split('\n'):
        if y < margen:
            c.showPage()
            c.setFont(fuente, tamano)
            y = alto - margen
        c.drawString(margen, y, linea)
        y -= alto_linea
    c.save()

    nombre = f"saldo_{f_ini:%Y%m%d}_{f_fin:%Y%m%d}.pdf"
    response = make_response(buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'inline; filename={nombre}'
    return response


@reportes_bp.route('/rep_ingresos_entre_fechas')
@login_required
def rep_ingresos_entre_fechas():
    if session.get('user_rol') != 'ADMIN':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p4 = "0"
    p5 = ""
    p6 = ""

    connection = get_db_connection()
    tipos_ingreso = []
    tipos_tercero = []

    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.LISTA_TIPO_INGRESOS)
        tipos_ingreso = cursor.fetchall()
        cursor.execute(sqlconstants.LISTA_3_TERCEROS)
        tipos_tercero = cursor.fetchall()
        cursor.close()
        connection.close()

    return render_template('rep_ingresos_entre_fechas.html',
                         p1=p1, p2=p2, p3=p3, p4=p4, p5=p5, p6=p6,
                         tipos_ingreso=tipos_ingreso, tipos_tercero=tipos_tercero)


@reportes_bp.route('/rep_control_pagos_prestamos')
@login_required
def rep_control_pagos_prestamos():
    if session.get('user_rol') != 'ADMIN':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p4 = "0"
    p5 = "0"

    connection = get_db_connection()
    padrones = []
    tipos_prestamo = []

    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.LISTA_2_PADRONES)
        padrones = cursor.fetchall()
        cursor.execute(sqlconstants.DROPLIST_DEUDAS)
        tipos_prestamo = cursor.fetchall()
        cursor.close()
        connection.close()

    return render_template('rep_control_pagos_prestamos.html',
                         p1=p1, p2=p2, p3=p3, p4=p4, p5=p5,
                         padrones=padrones, tipos_prestamo=tipos_prestamo)


@reportes_bp.route('/rep_consumo_pagos_combustible_credito')
@login_required
def rep_consumo_pagos_combustible_credito():
    if session.get('user_rol') not in ('ADMIN', 'GRIFERO', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    padron = "0"
    connection = get_db_connection()
    padrones = []

    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.LISTA_2_PADRONES)
        padrones = cursor.fetchall()
        cursor.close()
        connection.close()

    return render_template('rep_consumo_pagos_combustible_credito.html',
                         padron=padron, padrones=padrones)


class PDFConsumoCredito(FPDF):
    def __init__(self, padron, usuario):
        super().__init__()
        self.padron = padron
        self.usuario = usuario
        self.hora = str(datetime.datetime.now())[0:19]

    def header(self):
        # Encabezado izquierdo
        self.set_font("Arial", 'B', 10)
        self.cell(0, 8, f"E.T.Las Flores :: [{self.usuario}] :: {self.hora}", 0, 0, 'L')
        # Número de página en esquina superior derecha
        self.set_xy(self.w - 30, 10)
        self.set_font("Arial", 'B', 10)
        self.cell(0, 8, f"Pag. {self.page_no()}", 0, 1, 'R')

        # Título
        self.set_font("Arial", 'B', 14)
        self.cell(0, 8, "Reporte de Control de Consumo y Pagos de Combustible a Crédito", 0, 1, 'C')
        # Subtítulo
        self.set_font("Arial", '', 9)
        self.cell(0, 5, f"Padrón: {self.padron} | Desde: 2026-06-19", 0, 1, 'C')
        self.ln(4)


def generar_pdf_consumo_pagos_combustible_credito(padron):
    """Genera PDF del reporte de Consumo y Pagos de Combustible a Crédito con saldo histórico."""
    buffer = BytesIO()
    usr = session['user_username']
    pdf = PDFConsumoCredito(padron, usr)
    pdf.set_left_margin(8)
    pdf.set_right_margin(8)
    pdf.add_page()

    # Función para dibujar encabezados de tabla
    def dibujar_encabezados():
        pdf.set_font("Arial", 'B', 9)
        pdf.set_fill_color(200, 200, 200)
        pdf.cell(10, 6, "#", 1, 0, 'C', True)
        pdf.cell(25, 6, "Fecha", 1, 0, 'C', True)
        pdf.cell(15, 6, "Padrón", 1, 0, 'C', True)
        pdf.cell(30, 6, "Consumo", 1, 0, 'R', True)
        pdf.cell(30, 6, "Pagos", 1, 0, 'R', True)
        pdf.cell(30, 6, "Diferencia", 1, 0, 'R', True)
        pdf.cell(30, 6, "Saldo Acumulado", 1, 1, 'R', True)
        # Volver a fuente normal para datos
        pdf.set_font("Arial", '', 8)

    # Dibujar encabezados iniciales
    dibujar_encabezados()

    # Obtener datos
    connection = get_db_connection()
    if not connection:
        pdf.cell(0, 10, "Error de conexión", 0, 1)
        pdf_output = pdf.output(dest='S').encode('latin-1')
        buffer.write(pdf_output)
        buffer.seek(0)
        return buffer

    cursor = connection.cursor(dictionary=True)
    query = sqlconstants.REP_CONSUMO_PAGOS_COMBUSTIBLE_CREDITO
    query = query.replace("$padron_list$", str(padron))
    cursor.execute(query)
    datos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Procesar datos y calcular saldo histórico
    saldo_historico = 0
    lin = 0
    contador = 0
    MAX_ROWS = 40  # Máximo de filas por página

    for row in datos:
        # Verificar si necesita nueva página
        if lin >= MAX_ROWS:
            pdf.add_page()  # Esto automáticamente llama a header()
            dibujar_encabezados()  # Dibujar encabezados en la nueva página (también resetea fuente)
            lin = 0

        lin += 1
        contador += 1
        saldo_historico += float(row['col3']) if row['col3'] else 0

        fecha_str = row['fec'].strftime('%d-%m-%Y') if hasattr(row['fec'], 'strftime') else str(row['fec'])
        pdf.cell(10, 5, str(contador), 1, 0, 'C')
        pdf.cell(25, 5, fecha_str, 1, 0, 'C')
        pdf.cell(15, 5, str(row['pad']), 1, 0, 'C')
        pdf.cell(30, 5, f"S/. {float(row['col1']):.2f}", 1, 0, 'R')
        pdf.cell(30, 5, f"S/. {float(row['col2']):.2f}", 1, 0, 'R')
        pdf.cell(30, 5, f"S/. {float(row['col3']):.2f}", 1, 0, 'R')
        pdf.cell(30, 5, f"S/. {saldo_historico:.2f}", 1, 1, 'R')

    pdf_output = pdf.output(dest='S').encode('latin-1')
    buffer.write(pdf_output)
    buffer.seek(0)
    return buffer


@reportes_bp.route('/generar_consumo_pagos_combustible_credito', methods=['POST'])
@login_required
def generar_consumo_pagos_combustible_credito():

    try:
        padron = request.form.get('padron', '0')

        pdf_buffer = generar_pdf_consumo_pagos_combustible_credito(padron)
        pdf_base64 = base64.b64encode(pdf_buffer.getvalue()).decode('utf-8')
        return render_template('mostrar_pdf.html', pdf_data=pdf_base64, cod='REP_CONSUMO_PAGOS_COMBUSTIBLE_CREDITO')
    except Exception as e:
        import traceback
        print(f"Error: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': str(e)}), 500


@reportes_bp.route('/rep_detalle_pagos_prestamos', methods=['GET', 'POST'])
@login_required
def rep_detalle_pagos_prestamos():

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p4 = "0"
    p5 = "0"
    prestamos = []
    detalles_pagos = {}

    connection = get_db_connection()
    padrones = []
    tipos_prestamo = []

    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.LISTA_2_PADRONES)
        padrones = cursor.fetchall()
        cursor.execute(sqlconstants.DROPLIST_DEUDAS)
        tipos_prestamo = cursor.fetchall()
        cursor.close()
        connection.close()

    if request.method == 'POST':
        p1 = request.form.get('p1', datetime.datetime.now().strftime('%Y-%m-%d'))
        p2 = request.form.get('p2', datetime.datetime.now().strftime('%Y-%m-%d'))
        p3 = request.form.get('p3', '0')
        p4 = request.form.get('p4', '0')
        p5 = request.form.get('p5', '0')

        connection = get_db_connection()
        if connection:
            cursor = connection.cursor(dictionary=True)

            # Obtener préstamos
            query = sqlconstants.REP_DETALLE_PAGOS_PRESTAMOS
            query = query.replace("$p1$", p1)
            query = query.replace("$p2$", p2)
            query = query.replace("$p3$", p3)
            query = query.replace("$p4$", p4)
            query = query.replace("$p5$", p5)
            cursor.execute(query)
            prestamos = cursor.fetchall()

            # Obtener detalles de pagos para cada préstamo
            for prestamo in prestamos:
                query_detalles = sqlconstants.REP_DETALLE_PAGOS_PRESTAMOS_ITEMS
                query_detalles = query_detalles.replace("$prestamo_id$", str(prestamo['prestamo']))
                cursor.execute(query_detalles)
                detalles_pagos[prestamo['prestamo']] = cursor.fetchall()

            cursor.close()
            connection.close()

    return render_template('rep_detalle_pagos_prestamos.html',
                         p1=p1, p2=p2, p3=p3, p4=p4, p5=p5,
                         padrones=padrones, tipos_prestamo=tipos_prestamo,
                         prestamos=prestamos, detalles_pagos=detalles_pagos)


@reportes_bp.route('/rep_ventas_comb')
@login_required
def rep_ventas_comb():
    if session.get('user_rol') not in ('ADMIN', 'GRIFERO', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))
    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p4 = "TODOS"
    p5 = "0"

    connection = get_db_connection()
    usuarios = []
    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.LISTA_USUARIOS_ACTIVOS)
        all_usuarios = cursor.fetchall()
        usuarios = [u for u in all_usuarios if u['username'].upper() not in ('SELYN', 'MATIAS')]
        cursor.close()
        connection.close()

    return render_template('rep_ventas_comb.html', p1=p1, p2=p2, p3=p3, p4=p4, p5=p5, usuarios=usuarios)


@reportes_bp.route('/rep_ventas_comb_maquina')
@login_required
def rep_ventas_comb_maquina():
    if session.get('user_rol') not in ('ADMIN', 'GRIFERO', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    is_caja_or_grifero = session.get('user_rol') in ('CAJA', 'GRIFERO')
    current_user = session.get('user_username', '')

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p5 = current_user if is_caja_or_grifero else "0"

    # Cargar máquinas y usuarios
    maquinas = []
    usuarios = []
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.SEL_MAQUINAS_ORDEN)
        todas_las_maquinas = cursor.fetchall()
        maquinas = [m for m in todas_las_maquinas if m['numero'] != 'MQ1U']
        if not is_caja_or_grifero:
            cursor.execute(sqlconstants.LISTA_USUARIOS_ACTIVOS)
            usuarios = cursor.fetchall()
        cursor.close()
        connection.close()

    return render_template('rep_ventas_comb_maquina.html', p1=p1, p2=p2, p3=p3, p5=p5, maquinas=maquinas, usuarios=usuarios, is_caja_or_grifero=is_caja_or_grifero, current_user=current_user)


@reportes_bp.route('/rep_ventas_comb_diferencias')
@login_required
def rep_ventas_comb_diferencias():
    if session.get('user_rol') not in ('ADMIN', 'GRIFERO', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    hoy = datetime.date.today()
    try:
        f_ini = datetime.datetime.strptime(request.args.get('fecha_desde') or hoy.isoformat(), '%Y-%m-%d').date()
        f_fin = datetime.datetime.strptime(request.args.get('fecha_hasta') or hoy.isoformat(), '%Y-%m-%d').date()
    except ValueError:
        flash('Fechas no válidas.', 'danger')
        f_ini, f_fin = hoy, hoy

    filas = []
    totales = {'galones': 0.0, 'maquina': 0.0, 'general': 0.0, 'diferencia': 0.0}
    generado = False
    if request.args.get('generar'):
        if f_fin < f_ini:
            flash('La fecha final no puede ser menor que la fecha inicial.', 'danger')
        else:
            connection = get_db_connection()
            if not connection:
                flash('No se pudo conectar a la base de datos.', 'danger')
            else:
                try:
                    cursor = connection.cursor(dictionary=True)
                    cursor.execute(sqlconstants.DIF_VENTAS_COMB_GENERAL, (f_ini, f_fin))
                    general = {r['fecha']: float(r['total'] or 0) for r in cursor.fetchall()}
                    cursor.execute(sqlconstants.DIF_VENTAS_COMB_MAQUINA, (f_ini, f_fin))
                    maquina = {r['fecha']: (float(r['galones'] or 0), float(r['total'] or 0)) for r in cursor.fetchall()}
                    cursor.close()
                finally:
                    connection.close()

                for fecha in sorted(set(general) | set(maquina)):
                    galones, total_maq = maquina.get(fecha, (0.0, 0.0))
                    total_gen = general.get(fecha, 0.0)
                    dif = round(total_maq - total_gen, 2)
                    filas.append({'fecha': fecha, 'galones': galones, 'maquina': total_maq,
                                  'general': total_gen, 'diferencia': dif})
                    totales['galones'] += galones
                    totales['maquina'] += total_maq
                    totales['general'] += total_gen
                    totales['diferencia'] += dif
                totales = {k: round(v, 2) for k, v in totales.items()}
                generado = True

    return render_template('rep_ventas_comb_diferencias.html',
                           fecha_desde=f_ini.isoformat(), fecha_hasta=f_fin.isoformat(),
                           filas=filas, totales=totales, generado=generado)


@reportes_bp.route('/rep_ventas_urea_maquina')
@login_required
def rep_ventas_urea_maquina():
    if session.get('user_rol') not in ('ADMIN', 'GRIFERO', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    is_caja_or_grifero = session.get('user_rol') in ('CAJA', 'GRIFERO')
    current_user = session.get('user_username', '')

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"
    p5 = current_user if is_caja_or_grifero else "0"

    # Cargar máquinas y usuarios
    maquinas_urea = []
    usuarios = []
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sqlconstants.SEL_MAQUINAS_ORDEN)
        maquinas_urea = cursor.fetchall()
        if not is_caja_or_grifero:
            cursor.execute(sqlconstants.LISTA_USUARIOS_ACTIVOS)
            usuarios = cursor.fetchall()
        cursor.close()
        connection.close()

    return render_template('rep_ventas_urea_maquina.html', p1=p1, p2=p2, p3=p3, p5=p5, maquinas_urea=maquinas_urea, usuarios=usuarios, is_caja_or_grifero=is_caja_or_grifero, current_user=current_user)


def generar_pdf_saldos_comb(pdf, titulo, subtitulo):
    buffer = BytesIO()
    pdf.set_left_margin(15)
    pdf.set_right_margin(5)

    # Cabecera
    pdf.set_font("Arial", 'B', 10)
    hora = str(datetime.datetime.now())[0:19]
    usr = session['user_username']
    pag = pdf.page_no()
    pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 6, titulo, 0, 1, 'C')
    pdf.ln()

    # Subtítulo
    pdf.set_font("Arial", 'B', 10)
    subtitulo_clean = subtitulo.replace("−", "-")
    pdf.cell(0, 4, f"::{subtitulo_clean}::", 0, 1, 'C')
    pdf.ln(12)

    # Encabezados
    pdf.set_font("Arial", 'B', 9)
    pdf.set_fill_color(200, 200, 200)
    pdf.cell(10, 5, "#", 1, 0, 'C', True)
    pdf.cell(12, 5, "Padron", 1, 0, 'C', True)
    pdf.cell(75, 5, "Socio", 1, 0, 'L', True)
    pdf.cell(25, 5, "Ventas Cred", 1, 0, 'R', True)
    pdf.cell(25, 5, "Cobrado", 1, 0, 'R', True)
    pdf.cell(28, 5, "Saldo Pendiente", 1, 1, 'R', True)

    connection = get_db_connection()
    if not connection:
        pdf.cell(0, 10, "Error: No hay conexión a la base de datos", 0, 1)
        pdf_output = pdf.output(dest='S').encode('latin-1')
        buffer.write(pdf_output)
        buffer.seek(0)
        return buffer

    cursor = connection.cursor(dictionary=True)
    cursor.execute(sqlconstants.REP_SALDOS_COMB)
    saldos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Listar datos
    pdf.set_font("Arial", '', 8)
    total_general = 0
    lin = 0
    for idx, saldo in enumerate(saldos, 1):
        lin += 1
        nombre = saldo['nombre'][:50] if saldo['nombre'] else ""

        pdf.cell(10, 5, str(idx), 1, 0, 'C')
        pdf.cell(12, 5, str(saldo['padron']), 1, 0, 'C')
        pdf.cell(75, 5, nombre, 1, 0, 'L')
        pdf.cell(25, 5, f"S/. {float(saldo['ventas']):.2f}", 1, 0, 'R')
        pdf.cell(25, 5, f"S/. {float(saldo['cobrado']):.2f}", 1, 0, 'R')
        pdf.cell(28, 5, f"S/. {float(saldo['saldo']):.2f}", 1, 1, 'R')

        total_general += float(saldo['saldo'])

        if lin == 35:
            pdf.add_page()
            pdf.set_left_margin(15)
            pdf.set_right_margin(5)

            # Cabecera para nueva página
            pdf.set_font("Arial", 'B', 10)
            hora = str(datetime.datetime.now())[0:19]
            usr = session['user_username']
            pag = pdf.page_no()
            pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
            pdf.set_font("Arial", 'B', 16)
            pdf.cell(0, 6, titulo, 0, 1, 'C')
            pdf.ln()

            pdf.set_font("Arial", 'B', 10)
            subtitulo_clean = subtitulo.replace("−", "-")
            pdf.cell(0, 4, f"::{subtitulo_clean}::", 0, 1, 'C')
            pdf.ln(12)

            lin = 0
            pdf.set_font("Arial", 'B', 9)
            pdf.set_fill_color(200, 200, 200)
            pdf.cell(10, 5, "#", 1, 0, 'C', True)
            pdf.cell(12, 5, "Padron", 1, 0, 'C', True)
            pdf.cell(75, 5, "Socio", 1, 0, 'L', True)
            pdf.cell(25, 5, "Ventas Cred", 1, 0, 'R', True)
            pdf.cell(25, 5, "Cobrado", 1, 0, 'R', True)
            pdf.cell(28, 5, "Saldo Pendiente", 1, 1, 'R', True)
            pdf.set_font("Arial", '', 8)

    # Total general
    pdf.ln(2)
    pdf.set_font("Arial", 'B', 12)
    pdf.set_fill_color(150, 200, 150)
    saldos_count = len(saldos) if saldos else 0
    pdf.cell(0, 8, f"#REGS: {saldos_count} :: TOTAL SALDO PENDIENTE: S/. {total_general:.2f}", 0, 1, True)

    pdf_output = pdf.output(dest='S').encode('latin-1')
    buffer.write(pdf_output)
    buffer.seek(0)
    return buffer


def generar_pdf_ventas_comb(pdf, p1, p2, p3, p4, p5, titulo, subtitulo):
    buffer = BytesIO()
    pdf.set_left_margin(15)
    pdf.set_right_margin(5)

    # Cabecera
    pdf.set_font("Arial", 'B', 10)
    hora = str(datetime.datetime.now())[0:19]
    usr = session['user_username']
    pag = pdf.page_no()
    pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 6, titulo, 0, 1, 'C')
    pdf.ln()

    # Subtítulo con filtros
    pdf.set_font("Arial", 'B', 10)
    subtitulo = subtitulo.replace("$p1$", p1)
    subtitulo = subtitulo.replace("$p2$", p2)
    subtitulo = subtitulo.replace("$p3$", p3 if p3 != "0" else "Todos")
    subtitulo = subtitulo.replace("$p4$", p4)
    subtitulo = subtitulo.replace("$p5$", p5 if p5 != "0" else "Todos")
    subtitulo_clean = subtitulo.replace("−", "-")
    pdf.cell(0, 4, f"::{subtitulo_clean}::", 0, 1, 'C')
    pdf.ln(12)

    # Encabezados
    pdf.set_font("Arial", 'B', 9)
    pdf.set_fill_color(200, 200, 200)
    pdf.cell(18, 5, "Fecha", 1, 0, 'C', True)
    pdf.cell(12, 5, "Padron", 1, 0, 'C', True)
    pdf.cell(70, 5, "Nombre Padron", 1, 0, 'L', True)
    pdf.cell(25, 5, "Forma Pago", 1, 0, 'C', True)
    pdf.cell(20, 5, "Monto", 1, 0, 'R', True)
    pdf.cell(30, 5, "Observacion", 1, 0, 'L', True)
    pdf.cell(10, 5, "Usr", 1, 1, 'C', True)

    connection = get_db_connection()
    if not connection:
        pdf.cell(0, 10, "Error: No hay conexión a la base de datos", 0, 1)
        pdf_output = pdf.output(dest='S').encode('latin-1')
        buffer.write(pdf_output)
        buffer.seek(0)
        return buffer

    cursor = connection.cursor(dictionary=True)
    query = sqlconstants.REP_VENTAS_COMB
    query = query.replace("$p1$", p1)
    query = query.replace("$p2$", p2)
    query = query.replace("$p3$", p3)
    query = query.replace("$p4$", p4)
    query = query.replace("$p5$", p5)
    cursor.execute(query)
    datos = cursor.fetchall()

    # Datos por día para totales
    query_dia = sqlconstants.REP_VENTAS_COMB_TOTAL_DIA
    query_dia = query_dia.replace("$p1$", p1)
    query_dia = query_dia.replace("$p2$", p2)
    query_dia = query_dia.replace("$p3$", p3)
    query_dia = query_dia.replace("$p4$", p4)
    query_dia = query_dia.replace("$p5$", p5)
    cursor.execute(query_dia)
    datos_dia = cursor.fetchall()
    cursor.close()
    connection.close()

    # Listar datos detallados
    pdf.set_font("Arial", '', 7)
    total_general = 0
    lin = 0
    for dato in datos:
        lin += 1
        fecha_str = dato['fecha'].strftime('%d-%m-%Y') if hasattr(dato['fecha'], 'strftime') else str(dato['fecha'])
        nombre = dato['nombre_padron'][:35] if dato['nombre_padron'] else ""
        obs = (dato['observacion'][:15] if dato['observacion'] else "")
        usr_short = dato['webuser'][:6] if dato['webuser'] else ""

        pdf.cell(18, 4, fecha_str, 1, 0, 'C')
        pdf.cell(12, 4, str(dato['padron']), 1, 0, 'C')
        pdf.cell(70, 4, nombre, 1, 0, 'L')
        pdf.cell(25, 4, dato['forma_pago'], 1, 0, 'C')
        pdf.cell(20, 4, f"S/. {float(dato['monto']):.2f}", 1, 0, 'R')
        pdf.cell(30, 4, obs, 1, 0, 'L')
        pdf.cell(10, 4, usr_short, 1, 1, 'C')

        total_general += float(dato['monto'])

        if lin == 40:
            pdf.add_page()
            pdf.set_left_margin(15)
            pdf.set_right_margin(5)

            # Cabecera para nueva página
            pdf.set_font("Arial", 'B', 10)
            hora = str(datetime.datetime.now())[0:19]
            usr = session['user_username']
            pag = pdf.page_no()
            pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
            pdf.set_font("Arial", 'B', 16)
            pdf.cell(0, 6, titulo, 0, 1, 'C')
            pdf.ln()

            pdf.set_font("Arial", 'B', 10)
            subtitulo_new = subtitulo.replace("$p1$", p1)
            subtitulo_new = subtitulo_new.replace("$p2$", p2)
            subtitulo_new = subtitulo_new.replace("$p3$", p3 if p3 != "0" else "Todos")
            subtitulo_new = subtitulo_new.replace("$p4$", p4)
            subtitulo_new = subtitulo_new.replace("−", "-")
            pdf.cell(0, 4, f"::{subtitulo_new}::", 0, 1, 'C')
            pdf.ln(12)

            lin = 0
            pdf.set_font("Arial", 'B', 9)
            pdf.set_fill_color(200, 200, 200)
            pdf.cell(18, 5, "Fecha", 1, 0, 'C', True)
            pdf.cell(12, 5, "Padron", 1, 0, 'C', True)
            pdf.cell(70, 5, "Nombre Padron", 1, 0, 'L', True)
            pdf.cell(25, 5, "Forma Pago", 1, 0, 'C', True)
            pdf.cell(20, 5, "Monto", 1, 0, 'R', True)
            pdf.cell(30, 5, "Observacion", 1, 0, 'L', True)
            pdf.cell(10, 5, "Usr", 1, 1, 'C', True)
            pdf.set_font("Arial", '', 7)

    # Resumen por día
    pdf.ln(3)
    pdf.set_font("Arial", 'B', 9)
    pdf.cell(0, 5, "RESUMEN DIARIO", 0, 1, 'L')
    pdf.ln(1)

    pdf.set_font("Arial", 'B', 8)
    pdf.set_fill_color(220, 220, 200)
    pdf.cell(25, 5, "Fecha", 1, 0, 'C', True)
    pdf.cell(60, 5, "Forma Pago", 1, 0, 'L', True)
    pdf.cell(35, 5, "Total", 1, 0, 'R', True)
    pdf.cell(20, 5, "Cant", 1, 1, 'C', True)

    pdf.set_font("Arial", '', 8)
    fecha_anterior = None
    for dato_dia in datos_dia:
        fecha_str = dato_dia['fecha'].strftime('%d-%m-%Y') if hasattr(dato_dia['fecha'], 'strftime') else str(dato_dia['fecha'])
        pdf.cell(25, 5, fecha_str, 1, 0, 'C')
        pdf.cell(60, 5, dato_dia['forma_pago'], 1, 0, 'L')
        pdf.cell(35, 5, f"S/. {float(dato_dia['total_monto']):.2f}", 1, 0, 'R')
        pdf.cell(20, 5, str(dato_dia['cantidad']), 1, 1, 'C')

    # Total general
    pdf.ln(2)
    pdf.set_font("Arial", 'B', 12)
    pdf.set_fill_color(150, 200, 150)
    datos_count = len(datos) if datos else 0
    pdf.cell(0, 8, f"#REGS: {datos_count} :: TOTAL GENERAL: S/. {total_general:.2f}", 0, 1, True)

    pdf_output = pdf.output(dest='S').encode('latin-1')
    buffer.write(pdf_output)
    buffer.seek(0)
    return buffer


def generar_pdf_ventas_comb_maquina(p1, p2, p3, p5, titulo, subtitulo):
    buffer = BytesIO()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_left_margin(10)
    pdf.set_right_margin(5)

    # Cabecera
    pdf.set_font("Arial", 'B', 10)
    hora = str(datetime.datetime.now())[0:19]
    usr = session['user_username']
    pag = pdf.page_no()
    pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 6, titulo, 0, 1, 'C')
    pdf.ln()

    # Subtítulo con filtros
    pdf.set_font("Arial", 'B', 10)
    subtitulo = subtitulo.replace("$p1$", p1)
    subtitulo = subtitulo.replace("$p2$", p2)
    subtitulo = subtitulo.replace("$p3$", p3 if p3 != "0" else "Todas")
    subtitulo = subtitulo.replace("$p5$", p5 if p5 != "0" else "Todos")
    subtitulo_clean = subtitulo.replace("−", "-")
    pdf.cell(0, 4, f"::{subtitulo_clean}::", 0, 1, 'C')
    pdf.ln(8)

    # Encabezados
    pdf.set_font("Arial", 'B', 8)
    pdf.set_fill_color(200, 200, 200)
    pdf.cell(12, 5, "Maquina", 1, 0, 'C', True)
    pdf.cell(18, 5, "Turno", 1, 0, 'L', True)
    pdf.cell(20, 5, "Local", 1, 0, 'L', True)
    pdf.cell(16, 5, "Fecha", 1, 0, 'C', True)
    pdf.cell(12, 5, "L.Inicial", 1, 0, 'R', True)
    pdf.cell(12, 5, "L.Final", 1, 0, 'R', True)
    pdf.cell(13, 5, "Galones", 1, 0, 'R', True)
    pdf.cell(17, 5, "Total S/.", 1, 0, 'R', True)
    pdf.cell(15, 5, "Usuario", 1, 1, 'C', True)

    connection = get_db_connection()
    if not connection:
        pdf.cell(0, 10, "Error: No hay conexión a la base de datos", 0, 1)
        pdf_output = pdf.output(dest='S').encode('latin-1')
        buffer.write(pdf_output)
        buffer.seek(0)
        return buffer

    cursor = connection.cursor(dictionary=True)
    query = sqlconstants.REP_VENTAS_COMB_MAQUINA
    query = query.replace("$p1$", p1)
    query = query.replace("$p2$", p2)
    query = query.replace("$p3$", p3)
    query = query.replace("$p5$", p5)
    cursor.execute(query)
    datos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Listar datos
    pdf.set_font("Arial", '', 7)
    total_general_galones = 0
    total_general_soles = 0
    maquina_actual = None
    subtotal_maquina_galones = 0
    subtotal_maquina_soles = 0
    lin = 0

    for dato in datos:
        # Cambio de máquina
        if maquina_actual != dato['machine_number']:
            if maquina_actual is not None:
                # Subtotal de máquina anterior
                pdf.set_font("Arial", 'B', 8)
                pdf.cell(90, 5, f"Subtotal Maquina {maquina_actual}:", 0, 0, 'R')
                pdf.cell(13, 5, f"{subtotal_maquina_galones:.2f}", 0, 0, 'R')
                pdf.cell(17, 5, f"S/. {subtotal_maquina_soles:.2f}", 0, 1, 'R')
                pdf.ln(2)
                lin += 2

            maquina_actual = dato['machine_number']
            subtotal_maquina_galones = 0
            subtotal_maquina_soles = 0

        lin += 1
        fecha_str = dato['fecha'].strftime('%d-%m-%Y') if hasattr(dato['fecha'], 'strftime') else str(dato['fecha'])
        nombre = dato['nombre'] if dato['nombre'] else ""
        local = dato['local'] if dato['local'] else ""
        usr_short = dato['webuser'][:12] if dato['webuser'] else ""

        galones = float(dato['galones_vendidos']) if dato['galones_vendidos'] else 0
        total_soles = float(dato['total_precio']) if dato['total_precio'] else 0

        subtotal_maquina_galones += galones
        subtotal_maquina_soles += total_soles
        total_general_galones += galones
        total_general_soles += total_soles

        pdf.set_font("Arial", '', 7)
        pdf.cell(12, 4, str(maquina_actual), 1, 0, 'C')
        pdf.cell(18, 4, nombre[:18], 1, 0, 'L')
        pdf.cell(20, 4, local[:12], 1, 0, 'L')
        pdf.cell(16, 4, fecha_str, 1, 0, 'C')
        pdf.cell(12, 4, f"{dato['lectura_inicial']:.0f}", 1, 0, 'R')
        pdf.cell(12, 4, f"{dato['lectura_final']:.0f}", 1, 0, 'R')
        pdf.cell(13, 4, f"{galones:.2f}", 1, 0, 'R')
        pdf.cell(17, 4, f"S/. {total_soles:.2f}", 1, 0, 'R')
        pdf.cell(15, 4, usr_short, 1, 1, 'C')

        if lin == 40:
            pdf.add_page()
            pdf.set_left_margin(10)
            pdf.set_right_margin(5)

            # Cabecera para nueva página
            pdf.set_font("Arial", 'B', 10)
            hora = str(datetime.datetime.now())[0:19]
            usr = session['user_username']
            pag = pdf.page_no()
            pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
            pdf.set_font("Arial", 'B', 16)
            pdf.cell(0, 6, titulo, 0, 1, 'C')
            pdf.ln()

            pdf.set_font("Arial", 'B', 10)
            subtitulo_new = subtitulo.replace("$p1$", p1)
            subtitulo_new = subtitulo_new.replace("$p2$", p2)
            subtitulo_new = subtitulo_new.replace("$p3$", p3 if p3 != "0" else "Todas")
            subtitulo_new = subtitulo_new.replace("$p5$", p5 if p5 != "0" else "Todos")
            subtitulo_new = subtitulo_new.replace("−", "-")
            pdf.cell(0, 4, f"::{subtitulo_new}::", 0, 1, 'C')
            pdf.ln(8)

            lin = 0
            pdf.set_font("Arial", 'B', 8)
            pdf.set_fill_color(200, 200, 200)
            pdf.cell(12, 5, "Maquina", 1, 0, 'C', True)
            pdf.cell(18, 5, "Turno", 1, 0, 'L', True)
            pdf.cell(20, 5, "Local", 1, 0, 'L', True)
            pdf.cell(16, 5, "Fecha", 1, 0, 'C', True)
            pdf.cell(12, 5, "L.Inicial", 1, 0, 'R', True)
            pdf.cell(12, 5, "L.Final", 1, 0, 'R', True)
            pdf.cell(13, 5, "Galones", 1, 0, 'R', True)
            pdf.cell(17, 5, "Total S/.", 1, 0, 'R', True)
            pdf.cell(15, 5, "Usuario", 1, 1, 'C', True)
            pdf.set_font("Arial", '', 7)

    # Subtotal de última máquina
    if maquina_actual is not None:
        pdf.set_font("Arial", 'B', 8)
        pdf.cell(90, 5, f"Subtotal Maquina {maquina_actual}:", 0, 0, 'R')
        pdf.cell(13, 5, f"{subtotal_maquina_galones:.2f}", 0, 0, 'R')
        pdf.cell(17, 5, f"S/. {subtotal_maquina_soles:.2f}", 0, 1, 'R')
        pdf.ln(2)

    # Total general
    pdf.set_font("Arial", 'B', 12)
    pdf.set_fill_color(150, 200, 150)
    datos_count = len(datos) if datos else 0
    pdf.cell(0, 8, f"#REGS: {datos_count} :: TOTAL GALONES: {total_general_galones:.2f} :: TOTAL S/.: S/. {total_general_soles:.2f}", 0, 1, True)

    pdf_output = pdf.output(dest='S').encode('latin-1')
    buffer.write(pdf_output)
    buffer.seek(0)
    return buffer


def generar_pdf_ventas_urea_maquina(p1, p2, p3, p5, titulo, subtitulo):
    buffer = BytesIO()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_left_margin(10)
    pdf.set_right_margin(5)

    # Cabecera
    pdf.set_font("Arial", 'B', 10)
    hora = str(datetime.datetime.now())[0:19]
    usr = session['user_username']
    pag = pdf.page_no()
    pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 6, titulo, 0, 1, 'C')
    pdf.ln()

    # Subtítulo con filtros
    pdf.set_font("Arial", 'B', 10)
    subtitulo = subtitulo.replace("$p1$", p1)
    subtitulo = subtitulo.replace("$p2$", p2)
    subtitulo = subtitulo.replace("$p3$", "MQ1U")
    subtitulo = subtitulo.replace("$p5$", p5 if p5 != "0" else "Todos")
    subtitulo_clean = subtitulo.replace("−", "-")
    pdf.cell(0, 4, f"::{subtitulo_clean}::", 0, 1, 'C')
    pdf.ln(8)

    # Encabezados
    pdf.set_font("Arial", 'B', 8)
    pdf.set_fill_color(200, 200, 200)
    pdf.cell(12, 5, "Maquina", 1, 0, 'C', True)
    pdf.cell(18, 5, "Turno", 1, 0, 'L', True)
    pdf.cell(20, 5, "Local", 1, 0, 'L', True)
    pdf.cell(16, 5, "Fecha", 1, 0, 'C', True)
    pdf.cell(12, 5, "L.Inicial", 1, 0, 'R', True)
    pdf.cell(12, 5, "L.Final", 1, 0, 'R', True)
    pdf.cell(13, 5, "Litros", 1, 0, 'R', True)
    pdf.cell(17, 5, "Total S/.", 1, 0, 'R', True)
    pdf.cell(15, 5, "Usuario", 1, 1, 'C', True)

    connection = get_db_connection()
    if not connection:
        pdf.cell(0, 10, "Error: No hay conexión a la base de datos", 0, 1)
        pdf_output = pdf.output(dest='S').encode('latin-1')
        buffer.write(pdf_output)
        buffer.seek(0)
        return buffer

    cursor = connection.cursor(dictionary=True)
    query = sqlconstants.REP_VENTAS_UREA_MAQUINA
    query = query.replace("$p1$", p1)
    query = query.replace("$p2$", p2)
    query = query.replace("$p5$", p5)
    cursor.execute(query)
    datos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Listar datos
    pdf.set_font("Arial", '', 7)
    total_general_galones = 0
    total_general_soles = 0
    maquina_actual = None
    subtotal_maquina_galones = 0
    subtotal_maquina_soles = 0
    lin = 0

    for dato in datos:
        # Cambio de máquina
        if maquina_actual != dato['machine_number']:
            if maquina_actual is not None:
                # Subtotal de máquina anterior
                pdf.set_font("Arial", 'B', 8)
                pdf.cell(90, 5, f"Subtotal Maquina {maquina_actual}:", 0, 0, 'R')
                pdf.cell(13, 5, f"{subtotal_maquina_galones:.2f}", 0, 0, 'R')
                pdf.cell(17, 5, f"S/. {subtotal_maquina_soles:.2f}", 0, 1, 'R')
                pdf.ln(2)
                lin += 2

            maquina_actual = dato['machine_number']
            subtotal_maquina_galones = 0
            subtotal_maquina_soles = 0

        lin += 1
        fecha_str = dato['fecha'].strftime('%d-%m-%Y') if hasattr(dato['fecha'], 'strftime') else str(dato['fecha'])
        nombre = dato['nombre'] if dato['nombre'] else ""
        local = dato['local'] if dato['local'] else ""
        usr_short = dato['webuser'][:12] if dato['webuser'] else ""

        galones = float(dato['galones_vendidos']) if dato['galones_vendidos'] else 0
        total_soles = float(dato['total_precio']) if dato['total_precio'] else 0

        subtotal_maquina_galones += galones
        subtotal_maquina_soles += total_soles
        total_general_galones += galones
        total_general_soles += total_soles

        pdf.set_font("Arial", '', 7)
        pdf.cell(12, 4, str(maquina_actual), 1, 0, 'C')
        pdf.cell(18, 4, nombre[:18], 1, 0, 'L')
        pdf.cell(20, 4, local[:12], 1, 0, 'L')
        pdf.cell(16, 4, fecha_str, 1, 0, 'C')
        pdf.cell(12, 4, f"{dato['lectura_inicial']:.0f}", 1, 0, 'R')
        pdf.cell(12, 4, f"{dato['lectura_final']:.0f}", 1, 0, 'R')
        pdf.cell(13, 4, f"{galones:.2f}", 1, 0, 'R')
        pdf.cell(17, 4, f"S/. {total_soles:.2f}", 1, 0, 'R')
        pdf.cell(15, 4, usr_short, 1, 1, 'C')

        if lin == 40:
            pdf.add_page()
            pdf.set_left_margin(10)
            pdf.set_right_margin(5)

            # Cabecera para nueva página
            pdf.set_font("Arial", 'B', 10)
            hora = str(datetime.datetime.now())[0:19]
            usr = session['user_username']
            pag = pdf.page_no()
            pdf.cell(0, 8, f"E.T. Las Flores :: {usr} :: {hora} :: Pag. {pag}", 0, 1, 'L')
            pdf.set_font("Arial", 'B', 16)
            pdf.cell(0, 6, titulo, 0, 1, 'C')
            pdf.ln()

            pdf.set_font("Arial", 'B', 10)
            subtitulo_new = subtitulo.replace("$p1$", p1)
            subtitulo_new = subtitulo_new.replace("$p2$", p2)
            subtitulo_new = subtitulo_new.replace("$p3$", "MQ1U")
            subtitulo_new = subtitulo_new.replace("$p5$", p5 if p5 != "0" else "Todos")
            subtitulo_new = subtitulo_new.replace("−", "-")
            pdf.cell(0, 4, f"::{subtitulo_new}::", 0, 1, 'C')
            pdf.ln(8)

            lin = 0
            pdf.set_font("Arial", 'B', 8)
            pdf.set_fill_color(200, 200, 200)
            pdf.cell(12, 5, "Maquina", 1, 0, 'C', True)
            pdf.cell(18, 5, "Turno", 1, 0, 'L', True)
            pdf.cell(20, 5, "Local", 1, 0, 'L', True)
            pdf.cell(16, 5, "Fecha", 1, 0, 'C', True)
            pdf.cell(12, 5, "L.Inicial", 1, 0, 'R', True)
            pdf.cell(12, 5, "L.Final", 1, 0, 'R', True)
            pdf.cell(13, 5, "Litros", 1, 0, 'R', True)
            pdf.cell(17, 5, "Total S/.", 1, 0, 'R', True)
            pdf.cell(15, 5, "Usuario", 1, 1, 'C', True)
            pdf.set_font("Arial", '', 7)

    # Subtotal de última máquina
    if maquina_actual is not None:
        pdf.set_font("Arial", 'B', 8)
        pdf.cell(90, 5, f"Subtotal Maquina {maquina_actual}:", 0, 0, 'R')
        pdf.cell(13, 5, f"{subtotal_maquina_galones:.2f}", 0, 0, 'R')
        pdf.cell(17, 5, f"S/. {subtotal_maquina_soles:.2f}", 0, 1, 'R')
        pdf.ln(2)

    # Total general
    pdf.set_font("Arial", 'B', 12)
    pdf.set_fill_color(150, 200, 150)
    datos_count = len(datos) if datos else 0
    pdf.cell(0, 8, f"#REGS: {datos_count} :: TOTAL LITROS: {total_general_galones:.2f} :: TOTAL S/.: S/. {total_general_soles:.2f}", 0, 1, True)

    pdf_output = pdf.output(dest='S').encode('latin-1')
    buffer.write(pdf_output)
    buffer.seek(0)
    return buffer


def generar_pdf_cabecera(pdf, cod, titulo, subtitulo, sum4, p1, p2, p3, p4, p5, p6, serie="1"):
    pdf.set_font("Arial", 'B', 10)
    hora1 = str(datetime.datetime.now())[0:19] + "  -  Pag. # " + str(pdf.page_no()+sum4)
    usr = session['user_username']
    spc = " " * 70
    pdf.cell(0, 8, f"E.T.Las Flores :: [{cod}] - [{usr}] - {spc} {hora1}", 0, 1, 'R')
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 4, f"{titulo}", 0, 1, 'C')
    pdf.ln()
    pdf.set_font("Arial", 'B', 10)
    subtitulo = subtitulo.replace("$p1$", p1)
    subtitulo = subtitulo.replace("$p2$", p2)
    subtitulo = subtitulo.replace("$p3$", p3)
    subtitulo = subtitulo.replace("$p4$", p4)
    subtitulo = subtitulo.replace("$p5$", p5 if p5 != "0" else "Todos")
    subtitulo = subtitulo.replace("$p6$", p6)
    subtitulo = subtitulo.replace("$serie$", serie)
    subtitulo = subtitulo.replace("−", "-")
    pdf.cell(0, 4, f"::{subtitulo}::", 0, 1, 'C')
    pdf.ln()
    pdf.set_font("Arial", 'B', 9)
    if (cod in ('REP1APORTES', 'REP_FLEX_PAD')):
        pdf.cell(18, 5, "Nro.Rec", 1)
        pdf.cell(18, 5, "Registro", 1)
        pdf.cell(18, 5, "Girado..", 1)
        pdf.cell(18, 5, "TpRec", 1)
        pdf.cell(60, 5, "Padron Socio", 1)
        pdf.cell(20, 5, "Aportado", 1)
        pdf.cell(8, 5, "Act?", 1)
        pdf.cell(18, 5, "Usuario", 1)
        pdf.cell(15, 5, "IdCtrl", 1)
    elif(cod in ('REP2APORTES', 'REP_FLEX_APO')):
        pdf.cell(18, 5, "Nro.Rec.", 1)
        pdf.cell(18, 5, "Registro", 1)
        pdf.cell(18, 5, "Girado", 1)
        pdf.cell(60, 5, "Emitido A", 1)
        pdf.cell(18, 5, "TipRec", 1)
        pdf.cell(15, 5, "Mon", 1)
        pdf.cell(20, 5, "Aportado", 1, 0, 'R')
        pdf.cell(20, 5, "Tp.Aporte", 1)
    elif(cod=="REP-PCGE"):
        pdf.cell(15, 5, "Elmnto", 1)
        pdf.cell(20, 5, "Cuenta", 1)
        pdf.cell(140, 5, "Nombre de la Cuenta Contable", 1)
        pdf.cell(10, 5, "ID", 1)
    else:
        pdf.cell(15, 5, "ID", 1)
    pdf.ln()


def generar_pdf_ingresos_entre_fechas(p1, p2, p3, p4, p5, p6, titulo, subtitulo, cod='REP_INGRESOS_ENTRE_FECHAS', usuario=''):
    import datetime

    buffer = BytesIO()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_left_margin(8)
    pdf.set_right_margin(8)

    # Encabezado superior con detalles
    pdf.set_font("Arial", '', 9)
    empresa = "E.T.Las Flores"
    fecha_hora = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cabecera_izq = f"{empresa} :: [{cod}] - [{usuario}] -"
    cabecera_der = f"{fecha_hora} - Pag. # 1"

    # Primera línea de cabecera
    pdf.cell(100, 5, cabecera_izq, 0, 0, 'L')
    pdf.cell(0, 5, cabecera_der, 0, 1, 'R')

    # Título del reporte
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 6, titulo, 0, 1, 'C')

    # Subtítulo
    pdf.set_font("Arial", '', 9)
    pdf.cell(0, 4, subtitulo, 0, 1, 'C')
    pdf.ln(2)

    # Encabezados de columna
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(10, 5, 'Id', 1)
    pdf.cell(15, 5, 'Fecha', 1)
    pdf.cell(20, 5, 'Tp.Ing', 1)
    pdf.cell(50, 5, 'Ingreso', 1)
    pdf.cell(30, 5, 'Tercero', 1)
    pdf.cell(12, 5, 'T.Doc', 1)
    pdf.cell(16, 5, 'Nro Doc', 1)
    pdf.cell(20, 5, 'Monto', 1, 1, 'R')

    # Obtener datos
    connection = get_db_connection()
    if not connection:
        return None

    cursor = connection.cursor(dictionary=True)
    query = sqlconstants.REP_INGRESOS_ENTRE_FECHAS
    query = query.replace("$p1$", str(p1))
    query = query.replace("$p2$", str(p2))
    query = query.replace("$p3$", str(p3))
    query = query.replace("$p4$", str(p4))
    query = query.replace("$p5$", str(p5) if p5 else '')
    query = query.replace("$p6$", str(p6) if p6 else '')

    cursor.execute(query)
    datos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Procesar datos
    pdf.set_font("Arial", '', 8)
    total_general = 0
    total_dia = 0
    fecha_actual = None
    num_linea = 0
    num_pagina = 1

    for dato in datos:
        # Si cambia la fecha, mostrar subtotal del día anterior
        if fecha_actual and dato['fecha_orden'] != fecha_actual:
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(147, 5, f'Total del Día {fecha_actual}:', 1)
            pdf.cell(20, 5, f'{total_dia:.2f}', 1, 0, 'R')
            pdf.set_font("Arial", 'B', 7)
            pdf.cell(12, 5, '', 1, 1)
            total_dia = 0
            pdf.set_font("Arial", '', 8)

        fecha_actual = dato['fecha_orden']
        num_linea += 1

        # Abrevar tipo de doc
        tipo_doc_abrevia = str(dato['tipo_doc'])[:3] if dato['tipo_doc'] else ''

        # Mostrar fila
        pdf.cell(10, 5, str(dato['id']), 1)
        pdf.cell(15, 5, str(dato['fecha']), 1)
        pdf.cell(20, 5, str(dato['tipo_ingreso']).strip(), 1)
        pdf.cell(50, 5, str(dato['ingreso_desc'])[:35], 1)
        pdf.cell(30, 5, str(dato['tercero_nombre'])[:20], 1)
        pdf.cell(12, 5, tipo_doc_abrevia, 1)
        pdf.cell(16, 5, str(dato['numero_doc']), 1)
        pdf.cell(20, 5, f"{float(dato['monto']):.2f}", 1, 1, 'R')

        total_dia += float(dato['monto'])
        total_general += float(dato['monto'])

        # Nueva página si es necesario
        if num_linea >= 40:
            pdf.ln(2)
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(147, 5, f'Total del Día {fecha_actual}:', 1)
            pdf.cell(20, 5, f'{total_dia:.2f}', 1, 0, 'R')
            pdf.set_font("Arial", 'B', 7)
            pdf.cell(12, 5, '', 1, 1)
            pdf.add_page()
            pdf.set_left_margin(8)
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(10, 5, 'Id', 1)
            pdf.cell(15, 5, 'Fecha', 1)
            pdf.cell(20, 5, 'Tp.Ing', 1)
            pdf.cell(50, 5, 'Ingreso', 1)
            pdf.cell(30, 5, 'Tercero', 1)
            pdf.cell(12, 5, 'T.Doc', 1)
            pdf.cell(16, 5, 'Nro Doc', 1)
            pdf.cell(20, 5, 'Monto', 1, 1, 'R')
            total_dia = 0
            num_linea = 0
            pdf.set_font("Arial", '', 8)

    # Último total del día
    if fecha_actual:
        pdf.set_font("Arial", 'B', 8)
        pdf.cell(137, 5, f'Total del Día {fecha_actual}:', 1)
        pdf.cell(20, 5, f'{total_dia:.2f}', 1, 0, 'R')
        pdf.set_font("Arial", 'B', 7)
        pdf.cell(12, 5, '', 1, 1)

    # Total final
    pdf.set_font("Arial", 'B', 10)
    pdf.cell(147, 7, 'TOTAL FINAL:', 1)
    pdf.cell(20, 7, f'{total_general:.2f}', 1, 1, 'R')

    pdf_output = pdf.output(dest='S').encode('latin-1')
    return BytesIO(pdf_output)


def generar_pdf_salidas_entre_fechas(p1, p2, p3, p4, p5, p6, p7, p8, p9, titulo, subtitulo, cod='REP_SALIDAS_ENTRE_FECHAS', usuario=''):
    import datetime

    buffer = BytesIO()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_left_margin(8)
    pdf.set_right_margin(8)

    # Encabezado superior con detalles
    pdf.set_font("Arial", '', 9)
    empresa = "E.T.Las Flores"
    fecha_hora = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cabecera_izq = f"{empresa} :: [{cod}] - [{usuario}] -"
    cabecera_der = f"{fecha_hora} - Pag. # 1"

    # Primera línea de cabecera
    pdf.cell(100, 5, cabecera_izq, 0, 0, 'L')
    pdf.cell(0, 5, cabecera_der, 0, 1, 'R')

    # Título del reporte
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 6, titulo, 0, 1, 'C')

    # Subtítulo
    pdf.set_font("Arial", '', 9)
    pdf.cell(0, 4, subtitulo, 0, 1, 'C')
    pdf.ln(2)

    # Encabezados de columna
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(10, 5, 'Id', 1)
    pdf.cell(15, 5, 'Fecha', 1)
    pdf.cell(20, 5, 'Tp.Sal', 1)
    pdf.cell(53, 5, 'Salida', 1)
    pdf.cell(35, 5, 'Beneficiario', 1)
    pdf.cell(12, 5, 'T.Doc', 1)
    pdf.cell(16, 5, 'Nro Doc', 1)
    pdf.cell(18, 5, 'Monto', 1, 0, 'R')
    pdf.cell(8, 5, 'TC', 1, 0, 'C')
    pdf.set_font("Arial", 'B', 7)
    pdf.cell(12, 5, 'Cajero', 1, 1, 'C')

    # Obtener datos
    connection = get_db_connection()
    if not connection:
        return None

    cursor = connection.cursor(dictionary=True)
    query = sqlconstants.REP_SALIDAS_ENTRE_FECHAS
    query = query.replace("$p1$", str(p1))
    query = query.replace("$p2$", str(p2))
    query = query.replace("$p3$", str(p3))
    query = query.replace("$p4$", str(p4))
    query = query.replace("$p5$", str(p5) if p5 else '')
    query = query.replace("$p6$", str(p6) if p6 else '')
    query = query.replace("$p7$", str(p7) if p7 else '')
    query = query.replace("$p8$", str(p8) if p8 else 'todos')
    query = query.replace("$p9$", str(p9) if p9 else '0')

    ## print(f"\n{'='*80}\nQUERY:\n{query}\n{'='*80}\n")

    cursor.execute(query)
    datos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Procesar datos
    pdf.set_font("Arial", '', 8)
    total_general = 0
    total_dia = 0
    fecha_actual = None
    num_linea = 0
    num_pagina = 1

    for dato in datos:
        # Si cambia la fecha, mostrar subtotal del día anterior
        if fecha_actual and dato['fecha_orden'] != fecha_actual:
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(147, 5, f'Total del Día {fecha_actual}:', 1)
            pdf.cell(20, 5, f'{total_dia:.2f}', 1, 0, 'R')
            pdf.set_font("Arial", 'B', 7)
            pdf.cell(12, 5, '', 1, 1)
            total_dia = 0
            pdf.set_font("Arial", '', 8)

        fecha_actual = dato['fecha_orden']
        num_linea += 1

        # Abrevar tipo de doc
        tipo_doc_abrevia = str(dato['tipo_doc'])[:3] if dato['tipo_doc'] else ''

        # Convertir beneficiario a TitleCase si está en mayúsculas
        beneficiario = str(dato['beneficiario']).strip()
        if beneficiario == beneficiario.upper() and beneficiario:
            beneficiario = ' '.join(word.capitalize() for word in beneficiario.split())

        # Mostrar fila
        pdf.set_font("Arial", '', 8)
        pdf.cell(10, 5, str(dato['id']), 1)
        pdf.cell(15, 5, str(dato['fecha']), 1)
        pdf.cell(20, 5, str(dato['tipo_salida']).strip(), 1)
        pdf.cell(53, 5, str(dato['salida_desc'])[:40], 1)
        pdf.cell(35, 5, beneficiario[:25], 1)
        pdf.cell(12, 5, tipo_doc_abrevia, 1)
        pdf.cell(16, 5, str(dato['numero_doc']), 1)
        pdf.cell(18, 5, f"{float(dato['monto']):.2f}", 1, 0, 'R')

        # Tipo de caja: E para EFECTIVO, B para BANCOS
        tipo_caja = dato.get('tipo_caja', 'EFECTIVO')
        tipo_caja_abrevia = 'E' if tipo_caja.upper() == 'EFECTIVO' else 'B' if tipo_caja.upper() == 'BANCOS' else ''
        pdf.cell(8, 5, tipo_caja_abrevia, 1, 0, 'C')

        pdf.set_font("Arial", '', 7)
        pdf.cell(12, 5, str(dato['cajero'])[:8], 1, 1, 'C')

        total_dia += float(dato['monto'])
        total_general += float(dato['monto'])

        # Nueva página si es necesario
        if num_linea >= 40:
            pdf.ln(2)
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(147, 5, f'Total del Día {fecha_actual}:', 1)
            pdf.cell(20, 5, f'{total_dia:.2f}', 1, 0, 'R')
            pdf.set_font("Arial", 'B', 7)
            pdf.cell(12, 5, '', 1, 1)
            pdf.add_page()
            pdf.set_left_margin(8)
            pdf.set_right_margin(8)
            num_pagina += 1

            # Encabezado superior con detalles (nueva página)
            pdf.set_font("Arial", '', 9)
            empresa = "E.T.Las Flores"
            fecha_hora = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cabecera_izq = f"{empresa} :: [{cod}] - [{usuario}] -"
            cabecera_der = f"{fecha_hora} - Pag. # {num_pagina}"

            # Primera línea de cabecera
            pdf.cell(100, 5, cabecera_izq, 0, 0, 'L')
            pdf.cell(0, 5, cabecera_der, 0, 1, 'R')

            # Título del reporte
            pdf.set_font("Arial", 'B', 12)
            pdf.cell(0, 6, titulo, 0, 1, 'C')

            # Subtítulo
            pdf.set_font("Arial", '', 9)
            pdf.cell(0, 4, subtitulo, 0, 1, 'C')
            pdf.ln(2)

            # Encabezados de columna
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(10, 5, 'Id', 1)
            pdf.cell(15, 5, 'Fecha', 1)
            pdf.cell(20, 5, 'Tp.Sal', 1)
            pdf.cell(45, 5, 'Salida', 1)
            pdf.cell(35, 5, 'Beneficiario', 1)
            pdf.cell(12, 5, 'T.Doc', 1)
            pdf.cell(16, 5, 'Nro Doc', 1)
            pdf.cell(20, 5, 'Monto', 1, 0, 'R')
            pdf.set_font("Arial", 'B', 7)
            pdf.cell(12, 5, 'Cajero', 1, 1, 'C')
            total_dia = 0
            num_linea = 0
            pdf.set_font("Arial", '', 8)

    # Último total del día
    if fecha_actual:
        pdf.set_font("Arial", 'B', 8)
        pdf.cell(137, 5, f'Total del Día {fecha_actual}:', 1)
        pdf.cell(20, 5, f'{total_dia:.2f}', 1, 0, 'R')
        pdf.set_font("Arial", 'B', 7)
        pdf.cell(12, 5, '', 1, 1)

    # Total final
    pdf.set_font("Arial", 'B', 10)
    pdf.cell(147, 7, 'TOTAL FINAL:', 1)
    pdf.cell(20, 7, f'{total_general:.2f}', 1, 1, 'R')

    pdf_output = pdf.output(dest='S').encode('latin-1')
    return BytesIO(pdf_output)


def generar_pdf_control_pagos_prestamos(p1, p2, p3, p4, p5, titulo, subtitulo, cod='REP_CONTROL_PAGOS_PRESTAMOS', usuario=''):
    import datetime

    buffer = BytesIO()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_left_margin(8)
    pdf.set_right_margin(8)

    # Encabezado superior con detalles
    pdf.set_font("Arial", '', 9)
    empresa = "E.T.Las Flores"
    fecha_hora = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cabecera_izq = f"{empresa} :: [{cod}] - [{usuario}] -"
    cabecera_der = f"{fecha_hora} - Pag. # 1"

    # Primera línea de cabecera
    pdf.cell(100, 5, cabecera_izq, 0, 0, 'L')
    pdf.cell(0, 5, cabecera_der, 0, 1, 'R')

    # Título del reporte
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 6, titulo, 0, 1, 'C')

    # Subtítulo
    pdf.set_font("Arial", '', 9)
    pdf.cell(0, 4, subtitulo, 0, 1, 'C')
    pdf.ln(2)

    # Encabezados de columna
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(9, 5, 'Id', 1)
    pdf.cell(12, 5, 'Padron', 1)
    pdf.cell(69, 5, 'Nombre', 1)
    pdf.cell(15, 5, 'Tipo', 1)
    pdf.cell(12, 5, 'Fch.Sol', 1)
    pdf.cell(15, 5, 'Aprobado', 1, 0, 'R')
    pdf.cell(15, 5, 'Pagado', 1, 0, 'R')
    pdf.cell(15, 5, 'Deuda', 1, 0, 'R')
    pdf.cell(16, 5, 'Estado', 1)
    pdf.cell(20, 5, 'Actualizado', 1, 1)

    # Obtener datos
    connection = get_db_connection()
    if not connection:
        return None

    cursor = connection.cursor(dictionary=True)
    query = sqlconstants.REP_CONTROL_PAGOS_PRESTAMOS
    query = query.replace("$p1$", p1)
    query = query.replace("$p2$", p2)
    query = query.replace("$p3$", p3)
    query = query.replace("$p4$", p4)
    query = query.replace("$p5$", p5)
    cursor.execute(query)
    datos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Procesar datos
    pdf.set_font("Arial", '', 7)
    total_general_aprobado = 0
    total_general_pagado = 0
    total_general_deuda = 0
    num_linea = 0
    num_pagina = 1

    for dato in datos:
        num_linea += 1

        # Nueva página si es necesario
        if num_linea >= 35:
            pdf.add_page()
            pdf.set_left_margin(8)
            pdf.set_right_margin(8)
            num_pagina += 1

            # Encabezado superior (nueva página)
            pdf.set_font("Arial", '', 9)
            cabecera_izq = f"{empresa} :: [{cod}] - [{usuario}] -"
            cabecera_der = f"{fecha_hora} - Pag. # {num_pagina}"
            pdf.cell(100, 5, cabecera_izq, 0, 0, 'L')
            pdf.cell(0, 5, cabecera_der, 0, 1, 'R')

            # Título del reporte
            pdf.set_font("Arial", 'B', 12)
            pdf.cell(0, 6, titulo, 0, 1, 'C')

            # Subtítulo
            pdf.set_font("Arial", '', 9)
            pdf.cell(0, 4, subtitulo, 0, 1, 'C')
            pdf.ln(2)

            # Encabezados de columna (nueva página)
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(9, 5, 'Id', 1)
            pdf.cell(12, 5, 'Padron', 1)
            pdf.cell(69, 5, 'Nombre', 1)
            pdf.cell(15, 5, 'Tipo', 1)
            pdf.cell(12, 5, 'Fch.Sol', 1)
            pdf.cell(15, 5, 'Aprobado', 1, 0, 'R')
            pdf.cell(15, 5, 'Pagado', 1, 0, 'R')
            pdf.cell(15, 5, 'Deuda', 1, 0, 'R')
            pdf.cell(16, 5, 'Estado', 1)
            pdf.cell(20, 5, 'Actualizado', 1, 1)

            pdf.set_font("Arial", '', 7)
            num_linea = 0

        # Mostrar fila
        nombre = str(dato['nombre'])[:60] if dato['nombre'] else '-'
        tipo = str(dato['tipo_prestamo'])[:12] if dato['tipo_prestamo'] else '-'
        estado = str(dato['estado'])[:10] if dato['estado'] else '-'
        aprobado = float(dato['aprobado']) if dato['aprobado'] else 0
        pagado = float(dato['pagado']) if dato['pagado'] else 0
        deuda = float(dato['deuda']) if dato['deuda'] else 0

        pdf.cell(9, 4, str(dato['prestamo']), 1)
        pdf.cell(12, 4, str(dato['padron']), 1)
        pdf.cell(69, 4, nombre, 1)
        pdf.cell(15, 4, tipo, 1)
        pdf.cell(12, 4, str(dato['fecha_solicitud']), 1)
        pdf.cell(15, 4, f"{aprobado:.2f}", 1, 0, 'R')
        pdf.cell(15, 4, f"{pagado:.2f}", 1, 0, 'R')
        pdf.cell(15, 4, f"{deuda:.2f}", 1, 0, 'R')
        pdf.cell(16, 4, estado, 1)
        pdf.cell(20, 4, str(dato['actualizado']), 1, 1)

        total_general_aprobado += aprobado
        total_general_pagado += pagado
        total_general_deuda += deuda

    # Total final
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(117, 5, 'TOTALES:', 1)
    pdf.cell(15, 5, f'{total_general_aprobado:.2f}', 1, 0, 'R')
    pdf.cell(15, 5, f'{total_general_pagado:.2f}', 1, 0, 'R')
    pdf.cell(15, 5, f'{total_general_deuda:.2f}', 1, 0, 'R')
    pdf.cell(36, 5, '', 1, 1)

    pdf_output = pdf.output(dest='S').encode('latin-1')
    return BytesIO(pdf_output)


def generar_pdf_reporte(cod, titulo, subtitulo, p1, p2, p3, p4, p5, p6, p7="", p8="todos", p9="0", serie="1", tipo_fecha="fecha"):
    print(f"DEBUG: generar_pdf_reporte START - cod={cod}, serie={serie}")
    buffer = BytesIO()
    pdf = FPDF()
    pdf.add_page()

    if cod == "REP_VENTAS_COMB":
        print(f"DEBUG: Entrando a generar_pdf_ventas_comb")
        return generar_pdf_ventas_comb(pdf, p1, p2, p3, p4, p5, titulo, subtitulo)
    elif cod == "REP_SALDOS_COMB":
        print(f"DEBUG: Entrando a generar_pdf_saldos_comb")
        return generar_pdf_saldos_comb(pdf, titulo, subtitulo)
    elif cod == "REP_INGRESOS_ENTRE_FECHAS":
        print(f"DEBUG: Entrando a generar_pdf_ingresos_entre_fechas")
        usuario = session.get('user_username', 'desconocido')
        return generar_pdf_ingresos_entre_fechas(p1, p2, p3, p4, p5, p6, titulo, subtitulo, cod, usuario)
    elif cod == "REP_SALIDAS_ENTRE_FECHAS":
        print(f"DEBUG: Entrando a generar_pdf_salidas_entre_fechas")
        usuario = session.get('user_username', 'desconocido')
        return generar_pdf_salidas_entre_fechas(p1, p2, p3, p4, p5, p6, p7, p8, p9, titulo, subtitulo, cod, usuario)
    elif cod == "REP_CONTROL_PAGOS_PRESTAMOS":
        print(f"DEBUG: Entrando a generar_pdf_control_pagos_prestamos")
        usuario = session.get('user_username', 'desconocido')
        return generar_pdf_control_pagos_prestamos(p1, p2, p3, p4, p5, titulo, subtitulo, cod, usuario)

    # Configurar margen izquierdo
    if cod in ('REP_FLEX_PAD', 'REP_FLEX_APO'):
        pdf.set_left_margin(13.5)
    else:
        pdf.set_left_margin(3.5)
    print('Comenzando Reporte.. CABECERA')
    generar_pdf_cabecera(pdf, cod, titulo, subtitulo, 0, p1, p2, p3, p4, p5, p6, serie)
    print('Procesando Reporte..')
    query = sqlconstants.REP1APORTES
    if (cod=="REP2APORTES"):
        query = sqlconstants.REP2APORTES
    elif (cod=="REP-PCGE"):
        query = sqlconstants.REP0PCGE
    elif (cod=="REP_FLEX_PAD"):
        query = sqlconstants.REP_FLEX_RECIBOS_PADRON
    elif (cod=="REP_FLEX_APO"):
        query = sqlconstants.REP_FLEX_RECIBOS_APORTES

    # Convertir serie a formato SQL IN()
    serie_map = {'1': "'1'", '2': "'2'", '3-5': "'3','4','5'", '5': "'5'", '6': "'6'"}
    serie_sql = serie_map.get(serie, "'1'")

    print(f"DEBUG: cod={cod}, query type={type(query)}")
    connection = get_db_connection()
    if connection:
        print(f"DEBUG: Conexión exitosa")
        cursor = connection.cursor(dictionary=True)
        query = query.replace("$p1$", p1)
        query = query.replace("$p2$", p2)
        query = query.replace("$p3$", p3)
        query = query.replace("$p4$", p4)
        query = query.replace("$p5$", p5)
        query = query.replace("$p6$", p6)
        query = query.replace("$serie$", serie_sql)
        query = query.replace("$tipo_fecha$", tipo_fecha)
        print(f"DEBUG: Query después de reemplazos (primeras 200 chars): {query[:200]}")
        print(f"DEBUG: Ejecutando query...")
        cursor.execute(query)
        datos = cursor.fetchall()
        print(f"DEBUG: datos type={type(datos)}, datos is None={datos is None}, len(datos) si no es None={len(datos) if datos is not None else 'N/A'}")
        cursor.close()
        connection.close()
    else:
        return jsonify({'error': 'Error de conexión'}), 500

    if datos is None:
        print(f"DEBUG: datos es None, asignando lista vacía")
        datos = []
    else:
        print(f"DEBUG: datos es valido, {len(datos)} registros")

    pdf.set_font("Arial", '', 8)
    to1 = 0
    rgt = 0
    lin = 0
    for dato in datos:
        lin += 1
        rgt += 1
        if cod in ('REP1APORTES', 'REP_FLEX_PAD'):
            pdf.cell(18, 5, str(dato["d1"]) if dato["d1"] else "-", 1)
            pdf.cell(18, 5, str(dato["d2"]) if dato["d2"] else "-", 1)
            pdf.cell(18, 5, str(dato["d3"]) if dato["d3"] else "-", 1)
            pdf.cell(18, 5, str(dato["d4"]) if dato["d4"] else "-", 1)
            d6 = dato["d6"] if dato["d6"] else "-"
            pdf.cell(60, 5, str(d6)[:33], 1)
            d7 = str(dato["d7"]) if dato["d7"] else "-"
            pdf.cell(20, 5, d7, 1, 0, 'R')
            pdf.cell(8, 5, str(dato["d8"]) if dato["d8"] else "-", 1)
            pdf.cell(18, 5, str(dato["d9"]) if dato["d9"] else "-", 1)
            pdf.cell(15, 5, str(dato["d10"]) if dato["d10"] else "-", 1)
            to1 += float(dato["d7"]) if dato["d7"] else 0
        elif(cod in ('REP2APORTES', 'REP_FLEX_APO')):
            pdf.cell(18, 5, str(dato["d1"]) if dato["d1"] else "-", 1)
            pdf.cell(18, 5, str(dato["d2"]) if dato["d2"] else "-", 1)
            pdf.cell(18, 5, str(dato["d3"]) if dato["d3"] else "-", 1)
            d4 = dato["d4"] if dato["d4"] else "-"
            pdf.cell(60, 5, str(d4)[:33], 1)
            pdf.cell(18, 5, str(dato["d5"]) if dato["d5"] else "-", 1)
            pdf.cell(15, 5, str(dato["d6"]) if dato["d6"] else "-", 1)
            d7 = str(dato["d7"]) if dato["d7"] else "-"
            pdf.cell(20, 5, d7, 1, 0, 'R')
            pdf.cell(20, 5, str(dato["d8"]) if dato["d8"] else "-", 1)
            to1 += float(dato["d7"]) if dato["d7"] else 0
        elif(cod=="REP-PCGE"):
            pdf.cell(15, 5, str(dato["d1"]), 1)
            pdf.cell(20, 5, str(dato["d2"]), 1)
            pdf.cell(140, 5, str(dato["d3"]), 1)
            pdf.cell(10, 5, str(dato["d4"]), 1)
        else:
            pdf.cell(15, 5, str(lin), 1)
        pdf.ln()
        if lin==47:
            pdf.ln(6)
            lin = 0
            generar_pdf_cabecera(pdf, cod, titulo, subtitulo, 1, p1, p2, p3, p4, p5, p6, serie)
            pdf.set_font("Arial", '', 8)
    print('Finalizando Reporte..')
    pdf.ln(2)
    pdf.set_font("Arial", 'B', 12)
    total9 = f"TOTAL APORTADO:... {to1}"
    if(cod=="REP-PCGE"):
        total9 = ""
    pdf.cell(0, 10, f"#REGS:...{rgt} :: {total9}", 0, 1)
    pdf_output = pdf.output(dest='S').encode('latin-1')
    buffer.write(pdf_output)
    buffer.seek(0)
    return buffer


@reportes_bp.route('/generar_reporte_vtas_maquina', methods=['POST'])
def generar_reporte_vtas_maquina():
    try:
        titulo = request.form.get('titulo', 'Reporte')
        subtitulo = request.form.get('subtitulo', '')
        p1 = request.form.get('p1', '')
        p2 = request.form.get('p2', '')
        p3 = request.form.get('p3', '0')
        p5 = request.form.get('p5', '0')

        pdf_buffer = generar_pdf_ventas_comb_maquina(p1, p2, p3, p5, titulo, subtitulo)
        pdf_base64 = base64.b64encode(pdf_buffer.getvalue()).decode('utf-8')
        return render_template('mostrar_pdf.html', pdf_data=pdf_base64, cod='REP_VENTAS_COMB_MAQUINA')
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reportes_bp.route('/generar_reporte_vtas_urea', methods=['POST'])
def generar_reporte_vtas_urea():
    try:
        titulo = request.form.get('titulo', 'Reporte')
        subtitulo = request.form.get('subtitulo', '')
        p1 = request.form.get('p1', '')
        p2 = request.form.get('p2', '')
        p3 = request.form.get('p3', '0')
        p5 = request.form.get('p5', '0')

        pdf_buffer = generar_pdf_ventas_urea_maquina(p1, p2, p3, p5, titulo, subtitulo)
        pdf_base64 = base64.b64encode(pdf_buffer.getvalue()).decode('utf-8')
        return render_template('mostrar_pdf.html', pdf_data=pdf_base64, cod='REP_VENTAS_UREA_MAQUINA')
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reportes_bp.route('/generar_reporte', methods=['POST'])
def generar_reporte():
    try:
        cod = request.form.get('cod', 'Rep1')
        titulo = request.form.get('titulo', 'Reporte')
        subtitulo = request.form.get('subtitulo', '($p1$)')
        p1 = request.form.get('p1', '')
        p2 = request.form.get('p2', '')
        p3 = request.form.get('p3', '')
        p4 = request.form.get('p4', '')
        p5 = request.form.get('p5', '0')
        p6 = request.form.get('p6', '')
        p7 = request.form.get('p7', '')
        p8 = request.form.get('p8', 'todos')
        p9 = request.form.get('p9', '0')
        serie = request.form.get('serie', '1')
        tipo_fecha = request.form.get('tipo_fecha', 'fecha')

        # Validación para rol CAJA: asegurar que p5 es el usuario autenticado (solo en reportes que usan p5)
        if session.get('user_rol') == 'CAJA' and cod == 'REP_FLEX_PAD':
            current_user = session.get('user_username', '')
            if p5 != current_user:
                flash('Acceso denegado. No puede generar reportes de otros usuarios.', 'danger')
                return redirect(url_for('reportes.rep_recibos_padron'))

        print("p3:"+p3)
        print("p4:"+p4)
        print("p5:"+p5)
        print("serie:"+serie)
        print("tipo_fecha:"+tipo_fecha)

        print(f"DEBUG: Iniciando generación de PDF - cod={cod}, serie={serie}")
        pdf_buffer = generar_pdf_reporte(cod, titulo, subtitulo, p1, p2, p3, p4, p5, p6, p7, p8, p9, serie, tipo_fecha)
        print(f"DEBUG: PDF generado exitosamente, tamaño={pdf_buffer.getbuffer().nbytes if pdf_buffer else 0}")
        pdf_base64 = base64.b64encode(pdf_buffer.getvalue()).decode('utf-8')
        return render_template('mostrar_pdf.html', pdf_data=pdf_base64, cod=cod)
    except Exception as e:
        import traceback
        print(f"DEBUG ERROR: {str(e)}")
        print(f"DEBUG TRACEBACK:\n{traceback.format_exc()}")
        return jsonify({'error': str(e), 'traceback': traceback.format_exc()}), 500


@reportes_bp.route('/generar_reporte_plan_contable', methods=['POST', 'GET'])
def generar_reporte_plan_contable():
    try:
        cod = 'REP-PCGE'
        titulo = 'PLAN CONTABLE GENERAL'
        subtitulo = 'LISTADO DE CUENTA CONTABLES'
        pdf_buffer = generar_pdf_reporte(cod, titulo, subtitulo, p1='', p2='', p3='', p4='', p5='', p6='')
        pdf_base64 = base64.b64encode(pdf_buffer.getvalue()).decode('utf-8')
        return render_template('mostrar_pdf.html', pdf_data=pdf_base64, cod=cod)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


class ReciboTicket(FPDF):
    def __init__(self, fecha_impresion=None):
        super().__init__(orientation='P', unit='mm', format=(80, 140))
        self.set_auto_page_break(auto=True, margin=10)
        self.set_margins(5, 5, 5)
        self.width = 80
        self.max_chars = 30
        self.fecha_impresion = fecha_impresion or datetime.datetime.now()

    def header(self):
        self.set_font('Arial', 'B', 10)
        self.cell(0, 5, 'E.T.Las Flores', 0, 1, 'C')
        self.set_font('Arial', '', 8)
        self.cell(0, 4, 'RUC: 20172781005', 0, 1, 'C')
        self.ln(1)
        self.line(5, self.get_y(), self.width - 5, self.get_y())
        self.ln(1)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 7)
        self.cell(0, 4, 'Gracias por su pago', 0, 1, 'C')
        self.cell(0, 4, 'Documento válido como comprobante de pago', 0, 1, 'C')
        fecha_str = self.fecha_impresion.strftime("%d/%m/%Y %H:%M") if hasattr(self.fecha_impresion, 'strftime') else str(self.fecha_impresion)
        print(f"[ReciboTicket.footer] Usando fecha_impresion={self.fecha_impresion} -> {fecha_str}")
        self.cell(0, 4, f'Invertido al: {fecha_str}', 0, 1, 'C')

    def add_receipt_info(self, data):
        self.set_font('Arial', 'B', 10)
        self.cell(0, 6, data['titulo'], 0, 1, 'C')
        self.set_font('Arial', 'B', 9)
        dserie = "RP0"
        if (data['serie'] == '1'):
            dserie = "RI0"
        if (data['serie'] == '2'):
            dserie = "BE0"
        num9 = data['numero']
        print(num9)
        formatted_str = str(num9).zfill(5)
        self.cell(0, 4, '[ '+dserie+data['serie']+'-'+formatted_str+' ]', 0, 1, 'C')
        self.ln(1)
        self.set_font('Arial', 'B', 7)
        self.cell(20, 4, 'Padron/Socio:', 0, 0)
        self.set_font('Arial', 'B', 7)
        nombre = data['nombre_socio'] if data['nombre_socio'] else ""
        if len(nombre) > self.max_chars:
            nombre_line1 = nombre[:self.max_chars]
            self.cell(0, 4, nombre_line1, 0, 1)
        else:
            self.cell(0, 4, nombre, 0, 1)
        self.set_font('Arial', 'B', 7)
        self.cell(20, 4, 'Fec.Registro:', 0, 0)
        self.set_font('Arial', '', 7)
        self.cell(0, 4, data['fecha_recibo'], 0, 1)
        self.set_font('Arial', 'B', 7)
        self.cell(20, 4, 'Fec.de Giro:', 0, 0)
        self.set_font('Arial', '', 7)
        self.cell(0, 4, data['fecha_giro'], 0, 1)
        self.ln(1)
        self.line(5, self.get_y(), self.width - 5, self.get_y())
        self.ln(1)

    def add_items_table(self, items, data):
        self.set_font('Courier', 'B', 7)
        self.cell(20, 6, 'COD', 0, 0, 'L')
        self.cell(32, 6, 'DESCRIPCION', 0, 0, 'L')
        self.cell(18, 6, 'MONTO', 0, 1, 'R')
        self.line(5, self.get_y(), self.width - 5, self.get_y())
        self.ln(2)
        self.set_font('Courier', 'B', 8)
        total = 0
        for item in items:
            codigo = item['codigo']
            descripcion = item['descripcion'] if item['descripcion'] else ""
            monto = item['monto'] if item['monto'] else 0
            if float(monto) > 0:
                total += monto
                self.cell(20, 4, codigo, 0, 0, 'L')
                if len(descripcion) > 23:
                    desc_line1 = descripcion[:23]
                    self.cell(32, 4, desc_line1, 0, 0, 'L')
                else:
                    self.cell(32, 4, descripcion, 0, 0, 'L')
                self.cell(18, 4, f"S/. {monto:.2f}", 0, 1, 'R')
        self.ln(1)
        self.line(5, self.get_y(), self.width - 5, self.get_y())
        self.ln(1)
        self.set_font('Courier', 'B', 10)
        self.cell(40, 8, 'TOTAL PAGADO:______', 0, 0, 'R')
        self.cell(15, 8, f"S/. {total:.2f}", 0, 1, 'R')
        self.ln(6)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 5, '_________________________', 0, 1, 'C')
        self.cell(0, 5, 'Firma y Sello', 0, 1, 'C')
        return total


def generar_recibo(tipo_doc, serie, numero_doc, codigo_padron, nombre_socio, fecha_recibo, fecha_giro, items, nombre_archivo=None, fecha_impresion=None):
    print(f"[generar_recibo] Recibió fecha_impresion={fecha_impresion} (tipo: {type(fecha_impresion).__name__ if fecha_impresion else 'None'})")
    pdf = ReciboTicket(fecha_impresion=fecha_impresion)
    print(f"[generar_recibo] ReciboTicket.fecha_impresion={pdf.fecha_impresion} (tipo: {type(pdf.fecha_impresion).__name__})")
    pdf.add_page()
    igv = 'N'
    datos = {
        'serie': serie,
        'titulo': tipo_doc,
        'numero': numero_doc,
        'codigo_padron': codigo_padron,
        'nombre_socio': nombre_socio,
        'fecha_recibo': fecha_recibo,
        'fecha_giro': fecha_giro,
        'igv': igv
    }
    pdf.add_receipt_info(datos)
    total = pdf.add_items_table(items, datos)
    if nombre_archivo is None:
        nombre_archivo = f"recibos_/recibo_{serie}_{codigo_padron}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    pdf.output(nombre_archivo)
    print(f"Recibo generado: {nombre_archivo}")
    print(f"Total del recibo: S/. {total:.2f}")
    return nombre_archivo


@reportes_bp.route('/prestamos/pdf/<int:prestamo_id>')
def generar_pdf_prestamo(prestamo_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(sqlconstants.SEL_PRESTAMOS_PDF, (prestamo_id,))
    prestamo = cursor.fetchone()
    conn.close()
    if not prestamo:
        return "Préstamo no encontrado", 404
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                           rightMargin=72, leftMargin=72,
                           topMargin=32, bottomMargin=18)
    Story = []
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Center', alignment=TA_CENTER, fontSize=14, spaceAfter=10))
    styles.add(ParagraphStyle(name='Right', alignment=TA_RIGHT, fontSize=10))
    styles.add(ParagraphStyle(name='Left', alignment=TA_LEFT, fontSize=12, spaceAfter=10))
    fecha_actual = datetime.datetime.now().strftime("%d de %B de %Y")
    Story.append(Paragraph(f"<b>E.T. LAS FLORES</b>", styles['Title']))
    Story.append(Spacer(1, 0.1*inch))
    Story.append(Paragraph(f"<i>Fecha de emisión: {fecha_actual}</i>", styles['Right']))
    Story.append(Spacer(1, 0.1*inch))
    Story.append(Paragraph(f"<b>CARTA DE SOLICITUD DE PRÉSTAMO #{prestamo['id']}.</b>", styles['Center']))
    Story.append(Spacer(1, 0.3*inch))
    Story.append(Paragraph(f"<b>Señores</b>", styles['Left']))
    Story.append(Paragraph("Comité de Préstamos", styles['Left']))
    Story.append(Paragraph("Presente.", styles['Left']))
    Story.append(Spacer(1, 0.2*inch))
    Story.append(Paragraph(f"Yo, <b>{prestamo['socio_nombre']}</b>, con DNI _{prestamo['dni']}_, ", styles['Left']))
    Story.append(Paragraph(f"por medio de la presente solicito a ustedes un préstamo por la suma de ", styles['Left']))
    Story.append(Paragraph(f"<b>S/. {prestamo['monto_solicitado']:,.2f}</b>, el cual será destinado para <b>{prestamo['descripcion'] or 'No especificado'}</b>.", styles['Left']))
    Story.append(Spacer(1, 0.2*inch))

    data = [
        ['Detalle de la Solicitud', ''],
        ['Tipo de Préstamo:', prestamo['tipo_nombre']],
        ['Número de Padrón:', prestamo['padron']],
        ['Placa de Padrón:', prestamo['placa']],
        ['Monto Solicitado:', f"S/. {prestamo['monto_solicitado']:,.2f}"],
        ['Tasa de Interés:', f"{prestamo['tasa_interes']}%"],
        ['Cuota Diaria:', f"S/. {prestamo['cuota']:,.2f}"],
        ['Garantía:', 'Con garantía de aportes' if prestamo['garantia_aporte'] else 'Sin garantía específica'],
        ['Fecha de solicitud:', prestamo['fecha_solicitud'].strftime('%d/%m/%Y')],
        ['Estado de solicitud:', prestamo['estado'].upper()],
    ]

    tabla = Table(data, colWidths=[2*inch, 3*inch])
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    Story.append(tabla)
    Story.append(Spacer(1, 0.3*inch))

    if prestamo['garantia_aporte']:
        Story.append(Paragraph("<b>DECLARACIÓN DE GARANTÍA</b>", styles['Left']))
        Story.append(Paragraph("Declaro que este préstamo está garantizado con mis aportes, ", styles['Left']))
        Story.append(Spacer(1, 0.2*inch))

    Story.append(Paragraph("<b>COMPROMISO DE PAGO</b>", styles['Left']))
    Story.append(Paragraph("Me comprometo a cancelar el monto adeudado más los intereses ", styles['Left']))
    Story.append(Paragraph("generados en los plazos y condiciones establecidos por la institución.", styles['Left']))
    Story.append(Spacer(1, 0.5*inch))

    data_firmas = [
        ['_________________________', '_________________________'],
        [prestamo['socio_nombre'], 'Comité de Préstamos'],
        ['Solicitante', 'Autorizado por']
    ]

    tabla_firmas = Table(data_firmas, colWidths=[3*inch, 3*inch])
    tabla_firmas.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 1), (-1, 1), 5),
    ]))
    Story.append(tabla_firmas)

    doc.build(Story)

    pdf = buffer.getvalue()
    buffer.close()

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'inline; filename=solicitud_prestamo_{prestamo_id}.pdf'

    return response


@reportes_bp.route('/salidas/pdf/<int:salida_id>')
@login_required
def generar_pdf_salida(salida_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(sqlconstants.SELECT_1_SALIDA, (salida_id,))
    salida = cursor.fetchone()
    descripcion_tipo = ''
    if salida:
        cursor.execute(sqlconstants.SEL_DESCRIPCION_TIPO_SALIDA, (salida['tipo_salida'],))
        tipo = cursor.fetchone()
        descripcion_tipo = tipo['descripcion'] if tipo else salida['tipo_salida']
    cursor.close()
    conn.close()
    if not salida:
        return "Salida no encontrada", 404

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                           rightMargin=72, leftMargin=72,
                           topMargin=32, bottomMargin=18)
    Story = []
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Center', alignment=TA_CENTER, fontSize=14, spaceAfter=10))
    styles.add(ParagraphStyle(name='Right', alignment=TA_RIGHT, fontSize=10))
    styles.add(ParagraphStyle(name='Left', alignment=TA_LEFT, fontSize=12, spaceAfter=10))

    fecha_actual = datetime.datetime.now().strftime("%d de %B de %Y")
    beneficiario = escape(str(salida['beneficiario_nombre'] or ''))
    glosa = escape(str(salida['observaciones'] or 'No especificado'))
    monto = float(salida['monto'] or 0)
    fecha_salida = salida['fecha_solicitud'].strftime('%d/%m/%Y') if salida['fecha_solicitud'] else ''

    Story.append(Paragraph("<b>E.T. LAS FLORES</b>", styles['Title']))
    Story.append(Spacer(1, 0.1*inch))
    Story.append(Paragraph(f"<i>Fecha de emisión: {fecha_actual}</i>", styles['Right']))
    Story.append(Spacer(1, 0.1*inch))
    Story.append(Paragraph(f"<b>CONSTANCIA DE RECEPCIÓN DE SALIDA #{salida['id']}.</b>", styles['Center']))
    Story.append(Spacer(1, 0.3*inch))
    Story.append(Paragraph("<b>Señores</b>", styles['Left']))
    Story.append(Paragraph("Dpto. de Administración", styles['Left']))
    Story.append(Paragraph("Presente.", styles['Left']))
    Story.append(Spacer(1, 0.2*inch))
    Story.append(Paragraph(f"Yo, <b>{beneficiario}</b>, declaro haber recibido ", styles['Left']))
    Story.append(Paragraph(f"la suma de <b>S/. {monto:,.2f}</b>, por concepto de <b>{glosa}</b>.", styles['Left']))
    Story.append(Spacer(1, 0.2*inch))

    data = [
        ['Detalle de la Salida', ''],
        ['N° Documento:', str(salida['id'])],
        ['Fecha:', fecha_salida],
        ['Tipo de Salida:', escape(str(descripcion_tipo or ''))],
        ['Beneficiario:', beneficiario],
        ['Monto:', f"S/. {monto:,.2f}"],
        ['Estado:', str(salida['estado'] or '').upper()],
    ]

    tabla = Table(data, colWidths=[2*inch, 3*inch])
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    Story.append(tabla)
    Story.append(Spacer(1, 0.3*inch))

    Story.append(Paragraph("<b>DECLARACIÓN</b>", styles['Left']))
    Story.append(Paragraph("Declaro haber recibido conforme la suma indicada en el presente documento.", styles['Left']))
    Story.append(Spacer(1, 0.5*inch))

    data_firmas = [
        ['_________________________', '_________________________'],
        [beneficiario, escape(str(salida['cajero'] or ''))],
        ['Beneficiario', 'Entregado por'],
        ['DNI: ______________', ''],
    ]
    tabla_firmas = Table(data_firmas, colWidths=[3*inch, 3*inch])
    tabla_firmas.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 1), (-1, 1), 5),
    ]))
    Story.append(tabla_firmas)

    doc.build(Story)

    response = make_response(buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'inline; filename=formato_salida_{salida_id}.pdf'
    return response


@reportes_bp.route('/retiros/pdf/<int:retiro_id>')
def generar_pdf_retiro(retiro_id):
    conn = get_db_connection()
    with conn.cursor(dictionary=True) as cursor:
        cursor.execute(sqlconstants.SEL_RETIROS_PDF, (retiro_id,))
        retiro = cursor.fetchone()
    conn.close()
    if not retiro:
        return "Retiro no encontrado", 404
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                           rightMargin=72, leftMargin=72,
                           topMargin=72, bottomMargin=18)
    Story = []
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Center', alignment=TA_CENTER, fontSize=14, spaceAfter=20))
    styles.add(ParagraphStyle(name='Right', alignment=TA_RIGHT, fontSize=10))
    styles.add(ParagraphStyle(name='Left', alignment=TA_LEFT, fontSize=12, spaceAfter=12))

    fecha_actual = datetime.datetime.now().strftime("%d de %B de %Y")
    Story.append(Paragraph(f"<b>E.T. LAS FLORES</b>", styles['Title']))
    Story.append(Spacer(1, 0.2*inch))
    Story.append(Paragraph(f"<i>Fecha de emisión: {fecha_actual}</i>", styles['Right']))
    Story.append(Spacer(1, 0.3*inch))

    Story.append(Paragraph(f"<b>CARTA DE SOLICITUD DE RETIRO DE APORTES #00{retiro['id']}</b>", styles['Center']))
    Story.append(Spacer(1, 0.3*inch))

    Story.append(Paragraph(f"<b>Señores</b>", styles['Left']))
    Story.append(Paragraph("Dpto. de Administracion.", styles['Left']))
    Story.append(Paragraph("Presente.-", styles['Left']))
    Story.append(Spacer(1, 0.2*inch))

    Story.append(Paragraph(f"Yo, <b>{retiro['nombre_socio']}</b>, por medio de la presente solicito ", styles['Left']))
    Story.append(Paragraph(f"el retiro de la suma de <b>S/ {retiro['monto_retirado']:,.2f}</b> de mis aportes del tipo : <b>{retiro['tipo_aporte']}</b>,", styles['Left']))
    Story.append(Paragraph(f"correspondientes al padrón placa número <b>{retiro['placa']}</b>.", styles['Left']))
    Story.append(Spacer(1, 0.2*inch))

    data = [
        ['Detalle del Retiro', ''],
        ['Número de Padrón:', retiro['padron']],
        ['Monto a Retirar:', f"S/ {retiro['monto_retirado']:,.2f}"],
        ['Saldo cuando se solicito:', f"S/ {retiro['saldo_final_dia']:,.2f}"],
        ['Tipo de Aporte:', retiro['tipo_aporte']],
        ['Motivo:', retiro['descripcion'] or 'No especificado'],
        ['Fecha de Retiro:', retiro['fecha_retiro'].strftime('%d/%m/%Y')],
    ]

    tabla = Table(data, colWidths=[2*inch, 3*inch])
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.aliceblue),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    Story.append(tabla)
    Story.append(Spacer(1, 0.3*inch))

    Story.append(Paragraph("<b>AUTORIZACIÓN</b>", styles['Left']))
    Story.append(Paragraph("Autorizo al sistema a realizar el débito correspondiente de mis aportes ", styles['Left']))
    Story.append(Paragraph("por el monto indicado en esta solicitud.", styles['Left']))
    Story.append(Spacer(1, 0.5*inch))

    data_firmas = [
        ['_________________________', '_________________________'],
        [retiro['nombre_socio'], 'Departamento de Administracion'],
        ['Solicitante', 'Autorizado por']
    ]

    tabla_firmas = Table(data_firmas, colWidths=[3*inch, 3*inch])
    tabla_firmas.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 1), (-1, 1), 5),
    ]))
    Story.append(tabla_firmas)

    doc.build(Story)

    pdf = buffer.getvalue()
    buffer.close()

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'inline; filename=solicitud_retiro_{retiro_id}.pdf'

    return response


@reportes_bp.route('/rep_saldos_retiros')
@login_required
def rep_saldos_retiros():
    """Formulario para reporte de saldos por retiros."""
    if session.get('user_rol') not in ('ADMIN', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    conn = get_db_connection()
    aportes = []
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sqlconstants.DROPLIST_APORTES_RETIRADOS)
        aportes = cursor.fetchall()
        cursor.close()
        conn.close()

    return render_template('rep_saldos_retiros.html', aportes=aportes)


@reportes_bp.route('/generar_rep_saldos_retiros', methods=['POST'])
@login_required
def generar_rep_saldos_retiros():
    """Genera el reporte de saldos por retiros en PDF."""
    if session.get('user_rol') not in ('ADMIN', 'CAJA'):
        return jsonify({'error': 'Acceso denegado'}), 403

    padron = int(request.form.get('padron', '0'))
    aporte = request.form.get('aporte', '')

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500

    cursor = conn.cursor(dictionary=True)

    # Obtener recibos
    query_recibos = """
    SELECT
      p.id as padron,
      p.placa,
      s.nombre as socio,
      t.codigo,
      t.descripcion as aporte_desc,
      r.fecha as fecha_movimiento,
      rd.monto as monto_recibo,
      0 as monto_retiro
    FROM a_padrones p
    JOIN a_socios s ON p.socio = s.id
    JOIN a_tipos t ON t.tipo = 'APORTE' AND t.atributo4 = 'S'
    LEFT JOIN a_recibos r ON r.padron = p.id AND r.active = 'S'
    LEFT JOIN a_recibos_detalle rd ON rd.recibo = r.id AND rd.aporte = t.codigo
    WHERE p.active = 'S'
      AND COALESCE(rd.monto, 0) > 0
      AND (IF(%s = 0, TRUE, p.id = %s))
      AND (IF(%s = '', TRUE, t.codigo = %s))
    """

    # Obtener retiros
    query_retiros = """
    SELECT
      p.id as padron,
      p.placa,
      s.nombre as socio,
      rt.tipo_aporte as codigo,
      t.descripcion as aporte_desc,
      rt.fecha_retiro as fecha_movimiento,
      0 as monto_recibo,
      rt.monto_retirado as monto_retiro
    FROM a_retiros rt
    JOIN a_padrones p ON rt.padron = p.id
    JOIN a_socios s ON p.socio = s.id
    JOIN a_tipos t ON t.codigo = rt.tipo_aporte AND t.tipo = 'APORTE'
    WHERE p.active = 'S' AND rt.estado = 'aprobado'
      AND (IF(%s = 0, TRUE, p.id = %s))
      AND (IF(%s = '', TRUE, rt.tipo_aporte = %s))
    """

    params = (padron, padron, aporte, aporte)

    print(f"[REP_SALDOS_RETIROS] Ejecutando query_recibos con params: {params}")
    cursor.execute(query_recibos, params)
    recibos = cursor.fetchall()
    print(f"[REP_SALDOS_RETIROS] Recibos obtenidos: {len(recibos)}")

    print(f"[REP_SALDOS_RETIROS] Ejecutando query_retiros con params: {params}")
    cursor.execute(query_retiros, params)
    retiros = cursor.fetchall()
    print(f"[REP_SALDOS_RETIROS] Retiros obtenidos: {len(retiros)}")

    # Combinar datos
    datos = recibos + retiros
    datos.sort(key=lambda x: (x['padron'], x['codigo'], str(x['fecha_movimiento']) if x['fecha_movimiento'] else ''))

    cursor.close()
    conn.close()

    if not datos:
        return jsonify({'error': 'No hay datos para el reporte'}), 404

    # Generar PDF con encabezado personalizado
    buffer = BytesIO()
    from reportlab.platypus import PageTemplate, Frame, PageBreak

    usuario = session.get('user_username')
    fecha_hora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def header_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        # Encabezado izquierdo
        canvas.drawString(30, A4[1] - 20, f"E.T.Las Flores :: [REP_SALDOS_RETIROS] - [{usuario}] -")
        # Encabezado derecho
        canvas.drawRightString(A4[0] - 30, A4[1] - 20, f"{fecha_hora} - Pag. # {doc.page}")
        # Línea separadora
        canvas.setLineWidth(0.5)
        canvas.line(30, A4[1] - 25, A4[0] - 30, A4[1] - 25)
        canvas.restoreState()

    doc = SimpleDocTemplate(buffer, pagesize=A4,
                           rightMargin=30, leftMargin=30,
                           topMargin=45, bottomMargin=30)
    doc.build_page_templates = []

    Story = []
    styles = getSampleStyleSheet()

    # Encabezado
    styles.add(ParagraphStyle(name='CompanyName', alignment=TA_CENTER, fontSize=11, spaceAfter=2, textColor=colors.black))
    styles.add(ParagraphStyle(name='ReportTitle', alignment=TA_CENTER, fontSize=12, spaceAfter=4, textColor=colors.HexColor('#1f4788'), leading=14))
    styles.add(ParagraphStyle(name='Subtitle', alignment=TA_CENTER, fontSize=8, spaceAfter=6, textColor=colors.black))

    Story.append(Paragraph("<b>E.T. LAS FLORES</b>", styles['CompanyName']))
    Story.append(Paragraph("<b>REPORTE DE SALDOS POR RETIROS</b>", styles['ReportTitle']))

    # Subtítulo con filtros
    filtros_text = f"::Aporte: {aporte if aporte else 'Todos'} - Padrón: {padron if padron else 'Todos'} - Usuario: {session.get('user_username')}"
    Story.append(Paragraph(filtros_text, styles['Subtitle']))
    Story.append(Spacer(1, 0.1*inch))

    # Agrupar datos por padron y aporte
    saldos_por_padron = {}
    for row in datos:
        key = (row['padron'], row['codigo'])
        if key not in saldos_por_padron:
            saldos_por_padron[key] = {
                'padron': row['padron'],
                'placa': row['placa'],
                'socio': row['socio'],
                'codigo': row['codigo'],
                'aporte_desc': row['aporte_desc'],
                'movimientos': [],
                'total_recibos': 0,
                'total_retiros': 0
            }

        saldos_por_padron[key]['movimientos'].append(row)
        saldos_por_padron[key]['total_recibos'] += row['monto_recibo']
        saldos_por_padron[key]['total_retiros'] += row['monto_retiro']

    # Crear tabla con PageBreak cada 45 filas (datos, sin contar encabezado ni subtotal)
    from reportlab.platypus import PageBreak

    MAX_ROWS_PER_PAGE = 45
    prev_pad = None
    prev_placa = None
    prev_socio = None
    prev_aporte = None
    data = [['Pad', 'Placa', 'Socio', 'Aporte', 'Fecha', '+Recibo', '-Retiro', 'Saldo']]
    data_row_count = 0  # Contar solo filas de datos (sin encabezado ni subtotal)

    for key in sorted(saldos_por_padron.keys()):
        grupo = saldos_por_padron[key]
        saldo_acum = 0

        for mov in sorted(grupo['movimientos'], key=lambda x: str(x['fecha_movimiento']) if x['fecha_movimiento'] else ''):
            # Verificar si la tabla excedería el límite (len(data)-1 = filas de datos sin encabezado)
            if len(data) - 1 >= MAX_ROWS_PER_PAGE and len(data) > 1:
                print(f"[PageBreak] Tabla tiene {len(data)-1} filas de datos. Haciendo PageBreak")
                # Crear tabla y PageBreak
                tabla = Table(data, colWidths=[0.5*inch, 0.65*inch, 1.8*inch, 0.8*inch, 0.85*inch, 0.85*inch, 0.85*inch, 0.85*inch])
                tabla.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c3e50')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('ALIGN', (5, 0), (-1, -1), 'RIGHT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f7f1')),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                    ('FONTSIZE', (0, 1), (-1, -1), 7.5),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f7f1')]),
                ]))
                Story.append(tabla)
                Story.append(PageBreak())

                # Agregar encabezado en nueva página
                Story.append(Paragraph("<b>E.T. LAS FLORES</b>", styles['CompanyName']))
                Story.append(Paragraph("<b>REPORTE DE SALDOS POR RETIROS</b>", styles['ReportTitle']))
                Story.append(Paragraph(filtros_text, styles['Subtitle']))
                Story.append(Spacer(1, 0.1*inch))

                # Reiniciar tabla con encabezado
                data = [['Pad', 'Placa', 'Socio', 'Aporte', 'Fecha', '+Recibo', '-Retiro', 'Saldo']]
                # Resetear para mostrar datos en primera fila de nueva página
                prev_pad = None
                prev_placa = None
                prev_socio = None
                prev_aporte = None

            fecha = mov['fecha_movimiento'].strftime('%d/%m/%Y') if mov['fecha_movimiento'] else ''
            recibo = f"{mov['monto_recibo']:.2f}" if mov['monto_recibo'] > 0 else ""
            retiro = f"{mov['monto_retiro']:.2f}" if mov['monto_retiro'] > 0 else ""
            saldo_acum += mov['monto_recibo'] - mov['monto_retiro']
            saldo = f"{saldo_acum:.2f}"

            # Mostrar datos solo si cambian o es primera fila
            if prev_pad != str(grupo['padron']) or prev_placa != grupo['placa'][:6] or prev_socio != grupo['socio'][:20] or prev_aporte != grupo['codigo']:
                pad_cell = str(grupo['padron'])
                placa_cell = grupo['placa'][:6]
                socio_cell = grupo['socio'][:20]
                aporte_cell = grupo['codigo']
            else:
                pad_cell = ""
                placa_cell = ""
                socio_cell = ""
                aporte_cell = ""

            prev_pad = str(grupo['padron'])
            prev_placa = grupo['placa'][:6]
            prev_socio = grupo['socio'][:20]
            prev_aporte = grupo['codigo']

            data.append([
                pad_cell,
                placa_cell,
                socio_cell,
                aporte_cell,
                fecha,
                recibo,
                retiro,
                saldo
            ])

        # Fila de subtotal
        subtotal = grupo['total_recibos'] - grupo['total_retiros']
        data.append(['', '', '', 'SUBTOTAL', '',
                    f"{grupo['total_recibos']:.2f}",
                    f"{grupo['total_retiros']:.2f}",
                    f"{subtotal:.2f}"])

        # Resetear para siguiente grupo
        prev_pad = None
        prev_placa = None
        prev_socio = None
        prev_aporte = None

    # Agregar última tabla
    if len(data) > 1:
        tabla = Table(data, colWidths=[0.5*inch, 0.65*inch, 1.8*inch, 0.8*inch, 0.85*inch, 0.85*inch, 0.85*inch, 0.85*inch])
        tabla.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c3e50')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (5, 0), (-1, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f7f1')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 7.5),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f7f1')]),
        ]))
        Story.append(tabla)

    doc.build(Story, onFirstPage=header_footer, onLaterPages=header_footer)

    pdf = buffer.getvalue()
    buffer.close()

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'inline; filename=reporte_saldos_retiros.pdf'

    return response


@reportes_bp.route('/rep_envios_boveda')
@login_required
def rep_envios_boveda():
    """Formulario para reporte de envíos a bóveda."""
    if session.get('user_rol') not in ('ADMIN', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "0"

    conn = get_db_connection()
    usuarios = []
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT DISTINCT webuser FROM a_envios_dinero WHERE webuser IS NOT NULL ORDER BY webuser")
        usuarios = cursor.fetchall()
        cursor.close()
        conn.close()

    return render_template('rep_envios_boveda.html', p1=p1, p2=p2, p3=p3, usuarios=usuarios)


@reportes_bp.route('/generar_pdf_envios_boveda', methods=['POST'])
@login_required
def generar_pdf_envios_boveda():
    """Genera el reporte de envíos a bóveda en PDF con formato estándar."""
    if session.get('user_rol') not in ('ADMIN', 'CAJA'):
        return jsonify({'error': 'Acceso denegado'}), 403

    p1 = request.form.get('p1', datetime.datetime.now().strftime('%Y-%m-%d'))
    p2 = request.form.get('p2', datetime.datetime.now().strftime('%Y-%m-%d'))
    p3 = request.form.get('p3', '0')

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500

    cursor = conn.cursor(dictionary=True)

    # Construir query
    query = """
    SELECT
        e.id,
        e.fecha,
        e.numero_envio,
        e.webuser,
        e.venta_id,
        e.moneda_5_soles,
        e.moneda_2_soles,
        e.moneda_1_sol,
        e.moneda_0_50_cent,
        e.moneda_0_20_cent,
        e.moneda_0_10_cent,
        e.billete,
        (e.moneda_5_soles + e.moneda_2_soles + e.moneda_1_sol + e.moneda_0_50_cent +
         e.moneda_0_20_cent + e.moneda_0_10_cent + e.billete) as total,
        CASE WHEN e.venta_id = -1 THEN 'No aplica' ELSE COALESCE(v.nombre, 'N/A') END as turno
    FROM a_envios_dinero e
    LEFT JOIN a_ventas_comb v ON e.venta_id = v.id
    WHERE e.fecha BETWEEN %s AND %s
    """

    params = [p1, p2]

    if p3 != '0':
        query += " AND e.webuser = %s"
        params.append(p3)

    query += " ORDER BY e.fecha, e.numero_envio"

    cursor.execute(query, params)
    envios = cursor.fetchall()
    cursor.close()
    conn.close()

    # Generar PDF con FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_left_margin(8)
    pdf.set_right_margin(8)

    # Cabecera superior
    pdf.set_font("Arial", '', 9)
    usuario = session.get('user_username', 'Unknown')
    fecha_hora = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    pdf.cell(100, 5, f"E.T.Las Flores :: [REP_ENVIOS_BOVEDA] - [{usuario}] -", 0, 0, 'L')
    pdf.cell(0, 5, f"{fecha_hora} - Pag. # 1", 0, 1, 'R')

    # Título
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 6, "Reporte de Envios a Boveda", 0, 1, 'C')

    # Subtítulo
    usuario_label = "Todos" if p3 == '0' else p3
    pdf.set_font("Arial", '', 9)
    pdf.cell(0, 4, f"::Desde {p1} a {p2} - Usuario: {usuario_label}::", 0, 1, 'C')
    pdf.ln(2)

    # Encabezados de columna
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(17, 5, "Fecha", 1)
    pdf.cell(10, 5, "#Env", 1)
    pdf.cell(15, 5, "Usuario", 1)
    pdf.cell(15, 5, "Turno", 1)
    pdf.cell(13, 5, "Billete", 1, 0, 'R')
    pdf.cell(14, 5, "5 Soles", 1, 0, 'R')
    pdf.cell(14, 5, "2 Soles", 1, 0, 'R')
    pdf.cell(11, 5, "1 Sol", 1, 0, 'R')
    pdf.cell(14, 5, "0.5 cent", 1, 0, 'R')
    pdf.cell(14, 5, "0.2 cent", 1, 0, 'R')
    pdf.cell(14, 5, "0.1 cent", 1, 0, 'R')
    pdf.cell(15, 5, "Total", 1, 1, 'R')

    # Datos
    pdf.set_font("Arial", '', 7)
    total_general = 0
    total_billete_general = 0
    total_5soles_general = 0
    total_2soles_general = 0
    total_1sol_general = 0
    total_050cent_general = 0
    total_020cent_general = 0
    total_010cent_general = 0

    total_por_dia = {}
    totales_denominacion_dia = {}
    fecha_actual = None
    num_registros = 0

    for envio in envios:
        fecha_str = envio['fecha'].strftime('%d-%m-%Y') if envio['fecha'] else ''
        total_envio = envio['total'] or 0
        turno_str = '--' if envio['turno'] == 'No aplica' else (envio['turno'][:8] if envio['turno'] else '')

        if fecha_str != fecha_actual:
            if fecha_actual and fecha_actual in total_por_dia:
                pdf.set_font("Arial", 'B', 7)
                pdf.cell(17, 4, '', 1)
                pdf.cell(10, 4, '', 1)
                pdf.cell(15, 4, '', 1)
                pdf.cell(15, 4, f"SUBTOTAL {fecha_actual}", 1, 0, 'R')
                pdf.cell(13, 4, f"{totales_denominacion_dia[fecha_actual]['billete']:.2f}", 1, 0, 'R')
                pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['5soles']:.2f}", 1, 0, 'R')
                pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['2soles']:.2f}", 1, 0, 'R')
                pdf.cell(11, 4, f"{totales_denominacion_dia[fecha_actual]['1sol']:.2f}", 1, 0, 'R')
                pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['050cent']:.2f}", 1, 0, 'R')
                pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['020cent']:.2f}", 1, 0, 'R')
                pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['010cent']:.2f}", 1, 0, 'R')
                pdf.cell(15, 4, f"{total_por_dia[fecha_actual]:.2f}", 1, 1, 'R')
                pdf.set_font("Arial", '', 7)
            fecha_actual = fecha_str
            if fecha_str not in total_por_dia:
                total_por_dia[fecha_str] = 0
                totales_denominacion_dia[fecha_str] = {
                    'billete': 0, '5soles': 0, '2soles': 0, '1sol': 0,
                    '050cent': 0, '020cent': 0, '010cent': 0
                }

        billete = envio['billete'] or 0
        m5soles = envio['moneda_5_soles'] or 0
        m2soles = envio['moneda_2_soles'] or 0
        m1sol = envio['moneda_1_sol'] or 0
        m050cent = envio['moneda_0_50_cent'] or 0
        m020cent = envio['moneda_0_20_cent'] or 0
        m010cent = envio['moneda_0_10_cent'] or 0

        total_por_dia[fecha_str] += total_envio
        totales_denominacion_dia[fecha_str]['billete'] += billete
        totales_denominacion_dia[fecha_str]['5soles'] += m5soles
        totales_denominacion_dia[fecha_str]['2soles'] += m2soles
        totales_denominacion_dia[fecha_str]['1sol'] += m1sol
        totales_denominacion_dia[fecha_str]['050cent'] += m050cent
        totales_denominacion_dia[fecha_str]['020cent'] += m020cent
        totales_denominacion_dia[fecha_str]['010cent'] += m010cent

        total_general += total_envio
        total_billete_general += billete
        total_5soles_general += m5soles
        total_2soles_general += m2soles
        total_1sol_general += m1sol
        total_050cent_general += m050cent
        total_020cent_general += m020cent
        total_010cent_general += m010cent
        num_registros += 1

        pdf.cell(17, 4, fecha_str, 1)
        pdf.cell(10, 4, str(envio['numero_envio']), 1, 0, 'C')
        pdf.cell(15, 4, envio['webuser'] or '', 1)
        pdf.cell(15, 4, turno_str, 1)
        pdf.cell(13, 4, f"{billete:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{m5soles:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{m2soles:.2f}", 1, 0, 'R')
        pdf.cell(11, 4, f"{m1sol:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{m050cent:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{m020cent:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{m010cent:.2f}", 1, 0, 'R')
        pdf.cell(15, 4, f"{total_envio:.2f}", 1, 1, 'R')

    # Último subtotal
    if fecha_actual and fecha_actual in total_por_dia:
        pdf.set_font("Arial", 'B', 7)
        pdf.cell(17, 4, '', 1)
        pdf.cell(10, 4, '', 1)
        pdf.cell(15, 4, '', 1)
        pdf.cell(15, 4, f"SUBTOTAL {fecha_actual}", 1, 0, 'R')
        pdf.cell(13, 4, f"{totales_denominacion_dia[fecha_actual]['billete']:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['5soles']:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['2soles']:.2f}", 1, 0, 'R')
        pdf.cell(11, 4, f"{totales_denominacion_dia[fecha_actual]['1sol']:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['050cent']:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['020cent']:.2f}", 1, 0, 'R')
        pdf.cell(14, 4, f"{totales_denominacion_dia[fecha_actual]['010cent']:.2f}", 1, 0, 'R')
        pdf.cell(15, 4, f"{total_por_dia[fecha_actual]:.2f}", 1, 1, 'R')

    # Total general
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(17, 4, '', 1)
    pdf.cell(10, 4, '', 1)
    pdf.cell(15, 4, '', 1)
    pdf.cell(15, 4, "TOTAL GENERAL", 1, 0, 'R')
    pdf.cell(13, 4, f"{total_billete_general:.2f}", 1, 0, 'R')
    pdf.cell(14, 4, f"{total_5soles_general:.2f}", 1, 0, 'R')
    pdf.cell(14, 4, f"{total_2soles_general:.2f}", 1, 0, 'R')
    pdf.cell(11, 4, f"{total_1sol_general:.2f}", 1, 0, 'R')
    pdf.cell(14, 4, f"{total_050cent_general:.2f}", 1, 0, 'R')
    pdf.cell(14, 4, f"{total_020cent_general:.2f}", 1, 0, 'R')
    pdf.cell(14, 4, f"{total_010cent_general:.2f}", 1, 0, 'R')
    pdf.cell(15, 4, f"{total_general:.2f}", 1, 1, 'R')

    # Pie de página
    pdf.ln(2)
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(0, 4, f"#REGS:...{num_registros} :: TOTAL MONTO:... {total_general:.2f}", 0, 1)

    # Retornar PDF
    pdf_bytes = pdf.output(dest='S').encode('latin-1')

    response = make_response(pdf_bytes)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'inline; filename=reporte_envios_boveda.pdf'

    return response


def get_usuarios_caja_grifero():
    """Obtiene lista de usuarios con rol CAJA, GRIFERO o ADMIN (excluyendo selyn y matias)"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, username, fullname, roles FROM applicationuser WHERE roles IN ('CAJA', 'GRIFERO', 'ADMIN') AND status = 'ACTIVE' AND username NOT IN ('selyn', 'matias') ORDER BY fullname")
        usuarios = cursor.fetchall()
        cursor.close()
        conn.close()
        return usuarios
    except Exception as e:
        print(f"Error obteniendo usuarios: {e}")
        return []


@reportes_bp.route('/rep_control_envios_boveda')
@login_required
def rep_control_envios_boveda():
    """Formulario para reporte de control de envíos a bóveda."""
    if session.get('user_rol') not in ('ADMIN', 'CAJA'):
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    usuarios_caja_grifero = get_usuarios_caja_grifero()
    p1 = datetime.datetime.now().strftime('%Y-%m-%d')
    p2 = datetime.datetime.now().strftime('%Y-%m-%d')
    p3 = "todos"

    return render_template('rep_control_envios_boveda.html',
                         p1=p1, p2=p2, p3=p3,
                         usuarios_caja_grifero=usuarios_caja_grifero)


@reportes_bp.route('/generar_pdf_control_envios_boveda', methods=['POST'])
@login_required
def generar_pdf_control_envios_boveda():
    """Genera el PDF de control de envíos a bóveda."""
    p1 = request.form.get('p1', datetime.datetime.now().strftime('%Y-%m-%d'))
    p2 = request.form.get('p2', datetime.datetime.now().strftime('%Y-%m-%d'))
    p3 = request.form.get('p3', 'todos')

    # Obtener nombre del cajero si se filtra por uno
    cajero_nombre = 'Todos'
    if p3 != 'todos':
        usuarios = get_usuarios_caja_grifero()
        for u in usuarios:
            if u['username'].lower() == p3.lower():
                cajero_nombre = u['fullname']
                break

    buffer = BytesIO()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_left_margin(8)
    pdf.set_right_margin(8)

    # Encabezado
    pdf.set_font("Arial", '', 9)
    empresa = "E.T.Las Flores"
    fecha_hora = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    usuario = session.get('user_username', 'sistema')
    cabecera_izq = f"{empresa} :: [rep_control_envios_boveda] :: [{usuario}]"
    cabecera_der = f"{fecha_hora}"

    pdf.cell(120, 5, cabecera_izq, 0, 0, 'L')
    pdf.cell(0, 5, cabecera_der, 0, 1, 'R')

    # Título y subtítulo
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 6, 'Reporte de Control de Ingresos Salidas Cajero', 0, 1, 'C')

    pdf.set_font("Arial", '', 9)
    subtitulo = f"Desde: {p1} | Hasta: {p2} | Cajero: {cajero_nombre}"
    pdf.cell(0, 4, subtitulo, 0, 1, 'C')
    pdf.ln(2)

    # Encabezados de columna
    pdf.set_font("Arial", 'B', 8)
    pdf.cell(20, 5, 'Cajero', 1)
    pdf.cell(25, 5, 'Fecha', 1)
    pdf.cell(35, 5, 'Concepto', 1)
    pdf.cell(20, 5, 'Ingresos', 1, 0, 'R')
    pdf.cell(20, 5, 'Salidas', 1, 0, 'R')
    pdf.cell(20, 5, 'Saldo', 1, 1, 'R')

    # Obtener datos
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'No se pudo conectar a la base de datos'}), 500

    cursor = connection.cursor(dictionary=True)

    # Construir query dinámicamente con parámetros
    query = sqlconstants.REP_CONTROL_ING_SAL_CAJERO

    params = (p1, p2, p1, p2, p1, p2, p1, p2, p1, p2)
    cursor.execute(query, params)
    datos = cursor.fetchall()
    cursor.close()
    connection.close()

    # Procesar datos
    pdf.set_font("Arial", '', 8)
    cajero_actual = None
    fecha_actual = None
    total_salidas = 0
    total_ingresos = 0
    num_linea = 0

    # Filtrar por cajero si es necesario
    if p3 != 'todos':
        datos = [d for d in datos if d['cajero'].strip() == p3.upper().strip()]

    for idx, dato in enumerate(datos):
        # Si cambia el cajero o la fecha, mostrar corte
        cajero_limpio = str(dato['cajero']).strip() if dato['cajero'] else ''
        if cajero_actual and (cajero_limpio != cajero_actual or dato['fecha'] != fecha_actual):
            saldo = total_ingresos - total_salidas
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(80, 5, f"SALDO {cajero_actual} FECHA {fecha_actual}", 1, 0, 'R')
            pdf.cell(20, 5, f"{total_ingresos:.2f}", 1, 0, 'R')
            pdf.cell(20, 5, f"{total_salidas:.2f}", 1, 0, 'R')
            pdf.cell(20, 5, f"{saldo:.2f}", 1, 1, 'R')
            pdf.ln(1)
            total_salidas = 0
            total_ingresos = 0
            num_linea += 2
            pdf.set_font("Arial", '', 8)

        cajero_actual = cajero_limpio
        fecha_actual = dato['fecha']
        num_linea += 1

        # Mostrar fila sin saldo
        pdf.cell(20, 5, cajero_limpio[:10], 1)
        pdf.cell(25, 5, str(dato['fecha'])[:10], 1)
        pdf.cell(35, 5, str(dato['concepto'])[:35], 1)
        pdf.cell(20, 5, f"{float(dato['ingresos'] or 0):.2f}", 1, 0, 'R')
        pdf.cell(20, 5, f"{float(dato['salidas'] or 0):.2f}", 1, 0, 'R')
        pdf.cell(20, 5, '', 1, 1, 'R')

        total_salidas += float(dato['salidas'] or 0)
        total_ingresos += float(dato['ingresos'] or 0)

        # Nueva página si es necesario
        if num_linea >= 35:
            pdf.add_page()
            pdf.set_left_margin(8)
            pdf.set_font("Arial", 'B', 8)
            pdf.cell(20, 5, 'Cajero', 1)
            pdf.cell(25, 5, 'Fecha', 1)
            pdf.cell(35, 5, 'Concepto', 1)
            pdf.cell(20, 5, 'Ingresos', 1, 0, 'R')
            pdf.cell(20, 5, 'Salidas', 1, 0, 'R')
            pdf.cell(20, 5, 'Saldo', 1, 1, 'R')
            num_linea = 0
            pdf.set_font("Arial", '', 8)

    # Último corte
    if cajero_actual and fecha_actual:
        saldo = total_ingresos - total_salidas
        pdf.set_font("Arial", 'B', 8)
        pdf.cell(80, 5, f"SALDO {cajero_actual} FECHA {fecha_actual}", 1, 0, 'R')
        pdf.cell(20, 5, f"{total_ingresos:.2f}", 1, 0, 'R')
        pdf.cell(20, 5, f"{total_salidas:.2f}", 1, 0, 'R')
        pdf.cell(20, 5, f"{saldo:.2f}", 1, 1, 'R')

    # Retornar PDF
    pdf_bytes = pdf.output(dest='S').encode('latin-1')
    response = make_response(pdf_bytes)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'inline; filename=reporte_control_envios_boveda.pdf'

    return response
