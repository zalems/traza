#!/usr/bin/env python3
"""Pruebas de las OLT que se cargan en traza y se leen directo (SNMP), de la
prueba de conexión y del chasis que entrega la API.

Levanta la API con una base temporal y, al lado, una OLT Huawei de mentira
(pruebas/olt_falsa.py: SNMP y Telnet en 127.0.0.1) y un panel falso.

  python3 -m unittest discover -s pruebas -v
"""

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from olt_falsa import (OltFalsa, chasis_ma5608t, chasis_ma5680t, chasis_ma5680t_iec, chasis_ma5680t_sin_energia, chasis_ma5683t,
                       chasis_x2, chasis_x17)
from test_integraciones import Falso, puerto_libre

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_PY = os.path.join(RAIZ, "api", "ftth-api.py")
spec = importlib.util.spec_from_file_location("ftth_api_olt", API_PY)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

COMUNIDAD = "lectura-de-prueba"
CLAVE = "Clave-de-la-olt"


class OltDirectaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = os.path.join(cls.tmp.name, "red.db")
        cls.config = os.path.join(cls.tmp.name, "integraciones.json")
        api.Handler.store = api.Store(cls.db)
        api.Handler.integraciones = api.Integraciones(cls.config)
        api.Handler.historia = api.HistoriaOlt(os.path.join(cls.tmp.name, "olt.db"))
        api.Handler.secreto = ""
        cls.port = puerto_libre()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", cls.port), api.Handler)
        cls.httpd.daemon_threads = True
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.olt = OltFalsa(api, community=COMUNIDAD, clave=CLAVE)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.olt.cerrar()
        api.Handler.historia.close()
        cls.tmp.cleanup()

    # ------------------------------------------------------------- ayudas

    def pedir(self, method, path, body=None, redes=None, crudo=False):
        h = {"Host": "traza.ejemplo", "X-Usuario": "ana"}
        if redes is not None:
            h["X-Redes"] = redes
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                texto = res.read()
                return res.status, texto.decode() if crudo else json.loads(texto or b"null")
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"null")

    def ok(self, method, path, body=None, status=200, **kw):
        code, data = self.pedir(method, path, body, **kw)
        self.assertEqual(code, status, data)
        return data

    def red(self, nombre):
        return self.ok("POST", "/api/redes", {"nombre": nombre}, status=201)["red"]["id"]

    def equipo(self, olt=None, **cambios):
        olt = olt or self.olt
        base = {"nombre": "OLT Centro", "host": "127.0.0.1", "modelo": "", "snmp_puerto": olt.puerto, "comunidad": COMUNIDAD,
                "consola": "telnet", "consola_puerto": olt.telnet, "usuario": "traza", "clave": CLAVE, "utc": -180}
        base.update(cambios)
        return base

    def cargar(self, red, olt=None, **cambios):
        return self.ok("POST", "/api/olt/equipos", {"red": red, "equipo": self.equipo(olt, **cambios)}, status=201)["id"]

    def leer(self, red):
        """Lo que hace el hilo lector, acá mismo."""
        api.Handler.integraciones.leer_directas([red], minimo=0)

    # ------------------------------------------------------------- pruebas

    def test_utilidades(self):
        self.assertEqual(api.puerto_de_nombre("GPON 0/18/3"), ("pon", 0, 18, 3))
        self.assertEqual(api.puerto_de_nombre("ethernet0/9/0"), ("eth", 0, 9, 0))
        self.assertEqual(api.puerto_de_nombre("XG-PON 0/2/7"), ("pon", 0, 2, 7))
        self.assertIsNone(api.puerto_de_nombre("vlanif100"))
        self.assertIsNone(api.puerto_de_nombre("meth0"))
        self.assertEqual(api.puerto_gpon(4194304000 + 18 * 8192 + 3 * 256), "0/18/3")
        self.assertEqual(api.rol_placa("H901GPHF"), "pon")
        self.assertEqual(api.rol_placa("H903MPLA"), "control")
        self.assertEqual(api.rol_placa("H901PILA"), "energia")
        self.assertEqual(api.rol_placa("H901CIUA"), "interfaz")
        self.assertEqual(api.rol_placa("H901MPSC"), "control")
        # Las de la familia anterior (MA5600T, MA5680T, MA5683T, MA5608T).
        for nombre, rol in (("H801SCUN", "control"), ("H802SCUN", "control"), ("H801MCUD", "control"), ("H801PRTE", "energia"),
                            ("H801MPWC", "energia"), ("H801MPWE", "energia"), ("H801CITD", "interfaz"), ("H801GICF", "uplink"),
                            ("H801X2CS", "uplink"), ("H802GPBD", "pon"), ("H805GPFD", "pon"), ("H801GPBC", "pon"),
                            ("SCUN", "control"), ("GPBD", "pon"), ("H801FCBB", "ventilador"), ("", "otra"), (None, "otra")):
            self.assertEqual(api.rol_placa(nombre), rol, nombre)
        self.assertEqual(api.nombre_placa("H802GPBD_0_Board"), "H802GPBD")
        self.assertEqual(api.nombre_placa("h801scun"), "H801SCUN")
        self.assertEqual(api.nombre_placa("Board GPBD"), "GPBD")  # sin el H80x de adelante
        self.assertIsNone(api.nombre_placa("Board"))
        self.assertIsNone(api.nombre_placa("GPON Service Board"))  # una descripción no es el nombre de una placa
        self.assertIsNone(api.nombre_placa(None))
        self.assertEqual(api.estado_placa("Active_normal"), "normal")
        self.assertEqual(api.estado_placa("Failed"), "falla")
        self.assertEqual([api.modo_placa(t) for t in ("Active_normal", "Standby_normal", "Normal", "", None)],
                         ["activa", "reserva", None, None, None])
        # 2026-11-13 18:30:15 en el reloj de la OLT (UTC−3) son las 21:30:15 UTC.
        sin_zona = (2026).to_bytes(2, "big") + bytes([11, 13, 18, 30, 15, 0])
        self.assertEqual(api.fecha_snmp(sin_zona, -180), "2026-11-13T21:30:15Z")
        self.assertEqual(api.fecha_snmp(sin_zona + b"-" + bytes([3, 0]), 0), "2026-11-13T21:30:15Z")
        self.assertIsNone(api.fecha_snmp(bytes(8), -180))  # nunca cayó
        self.assertIsNone(api.fecha_snmp(b"x", -180))

        def placas(**roles):
            return [{"slot": s, "rol": r} for r, slots in roles.items() for s in slots]

        self.assertEqual(api.chasis_de("MA5800-X17", []), "X17")
        self.assertEqual(api.chasis_de("EA5800-X2", []), "X2")
        self.assertEqual(api.chasis_de(None, placas(control=[9], pon=[18, 19], energia=[20])), "X17")
        self.assertEqual(api.chasis_de(None, placas(control=[8, 9], pon=[1, 2, 15])), "X15")
        self.assertEqual(api.chasis_de(None, placas(control=[8, 9], pon=[1, 2], energia=[10])), "X7")
        self.assertEqual(api.chasis_de(None, placas(control=[3], pon=[1], energia=[0])), "X2")
        self.assertIsNone(api.chasis_de(None, placas(pon=[1, 2])))
        self.assertIsNone(api.chasis_de("otra cosa", []))
        # La familia anterior: por el modelo elegido...
        for modelo, chasis in (("MA5680T-ETSI", "T21"), ("MA5680T-IEC", "T19"), ("MA5600T-ETSI", "T21"), ("MA5600T-IEC", "T19"),
                               ("MA5683T", "T6"), ("MA5603T", "T6"), ("MA5608T", "T2")):
            self.assertEqual(api.chasis_de(modelo, []), chasis, modelo)
            self.assertEqual(api.chasis_de(api.modelo_de(chasis, modelo), []), chasis, modelo)
            self.assertEqual(api.modelo_de(chasis, modelo), modelo)
            self.assertIn(modelo, api.MODELOS_OLT)
        self.assertEqual(api.modelo_de("X2", "EA5800"), "EA5800-X2")
        self.assertEqual(api.modelo_de("X17"), "MA5800-X17")
        self.assertEqual(api.modelo_de("T21"), "MA5680T-ETSI")
        self.assertEqual(api.nombre_modelo("MA5680T-ETSI"), "MA5680T de 21 pulgadas (ETSI)")
        self.assertEqual(api.nombre_modelo("MA5600T-IEC"), "MA5600T de 19 pulgadas (IEC)")
        self.assertEqual(api.nombre_modelo("EA5800-X2"), "EA5800-X2")

        # ... o por dónde tiene las placas de control y de energía (los nombres H80x dicen que es de esa familia).
        def de(juego):
            return [{"slot": s, "nombre": n, "rol": api.rol_placa(n)} for s, n in juego.items()]

        for juego, chasis in ((chasis_ma5680t(), "T21"), (chasis_ma5680t_iec(), "T19"), (chasis_ma5680t_sin_energia(), "T19"),
                              (chasis_ma5683t(), "T6"),
                              (chasis_ma5608t(), "T2"), (chasis_ma5608t(dos_fuentes=True), "T2"),
                              (chasis_x2(), "X2"), (chasis_x17(), "X17")):
            self.assertEqual(api.chasis_de(None, de(juego)), chasis, juego)
        # Sin algo que distinga un chasis de los demás, no se contesta: un control en el 9 (X17 o X15), en el 7 (MA5680T de 19
        # o MA5683T) o en el 8 sin nada más allá del slot 11 (X15 o X7).
        self.assertIsNone(api.chasis_de(None, placas(control=[9], pon=[1, 2])))
        self.assertIsNone(api.chasis_de(None, placas(control=[8], pon=[1, 2])))
        self.assertIsNone(api.chasis_de(None, de({0: "H802GPBD", 7: "H801SCUN"})))
        # Con una sola placa de control puesta (sin la de reserva) también se reconoce.
        self.assertEqual(api.chasis_de(None, de({1: "H802GPBD", 9: "H801SCUN", 21: "H801PRTE"})), "T21")
        self.assertEqual(api.chasis_de(None, de({1: "H802GPBD", 7: "H801SCUN", 19: "H801PRTE"})), "T19")
        self.assertEqual(api.chasis_de(None, de({0: "H802GPBD", 7: "H801SCUN", 10: "H801PRTE", 12: "H801CITD"})), "T6")
        self.assertEqual(api.chasis_de(None, de({0: "H802GPBD", 3: "H801MCUD", 4: "H801MPWC"})), "T2")
        # Una OLT que dice ser una MA5680T: cuál de las dos, lo dicen sus placas; sin ellas no se adivina.
        self.assertEqual(api.chasis_de("MA5680T", de(chasis_ma5680t_iec())), "T19")
        self.assertEqual(api.chasis_de("MA5680T", de(chasis_ma5680t())), "T21")
        self.assertIsNone(api.chasis_de("MA5680T", []))
        self.assertIsNone(api.chasis_de("MA5680T", [{"slot": 1, "nombre": None, "rol": "pon"}]))
        # Y si alguien le dejó ese nombre a una MA5800, mandan las placas.
        self.assertEqual(api.chasis_de("MA5680T", de(chasis_x17())), "X17")

    def test_lectura_por_snmp(self):
        olt = OltFalsa(api, community="otra-comunidad")
        self.addCleanup(olt.cerrar)
        eq = api.equipo_de({"id": "abcdef01", "nombre": "Prueba", "host": "127.0.0.1",
                            "snmp": {"puerto": olt.puerto, "community": "otra-comunidad"}})
        uno = api.leer_huawei(eq)
        self.assertEqual(uno["sistema"]["nombre"], "OLT-DE-PRUEBA")
        self.assertEqual(len(uno["onts"]), 12)
        self.assertEqual({s: p["nombre"] for s, p in uno["placas"].items()},
                         {0: "H901PISB", 1: "H901GPHF", 2: "H902GPSF", 3: "H901MPSC", 4: "H901MPSC"})
        self.assertEqual(sum(1 for p in uno["puertos"].values() if p["tipo"] == "pon"), 32)  # y nada de vlanif ni meth
        self.assertEqual(sum(1 for p in uno["puertos"].values() if p["tipo"] == "eth"), 8)
        medidas = {m["sn"]: m for m in api.medidas_directas(uno, "Prueba")}
        m = medidas["HWTC00000065"]
        self.assertEqual((m["interfaz"], m["ont_id"], m["estado"], m["rx"], m["descripcion"], m["distancia"], m["fuente"]),
                         ("0/1/0", 0, "online", -18.5, "#101 Cliente 101", 800, "olt"))
        placas = {p["slot"]: p for p in api.placas_de_lectura(uno)}
        self.assertEqual(placas[1]["rol"], "pon")
        puerto = placas[1]["puertos"][0]
        self.assertEqual((puerto["clave"], puerto["interfaz"], puerto["estado"], puerto["tx"], puerto["entra"]),
                         ("pon:0/1/0", "0/1/0", "up", 3.2, None))  # el tráfico necesita dos lecturas
        self.assertEqual(placas[1]["puertos"][8]["estado"], "down")  # un puerto sin ONT
        self.assertEqual([p["estado"] for p in placas[3]["puertos"]], ["up", "ausente", "ausente", "ausente"])
        # De las dos placas de control, cuál trabaja y cuál está de reserva; y la temperatura de cada placa.
        self.assertEqual([(s, placas[s]["modo"], placas[s]["temperatura"]) for s in (0, 1, 3, 4)],
                         [(0, None, 30), (1, None, 31), (3, "activa", 33), (4, "reserva", 34)])
        self.assertEqual(api.chasis_de(None, list(placas.values())), "X2")

        # Una lectura rápida: solo el estado; de quién es cada ONT y cuánto recibe quedan de la anterior.
        cuando = time.time() - 300
        olt.caer("HWTC00000066", causa=13, cuando=cuando)
        antes = olt.pedidos
        dos = api.leer_huawei(eq, uno, completa=False)
        self.assertLess(olt.pedidos - antes, 14)
        caida = {m["sn"]: m for m in api.medidas_directas(dos, "Prueba")}["HWTC00000066"]
        self.assertEqual((caida["estado"], caida["causa"], caida["rx"], caida["descripcion"]),
                         ("offline", "dying-gasp", -19.6, "#102 Cliente 102"))
        self.assertAlmostEqual(api.momento(caida["ultima_caida"]), cuando, delta=2)
        self.assertEqual(api.tipo_causa(caida["causa"]), "energia")
        # Una ONT desactivada en la OLT (el corte del sistema viejo): lo dice la causa, aunque la última caída fuera otra.
        olt.caer("HWTC00000067", causa=2)
        olt.desactivar("HWTC00000067")
        cortada = {m["sn"]: m for m in api.medidas_directas(api.leer_huawei(eq, dos, completa=False), "Prueba")}["HWTC00000067"]
        self.assertEqual((cortada["estado"], cortada["causa"]), ("offline", "desactivada en la OLT (antes: LOSi/LOBi)"))
        self.assertEqual(api.tipo_causa(cortada["causa"]), "corte")
        olt.desactivar("HWTC00000067", False)
        olt.volver("HWTC00000067")
        # Aparece una ONT: aunque la lectura sea rápida, se lee de quién es.
        olt.agregar(5, 999, "#999 Nueva")
        tres = api.leer_huawei(eq, dos, completa=False)
        self.assertIn("HWTC000003E7", {m["sn"] for m in api.medidas_directas(tres, "Prueba")})
        # Una OLT que nombra de otra manera sus puertos PON: salen igual, por su número de interfaz.
        olt.nombre_pon = "Huawei-MA5800-GPON_UNI"
        cuatro = api.leer_huawei(eq)
        self.assertEqual(sum(1 for p in cuatro["puertos"].values() if p["tipo"] == "pon"), 16)  # los que tienen módulo
        self.assertEqual({m["sn"]: m for m in api.medidas_directas(cuatro, "Prueba")}["HWTC00000065"]["interfaz"], "0/1/0")
        self.assertEqual(api.placas_de_lectura(cuatro)[1]["puertos"][2]["interfaz"], "0/1/2")
        olt.nombre_pon = "GPON 0/{slot}/{puerto}"
        # Una OLT a la que no le entran 40 filas en una respuesta (contesta tooBig): se le pide de a menos y se lee igual.
        olt.tope = 12
        antes = olt.pedidos
        cinco = api.leer_huawei(eq)
        self.assertEqual(len(cinco["onts"]), 13)
        self.assertEqual(sum(1 for p in cinco["puertos"].values() if p["tipo"] == "pon"), 32)
        self.assertEqual(len(cinco["placas"]), 5)
        self.assertEqual(cinco["notas"], [])
        self.assertLess(olt.pedidos - antes, 200)
        olt.tope = 0
        # Con otra comunidad, la OLT no contesta.
        mala = api.equipo_de({"id": "abcdef02", "host": "127.0.0.1", "snmp": {"puerto": olt.puerto, "community": "x"}})
        with self.assertRaises(api.IntegracionError) as ctx:
            with api.Snmp(mala["host"], mala["snmp"]["puerto"], "x", espera=0.3) as s:
                s.get([api.SYS_NOMBRE])
        self.assertEqual(str(ctx.exception), "no respondió por SNMP")

    def test_cargar_una_olt(self):
        red = self.red("Carga")
        # Solo quien administra: acá entran la comunidad y la clave.
        code, data = self.pedir("POST", "/api/olt/equipos", {"red": red, "equipo": self.equipo()}, redes=str(red))
        self.assertEqual(code, 403, data)
        code, _ = self.pedir("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo()}, redes=str(red))
        self.assertEqual(code, 403)
        for mal, falta in (({"host": ""}, "dirección"), ({"host": "http://10.0.0.1"}, "dirección"), ({"host": "10.0.0.1 x"}, "dirección"),
                           ({"nombre": ""}, "nombre"), ({"snmp_puerto": 70000}, "puerto"), ({"modelo": "ZX-1"}, "modelo"),
                           ({"consola": "rsh"}, "consola"), ({"utc": "tres"}, "hora"), ({"comunidad": "a\nb"}, "comunidad")):
            code, data = self.pedir("POST", "/api/olt/equipos", {"red": red, "equipo": self.equipo(**mal)})
            self.assertEqual(code, 400, mal)
            self.assertIn(falta, data["error"].lower(), mal)
        eq_id = self.cargar(red)
        code, data = self.pedir("POST", "/api/olt/equipos", {"red": red, "equipo": self.equipo(nombre="olt centro")})
        self.assertEqual(code, 400)
        self.assertIn("ya hay una olt con ese nombre", data["error"].lower())
        # El archivo queda solo para el servicio, con la comunidad y la clave adentro.
        self.assertEqual(stat.S_IMODE(os.stat(self.config).st_mode), 0o600)
        guardado = api.leer_config(self.config)["redes"][str(red)]["olts"][0]
        self.assertEqual((guardado["snmp"]["community"], guardado["consola"]["clave"]), (COMUNIDAD, CLAVE))
        # Y no vuelven a salir: ni para quien administra.
        code, texto = self.pedir("GET", f"/api/olt?red={red}", crudo=True)
        self.assertEqual(code, 200)
        self.assertNotIn(COMUNIDAD, texto)
        self.assertNotIn(CLAVE, texto)
        equipos = json.loads(texto)["equipos"]
        self.assertEqual(len(equipos), 1)
        self.assertEqual(equipos[0]["conexion"], {
            "host": "127.0.0.1", "modelo": "", "snmp_puerto": self.olt.puerto, "tiene_comunidad": True, "consola": "telnet",
            "consola_puerto": self.olt.telnet, "usuario": "traza", "tiene_clave": True, "utc": -180, "leer": True, "panel": None})
        # Quien no administra ve la OLT, no cómo se llega a ella.
        otro = self.ok("GET", f"/api/olt?red={red}", redes=str(red))
        self.assertFalse(otro["administra"])
        self.assertNotIn("conexion", otro["equipos"][0])
        # Cambiarla sin escribir la comunidad ni la clave las conserva; con otro usuario, la clave vieja no sirve más.
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(nombre="OLT Sur", comunidad="", clave="")})
        guardado = api.leer_config(self.config)["redes"][str(red)]["olts"][0]
        self.assertEqual((guardado["nombre"], guardado["snmp"]["community"], guardado["consola"]["clave"]), ("OLT Sur", COMUNIDAD, CLAVE))
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(usuario="otro", comunidad="nueva", clave="")})
        guardado = api.leer_config(self.config)["redes"][str(red)]["olts"][0]
        self.assertEqual((guardado["snmp"]["community"], guardado["consola"]["usuario"], guardado["consola"]["clave"]),
                         ("nueva", "otro", ""))
        code, _ = self.pedir("PUT", "/api/olt/equipos/ffffffff", {"red": red, "equipo": self.equipo()})
        self.assertEqual(code, 404)
        # Lo guardado no se le manda a otro lado: si cambia la dirección o el puerto, hay que escribirlo de nuevo
        # (si no, alcanzaría con apuntar la OLT a otro equipo para llevarse la comunidad o la clave).
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(clave=CLAVE, comunidad=COMUNIDAD)})
        for cambio, falta in (({"host": "127.0.0.2"}, "comunidad"), ({"snmp_puerto": 1161}, "comunidad"),
                              ({"host": "127.0.0.2", "comunidad": "x"}, "clave"), ({"consola_puerto": 2323}, "clave"),
                              ({"consola": "ssh", "consola_puerto": self.olt.telnet}, "clave")):
            for ruta, metodo, cuerpo in ((f"/api/olt/equipos/{eq_id}", "PUT", {}), ("/api/olt/equipos/probar", "POST", {"id": eq_id})):
                code, data = self.pedir(metodo, ruta, {"red": red, **cuerpo, "equipo": self.equipo(**{"comunidad": "", "clave": "", **cambio})})
                self.assertEqual(code, 400, (cambio, ruta))
                self.assertIn(f"escribí de nuevo la {falta}", data["error"], (cambio, ruta))
        guardado = api.leer_config(self.config)["redes"][str(red)]["olts"][0]
        self.assertEqual((guardado["host"], guardado["snmp"]["community"], guardado["consola"]["clave"]), ("127.0.0.1", COMUNIDAD, CLAVE))
        # En otra red no se toca.
        otra = self.red("Carga B")
        code, _ = self.pedir("DELETE", f"/api/olt/equipos/{eq_id}?red={otra}")
        self.assertEqual(code, 404)
        self.ok("DELETE", f"/api/olt/equipos/{eq_id}?red={red}")
        self.assertEqual(self.ok("GET", f"/api/olt?red={red}")["equipos"], [])
        self.assertNotIn(str(red), api.leer_config(self.config)["redes"])

    def test_probar_la_conexion(self):
        red = self.red("Prueba de conexión")
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo()})
        snmp, consola = data["pruebas"]
        self.assertTrue(snmp["ok"], snmp)
        self.assertEqual(snmp["titulo"], f"Lectura por SNMP (UDP {self.olt.puerto})")
        datos = dict(snmp["datos"])
        self.assertEqual(datos["Nombre"], "OLT-DE-PRUEBA")
        self.assertEqual(datos["Puertos PON"], "32")
        self.assertEqual(datos["ONT"], "12 (12 en línea)")
        self.assertIn("H901GPHF en 1", datos["Placas"])
        self.assertIn("3,2 dBm en 0/1/0", datos["Potencia que emiten los puertos"])
        self.assertEqual(data["detectado"], {"nombre": "OLT-DE-PRUEBA", "modelo": "MA5800-X2"})
        self.assertTrue(consola["ok"], consola)
        self.assertIn("Entró con el usuario «traza»", consola["texto"])
        antes = self.olt.sesiones
        # Con la comunidad y la clave equivocadas: dice qué revisar, y no entra.
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(comunidad="otra", clave="mala")})
        snmp, consola = data["pruebas"]
        self.assertFalse(snmp["ok"])
        self.assertEqual(snmp["texto"], "La OLT no respondió por SNMP.")
        self.assertEqual(len(snmp["pistas"]), 3)
        self.assertIn("127.0.0.1", snmp["pistas"][1])
        self.assertFalse(consola["ok"])
        self.assertEqual(consola["texto"], "La OLT no aceptó el usuario o la clave.")
        self.assertEqual(self.olt.sesiones, antes)
        # Sin consola, se prueba solo la lectura; sin usuario, solo que el puerto responda.
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(consola="")})
        self.assertEqual([p["que"] for p in data["pruebas"]], ["snmp"])
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(usuario="", clave="")})
        self.assertTrue(data["pruebas"][1]["ok"])
        self.assertTrue(data["pruebas"][1]["parcial"])
        # Un puerto donde no hay nada.
        libre = puerto_libre()
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(consola_puerto=libre, snmp_puerto=libre)})
        self.assertFalse(data["pruebas"][0]["ok"])
        self.assertIn("rechazó", data["pruebas"][1]["texto"])
        self.assertTrue(data["pruebas"][1]["pistas"])
        # De una OLT ya cargada, la prueba usa lo guardado si no se escribe de nuevo.
        eq_id = self.cargar(red)
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "id": eq_id, "equipo": self.equipo(comunidad="", clave="")})
        self.assertTrue(data["pruebas"][0]["ok"])
        self.assertTrue(data["pruebas"][1]["ok"])
        self.assertNotIn(COMUNIDAD, json.dumps(data))
        self.assertNotIn(CLAVE, json.dumps(data))

    def test_tablero_de_una_olt_directa(self):
        olt = OltFalsa(api, community=COMUNIDAD)
        self.addCleanup(olt.cerrar)
        red = self.red("Directa")
        self.assertEqual(self.ok("GET", f"/api/integracion?red={red}"), {"wispro": False, "panel": False})
        eq_id = self.cargar(red, olt, consola="")
        self.assertEqual(self.ok("GET", f"/api/integracion?red={red}"), {"wispro": False, "panel": True})
        # Recién cargada: todavía no se leyó.
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["errores"], ["OLT Centro: se está leyendo por primera vez."])
        self.assertEqual(data["onts"], [])
        self.leer(red)
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["errores"], [])
        self.assertEqual(data["olts"], ["OLT Centro"])
        r = data["resumen"]
        self.assertEqual((r["onts"], r["en_linea"], r["caidas"]), (12, 12, 0))
        self.assertEqual([p["interfaz"] for p in data["pon"]], ["0/1/0", "0/1/1", "0/1/2", "0/1/3"])
        self.assertEqual(data["pon"][0]["tx"], 3.2)
        ont = data["onts"][0]
        self.assertEqual((ont["panel_id"], ont["sn"], ont["interfaz"], ont["rx"], ont["nivel"], ont["distancia"]),
                         (None, "HWTC00000065", "0/1/0", -18.5, "bien", 800))
        (equipo,) = data["equipos"]
        self.assertEqual((equipo["id"], equipo["origen"], equipo["chasis"], equipo["registrado"], equipo["error"]),
                         (eq_id, "directa", "X2", True, None))
        self.assertEqual([(p["slot"], p["nombre"], p["rol"], len(p["puertos"])) for p in equipo["placas"]],
                         [(0, "H901PISB", "energia", 0), (1, "H901GPHF", "pon", 16), (2, "H902GPSF", "pon", 16),
                          (3, "H901MPSC", "control", 4), (4, "H901MPSC", "control", 4)])
        # Un cliente del mapa con esa ONT anotada: la señal lo encuentra.
        cliente = self.ok("POST", "/api/elementos", {"red": red, "tipo": "cliente", "nombre": "Ana", "lon": -58.17, "lat": -26.17,
                                                     "datos": {"ont": "HWTC00000065"}}, status=201)["elemento"]
        estados = self.ok("GET", f"/api/integracion/estados?red={red}")
        self.assertEqual(estados["clientes"][str(cliente["id"])]["rx"], -18.5)
        # Tres ONT de un puerto se quedan sin luz: novedad, con las ONT por su número de serie.
        historia = api.Handler.historia
        for sn in ("HWTC00000065", "HWTC00000066", "HWTC00000067"):
            olt.caer(sn, causa=2)
        time.sleep(1.1)  # otra lectura, otro instante
        self.leer(red)
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["resumen"]["caidas"], 3)
        novedad = next(n for n in data["novedades"] if n["tipo"] == "pon-caido")
        self.assertEqual((novedad["interfaz"], novedad["motivo"], novedad["onts"], sorted(novedad["sns"])),
                         ("0/1/0", "fibra", [], ["HWTC00000065", "HWTC00000066", "HWTC00000067"]))
        # La historia de una ONT leída directo sale de lo que traza anotó.
        t = int(time.time())
        c = historia.conn()
        c.executemany("INSERT INTO lecturas (red, sn, t, rx) VALUES (?, ?, ?, ?)",
                      [(red, "HWTC00000068", t - t % 900 - 900 * i, -20.0 - i * 0.01) for i in range(1, 300)])
        c.execute("INSERT INTO eventos (red, t, sn, olt, pon, tipo, causa) VALUES (?, ?, 'HWTC00000068', 'OLT Centro', '0/1/1', 'cae', 'LOSi/LOBi')",
                  (red, t - 7200))
        serie = self.ok("GET", f"/api/olt/ont?red={red}&sn=HWTC00000068&horas=168")
        self.assertGreater(len(serie["puntos"]), 40)
        self.assertEqual(serie["eventos"], [{"cuando": api.iso_de(t - 7200), "tipo": "offline", "causa": "LOSi/LOBi"}])
        self.assertAlmostEqual(serie["tendencia"]["db_semana"], 6.72, delta=0.3)  # 0,01 dB cada 15 minutos
        code, _ = self.pedir("GET", f"/api/olt/ont?red={red}&sn=HWTC99999999")
        self.assertEqual(code, 404)
        otra = self.red("Directa B")
        code, _ = self.pedir("GET", f"/api/olt/ont?red={otra}&sn=HWTC00000068")
        self.assertEqual(code, 404)
        # El tráfico de cada puerto queda anotado (hace falta una segunda lectura para saber el ritmo).
        time.sleep(5.2)
        self.leer(red)
        dp = api.Handler.integraciones.datos_panel(red)[0]
        historia.anotar(red, dp)
        trafico = self.ok("GET", f"/api/olt/trafico?red={red}&olt=OLT%20Centro&puerto=pon:0/1/1&horas=24")
        (punto,) = trafico["puntos"]
        self.assertAlmostEqual(punto["sale"], 120e6, delta=6e6)  # tres ONT a 40 Mb/s
        self.assertAlmostEqual(punto["entra"], 12e6, delta=1e6)
        code, _ = self.pedir("GET", f"/api/olt/trafico?red={red}&olt=x&puerto=../../etc")
        self.assertEqual(code, 400)
        # La OLT deja de contestar: queda lo último leído, con el aviso.
        olt.muda = True
        api.Handler.integraciones.leer_directas([red], minimo=0)
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(len(data["errores"]), 1)
        self.assertRegex(data["errores"][0], r"^OLT Centro: no respondió por SNMP; se muestra lo leído ")
        self.assertEqual(data["resumen"]["onts"], 12)
        self.assertEqual(data["equipos"][0]["error"], "no respondió por SNMP")
        # En pausa: no se lee más y la red queda sin OLT de dónde leer.
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(olt, consola="", leer=False)})
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["configurada"]["panel"], False)
        self.assertEqual(data["equipos"][0]["error"], "no se lee: está en pausa")

    def test_placas_del_nodo_vinculadas(self):
        """La placa de OLT de la carta de un nodo, vinculada con una placa real: lo que la API le da de
        cada puerto, qué se acepta al vincular y que una placa real va una sola vez por red."""
        olt = OltFalsa(api, community=COMUNIDAD)
        self.addCleanup(olt.cerrar)
        red = self.red("Placas")
        eq_id = self.cargar(red, olt, consola="")
        self.assertEqual(self.ok("GET", f"/api/integracion/estados?red={red}")["olts"],
                         [{"red": red, "id": eq_id, "nombre": "OLT Centro", "modelo": None, "leido": None,
                           "error": "se está leyendo por primera vez", "placas": []}])
        self.leer(red)
        (de_carta,) = self.ok("GET", f"/api/integracion/estados?red={red}")["olts"]
        self.assertEqual((de_carta["id"], de_carta["nombre"], de_carta["modelo"], de_carta["error"]), (eq_id, "OLT Centro", "MA5800-X2 / EA5800-X2", None))
        self.assertIsNotNone(de_carta["leido"])
        # Solo las placas PON (ni la de energía ni las de control), cada una con su chasis/slot y sus 16 puertos desde el 0.
        self.assertEqual([(x["placa"], x["slot"], x["nombre"], x["estado"], x["desde"], len(x["puertos"])) for x in de_carta["placas"]],
                         [("0/1", 1, "H901GPHF", "normal", 0, 16), ("0/2", 2, "H902GPSF", "normal", 0, 16)])
        cero = de_carta["placas"][0]["puertos"][0]
        self.assertEqual((cero["n"], cero["interfaz"], cero["estado"], cero["tx"], cero["onts"], cero["en_linea"], cero["fibra"],
                          cero["nivel"], cero["rx_min"]), (0, "0/1/0", "up", 3.2, 3, 3, 0, "bien", -20.7))
        self.assertAlmostEqual(cero["rx_prom"], -19.6, delta=0.05)
        libre = de_carta["placas"][0]["puertos"][9]  # un puerto sin ONT: lo que se lee del puerto y nada más
        self.assertEqual((libre["n"], libre["interfaz"], "onts" in libre, "nivel" in libre), (9, "0/1/9", False, False))

        nodo = self.ok("POST", "/api/elementos", {"red": red, "tipo": "nodo", "nombre": "Central", "lon": -58.17, "lat": -26.17},
                       status=201)["elemento"]

        def placa(status=201, elemento=nodo, **datos):
            code, data = self.pedir("POST", "/api/equipos", {"elemento": elemento["id"], "tipo": "olt", "nombre": datos.pop("nombre", "Placa"),
                                                             "salidas": 16, "datos": {"desde": 0, **datos}})
            self.assertEqual(code, status, data)
            return data["equipos"][0] if status == 201 else data

        uno = placa(nombre="Placa 1", olt="OLT Centro", olt_id=eq_id, placa="0/1", potencia=4)
        self.assertEqual(uno["datos"], {"desde": 0, "olt": "OLT Centro", "olt_id": eq_id, "placa": "0/1", "potencia": 4})
        # Lo que no es un vínculo: falta la OLT o la placa, o están mal escritas.
        for datos in ({"placa": "0/2"}, {"olt": "OLT Centro"}, {"olt": "OLT Centro", "placa": "0/"}, {"olt": "OLT Centro", "placa": 2},
                      {"olt": "OLT Centro", "placa": "slot 2"}, {"olt": 7, "placa": "0/2"}, {"olt": "x" * 81, "placa": "0/2"},
                      {"olt": "OLT Centro", "placa": "0/2", "olt_id": "../etc"}, {"olt_id": eq_id}):
            with self.subTest(datos=datos):
                self.assertIn("error", placa(400, **datos))
        # Una placa real, una sola vez por red: ni en este nodo ni en otro, aunque la OLT se nombre con otras
        # mayúsculas o haya cambiado de nombre (se la reconoce por su número).
        otro_nodo = self.ok("POST", "/api/elementos", {"red": red, "tipo": "nodo", "nombre": "Norte", "lon": -58.18, "lat": -26.18},
                            status=201)["elemento"]
        error = placa(409, olt="OLT Centro", placa="0/1")["error"]
        self.assertEqual(error, "La placa 0/1 de OLT Centro ya está en el mapa: es «Placa 1», en Central.")
        placa(409, elemento=otro_nodo, olt="olt centro", placa="0/1")
        placa(409, elemento=otro_nodo, olt="OLT con otro nombre", olt_id=eq_id, placa="0/1")
        dos = placa(nombre="Placa 2", elemento=otro_nodo, olt="OLT Centro", olt_id=eq_id, placa="0/2")
        placa(nombre="De otra OLT", elemento=otro_nodo, olt="OLT Sur", placa="0/1")  # el mismo slot de otra OLT sí
        suelta = placa(nombre="Sin vincular")
        self.assertEqual(suelta["datos"], {"desde": 0})
        # Vincular una ya cargada (Editar): a una placa ocupada no; guardarla como está, sí.
        code, data = self.pedir("PUT", f"/api/equipos/{suelta['id']}", {"datos": {"desde": 0, "olt": "OLT Centro", "olt_id": eq_id, "placa": "0/2"},
                                                                       "version": suelta["version"]})
        self.assertEqual((code, data["error"]), (409, "La placa 0/2 de OLT Centro ya está en el mapa: es «Placa 2», en Norte."))
        uno = self.ok("PUT", f"/api/equipos/{uno['id']}", {"nombre": "Placa uno", "version": uno["version"]})["equipos"][0]
        self.assertEqual(uno["datos"]["placa"], "0/1")
        # Al borrar la placa del mapa (o al desvincularla), la real queda libre para otra.
        self.ok("DELETE", f"/api/equipos/{dos['id']}?version={dos['version']}")
        suelta = self.ok("PUT", f"/api/equipos/{suelta['id']}", {"datos": {"desde": 0, "olt": "OLT Centro", "olt_id": eq_id, "placa": "0/2"},
                                                               "version": suelta["version"]})["equipos"][0]
        self.assertEqual(suelta["datos"]["placa"], "0/2")
        uno = self.ok("PUT", f"/api/equipos/{uno['id']}", {"datos": {"desde": 0}, "version": uno["version"]})["equipos"][0]
        self.assertEqual(uno["datos"], {"desde": 0})
        placa(nombre="Otra vez la 1", olt="OLT Centro", olt_id=eq_id, placa="0/1")
        # En otra red, la misma OLT y la misma placa no molestan (cada red, lo suyo).
        otra = self.red("Placas B")
        nodo_b = self.ok("POST", "/api/elementos", {"red": otra, "tipo": "nodo", "nombre": "B", "lon": -58.2, "lat": -26.2},
                         status=201)["elemento"]
        placa(elemento=nodo_b, olt="OLT Centro", placa="0/1")
        self.assertEqual(self.ok("GET", f"/api/integracion/estados?red={otra}")["olts"], [])  # y esa red no ve la OLT de esta
        # Un puerto se queda sin luz: la carta lo ve caído, con el motivo.
        for sn in ("HWTC00000065", "HWTC00000066", "HWTC00000067"):
            olt.caer(sn, causa=2)
        self.leer(red)
        cero = self.ok("GET", f"/api/integracion/estados?red={red}")["olts"][0]["placas"][0]["puertos"][0]
        self.assertEqual((cero["onts"], cero["en_linea"], cero["fibra"], cero["energia"], cero["nivel"], cero["rx_prom"]),
                         (3, 0, 3, 0, "caido", None))
        self.assertIsNotNone(cero["ultima_caida"])

    def test_la_familia_ma5600t(self):
        """Una MA5680T (y sus hermanas): se lee con las mismas tablas y se reconoce su chasis."""
        olt = OltFalsa(api, community=COMUNIDAD, placas=chasis_ma5680t(), nombre="MA5680T")
        self.addCleanup(olt.cerrar)
        red = self.red("Familia anterior")
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(olt, consola="")})
        (snmp,) = data["pruebas"]
        self.assertTrue(snmp["ok"], snmp)
        self.assertNotIn("parcial", snmp)
        datos = dict(snmp["datos"])
        self.assertEqual(datos["Chasis"], "MA5680T de 21 pulgadas (ETSI) (por dónde tiene las placas)")
        self.assertEqual(datos["Puertos PON"], "28")  # una placa de 16, una de 8 y una de 4
        self.assertEqual(datos["Identificador"], "1.3.6.1.4.1.2011.2.999")
        for placa in ("H801CITD en 0", "H805GPFD en 1", "H801SCUN en 9", "H801X2CS en 19", "H801PRTE en 22"):
            self.assertIn(placa, datos["Placas"])
        self.assertEqual(data["detectado"], {"nombre": "MA5680T", "modelo": "MA5680T-ETSI"})
        # Si se eligió otro modelo, la prueba lo dice.
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(olt, consola="", modelo="MA5800-X17")})
        self.assertEqual(dict(data["pruebas"][0]["datos"])["Chasis"],
                         "MA5680T de 21 pulgadas (ETSI) (por dónde tiene las placas; el modelo elegido es otro: MA5800-X17)")
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(olt, consola="", modelo="MA5600T-ETSI")})
        self.assertEqual(dict(data["pruebas"][0]["datos"])["Chasis"], "MA5600T de 21 pulgadas (ETSI) (por dónde tiene las placas)")
        # Cargada sin elegir el modelo: el tablero la entrega con su chasis y cada placa con su papel y sus puertos.
        eq_id = self.cargar(red, olt, consola="", nombre="OLT Carcarañá")
        self.leer(red)
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["errores"], [])
        self.assertEqual(data["resumen"]["onts"], 12)
        (equipo,) = data["equipos"]
        self.assertEqual((equipo["id"], equipo["chasis"], equipo["chasis_nombre"], equipo["modelo"]),
                         (eq_id, "T21", "MA5600T / MA5680T de 21 pulgadas (ETSI)", None))
        self.assertEqual([(p["slot"], p["nombre"], p["rol"], len(p["puertos"])) for p in equipo["placas"]],
                         [(0, "H801CITD", "interfaz", 0), (1, "H805GPFD", "pon", 16), (2, "H802GPBD", "pon", 8), (3, "H801GPBC", "pon", 4),
                          (9, "H801SCUN", "control", 4), (10, "H801SCUN", "control", 4), (19, "H801X2CS", "uplink", 2),
                          (20, "H801GICF", "uplink", 2), (21, "H801PRTE", "energia", 0), (22, "H801PRTE", "energia", 0)])
        placas = {p["slot"]: p for p in equipo["placas"]}
        self.assertEqual([p["estado"] for p in placas[19]["puertos"]], ["up", "ausente"])
        self.assertEqual((placas[1]["puertos"][0]["interfaz"], placas[1]["puertos"][0]["tx"]), ("0/1/0", 3.2))
        self.assertEqual([p["interfaz"] for p in data["pon"]], ["0/1/0", "0/1/1", "0/1/2", "0/1/3"])
        self.assertNotIn("nota", equipo)
        # Con el modelo elegido, se la nombra como se eligió.
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(olt, consola="", nombre="OLT Carcarañá",
                                                                                    comunidad="", modelo="MA5680T-ETSI")})
        (equipo,) = self.ok("GET", f"/api/olt?red={red}")["equipos"]
        self.assertEqual((equipo["chasis"], equipo["chasis_nombre"], equipo["modelo"]),
                         ("T21", "MA5680T de 21 pulgadas (ETSI)", "MA5680T-ETSI"))
        self.assertNotIn("nota", equipo)
        # Con un modelo que no es el que dicen sus placas: se dibuja el elegido, con el aviso.
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(olt, consola="", nombre="OLT Carcarañá",
                                                                                    comunidad="", modelo="MA5800-X17")})
        (equipo,) = self.ok("GET", f"/api/olt?red={red}")["equipos"]
        self.assertEqual((equipo["chasis"], equipo["chasis_dudoso"]), ("X17", True))
        self.assertEqual(equipo["nota"], "Por dónde tiene las placas de control y de energía parece MA5600T / MA5680T de 21 pulgadas (ETSI), "
                                         "y el modelo indicado es MA5800-X17: el dibujo puede no ser el suyo.")
        # Las otras tres: la de 19 pulgadas, la MA5683T y la MA5608T (con una placa de energía o con dos).
        for juego, chasis, pon in ((chasis_ma5680t_iec(), "T19", 24), (chasis_ma5683t(), "T6", 24),
                                   (chasis_ma5608t(), "T2", 24), (chasis_ma5608t(dos_fuentes=True), "T2", 24)):
            otra = OltFalsa(api, community=COMUNIDAD, placas=juego, puertos_con_onts=1)
            try:
                eq = api.equipo_de({"id": "abcdef03", "nombre": "Otra", "host": "127.0.0.1",
                                    "snmp": {"puerto": otra.puerto, "community": COMUNIDAD}})
                lectura = api.leer_huawei(eq)
                placas = api.placas_de_lectura(lectura)
                self.assertEqual(api.chasis_de(None, placas), chasis, juego)
                self.assertEqual({p["slot"]: p["nombre"] for p in placas}, juego)
                self.assertEqual(sum(len(p["puertos"]) for p in placas if p["rol"] == "pon"), pon, juego)
                self.assertEqual(len(api.medidas_directas(lectura, "Otra")), 3)
                prueba = api.probar_snmp(eq)
                self.assertEqual(prueba["modelo"], api.modelo_de(chasis), juego)
            finally:
                otra.cerrar()
        # Una OLT que dice ser una MA5680T y no entrega sus placas: no se adivina cuál de las dos es; se elige.
        olt.sin_placas = True
        data = self.ok("POST", "/api/olt/equipos/probar", {"red": red, "equipo": self.equipo(olt, consola="")})
        (snmp,) = data["pruebas"]
        self.assertTrue(snmp["parcial"])
        self.assertIn("no entregó las placas", snmp["texto"])
        self.assertIn("MA5680T", snmp["pistas"][0])
        self.assertEqual(dict(snmp["datos"])["Chasis"], "dice ser una MA5680T, pero sin sus placas de control y de energía "
                                                        "no se sabe si es la de 21 o la de 19 pulgadas: elegí el modelo")
        self.assertIsNone(data["detectado"]["modelo"])
        # (con otra zona horaria la lectura empieza de nuevo, completa; sin las placas guardadas de antes,
        # como una OLT que nunca las entregó)
        guardadas = os.path.join(os.path.dirname(self.config), "olt-placas.json")
        if os.path.exists(guardadas):
            os.remove(guardadas)
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(olt, consola="", nombre="OLT Carcarañá",
                                                                                    comunidad="", utc=-240)})
        self.leer(red)
        (equipo,) = self.ok("GET", f"/api/olt?red={red}")["equipos"]
        self.assertEqual((equipo["chasis"], equipo["chasis_nombre"]), (None, None))
        self.assertEqual([(p["slot"], p["nombre"], p["rol"]) for p in equipo["placas"] if p["rol"] == "pon"],
                         [(1, None, "pon"), (2, None, "pon"), (3, None, "pon")])
        self.ok("PUT", f"/api/olt/equipos/{eq_id}", {"red": red, "equipo": self.equipo(olt, consola="", nombre="OLT Carcarañá",
                                                                                    comunidad="", utc=-240, modelo="MA5680T-IEC")})
        (equipo,) = self.ok("GET", f"/api/olt?red={red}")["equipos"]
        self.assertEqual((equipo["chasis"], equipo["chasis_nombre"]), ("T19", "MA5680T de 19 pulgadas (IEC)"))

    def test_las_placas_no_se_pierden(self):
        """Si en una lectura completa la OLT no entrega la tabla de sus placas (se cortó, no
        contestó a tiempo), el chasis no se pierde: quedan las de la lectura anterior. Y si la
        API se reinicia, las de la última lectura buena, guardadas en disco."""
        olt = OltFalsa(api, community=COMUNIDAD, placas=chasis_ma5680t_iec())
        self.addCleanup(olt.cerrar)
        red = self.red("Placas que no se pierden")
        eq_id = self.cargar(red, olt, consola="")
        self.leer(red)
        (equipo,) = self.ok("GET", f"/api/olt?red={red}")["equipos"]
        antes = [(p["slot"], p["nombre"]) for p in equipo["placas"] if p["nombre"]]
        self.assertTrue(antes)
        self.assertEqual(equipo["chasis"], "T19")
        guardadas = os.path.join(os.path.dirname(self.config), "olt-placas.json")
        with open(guardadas, encoding="utf-8") as fh:
            self.assertIn(f"{eq_id}@127.0.0.1", json.load(fh))
        # La tabla de placas no llega en la lectura completa siguiente: quedan las de antes.
        olt.sin_placas = True
        integ = api.Handler.integraciones
        for e in integ._lecturas.values():
            if e["lectura"]:
                e["lectura"]["mono_completa"] = None
        self.leer(red)
        (equipo,) = self.ok("GET", f"/api/olt?red={red}")["equipos"]
        self.assertEqual([(p["slot"], p["nombre"]) for p in equipo["placas"] if p["nombre"]], antes)
        self.assertEqual(equipo["chasis"], "T19")
        # La API se reinicia (lo leído en memoria se pierde) y la OLT sigue sin entregarlas: salen del disco.
        api.Handler.integraciones = api.Integraciones(self.config)
        self.addCleanup(setattr, api.Handler, "integraciones", integ)
        self.leer(red)
        todo = self.ok("GET", f"/api/olt?red={red}")
        (equipo,) = todo["equipos"]
        self.assertEqual([(p["slot"], p["nombre"]) for p in equipo["placas"] if p["nombre"]], antes)
        self.assertEqual(equipo["chasis"], "T19")
        self.assertIn("se muestran las placas de la lectura anterior", json.dumps(todo, ensure_ascii=False))
        olt.sin_placas = False

    def test_trafico_de_los_puertos_pon(self):
        """El tráfico de cada puerto PON: de los contadores estándar (MA5800) o, si esos no se mueven,
        de la tabla de Huawei (MA5680T y su familia). El de los puertos de subida, siempre de los estándar."""
        olts = {modo: OltFalsa(api, community=COMUNIDAD, placas=chasis_ma5680t_iec(), trafico=modo) for modo in ("estandar", "huawei", "ambos")}
        for olt in olts.values():
            self.addCleanup(olt.cerrar)
        eqs = {modo: api.equipo_de({"id": "abcdef0%d" % n, "nombre": modo, "host": "127.0.0.1",
                                    "snmp": {"puerto": olt.puerto, "community": COMUNIDAD}})
               for n, (modo, olt) in enumerate(olts.items())}
        primera = {modo: api.leer_huawei(eq) for modo, eq in eqs.items()}
        for lectura in primera.values():  # con una sola lectura todavía no hay ritmo
            self.assertTrue(all(p["entra"] is None and p["sale"] is None for p in lectura["puertos"].values()))
        time.sleep(5.3)
        for modo, eq in eqs.items():
            segunda = api.leer_huawei(eq, primera[modo], completa=False)
            placas = {p["slot"]: p for p in api.placas_de_lectura(segunda)}
            pon = placas[1]["puertos"][0]  # tres ONT en línea: 40 Mb/s de bajada y 4 de subida cada una
            self.assertAlmostEqual(pon["sale"], 120e6, delta=8e6, msg=modo)
            self.assertAlmostEqual(pon["entra"], 12e6, delta=1e6, msg=modo)
            sin_ont = placas[16]["puertos"][0]
            self.assertEqual((sin_ont["entra"], sin_ont["sale"]), (0, 0), modo)
            subida = placas[17]["puertos"][0]  # el de subida: por los contadores estándar, en los tres casos
            self.assertAlmostEqual(subida["entra"], 480e6, delta=30e6, msg=modo)
            self.assertAlmostEqual(subida["sale"], 48e6, delta=3e6, msg=modo)
            self.assertEqual(segunda["sin_trafico_pon"], False, modo)
            self.assertEqual(segunda["notas"], [], modo)
        # Lo que cuesta: dos tablas cortas más por lectura (las de los puertos PON), no una por puerto.
        antes = olts["huawei"].pedidos
        api.leer_huawei(eqs["huawei"], primera["huawei"], completa=False)
        self.assertLess(olts["huawei"].pedidos - antes, 20)

    def test_olt_del_panel_con_su_chasis(self):
        panel = Falso("panel")
        self.addCleanup(panel.cerrar)
        olt = OltFalsa(api, community=COMUNIDAD, placas=chasis_x17(), puertos_con_onts=0)
        self.addCleanup(olt.cerrar)
        p = panel.rutas
        p["/api/olts"] = lambda q, h: (200, [
            {"id": 1, "name": "ALVATIC-MA5800-01", "model": "MA5800-X17", "firmware": "V100R019", "host": "10.10.0.2",
             "last_poll_at": api.now_iso(), "last_error": None},
            {"id": 9, "name": "DE-OTRA-EMPRESA", "model": "MA5800-X7", "host": "10.9.9.9"}])
        p["/api/olts/1/onts"] = lambda q, h: (200, [] if int(q.get("offset", ["0"])[0]) else [
            {"id": 5, "slot": 18, "port": 0, "ont_id": 0, "sn": "4857544390BCF28A", "description": "#391 Gómez Ana",
             "run_state": "online", "rx_power_dbm": "-21.30", "last_seen": api.now_iso(), "distance_m": 1234}])
        p["/api/thresholds"] = lambda q, h: (200, {"gpon": {"warn": -25.0, "crit": -28.0, "high": -8.0}})
        p["/api/olts/1/chassis"] = lambda q, h: (200, {"olt_id": 1, "boards": (
            [{"slot_id": s, "board_name": None, "status": None, "role": None, "ports": []} for s in range(0, 9)]
            + [{"slot_id": 9, "board_name": "H903MPLA", "status": "Active_normal", "role": "control", "technology": None, "ports": []},
               {"slot_id": 10, "board_name": None, "status": None, "role": None, "ports": []},
               {"slot_id": 18, "board_name": "H901GPHF", "status": "Normal", "role": "pon", "technology": "gpon",
                "ports": [{"slot": 18, "port": n, "total": 1 if n == 0 else 0, "online": 1 if n == 0 else 0, "critical": 0, "warning": 0}
                          for n in range(16)]},
               {"slot_id": 20, "board_name": "H901PILA", "status": "Normal", "role": "power", "ports": []}])})
        p["/api/olts/1/interfaces"] = lambda q, h: (200, [
            {"id": 40, "if_index": 234954816, "if_name": "ethernet0/9/0", "slot": 9, "port": 0, "speed_mbps": 10000,
             "oper_status": "up", "is_uplink": True, "in_bps": 909000000.0, "out_bps": 54000000.0},
            {"id": 41, "if_index": 234954880, "if_name": "ethernet0/9/1", "slot": 9, "port": 1, "speed_mbps": 0,
             "oper_status": "notPresent", "is_uplink": True, "in_bps": None, "out_bps": None},
            # El slot 10 (la placa de control de reserva) está vacío, pero la OLT lista igual sus puertos.
            {"id": 44, "if_index": 234963008, "if_name": "ethernet0/10/0", "slot": 10, "port": 0, "speed_mbps": 0,
             "oper_status": "notPresent", "is_uplink": True, "in_bps": None, "out_bps": None},
            {"id": 50, "if_index": 4194451456, "if_name": "GPON 0/18/0", "slot": 18, "port": 0, "speed_mbps": 2500,
             "oper_status": "up", "is_uplink": False, "in_bps": 9500000.0, "out_bps": 172000000.0}])
        red = self.red("Con panel")
        data = api.leer_config(self.config)
        data["redes"].setdefault(str(red), {})["panel"] = {"url": panel.url, "olts": [1]}
        api.guardar_config(self.config, data)
        os.utime(self.config, ns=(time.time_ns(), time.time_ns() + 1))
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["errores"], [])
        (equipo,) = data["equipos"]  # la OLT de la otra empresa no aparece
        self.assertEqual((equipo["id"], equipo["nombre"], equipo["origen"], equipo["modelo"], equipo["chasis"], equipo["registrado"],
                          equipo["host_panel"]), ("p1", "ALVATIC-MA5800-01", "panel", "MA5800-X17", "X17", False, "10.10.0.2"))
        placas = {x["slot"]: x for x in equipo["placas"]}
        self.assertEqual(sorted(placas), [9, 18, 20])  # los slots vacíos no van
        self.assertEqual((placas[9]["rol"], placas[9]["estado"], placas[9]["detalle"], placas[9]["modo"]),
                         ("control", "normal", "Active_normal", "activa"))
        self.assertIsNone(placas[18]["modo"])
        self.assertEqual(placas[20]["rol"], "energia")
        subida = placas[9]["puertos"][0]
        self.assertEqual((subida["clave"], subida["estado"], subida["entra"], subida["uplink"]), ("eth:0/9/0", "up", 909000000.0, True))
        self.assertEqual(placas[9]["puertos"][1]["estado"], "ausente")
        self.assertEqual(len(placas[18]["puertos"]), 16)
        self.assertEqual((placas[18]["puertos"][0]["sale"], placas[18]["puertos"][1]["estado"]), (172000000.0, None))
        self.assertEqual((data["pon"][0]["sale"], data["pon"][0]["entra"], data["pon"][0]["tx"]), (172000000.0, 9500000.0, None))
        self.assertEqual(data["onts"][0]["distancia"], 1234.0)
        self.assertNotIn("host_panel", self.ok("GET", f"/api/olt?red={red}", redes=str(red))["equipos"][0])
        # Para la carta del nodo: de la OLT del panel, solo su placa PON, con lo que el panel sabe de cada puerto.
        (de_carta,) = self.ok("GET", f"/api/integracion/estados?red={red}")["olts"]
        self.assertEqual((de_carta["red"], de_carta["id"], de_carta["nombre"], de_carta["modelo"]), (red, "p1", "ALVATIC-MA5800-01", "MA5800-X17"))
        (pon,) = de_carta["placas"]
        self.assertEqual((pon["placa"], pon["slot"], pon["nombre"], pon["desde"], len(pon["puertos"])), ("0/18", 18, "H901GPHF", 0, 16))
        self.assertEqual(pon["puertos"][0], {"n": 0, "interfaz": "0/18/0", "estado": "up", "entra": 9500000.0, "sale": 172000000.0,
                                             "onts": 1, "en_linea": 1, "fibra": 0, "energia": 0, "cortadas": 0, "otras": 0, "criticas": 0,
                                             "rx_prom": -21.3, "rx_min": -21.3, "ultima_caida": None, "nivel": "bien"})
        self.assertEqual(pon["puertos"][5], {"n": 5, "interfaz": "0/18/5", "estado": None})  # sin ONT ni lectura del puerto
        # Se le carga la conexión a esa OLT: sus ONT siguen saliendo del panel y de la OLT se lee lo que el panel no da.
        code, data = self.pedir("POST", "/api/olt/equipos", {"red": red, "equipo": self.equipo(olt, consola="", panel=9)})
        self.assertEqual(code, 400)  # la 9 es de otra empresa
        eq_id = self.cargar(red, olt, consola="", panel=1, nombre="")
        self.leer(red)
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["errores"], [])
        self.assertEqual(data["resumen"]["onts"], 1)
        (equipo,) = data["equipos"]
        self.assertEqual((equipo["id"], equipo["nombre"], equipo["origen"], equipo["registrado"], equipo["conexion"]["panel"]),
                         (eq_id, "ALVATIC-MA5800-01", "panel", True, 1))
        placas = {x["slot"]: x for x in equipo["placas"]}
        self.assertEqual(placas[18]["puertos"][3]["tx"], 3.41)  # de la OLT, por SNMP
        self.assertEqual(data["pon"][0]["tx"], 3.2)
        (de_carta,) = self.ok("GET", f"/api/integracion/estados?red={red}")["olts"]
        self.assertEqual((de_carta["id"], de_carta["placas"][0]["puertos"][3]["tx"]), (eq_id, 3.41))  # y pasa a la carta
        # El historial anota el tráfico de los puertos, también el de subida.
        historia = api.Handler.historia
        historia.anotar(red, api.Handler.integraciones.datos_panel(red)[0])
        trafico = self.ok("GET", f"/api/olt/trafico?red={red}&olt=ALVATIC-MA5800-01&puerto=eth:0/9/0&horas=24")
        self.assertEqual([(x["entra"], x["sale"]) for x in trafico["puntos"]], [(909000000, 54000000)])
        # Si el panel dice que no puede leer la OLT, se ve.
        p["/api/olts"] = lambda q, h: (200, [{"id": 1, "name": "ALVATIC-MA5800-01", "model": "MA5800-X17",
                                             "last_poll_at": "2026-07-01T10:00:00Z", "last_error": "SNMP timeout",
                                             "last_error_at": api.now_iso()}])
        api.Handler.integraciones.olvidar(("panel", red))
        data = self.ok("GET", f"/api/olt?red={red}")
        self.assertEqual(data["equipos"][0]["error"], "el panel no puede leerla: SNMP timeout")

    def test_comando_ver(self):
        red = self.red("Comando")
        self.cargar(red)
        r = subprocess.run([sys.executable, API_PY, "--db", self.db, "integraciones", "ver"], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"OLT «OLT Centro»: 127.0.0.1 (SNMP en el puerto {self.olt.puerto}; consola por telnet en el {self.olt.telnet})", r.stdout)
        self.assertNotIn(COMUNIDAD, r.stdout)
        self.assertNotIn(CLAVE, r.stdout)
        r = subprocess.run([sys.executable, API_PY, "--db", self.db, "integraciones", "probar", "Comando"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OLT: 12 ONTs de OLT Centro", r.stdout)


if __name__ == "__main__":
    unittest.main()
