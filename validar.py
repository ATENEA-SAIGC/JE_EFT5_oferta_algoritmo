"""Recalcula la asignación y la compara, byte a byte, con las tablas de resultados/.

Uso: python validar.py            (no modifica resultados/ ni output/)
"""
from hashlib import sha256
from pathlib import Path
import platform
import sys
import tempfile

sys.dont_write_bytecode = True
from JE_EFT5_Main import RAIZ, calcular, cfg
from modules.mecanismo import exportar

# Huella de mecanismo.py en el paquete de replicación ajustado (23-dic-2026)
SHA_MECANISMO = "1a809674b7d548318c16cba9de479488b6151d32a293c5ac09f8d904c32314b6"


def main():
    print("REPORTE DE VALIDACIÓN - JE-EFT5, ASIGNACIÓN DE CUPOS (OFERTA)")
    print("Python", platform.python_version(), "\n")
    fallas = 0

    def informe(ok, texto):
        nonlocal fallas
        fallas += not ok
        print("[OK]   " if ok else "[FALLA]", texto)

    huella = sha256((RAIZ / "modules" / "mecanismo.py").read_bytes()).hexdigest()
    informe(huella == SHA_MECANISMO, "mecanismo.py es idéntico al del paquete de replicación")
    entrada, res = calcular()
    with tempfile.TemporaryDirectory() as tmp:
        salida = exportar(res, cfg, tmp, entrada)
        ref = {p.name: p.read_bytes() for p in (RAIZ / "resultados").glob("*.csv")}
        nuevo = {p.name: p.read_bytes() for p in salida.glob("*.csv")}
    informe(set(ref) == set(nuevo), f"mismas tablas generadas ({len(ref)})")
    for nombre in sorted(ref):
        informe(ref[nombre] == nuevo.get(nombre), f"{nombre}: idéntico a la referencia")
    informe((res["cupos"], res["gasto"], res["saldo"]) == (935, 6258154384, 16271365),
            "935 cupos, $6.258.154.384 asignados, $16.271.365 de saldo")
    print("\nRESULTADO:", "SIN DIFERENCIAS" if not fallas else f"{fallas} DIFERENCIAS")
    return fallas


if __name__ == "__main__":
    sys.exit(bool(main()))
