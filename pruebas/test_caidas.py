#!/usr/bin/env python3
"""Pruebas de las caídas de ONT (0.17.0): el detector de cortes que corre con
cada lectura de una OLT que se lee directo, la bitácora, los reincidentes y lo
que lee el bot de técnicos (/api/olt/cambios).

  python3 -m unittest discover -s pruebas -v
"""

import importlib.util
import os
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer

from olt_falsa import OltFalsa
from test_integraciones import puerto_libre
import test_olt_directa as directa

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_PY = os.path.join(RAIZ, "api", "ftth-api.py")
spec = importlib.util.spec_from_file_location("ftth_api_caidas", API_PY)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

T0 = 1_800_000_000  # un instante cualquiera, redondo


def ont(sn, en_linea=True, caida=None, causa=None, pon="0/1/0", ont_id=0, olt="OLT Centro", descripcion=None):
    """Una ONT como la entrega medidas_directas."""
    return {"fuente": "olt", "panel_id": None, "olt": olt, "sn": sn, "interfaz": pon, "ont_id": ont_id,
            "estado": "online" if en_linea else "offline", "rx": -20.0 if en_linea else None, "tx": None,
            "rx_estado": None, "cuando": api.iso_de(T0), "ultima_caida": api.iso_de(caida) if caida else None,
            "causa": causa, "tecnologia": "gpon", "descripcion": descripcion, "distancia": 800}


class DetectorTest(unittest.TestCase):
    """Las reglas del detector, sobre la base, sin OLT ni API."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.h = api.HistoriaOlt(os.path.join(self.tmp.name, "olt.db"))

    def tearDown(self):
        self.h.close()
        self.tmp.cleanup()

    def pasar(self, onts, t, encendida=10 ** 6, olt="OLT Centro", red=1):
        return self.h.registrar_cortes(red, olt, onts, t, encendida)

    def cortes(self, red=1):
        return [dict(r) for r in self.h.conn().execute("SELECT * FROM cortes WHERE red = ? ORDER BY id", (red,))]

    def log(self, red=1):
        return [(r["tipo"], r["corte_id"]) for r in self.h.conn().execute(
            "SELECT * FROM cortes_log WHERE red = ? ORDER BY id", (red,))]

    def test_r1_la_primera_vez(self):
        # En línea: solo la foto. Caída: un corte 'inicial', sin aviso (ya estaba caída al empezar a mirar).
        self.pasar([ont("A"), ont("B", False, T0 - 3600, "dying-gasp")], T0)
        (c,) = self.cortes()
        self.assertEqual((c["sn"], c["inicio"], c["fin"], c["motivo"], c["origen"], c["aviso"], c["breve"]),
                         ("B", T0 - 3600, None, "energia", "inicial", 0, 0))
        self.assertEqual(self.log(), [("abre", c["id"])])

    def test_r2_y_r3_cae_y_vuelve(self):
        self.pasar([ont("A")], T0)
        # Cae: el inicio es la hora que dice la OLT (posterior a la foto anterior).
        self.pasar([ont("A", False, T0 + 40, "LOSi/LOBi")], T0 + 60)
        (c,) = self.cortes()
        self.assertEqual((c["inicio"], c["fin"], c["motivo"], c["causa"], c["origen"], c["aviso"]),
                         (T0 + 40, None, "fibra", "LOSi/LOBi", "lectura", 1))
        # Sigue caída: nada nuevo.
        self.pasar([ont("A", False, T0 + 40, "LOSi/LOBi")], T0 + 120)
        self.assertEqual(len(self.cortes()), 1)
        # Vuelve: se cierra en la lectura.
        self.pasar([ont("A", True, T0 + 40, "LOSi/LOBi")], T0 + 180)
        (c,) = self.cortes()
        self.assertEqual((c["fin"], c["cierre"]), (T0 + 180, "volvio"))
        self.assertEqual([t for t, _ in self.log()], ["abre", "cierra"])

    def test_caida_que_resulta_cortada(self):
        # Ya caída (LOS) al empezar a mirar; después se ve que está desactivada en la OLT: el mismo corte pasa a
        # «corte», sin abrir otro ni avisar de nuevo.
        self.pasar([ont("A", False, T0 - 86400, "LOS")], T0)
        self.pasar([ont("A", False, T0 - 86400, "desactivada en la OLT (antes: LOS)")], T0 + 60)
        (c,) = self.cortes()
        self.assertEqual((c["motivo"], c["causa"], c["fin"]), ("corte", "desactivada en la OLT (antes: LOS)", None))
        self.assertEqual(len(self.log()), 1)

    def test_r2_hora_de_la_olt_vieja_o_rara(self):
        # Si la hora de caída de la OLT es anterior a la foto (o del futuro), el inicio es la lectura.
        self.pasar([ont("A", True, T0 - 9000, "LOS")], T0)
        self.pasar([ont("A", False, T0 - 9000, "LOS")], T0 + 60)
        self.pasar([ont("B")], T0, red=2)
        self.pasar([ont("B", False, T0 + 99999, "LOS")], T0 + 60, red=2)
        self.assertEqual(self.cortes()[0]["inicio"], T0 + 60)
        self.assertEqual(self.cortes(2)[0]["inicio"], T0 + 60)

    def test_r4_corte_breve_entre_dos_lecturas(self):
        self.pasar([ont("A", True, T0 - 9000, "LOS")], T0)
        # Sigue en línea, pero la OLT anotó una caída nueva: cayó y volvió entre las dos lecturas.
        self.pasar([ont("A", True, T0 + 20, "dying-gasp")], T0 + 60)
        (c,) = self.cortes()
        self.assertEqual((c["inicio"], c["fin"], c["breve"], c["motivo"], c["aviso"], c["cierre"]),
                         (T0 + 20, T0 + 60, 1, "energia", 1, "volvio"))
        self.assertEqual([t for t, _ in self.log()], ["abre", "cierra"])
        # La misma hora en la lectura siguiente no es otro corte.
        self.pasar([ont("A", True, T0 + 20, "dying-gasp")], T0 + 120)
        self.assertEqual(len(self.cortes()), 1)

    def test_r5_caida_en_las_dos_con_hora_nueva(self):
        self.pasar([ont("A")], T0)
        self.pasar([ont("A", False, T0 + 30, "LOS")], T0 + 60)
        # Volvió y cayó de nuevo entre dos lecturas: se cierra el anterior y se abre otro.
        self.pasar([ont("A", False, T0 + 100, "dying-gasp")], T0 + 120)
        a, b = self.cortes()
        self.assertEqual((a["fin"], a["cierre"], b["inicio"], b["fin"], b["motivo"]),
                         (T0 + 100, "volvio", T0 + 100, None, "energia"))

    def test_reinicio_de_la_olt(self):
        self.pasar([ont("A"), ont("B", ont_id=1)], T0, encendida=500000)
        # El tiempo encendida bajó: se reinició. Lo que cae en esa pasada va con origen 'olt' y sin aviso.
        self.pasar([ont("A", False, T0 + 10, "LOS"), ont("B", False, T0 + 10, "LOS", ont_id=1)], T0 + 60, encendida=40)
        self.assertEqual({(c["origen"], c["aviso"]) for c in self.cortes()}, {("olt", 0)})
        # Después, normal.
        self.pasar([ont("A"), ont("B", ont_id=1)], T0 + 120, encendida=100)
        self.pasar([ont("A", False, T0 + 150, "LOS"), ont("B", ont_id=1)], T0 + 180, encendida=160)
        self.assertEqual((self.cortes()[-1]["origen"], self.cortes()[-1]["aviso"]), ("lectura", 1))

    def test_lectura_vacia_no_toca_nada(self):
        self.pasar([ont("A", False, T0 - 60, "LOS")], T0)
        self.pasar([], T0 + 60)
        (c,) = self.cortes()
        self.assertIsNone(c["fin"])

    def test_ont_quitada(self):
        self.pasar([ont("A", False, T0 - 60, "LOS"), ont("B", ont_id=1)], T0)
        self.pasar([ont("B", ont_id=1)], T0 + 60)
        (c,) = self.cortes()
        self.assertEqual((c["fin"], c["cierre"]), (T0 + 60, "quitada"))
        # Las ONT de otra OLT de la misma red no se tocan.
        self.pasar([ont("C", False, T0, "LOS", olt="Otra")], T0 + 60, olt="Otra")
        self.pasar([ont("B", ont_id=1)], T0 + 120)
        self.assertIsNone(self.cortes()[-1]["fin"])

    def test_dos_olt_con_el_mismo_nombre(self):
        # Se distinguen por su id de equipo, no por el nombre: no se cierran ni reabren las de la otra.
        for k in range(3):
            self.h.registrar_cortes(1, "OLT", [ont("A", False, T0 - 60, "LOS", olt="OLT")], T0 + 60 * k, 10 ** 6, olt_id="aaa")
            self.h.registrar_cortes(1, "OLT", [ont("B", olt="OLT")], T0 + 60 * k + 1, 10 ** 6, olt_id="bbb")
        (c,) = self.cortes()
        self.assertEqual((c["sn"], c["fin"]), ("A", None))
        self.assertEqual(len(self.log()), 1)

    def test_ont_que_pasa_a_otra_olt(self):
        self.h.registrar_cortes(1, "Norte", [ont("A", False, T0 - 60, "LOS", olt="Norte")], T0, 10 ** 6, olt_id="n")
        # Aparece en la otra OLT, en línea: su corte abierto se cierra (no queda colgado para siempre).
        self.h.registrar_cortes(1, "Sur", [ont("A", olt="Sur")], T0 + 60, 10 ** 6, olt_id="s")
        self.h.registrar_cortes(1, "Norte", [ont("Z", olt="Norte")], T0 + 61, 10 ** 6, olt_id="n")
        (c,) = self.cortes()
        self.assertEqual(c["fin"], T0 + 60)
        self.assertEqual(self.h.abiertos(1), [])

    def test_el_contador_de_encendida_da_la_vuelta(self):
        # sysUpTime es de 32 bits en centésimas: a los ~497 días vuelve a 0. Eso no es un reinicio.
        self.pasar([ont("A")], T0, encendida=2 ** 32 // 100 - 30)
        self.pasar([ont("A", False, T0 + 50, "LOS")], T0 + 60, encendida=30)
        self.assertEqual((self.cortes()[0]["origen"], self.cortes()[0]["aviso"]), ("lectura", 1))

    def test_cursor_mas_grande_que_la_base(self):
        # Si la base se rehízo, un cursor viejo no deja al bot sin novedades para siempre: se le pide reiniciarlo.
        r = self.h.cambios(1, 999)
        self.assertEqual((r["cursor"], r["cambios"], r.get("reiniciar")), (0, [], True))

    def test_motivos(self):
        self.pasar([ont(s) for s in "ABCD"], T0)
        self.pasar([ont("A", False, T0 + 1, "dying-gasp"), ont("B", False, T0 + 1, "LOFi"),
                    ont("C", False, T0 + 1, "reset ONT"), ont("D", False, T0 + 1, None)], T0 + 60)
        self.assertEqual([c["motivo"] for c in self.cortes()], ["energia", "fibra", "otra", "otra"])

    def test_cambios_para_el_bot(self):
        self.assertEqual(self.h.cambios(1, None), {"cursor": 0, "cambios": []})
        self.pasar([ont("A"), ont("B", ont_id=1)], T0)
        cursor = self.h.cambios(1, None)["cursor"]
        self.assertEqual(self.h.cambios(1, None)["cambios"], [])  # sin cursor: no repasa la historia
        self.pasar([ont("A", False, T0 + 5, "LOS"), ont("B", ont_id=1)], T0 + 60)
        r = self.h.cambios(1, cursor)
        (cambio,) = r["cambios"]
        self.assertEqual((cambio["tipo"], cambio["sn"], cambio["motivo"], cambio["inicio"], cambio["aviso"]),
                         ("abre", "A", "fibra", api.iso_de(T0 + 5), 1))
        self.assertEqual(self.h.cambios(1, r["cursor"])["cambios"], [])
        self.pasar([ont("A"), ont("B", ont_id=1)], T0 + 120)
        (cambio,) = self.h.cambios(1, r["cursor"])["cambios"]
        self.assertEqual((cambio["tipo"], cambio["fin"], cambio["duracion_s"]), ("cierra", api.iso_de(T0 + 120), 115))
        # Lo de otra red no se ve.
        self.assertEqual(self.h.cambios(2, 0)["cambios"], [])

    def test_bitacora_y_reincidentes(self):
        ahora = int(time.time())
        self.pasar([ont("A"), ont("B", ont_id=1)], ahora - 7200)
        t = ahora - 7000
        for k in range(3):  # A cae y vuelve tres veces
            self.pasar([ont("A", False, t + 10, "dying-gasp"), ont("B", ont_id=1)], t + 60)
            self.pasar([ont("A", True, t + 10, "dying-gasp"), ont("B", ont_id=1)], t + 120)
            t += 600
        self.pasar([ont("A"), ont("B", False, t + 5, "LOS", ont_id=1)], t + 60)
        b = self.h.bitacora(1, 24)
        self.assertEqual([c["sn"] for c in b], ["B", "A", "A", "A"])  # lo último primero
        self.assertEqual((b[0]["fin"], b[0]["duracion_s"]), (None, None))
        self.assertEqual(b[1]["duracion_s"], 110)
        (r,) = self.h.reincidentes(1)
        self.assertEqual((r["sn"], r["cortes_24h"], r["energia"], r["fibra"], r["otra"]), ("A", 3, 3, 0, 0))
        abiertos = self.h.abiertos(1)
        self.assertEqual([(c["sn"], c["motivo"]) for c in abiertos], [("B", "fibra")])

    def test_poda(self):
        self.pasar([ont("A")], T0)
        self.pasar([ont("A", False, T0 + 5, "LOS")], T0 + 60)
        self.pasar([ont("A")], T0 + 120)
        self.h.podar(ahora=T0 + 401 * 86400, todo=True)
        self.assertEqual(self.cortes(), [])
        self.assertEqual(self.log(), [])


class CaidasApiTest(unittest.TestCase):
    """Con la OLT de mentira leída directo y la API de verdad."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        api.Handler.store = api.Store(os.path.join(cls.tmp.name, "red.db"))
        api.Handler.integraciones = api.Integraciones(os.path.join(cls.tmp.name, "integraciones.json"))
        api.Handler.historia = api.HistoriaOlt(os.path.join(cls.tmp.name, "olt.db"))
        api.Handler.integraciones.tras_lectura = api.registrador_de_cortes(api.Handler.historia)
        api.Handler.secreto = ""
        cls.port = puerto_libre()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", cls.port), api.Handler)
        cls.httpd.daemon_threads = True
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        api.Handler.historia.close()
        cls.tmp.cleanup()

    pedir = directa.OltDirectaTest.pedir
    ok = directa.OltDirectaTest.ok
    red = directa.OltDirectaTest.red
    equipo = directa.OltDirectaTest.equipo
    cargar = directa.OltDirectaTest.cargar

    def leer(self, red):
        """Lo que hace el hilo lector, acá mismo (sin esperar el minuto entre lecturas)."""
        api.Handler.integraciones.leer_directas([red], minimo=0)

    leer_ya = leer

    def olt_falsa(self):
        olt = OltFalsa(api, community=directa.COMUNIDAD, clave=directa.CLAVE)
        self.addCleanup(olt.cerrar)
        return olt

    def test_caer_volver_y_el_bot(self):
        olt = self.olt_falsa()
        red = self.red("Caídas")
        self.cargar(red, olt, consola="")
        self.leer(red)
        data = self.ok("GET", f"/api/olt/caidas?red={red}")
        self.assertEqual(data["cuentas"]["ahora"], 0)
        cursor = self.ok("GET", f"/api/olt/cambios?red={red}")["cursor"]
        olt.caer("HWTC00000065", causa=13)
        olt.caer("HWTC00000066", causa=2)
        self.leer_ya(red)
        data = self.ok("GET", f"/api/olt/caidas?red={red}")
        self.assertEqual({k: data["cuentas"][k] for k in ("ahora", "energia", "fibra", "otra")},
                         {"ahora": 2, "energia": 1, "fibra": 1, "otra": 0})
        primera = next(o for o in data["ahora"] if o["sn"] == "HWTC00000065")
        self.assertEqual((primera["motivo"], primera["interfaz"], primera["nombre"]), ("energia", "0/1/0", "#101 Cliente 101"))
        cambios = self.ok("GET", f"/api/olt/cambios?red={red}&desde={cursor}")
        self.assertEqual(sorted((c["tipo"], c["sn"], c["motivo"]) for c in cambios["cambios"]),
                         [("abre", "HWTC00000065", "energia"), ("abre", "HWTC00000066", "fibra")])
        self.assertTrue(cambios["cambios"][0]["nombre"].startswith("#10"))
        olt.volver("HWTC00000065")
        self.leer_ya(red)
        cambios = self.ok("GET", f"/api/olt/cambios?red={red}&desde={cambios['cursor']}")
        self.assertEqual([(c["tipo"], c["sn"]) for c in cambios["cambios"]], [("cierra", "HWTC00000065")])
        data = self.ok("GET", f"/api/olt/caidas?red={red}&horas=24")
        self.assertEqual(data["cuentas"]["ahora"], 1)
        self.assertEqual(len(data["bitacora"]["cortes"]), 2)
        # Los grupos: las dos del mismo puerto PON.
        self.assertEqual(data["bitacora"]["horas"], 24)
        # CSV para Excel.
        code, texto = self.pedir("GET", f"/api/olt/caidas.csv?red={red}&horas=24", crudo=True)
        self.assertEqual(code, 200)
        self.assertTrue(texto.startswith("\ufeff"))
        lineas = texto.lstrip("\ufeff").splitlines()
        self.assertEqual(lineas[0].split(";")[:4], ["inicio", "fin", "duracion_min", "motivo"])
        self.assertEqual(len(lineas), 3)
        # Quien no tiene esa red no la ve.
        otra = self.red("Otra")
        code, _ = self.pedir("GET", f"/api/olt/caidas?red={red}", redes=str(otra))
        self.assertEqual(code, 403)
        code, _ = self.pedir("GET", f"/api/olt/cambios?red={red}", redes=str(otra))
        self.assertEqual(code, 403)
        code, _ = self.pedir("GET", f"/api/olt/cambios?red={red}&desde=abc")
        self.assertEqual(code, 400)

    def test_corte_breve_entre_dos_lecturas(self):
        olt = self.olt_falsa()
        red = self.red("Breves")
        self.cargar(red, olt, consola="")
        self.leer(red)
        olt.caer("HWTC00000067", causa=13, cuando=time.time() - 3)
        olt.volver("HWTC00000067")
        self.leer_ya(red)
        corte = self.ok("GET", f"/api/olt/caidas?red={red}&horas=24")["bitacora"]["cortes"][0]
        self.assertEqual((corte["sn"], corte["breve"], corte["motivo"]), ("HWTC00000067", 1, "energia"))
        self.assertIsNotNone(corte["fin"])


if __name__ == "__main__":
    unittest.main()
