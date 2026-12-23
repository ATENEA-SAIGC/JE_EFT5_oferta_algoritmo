"""Mecanismo de asignación EFT5. Las decisiones documentales son entradas externas."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path
import csv
import json
from hashlib import sha256

# %% 01
def leer_csv(archivo):
    """Preserva como texto los códigos SIET y CUOC con ceros a la izquierda."""
    with Path(archivo).open(encoding="utf-8-sig", newline="") as h:
        return list(csv.DictReader(h, delimiter=";"))


def cotejar_indices(filas, carpeta):
    """Lee las tres tablas locales, sin alterar los archivos ni decidir la habilitación."""
    from openpyxl import load_workbook

    def datos(nombre):
        libro = load_workbook(carpeta / nombre, read_only=True, data_only=True)
        try:
            yield from libro.worksheets[0].iter_rows(min_row=9, values_only=True)
        finally:
            libro.close()

    def unico(pares):
        tabla = {}
        for clave, valor in pares:
            if clave in tabla:
                raise ValueError(f"Clave duplicada en anexos: {clave}")
            tabla[clave] = valor
        return tabla

    ipo = unico((str(r[0]), r[2]) for r in datos("A1_IPO.xlsx") if str(r[0]).isdigit())
    programas = unico(((str(r[0]), str(r[2])), (str(r[9]), r[16]))
                      for r in datos("A2_Programas.xlsx") if r[0] is not None)
    sedes = unico((str(r[0]), r[7]) for r in datos("A3_Sedes.xlsx") if r[0] is not None)
    auditoria = []
    for r in filas:
        sede, cod, cuoc = str(r["sede"]), str(r["programa"]), str(r["cuoc"])
        clave = (sede, cod.lstrip("0") or "0")
        if cuoc not in ipo or D(str(ipo[cuoc])) != D(str(r["ipo"])):
            raise ValueError(f"{r['id']}: revisar el IPO frente a A1")
        if str(r["ruta"]) == "1":
            if clave not in programas or programas[clave][0] != cuoc or str(programas[clave][1]) != str(r["isoeft"]):
                raise ValueError(f"{r['id']}: revisar sede, programa, CUOC o ISOEFT frente a A2")
        auditoria.append(dict(id=r["id"], cuoc=cuoc, ipo_a1=ipo[cuoc],
                              figura_a2=int(clave in programas), figura_a3=int(sede in sedes),
                              isoeft_sede=sedes.get(sede)))
    return auditoria


def numero(valor, campo, minimo=0, maximo=None, entero=False):
    """Rechaza faltantes, infinitos, negativos y fracciones de unidades enteras."""
    try:
        x = D(str(valor))
    except ArithmeticError:
        raise ValueError(f"{campo}: falta un número válido") from None
    if (not x.is_finite() or x < minimo or (maximo is not None and x > maximo)
            or (entero and x != int(x))):
        raise ValueError(f"{campo}: fuera del intervalo permitido")
    return int(x) if entero else x


def validar(filas, cfg):
    """Las exclusiones también quedan registradas para el control de cobertura."""
    numero(cfg["presupuesto"], "presupuesto", entero=True)
    numero(cfg["fraccion_r1"], "fraccion_r1", 0, 1)
    numero(cfg["umbral_ipo"], "umbral_ipo", 0, 1)
    if cfg["base"] not in ("pendiente", "inicial") or any(type(cfg[k]) is not bool for k in ("parcial_r1","cero_por_ronda")):
        raise ValueError("Revisar los parámetros de asignación")
    vistos, claves, indices, instituciones, visitas = set(), set(), {}, {}, {}
    resultado = []
    for entrada in filas:
        r = entrada.copy()
        ident = r["id"]
        if (not ident.startswith("P") or not ident[1:].isdigit() or not 1 <= int(ident[1:]) <= 999999
                or int(ident[1:]) in vistos):
            raise ValueError(f"ID ausente, inválido o repetido: {ident}")
        vistos.add(int(ident[1:]))
        for k in ["institucion", "sede", "programa", "nombre", "cuoc", "fuente"]:
            if not str(r.get(k) or "").strip():
                raise ValueError(f"{ident}: falta {k}")
        clave = (r["sede"], r["programa"], r.get("modalidad", ""))
        if clave in claves:
            raise ValueError(f"{ident}: programa duplicado en la sede y modalidad")
        claves.add(clave)
        def n(k, a=0, b=None, entero=True):
            r[k] = numero(r.get(k), f"{ident} / {k}", a, b, entero)
        n("ruta", 1, 2)
        n("habilitada", 0, 1)
        n("visita_apta", 0, 1)
        n("ipo", 0, 1, False)
        if indices.setdefault(r["cuoc"], r["ipo"]) != r["ipo"]:
            raise ValueError(f"{ident}: IPO inconsistente para el CUOC")
        if visitas.setdefault(r["sede"], r["visita_apta"]) != r["visita_apta"]:
            raise ValueError(f"{ident}: visitas inconsistentes en una sede")
        r["empate_pendiente"] = False
        motivos = []
        if not r["habilitada"]:
            motivos.append("No habilitada")
        if not r["visita_apta"]:
            motivos.append("Visita insuficiente")
        if r["ipo"] < D(str(cfg["umbral_ipo"])):
            motivos.append("IPO insuficiente")
        r["estado"] = ", ".join(motivos) or "Participa"
        if not motivos:
            n("maximo", 1)
            n("cupos", 1, r["maximo"])
            n("semestres", 1)
            n("minimo", 1, r["cupos"])
            n("costo", 1)
            for campo in ("horas","orden_legal"):
                if r.get(campo) not in (None,""):
                    n(campo,1)
                else:
                    r[campo] = None
            if instituciones.setdefault(r["institucion"], r["orden_legal"]) != r["orden_legal"]:
                raise ValueError(f"{ident}: el orden legal debe ser institucional")
            if r["ruta"] == 1:
                n("isoeft", 0, 1, False)
            else:
                n("puntaje", 0, 100, False)
                if r.get("transito") not in (None,""):
                    n("transito", 0, r["puntaje"], False)
                else:
                    r["transito"] = None
        resultado.append(r)
    if not resultado:
        raise ValueError("Sin registros de oferta")
    return resultado


# %% 02
def separar(cfg):
    """La ruta 1 recibe la parte entera y la ruta 2 conserva el complemento."""
    total = int(cfg["presupuesto"])
    uno = int(D(total) * D(str(cfg["fraccion_r1"])))
    return {1: uno, 2: total - uno}


# %% 03
def minimo_entrega(r, falta):
    """El mínimo abre el programa una sola vez por ID de oferta y sede.

    Si la oferta ya acumuló el mínimo, cada cupo adicional es financiable.
    Las ofertas sin cupos pendientes quedan fuera de la distribución.
    """
    acumulados = r["cupos"] - falta
    return 1 if acumulados >= r["minimo"] else r["minimo"]


def distribuir(filas, bolsa, pendientes, base):
    """Calcula una cuota entera por ocupación y conserva el residuo en la ruta."""
    pesos, cantidades = defaultdict(D), defaultdict(int)
    for r in filas:
        falta = pendientes[r["id"]]
        if falta < minimo_entrega(r, falta):
            continue
        capacidad = falta if base == "pendiente" else r["cupos"]
        pesos[r["cuoc"]] += r["ipo"] * capacidad
        cantidades[r["cuoc"]] += capacidad
    total = sum(pesos.values(), D(0))
    tabla = []
    for cuoc, peso in sorted(pesos.items()):
        proporcion = peso / total if total else D(0)
        # Redondeo técnico a 5 decimales de peso para estabilizar el paso a Excel.
        valor = (bolsa * proporcion).quantize(D("0.00001"), rounding=ROUND_HALF_UP)
        tabla.append(dict(cuoc=cuoc, cupos_base=cantidades[cuoc], peso=peso,
                          participacion=proporcion, cuota=int(valor.to_integral_value(rounding=ROUND_FLOOR))))
    if sum(x["cuota"] for x in tabla) > bolsa:
        raise ValueError("Se debe revisar el redondeo de las cuotas")
    return tabla


# %% 04
def semilla(cierre):
    siguiente = date.fromisoformat(cierre) + timedelta(days=1)
    return int(siguiente.strftime("%Y%m%d"))


def sorteo(ident, sem):
    """Clave reproducible por ID, compartido con Excel. Nunca usa el orden físico."""
    modulo = 2147483647
    valor = sem + int(ident[1:])
    for _ in range(3):
        valor = (valor * 48271) % modulo
    return valor


def prioridad(r, sem):
    """Una tupla representa la precedencia sucesiva de los criterios."""
    if r["ruta"] == 1:
        criterios = (-r["isoeft"], r["costo"], -r["cupos"], (r["horas"] or 0))
    else:
        criterios = (-r["puntaje"], -r["cupos"], -(r["transito"] or 0), r["costo"], (r["horas"] or 0))
    return (*criterios, (r["orden_legal"] or 0), sorteo(r["id"], sem))


def ordenar(oferta, cfg):
    sem = semilla(cfg["cierre"])
    rutas = {}
    for ruta in [1, 2]:
        grupo = [r for r in oferta if r["estado"] == "Participa" and r["ruta"] == ruta]
        rutas[ruta] = sorted(grupo, key=lambda r: prioridad(r, sem))
        # Si un dato de desempate ausente pudiera decidir la asignación, se marca.
        for r in grupo:
            r["empate_pendiente"] = False
        for i, x in enumerate(grupo):
            for y in grupo[i+1:]:
                if ruta == 1:
                    par = lambda r: (r["isoeft"], r["costo"], r["cupos"])
                    if par(x) != par(y):
                        continue
                else:
                    par = lambda r: (r["cuoc"], r["puntaje"], r["cupos"])
                    if par(x) != par(y):
                        continue
                    if x["transito"] is None or y["transito"] is None:
                        x["empate_pendiente"] = y["empate_pendiente"] = True
                        continue
                    if (x["transito"],x["costo"]) != (y["transito"],y["costo"]):
                        continue
                if (not x["horas"] or not y["horas"] or
                    (x["horas"] == y["horas"] and (not x["orden_legal"] or not y["orden_legal"]))):
                    x["empate_pendiente"] = y["empate_pendiente"] = True
    return rutas


# %% 05
def asignar(r, disponible, pendientes, cfg, etapa, registro):
    """Consume el saldo solo después de comprobar costo, mínimo y capacidad."""
    ident = r["id"]
    falta = pendientes[ident]
    # L58_EP V2, p. 33. Se interpreta que desde el mínimo cabe una parte de R1.
    minimo = falta if r["ruta"] == 1 and not cfg["parcial_r1"] else minimo_entrega(r, falta)
    posibles = min(falta, disponible // r["costo"])
    asignados = posibles if posibles >= minimo else 0
    gasto = asignados * r["costo"]
    pendientes[ident] -= asignados
    motivo = ("Oferta cubierta" if asignados == falta and falta else "Parcial" if asignados
              else "Capacidad inferior al mínimo" if falta < minimo else "Saldo insuficiente")
    registro.append(dict(etapa=etapa, id=ident, ruta=r["ruta"], cuoc=r["cuoc"],
                         saldo_antes=disponible, pendientes_antes=falta,
                         acumulados_antes=r["cupos"]-falta, minimo_apertura=r["minimo"], minimo_exigido=minimo,
                         cupos=asignados, gasto=gasto, saldo_despues=disponible-gasto, motivo=motivo))
    return disponible - gasto


def pasar_ruta(ruta, grupo, bolsa, pendientes, cfg, etiqueta, traza):
    """Distribución por CUOC y recorrido por prioridad. Las ocupaciones no se prestan saldo."""
    base = "pendiente" if etiqueta == "Inicial" else cfg["base"]
    cuotas = distribuir(grupo, bolsa, pendientes, base)
    saldos = {x["cuoc"]: x["cuota"] for x in cuotas}
    sin_cupos = []
    for r in grupo:
        c, ident = r["cuoc"], r["id"]
        antes = pendientes[ident]
        if antes < minimo_entrega(r, antes):
            continue
        saldos[c] = asignar(r, saldos[c], pendientes, cfg, etiqueta, traza["decisiones"])
        # P. 33. Permite contrastar el cero de la ronda y el cero acumulado.
        if antes == pendientes[ident] and (cfg["cero_por_ronda"] or antes == r["cupos"]):
            sin_cupos.append(r)
    for x in cuotas:
        traza["ocupaciones"].append(dict(etapa=etiqueta, ruta=ruta, bolsa=bolsa,
            **x, gasto=x["cuota"] - saldos[x["cuoc"]], saldo=saldos[x["cuoc"]]))
    resto = bolsa - sum(x["cuota"] for x in cuotas) + sum(saldos.values())
    directo = bolsa - resto

    # Solo R1 consolida sus saldos según la referencia de cero seleccionada.
    if ruta == 1:
        for r in sin_cupos:
            resto = asignar(r, resto, pendientes, cfg, etiqueta+" / saldo R1", traza["decisiones"])
    traza["rondas"].append(dict(etapa=etiqueta, ruta=ruta, entrada=bolsa,
        por_ocupacion=directo, recuperado_r1=bolsa-directo-resto, salida=resto))
    return resto


# %% 06
def redistribuir(rutas, saldo, pendientes, cfg, traza, prefijo="Común"):
    """Repite la nota 12 mientras exista progreso. Expone cualquier estancamiento."""
    ronda = 0
    while saldo:
        disponibles = [r for grupo in rutas.values() for r in grupo
                       if pendientes[r["id"]] >= minimo_entrega(r, pendientes[r["id"]])]
        if not disponibles:
            return saldo, "Sin cupos pendientes"
        if not any(minimo_entrega(r, pendientes[r["id"]]) * r["costo"] <= saldo for r in disponibles):
            return saldo, "El saldo no alcanza para otra apertura ni para un cupo adicional"
        inicio = saldo
        ronda += 1
        for ruta in (2, 1):
            saldo = pasar_ruta(ruta, rutas[ruta], saldo, pendientes, cfg,
                               f"{prefijo} {ronda}", traza)
        if saldo == inicio:
            return saldo, "Saldo sin asignar. La última ronda no financió más cupos con las cuotas y prioridades aplicadas"
    return saldo, "Presupuesto agotado"


# %% 07
def comprobar(condicion, motivo):
    if not condicion:
        raise ValueError(motivo)


def ejecutar(filas, cfg, rechazos=()):
    """Devuelve estados y movimientos. Los rechazos son pares (institución, ruta)."""
    oferta = validar(filas, cfg)
    rutas = ordenar(oferta, cfg)
    bolsas = separar(cfg)
    grupo = rutas[1] + rutas[2]
    pendientes = {r["id"]: r["cupos"] for r in grupo}
    traza = dict(decisiones=[], ocupaciones=[], rondas=[], devoluciones=[])
    resto = sum(pasar_ruta(k, rutas[k], bolsas[k], pendientes, cfg, "Inicial", traza) for k in (1, 2))
    saldo, cierre = redistribuir(rutas, resto, pendientes, cfg, traza)
    antes = pendientes.copy()
    rechazos = set(rechazos)
    if rechazos:
        pares = {(r["institucion"], r["ruta"]) for r in grupo if antes[r["id"]] < r["cupos"]}
        comprobar(rechazos <= pares, "Rechazo sin asignación previa")
        liberado = 0
        for r in grupo:
            if (r["institucion"], r["ruta"]) in rechazos:
                i = r["id"]
                cantidad = r["cupos"] - pendientes[i]
                liberado += cantidad * r["costo"]
                traza["devoluciones"].append(dict(id=i, cupos=cantidad, liberado=cantidad*r["costo"]))
                pendientes[i] = r["cupos"]
        aceptan = {k:[r for r in g if (r["institucion"], k) not in rechazos] for k,g in rutas.items()}
        nuevo, cierre = redistribuir(aceptan, liberado, pendientes, cfg, traza, "Reasignación")
        saldo += nuevo
    resultado = []
    for r in grupo:
        i = r["id"]
        total = r["cupos"] - pendientes[i]
        mov = [m for m in traza["decisiones"] if m["id"] == i]
        dev = sum(m["cupos"] for m in traza["devoluciones"] if m["id"] == i)
        comprobar(0 <= total <= r["cupos"], f"{i}: capacidad")
        comprobar(sum(m["cupos"] for m in mov)-dev == total, f"{i}: conciliación")
        comprobar(all(m["saldo_despues"] >= 0 and (not m["cupos"] or m["cupos"] >= m["minimo_exigido"])
                      for m in mov), f"{i}: saldo o mínimo")
        comprobar(total == 0 or total >= r["minimo"], f"{i}: mínimo de apertura acumulado")
        resultado.append(dict(id=i, institucion=r["institucion"], sede=r["sede"], programa=r["programa"],
            nombre=r["nombre"], ruta=r["ruta"], cuoc=r["cuoc"], oferta=r["cupos"], costo=r["costo"],
            inicial=sum(m["cupos"] for m in mov if m["etapa"]=="Inicial"),
            saldo_r1=sum(m["cupos"] for m in mov if m["etapa"]=="Inicial / saldo R1"),
            comun=sum(m["cupos"] for m in mov if m["etapa"].startswith("Común")),
            devueltos=dev, adicionales=sum(m["cupos"] for m in mov if m["etapa"].startswith("Reasignación")),
            asignados=total, gasto=total*r["costo"]))
    gasto = sum(r["gasto"] for r in resultado)
    comprobar(gasto+saldo == cfg["presupuesto"] and saldo >= 0, "No concilia el presupuesto")
    comprobar(all(x["entrada"] == x["por_ocupacion"]+x["recuperado_r1"]+x["salida"]
                  for x in traza["rondas"]), "No concilia una ronda")
    pendientes_desempate = [r["id"] for r in grupo if r["empate_pendiente"] and
                             antes[r["id"]] not in (0,) and (r["institucion"],r["ruta"]) not in rechazos]
    if pendientes_desempate:
        cierre = "REVISAR desempate sin soporte: " + ", ".join(pendientes_desempate)
    return dict(**traza, oferta=oferta, resultados=resultado, saldo=saldo, gasto=gasto,
                cupos=sum(r["asignados"] for r in resultado), cierre=cierre, bolsa_comun=resto)


def exportar(res, cfg, carpeta, datos, rechazos=()):
    """Guarda las tablas de asignación. La fecha queda en ejecucion.json."""
    from datetime import datetime
    instante = datetime.now().astimezone()
    salida = Path(carpeta) / "actual"
    salida.mkdir(parents=True, exist_ok=True)
    meta = dict(fecha=instante.isoformat(), parametros=cfg, semilla=semilla(cfg["cierre"]),
                rechazos=list(rechazos), sha_entrada=sha256(json.dumps(datos,sort_keys=True,default=str).encode()).hexdigest())
    for nombre, valor in res.items():
        if not isinstance(valor, list):
            meta[nombre] = valor
        elif valor:
            with (salida / (nombre+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(valor[0]), delimiter=";")
                w.writeheader()
                w.writerows(valor)
    (salida / "ejecucion.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
    return salida
