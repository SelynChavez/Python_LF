"""Revisión y eliminación de detalles duplicados en recibos (a_recibos_detalle).

Un detalle se considera duplicado cuando existe otro detalle del mismo recibo con
el mismo aporte, préstamo y monto. Se conserva siempre el de id menor y los demás
quedan marcados para eliminar.
"""
from collections import OrderedDict
from decimal import Decimal

from flask import render_template, request, redirect, url_for, flash, session, current_app

from .recibos import recibos_bp
from .recibos_routes import login_required
from utils.database import get_db_connection


def _consultar_duplicados(connection, serie=None):
    """Devuelve (recibos, ids_a_eliminar).

    recibos: lista de dicts con cabecera de a_recibos e items de a_recibos_detalle.
    ids_a_eliminar: set de ids de detalle que sobran (todos menos el de id menor por grupo).
    """
    params = []
    filtro_serie = ''
    if serie:
        filtro_serie = ' AND r.serie = %s'
        params.append(serie)

    sql = f"""
        SELECT rd.id, rd.recibo, rd.aporte, rd.monto, rd.prestamo, rd.tipodeuda,
               rd.modified AS detalle_modified, rd.webuser AS detalle_usuario,
               r.serie, r.numero, r.padron, r.socio, r.fecha, r.giro, r.active,
               r.comentarios, r.modified AS recibo_modified, r.webuser AS recibo_usuario,
               (SELECT s.nombre FROM a_padrones p JOIN a_socios s ON s.id = p.socio
                 WHERE p.id = r.padron LIMIT 1) AS socio_nombre
        FROM a_recibos_detalle rd
        JOIN a_recibos r ON r.id = rd.recibo
        WHERE (rd.recibo, rd.aporte, rd.prestamo, rd.monto) IN (
              SELECT recibo, aporte, prestamo, monto
              FROM a_recibos_detalle
              GROUP BY recibo, aporte, prestamo, monto
              HAVING COUNT(*) > 1)
        {filtro_serie}
        ORDER BY r.fecha DESC, rd.recibo, rd.id
    """
    cur = connection.cursor(dictionary=True)
    cur.execute(sql, params)
    filas = cur.fetchall()
    cur.close()

    # Primer id (menor) de cada grupo de duplicados: ese se conserva
    primero = {}
    for f in filas:
        clave = (f['recibo'], f['aporte'], f['prestamo'], f['monto'])
        if clave not in primero or f['id'] < primero[clave]:
            primero[clave] = f['id']

    recibos = OrderedDict()
    ids_a_eliminar = set()
    for f in filas:
        clave = (f['recibo'], f['aporte'], f['prestamo'], f['monto'])
        duplicado = f['id'] != primero[clave]
        if duplicado:
            ids_a_eliminar.add(f['id'])
        if f['recibo'] not in recibos:
            recibos[f['recibo']] = {
                'cabecera': {k: f[k] for k in ('recibo', 'serie', 'numero', 'padron', 'socio_nombre', 'fecha',
                                               'giro', 'active', 'comentarios', 'recibo_modified',
                                               'recibo_usuario')},
                'items': [],
            }
        recibos[f['recibo']]['items'].append({
            'id': f['id'], 'aporte': f['aporte'], 'monto': Decimal(f['monto'] or 0),
            'prestamo': f['prestamo'], 'tipodeuda': f['tipodeuda'],
            'modified': f['detalle_modified'], 'usuario': f['detalle_usuario'],
            'duplicado': duplicado,
        })

    lista = list(recibos.values())
    for g in lista:
        total = sum((i['monto'] for i in g['items']), Decimal('0'))
        sobra = sum((i['monto'] for i in g['items'] if i['duplicado']), Decimal('0'))
        g['total_antes'] = total
        g['total_despues'] = total - sobra
        g['filas_sobran'] = sum(1 for i in g['items'] if i['duplicado'])
    return lista, ids_a_eliminar


@recibos_bp.route('/duplicados', methods=['GET'])
@login_required
def recibos_duplicados():
    serie = (request.args.get('serie') or '').strip()
    connection = get_db_connection()
    try:
        grupos, ids_a_eliminar = _consultar_duplicados(connection, serie or None)
    finally:
        connection.close()
    total_sobran = sum(g['filas_sobran'] for g in grupos)
    monto_sobra = sum((g['total_antes'] - g['total_despues'] for g in grupos), Decimal('0'))
    return render_template('recibos_duplicados.html', grupos=grupos, serie=serie,
                           total_sobran=total_sobran, monto_sobra=monto_sobra,
                           es_admin=session.get('user_rol') == 'ADMIN')


@recibos_bp.route('/duplicados/eliminar', methods=['POST'])
@login_required
def eliminar_duplicados():
    serie = (request.form.get('serie') or '').strip()
    if session.get('user_rol') != 'ADMIN':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('recibos.recibos_duplicados', serie=serie))

    solicitados = {int(x) for x in request.form.getlist('ids') if x.isdigit()}
    connection = get_db_connection()
    try:
        _, validos = _consultar_duplicados(connection, serie or None)
        # Solo se borran los ids que el servidor identifica como duplicados sobrantes
        a_borrar = solicitados & validos
        if not a_borrar:
            flash('No hay detalles marcados para eliminar.', 'warning')
        else:
            cur = connection.cursor()
            marcas = ','.join(['%s'] * len(a_borrar))
            cur.execute(f"DELETE FROM a_recibos_detalle WHERE id IN ({marcas})", list(a_borrar))
            borrados = cur.rowcount
            cur.close()
            connection.commit()
            current_app.logger.warning(
                f"DUPLICADOS ELIMINADOS: {borrados} detalle(s) por {session.get('user_username')}: ids={sorted(a_borrar)}")
            flash(f'Se eliminaron {borrados} detalle(s) duplicado(s).', 'success')
    except Exception as e:
        connection.rollback()
        current_app.logger.error(f"Error al eliminar duplicados: {e}")
        flash(f'Error al eliminar: {e}', 'danger')
    finally:
        connection.close()
    return redirect(url_for('recibos.recibos_duplicados', serie=serie))
