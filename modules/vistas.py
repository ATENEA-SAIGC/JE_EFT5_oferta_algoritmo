"""Tablas de resultados de EFT5. Las reglas se conservan en mecanismo.py."""
from modules.mecanismo import comprobar

RUTAS = {1: "Ruta 1 · Antiguos", 2: "Ruta 2 · Nuevos"}


def por_ocupacion(res, fichas):
    """Conserva una sola cuota por ruta y CUOC. El saldo se mide antes de la recuperación interna."""
    cuotas = {(r["ruta"],r["cuoc"]):r for r in res["ocupaciones"] if r["etapa"]=="Inicial"}
    salida = []
    for ruta,cuoc in sorted({(p["ruta"],p["cuoc"]) for p in res["oferta"]}):
        programas = [p for p in res["resultados"] if (p["ruta"],p["cuoc"])==(ruta,cuoc)]
        referencia = next(p for p in res["oferta"] if (p["ruta"],p["cuoc"])==(ruta,cuoc))
        fila = cuotas.get((ruta,cuoc), {})
        def total(campo):
            return sum(p[campo] for p in programas)
        salida.append(dict(ruta=RUTAS[ruta], cuoc=cuoc, ocupacion=fichas[referencia["id"]]["ocupacion"],
            programas=", ".join(sorted(p["id"] for p in programas)), oferta=total("oferta"),
            ipo=referencia["ipo"], peso=fila.get("peso",0), participacion=fila.get("participacion",0),
            cuota=fila.get("cuota",0), gasto_directo=fila.get("gasto",0), saldo_cuota=fila.get("saldo",0),
            inicial=total("inicial")+total("saldo_r1"), comun=total("comun"),
            asignados=total("asignados"), gasto=total("gasto")))
    comprobar(sum(r["gasto"] for r in salida)==res["gasto"],"Gasto por ocupación")
    comprobar(sum(r["asignados"] for r in salida)==res["cupos"],"Cupos por ocupación")
    return salida


def por_etapa(res, cfg):
    """Separar cada fase de financiación por ruta y calcular el saldo global acumulado."""
    etapas = list(dict.fromkeys(r["etapa"] for r in res["rondas"]))
    saldo = cfg["presupuesto"]
    salida = []
    for etapa in etapas:
        def suma(ruta, campo):
            return sum(r[campo] for r in res["decisiones"] if r["ruta"]==ruta
                       and r["etapa"].split(" / ")[0]==etapa)
        a,b = suma(1,"cupos"),suma(2,"cupos")
        x,y = suma(1,"gasto"),suma(2,"gasto")
        saldo -= x+y
        salida.append(dict(etapa="1 · Asignación inicial" if etapa=="Inicial" else "2 · Bolsa común "+etapa.split()[-1],
            cupos_antiguos=a,cupos_nuevos=b,cupos=a+b,costo_antiguos=x,costo_nuevos=y,
            costo=x+y,saldo=saldo,ejecucion=1-saldo/cfg["presupuesto"] if cfg["presupuesto"] else None))
    comprobar(saldo==res["saldo"],"Saldo por etapas")
    return salida


def describir(filas,fichas):
    """Relaciona cada ID con su programa y ocupación sin alterar los registros de cálculo."""
    salida=[]
    for fila in filas:
        ficha=fichas[fila["id"]]
        r={**ficha,**fila}
        r["ruta"]=RUTAS[int(r["ruta"])]
        salida.append(r)
    return sorted(salida,key=lambda x:(x["ruta"],x["cuoc"],x["id"]))


def vistas(res,cfg,fichas):
    return dict(distribucion_ocupaciones=por_ocupacion(res,fichas), etapas=por_etapa(res,cfg),
                programas_por_ocupacion=describir(res["resultados"],fichas))
