"""Pruebas de frontera, conservación y trazabilidad con entradas locales."""
import unittest,sys,random
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from modules.mecanismo import ejecutar, leer_csv, semilla, sorteo, separar, validar
cfg = dict(presupuesto=6_274_425_749, fraccion_r1=0.50, umbral_ipo=0.41,
           cierre="2026-12-07", parcial_r1=True, base="pendiente", cero_por_ronda=False, convocatoria="EFT5",
           fecha_oferta="2026-12-21")
def ejemplo(i,**campos):
    x=dict(id=f"P{i:03}",institucion=f"IES {i}",sede=str(i),programa=str(i),nombre="Programa de prueba",
           ruta=1,cuoc="1111",cupos=50,ipo=.41,isoeft=.7,habilitada=1,visita_apta=1,maximo=100,semestres=2,minimo=20,costo=10,
           horas=900,puntaje=70,transito=20,orden_legal=1,validado=0,fuente="Ejemplo sintético")
    x.update(campos)
    return x

def calcular(f,p=320,**op):
    a=dict(cfg,presupuesto=p,fraccion_r1=1)
    a.update(op)
    return ejecutar(f,a)

class Pruebas(unittest.TestCase):
    def test_fronteras(self):
        self.assertEqual(calcular([ejemplo(1)])["cupos"],32)
        self.assertEqual(calcular([ejemplo(1)],199)["cupos"],0)
        self.assertEqual(calcular([ejemplo(1)],200)["cupos"],20)
        self.assertEqual(calcular([ejemplo(1)],1000)["saldo"],500)
        self.assertEqual(calcular([ejemplo(1)],0)["cupos"],0)
        self.assertEqual(calcular([ejemplo(1)],parcial_r1=False)["cupos"],0)

    def test_pasa_al_siguiente(self):
        f=[ejemplo(1,costo=30,isoeft=.9),ejemplo(2)]
        self.assertEqual([x["asignados"] for x in calcular(f)["resultados"]],[0,32])

    def test_reparto(self):
        x=calcular([ejemplo(1),ejemplo(2,cuoc="2222",cupos=100)],900)
        self.assertEqual([r["cuota"] for r in x["ocupaciones"][:2]],[300,600])
        self.assertEqual(separar(dict(cfg,presupuesto=31)),{1:15,2:16})

    def test_criterios(self):
        for k,v in dict(habilitada=0,visita_apta=0,ipo=.40999).items():
            self.assertEqual(calcular([ejemplo(1,**{k:v})])["cupos"],0)
        for k,v in dict(costo=None,minimo=0,cupos=19,horas=0,isoeft=1.1).items():
            with self.assertRaises(ValueError):calcular([ejemplo(1,**{k:v})])
        with self.assertRaises(ValueError):calcular([ejemplo(1),ejemplo(1)])
        with self.assertRaises(ValueError):calcular([ejemplo(1),ejemplo(2,ipo=.75)])
        with self.assertRaises(ValueError):calcular([ejemplo(1,ruta=2,puntaje=None)])

    def test_prioridad(self):
        for ruta,d in [(1,dict(costo=9)),(1,dict(cupos=51)),(1,dict(horas=800)),(1,dict(orden_legal=1)),
                       (2,dict(puntaje=80)),(2,dict(cupos=51)),(2,dict(transito=21)),(2,dict(costo=9)),(2,dict(horas=890))]:
            f=[ejemplo(1,ruta=ruta,orden_legal=2),ejemplo(2,ruta=ruta,**d)]
            x=calcular(f,fraccion_r1=2-ruta)
            self.assertEqual(x["resultados"][0]["id"],"P002")

    def test_sorteo(self):
        self.assertEqual(semilla("2028-02-28"),20280229)
        self.assertEqual(semilla("2026-12-31"),20270101)
        self.assertEqual(len({sorteo(f"P{i:03}",20261208) for i in range(1,101)}),100)
        f=[ejemplo(1),ejemplo(2)]
        self.assertEqual(calcular(f)["resultados"],calcular(f[::-1])["resultados"])

    def test_saldo_interno(self):
        f=[ejemplo(1,cuoc="2222",isoeft=.8),ejemplo(2)]
        x=calcular(f,300)
        self.assertEqual(x["resultados"][0]["saldo_r1"],30)

    def test_bolsa(self):
        x=calcular([ejemplo(1,ruta=2)])
        self.assertEqual(x["resultados"][0]["comun"],32)
        self.assertEqual(x["rondas"][2]["ruta"],2)
        y=calcular([ejemplo(1,ruta=2),ejemplo(2,ruta=2,cuoc="2222")],300)
        self.assertTrue(y["cierre"].startswith("Saldo sin asignar."))

    def test_rechazo(self):
        f=[ejemplo(1,isoeft=.8),ejemplo(2)]
        x=ejecutar(f,dict(cfg,presupuesto=320,fraccion_r1=1),[("IES 1",1)])
        self.assertEqual(x["resultados"][0]["devueltos"],32)
        self.assertEqual(x["resultados"][1]["adicionales"],32)
        self.assertEqual(x["gasto"],320)

    def test_minimo_una_vez(self):
        for ruta in (1,2):
            for extra in (1,9,19):
                p=ejemplo(1,ruta=ruta,cupos=20+extra)
                # La primera ruta con oferta obtiene 200 pesos. La otra aporta el resto.
                saldo=10*extra
                total=200+saldo
                fraccion=(200.1 if ruta==1 else saldo+0.1)/total
                x=calcular([p],total,fraccion_r1=fraccion)
                self.assertEqual(x['cupos'],20+extra)
                self.assertEqual([(v['acumulados_antes'],v['minimo_exigido'],v['cupos'])
                                  for v in x['decisiones'] if v['cupos']],[(0,20,20),(20,1,extra)])

    def test_apertura_y_saldo_interno(self):
        for ruta in (1,2):
            self.assertEqual(calcular([ejemplo(1,ruta=ruta)],199,fraccion_r1=2-ruta)['cupos'],0)
        r=ejecutar(leer_csv(root/'data/oferta_VF.csv'),cfg)
        nuevas={v['id']:v['comun'] for v in r['resultados'] if v['comun']}
        self.assertEqual(nuevas,dict(P023=26,P024=9,P017=1,P006=5,P005=6,P008=4,P010=1))
        self.assertTrue(all(v['acumulados_antes']==0 for v in r['decisiones'] if 'saldo R1' in v['etapa']))
        self.assertEqual([v['salida'] for v in r['rondas'][-2:]],[16271365,16271365])
        self.assertTrue(r['cierre'].startswith('Saldo sin asignar.'))

    def test_entrega(self):
        f=leer_csv(root/"data/oferta_VF.csv")
        self.assertEqual(len(f),20)
        with self.assertRaises(ValueError):validar(f,dict(cfg,cero_por_ronda=1))
        r=ejecutar(f,cfg)
        self.assertEqual((r["cupos"],r["gasto"],r["saldo"]),(935,6258154384,16271365))
        for opcion,esperado in [(False,[40,0,935]),(True,[42,0,937])]:
            x=ejecutar(f,dict(cfg,cero_por_ronda=opcion))
            self.assertEqual([v["asignados"] for v in x["resultados"] if v["institucion"]=="FEE"]+[x["cupos"]],esperado)
        invertido=[dict(v,transito={"P025":1,"P026":0}.get(v["id"])) for v in f]
        totales=lambda z:{v["id"]:v["asignados"] for v in z["resultados"]}
        self.assertEqual(totales(r),totales(ejecutar(invertido,cfg)))
        randomizador=random.Random(20261208)
        for _ in range(100):
            aleatorio=randomizador.randrange(20_000_000_000)
            r=ejecutar(f,dict(cfg,presupuesto=aleatorio))
            self.assertEqual(r["saldo"]+r["gasto"],aleatorio)
            self.assertLessEqual(r["cupos"],2135)
if __name__=="__main__":unittest.main(verbosity=2)
