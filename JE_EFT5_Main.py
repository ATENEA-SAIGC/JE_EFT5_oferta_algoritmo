"""ORQUESTADOR: asignación de cupos JE-EFT5 (oferta).

Uso, desde la raíz del repositorio:  python JE_EFT5_Main.py
Lee data/, aplica modules/mecanismo.py y escribe las tablas en output/actual/.
Solo usa la biblioteca estándar de Python.
"""
from pathlib import Path
import json

from modules.mecanismo import ejecutar, exportar, leer_csv
from modules.vistas import vistas

RAIZ = Path(__file__).resolve().parent

# Parámetros de la convocatoria (ver README, sección 4)
cfg = dict(presupuesto=6_274_425_749, fraccion_r1=0.50, umbral_ipo=0.41,
           cierre="2026-12-07", parcial_r1=True, base="pendiente", cero_por_ronda=False, convocatoria="EFT5",
           fecha_oferta="2026-12-21")


def comparar(entrada, cfg):
    """Cada fila mantiene los demás parámetros de la ejecución."""
    cambios = [
        ("Asignación EFT5", {}),
        ("Cero acumulado", {"cero_por_ronda": False}),
        ("Cero por ronda", {"cero_por_ronda": True}),
        ("Toda la oferta R1", {"parcial_r1": False}),
        ("Oferta inicial como peso", {"base": "inicial"}),
    ]
    salida = []
    for nombre, ajustes in cambios:
        x = ejecutar(entrada, dict(cfg, **ajustes))
        cupos = {r["id"]: r["asignados"] for r in x["resultados"]}
        salida.append(dict(lectura=nombre, P017=cupos.get("P017",0), P020=cupos.get("P020",0),
                           cupos=x["cupos"], gasto=x["gasto"], saldo=x["saldo"], cierre=x["cierre"]))
    return salida


def agregar(filas, claves):
    """Resume el resultado sin duplicar las cuotas de ocupación."""
    tabla = {}
    for r in filas:
        llave = tuple(r[c] for c in claves)
        fila = tabla.setdefault(llave, dict(zip(claves,llave)))
        for campo in ("oferta","inicial","saldo_r1","comun","asignados","gasto"):
            fila[campo] = fila.get(campo,0) + r[campo]
    return list(tabla.values())


def calcular():
    """Devuelve la oferta de entrada y todas las tablas del resultado."""
    entrada = leer_csv(RAIZ / "data" / "oferta_VF.csv")
    fichas = json.loads((RAIZ / "data" / "catalogo_programas.json").read_text(encoding="utf-8"))
    res = ejecutar(entrada, cfg)
    res.update(sensibilidad=comparar(entrada, cfg),
               sedes=agregar(res["resultados"], ["institucion", "sede"]),
               por_ruta=agregar(res["resultados"], ["ruta"]))
    res.update(vistas(res, cfg, fichas))
    return entrada, res


if __name__ == "__main__":
    entrada, res = calcular()
    salida = exportar(res, cfg, RAIZ / "output", entrada)
    print(f"{res['cupos']} cupos | ${res['gasto']:,} COP asignados | ${res['saldo']:,} COP de saldo".replace(",", "."))
    print(res["cierre"])
    print("Tablas en", salida.relative_to(RAIZ))
