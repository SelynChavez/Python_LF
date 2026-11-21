"""Informe ejecutivo de movimientos y saldos (solo lectura).

Ingresos : a_recibos_detalle.aporte  (join a_recibos.id = a_recibos_detalle.recibo, a_recibos.active='S')
Egresos  : a_salidas.tipo_salida     (estado='CONFIRMADO', tipo_caja EFECTIVO / BANCOS)

Uso:
    python3 informes/informe_ejecutivo.py [ruta_config.json]

La configuracion (por defecto informes/config_informe.json) define la fecha de inicio,
los aportes que cuentan como ingreso y los tipos de salida que cuentan como egreso.
Las credenciales se toman de config.py / variables de entorno MYSQL_*.
"""
import json
import os
import sys
from datetime import date, datetime

import pymysql
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import Config  # noqa: E402  (credenciales del proyecto)

HERE = os.path.dirname(os.path.abspath(__file__))


def conectar():
    return pymysql.connect(
        host=Config.MYSQL_HOST,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
        port=Config.MYSQL_PORT,
        charset="utf8mb4",
        connect_timeout=15,
        read_timeout=120,
    )


def cargar_config(ruta):
    with open(ruta, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("saldo_inicial", 0)
    cfg.setdefault("fecha_fin", date.today().isoformat())
    return cfg


def nombres_tipos(cur):
    cur.execute("SELECT tipo, codigo, descripcion FROM a_tipos")
    nombres = {}
    for tipo, codigo, desc in cur.fetchall():
        if tipo == "APORTE":
            nombres[("APORTE", codigo)] = desc
        else:
            nombres.setdefault(("SALIDA", codigo), desc)
    return nombres


def movimientos_ingreso(cur, cfg, nombres):
    aportes = cfg["ingresos"]
    if not aportes:
        return []
    marcas = ",".join(["%s"] * len(aportes))
    cur.execute(
        f"""SELECT DATE(r.fecha) AS fecha, rd.aporte, COUNT(*) AS n, SUM(rd.monto) AS total
              FROM a_recibos_detalle rd
              JOIN a_recibos r ON r.id = rd.recibo AND r.active = 'S'
             WHERE r.fecha BETWEEN %s AND %s AND rd.aporte IN ({marcas})
             GROUP BY DATE(r.fecha), rd.aporte""",
        [cfg["fecha_inicio"], cfg["fecha_fin"], *aportes],
    )
    filas = []
    for fecha, aporte, n, total in cur.fetchall():
        glosa = nombres.get(("APORTE", aporte), aporte)
        filas.append({"fecha": fecha, "orden": 0, "glosa": glosa, "detalle": f"{n} recibo(s)",
                      "caja": "-", "ingreso": float(total), "egreso": 0.0})
    return filas


def movimientos_egreso(cur, cfg, nombres):
    salidas = cfg["salidas"]
    if not salidas:
        return []
    marcas = ",".join(["%s"] * len(salidas))
    cur.execute(
        f"""SELECT fecha_solicitud, tipo_caja, tipo_salida, COUNT(*) AS n, SUM(monto) AS total
              FROM a_salidas
             WHERE estado = 'CONFIRMADO' AND fecha_solicitud BETWEEN %s AND %s
               AND tipo_salida IN ({marcas})
             GROUP BY fecha_solicitud, tipo_caja, tipo_salida""",
        [cfg["fecha_inicio"], cfg["fecha_fin"], *salidas],
    )
    filas = []
    for fecha, caja, tipo, n, total in cur.fetchall():
        glosa = nombres.get(("SALIDA", tipo), tipo)
        filas.append({"fecha": fecha, "orden": 1, "glosa": glosa, "detalle": f"{n} salida(s)",
                      "caja": caja, "ingreso": 0.0, "egreso": float(total)})
    return filas


def construir_movimientos(cfg):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("SET SESSION TRANSACTION READ ONLY")
        nombres = nombres_tipos(cur)
        filas = movimientos_ingreso(cur, cfg, nombres) + movimientos_egreso(cur, cfg, nombres)
    finally:
        conn.close()
    filas.sort(key=lambda r: (r["fecha"], r["orden"], r["glosa"], r["caja"]))
    return filas


def escribir_excel(filas, cfg, ruta_salida):
    wb = Workbook()
    ws = wb.active
    ws.title = "Movimientos"

    azul = PatternFill("solid", fgColor="1F4E78")
    blanco_bold = Font(bold=True, color="FFFFFF")
    borde = Border(*(Side(style="thin", color="BFBFBF"),) * 4)

    ws["A1"] = "Informe ejecutivo de movimientos y saldos - E.T. Las Flores"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = (f"Periodo: {cfg['fecha_inicio']} a {cfg['fecha_fin']}   |   "
                f"Saldo inicial: {cfg['saldo_inicial']:,.2f}   |   "
                f"Generado: {datetime.now():%d/%m/%Y %H:%M}")
    ws["A2"].font = Font(italic=True, color="595959")

    cabeceras = ["Fecha", "Glosa", "Detalle", "Caja", "Ingresos", "Egresos", "Saldo"]
    fila_h = 4
    for c, t in enumerate(cabeceras, start=1):
        celda = ws.cell(row=fila_h, column=c, value=t)
        celda.font, celda.fill = blanco_bold, azul
        celda.alignment = Alignment(horizontal="center", vertical="center")
        celda.border = borde

    r = fila_h + 1
    primera = r
    # Fila de saldo inicial
    ws.cell(row=r, column=2, value="Saldo inicial").font = Font(bold=True)
    ws.cell(row=r, column=7, value=cfg["saldo_inicial"])
    r += 1
    for m in filas:
        ws.cell(row=r, column=1, value=m["fecha"]).number_format = "dd/mm/yyyy"
        ws.cell(row=r, column=2, value=m["glosa"])
        ws.cell(row=r, column=3, value=m["detalle"])
        ws.cell(row=r, column=4, value=m["caja"])
        ws.cell(row=r, column=5, value=m["ingreso"]).number_format = "#,##0.00"
        ws.cell(row=r, column=6, value=m["egreso"]).number_format = "#,##0.00"
        ws.cell(row=r, column=7, value=f"=G{r-1}+E{r}-F{r}").number_format = "#,##0.00"
        for c in range(1, 8):
            ws.cell(row=r, column=c).border = borde
        r += 1
    ultima = r - 1

    ws.cell(row=r, column=2, value="TOTAL").font = Font(bold=True)
    for c, col in ((5, "E"), (6, "F")):
        ws.cell(row=r, column=c, value=f"=SUM({col}{primera+1}:{col}{ultima})").number_format = "#,##0.00"
        ws.cell(row=r, column=c).font = Font(bold=True)
    ws.cell(row=r, column=7, value=f"=G{ultima}" if filas else f"=G{primera}").number_format = "#,##0.00"
    ws.cell(row=r, column=7).font = Font(bold=True)

    for i, ancho in enumerate([12, 42, 16, 11, 14, 14, 14], start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.freeze_panes = f"A{fila_h+1}"

    # Hoja de resumen por concepto
    rs = wb.create_sheet("Resumen")
    rs["A1"] = "Resumen por concepto"
    rs["A1"].font = Font(bold=True, size=13)
    cab2 = ["Tipo", "Concepto", "Total periodo"]
    for c, t in enumerate(cab2, start=1):
        celda = rs.cell(row=3, column=c, value=t)
        celda.font, celda.fill = blanco_bold, azul
    agregados = {}
    for m in filas:
        clave = ("Ingreso", m["glosa"]) if m["ingreso"] else ("Egreso", m["glosa"])
        agregados[clave] = agregados.get(clave, 0.0) + m["ingreso"] + m["egreso"]
    rr = 4
    for (tipo, glosa), total in sorted(agregados.items()):
        rs.cell(row=rr, column=1, value=tipo)
        rs.cell(row=rr, column=2, value=glosa)
        rs.cell(row=rr, column=3, value=total).number_format = "#,##0.00"
        rr += 1
    rs.cell(row=rr + 1, column=2, value="Total ingresos").font = Font(bold=True)
    rs.cell(row=rr + 1, column=3, value=f'=SUMIF(A4:A{rr-1},"Ingreso",C4:C{rr-1})').number_format = "#,##0.00"
    rs.cell(row=rr + 2, column=2, value="Total egresos").font = Font(bold=True)
    rs.cell(row=rr + 2, column=3, value=f'=SUMIF(A4:A{rr-1},"Egreso",C4:C{rr-1})').number_format = "#,##0.00"
    rs.cell(row=rr + 3, column=2, value="Saldo final del periodo").font = Font(bold=True)
    rs.cell(row=rr + 3, column=3,
            value=f"=C{rr+1}-C{rr+2}+{cfg['saldo_inicial']}").number_format = "#,##0.00"
    rs.column_dimensions["A"].width = 12
    rs.column_dimensions["B"].width = 42
    rs.column_dimensions["C"].width = 16

    # Hoja de configuracion usada (trazabilidad)
    wc = wb.create_sheet("Configuracion")
    wc["A1"] = "Parametros usados en este informe"
    wc["A1"].font = Font(bold=True, size=13)
    parametros = [
        ("Fecha inicio", cfg["fecha_inicio"]),
        ("Fecha fin", cfg["fecha_fin"]),
        ("Saldo inicial", cfg["saldo_inicial"]),
        ("Aportes (ingresos)", ", ".join(cfg["ingresos"])),
        ("Tipos de salida (egresos)", ", ".join(cfg["salidas"])),
        ("Reglas ingresos", "a_recibos_detalle JOIN a_recibos ON id=recibo, active='S'"),
        ("Reglas egresos", "a_salidas, estado='CONFIRMADO', tipo_caja EFECTIVO y BANCOS"),
    ]
    for i, (k, v) in enumerate(parametros, start=3):
        wc.cell(row=i, column=1, value=k).font = Font(bold=True)
        wc.cell(row=i, column=2, value=str(v))
    wc.column_dimensions["A"].width = 26
    wc.column_dimensions["B"].width = 80

    wb.save(ruta_salida)


def main():
    ruta_cfg = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "config_informe.json")
    cfg = cargar_config(ruta_cfg)
    filas = construir_movimientos(cfg)
    salida = os.path.join(HERE, f"informe_ejecutivo_{cfg['fecha_inicio']}_{cfg['fecha_fin']}.xlsx")
    escribir_excel(filas, cfg, salida)
    ingresos = sum(f["ingreso"] for f in filas)
    egresos = sum(f["egreso"] for f in filas)
    print(f"Movimientos: {len(filas)}")
    print(f"Ingresos: {ingresos:,.2f}  Egresos: {egresos:,.2f}  Saldo: {cfg['saldo_inicial'] + ingresos - egresos:,.2f}")
    print(f"Archivo: {salida}")


if __name__ == "__main__":
    main()
