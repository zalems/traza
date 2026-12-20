#!/usr/bin/env python3
"""Pruebas de la sincronización con Wispro (0.18.0): la rutina que trae los
clientes de Wispro al mapa y los mantiene al día, y el paso de las cajas NAP de
traza a Wispro.

Levanta un Wispro falso que acepta GET (colecciones paginadas, 200 con el estado
en el cuerpo) y POST /naps, con datos que se cambian en cada prueba.

  python3 -m unittest discover -s pruebas -v
"""

import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_PY = os.path.join(RAIZ, "api", "ftth-api.py")
spec = importlib.util.spec_from_file_location("ftth_api_sinc", API_PY)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

TOKEN = "token-sinc-456"
U = "00000000-0000-4000-9000-{:012d}".format


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class WisproFalso:
    """Un Wispro con NAPs, contratos y clientes que la prueba cambia a gusto."""

    def __init__(self):
        self.naps, self.contratos, self.clientes = [], [], []
        self.creadas = []  # cuerpos de los POST /naps aceptados
        self.posts = 0
        self.caido = False
        self.pide_envoltorio = False  # True: solo acepta {"nap": {...}}
        self.rechazar = set()  # nombres de NAP que responde 422
        self.vacias = set()  # colecciones que responde vacías (una lectura incompleta)
        self.lento = 0.0  # segundos que tarda cada POST
        self._n = 0
        falso = self

        class H(BaseHTTPRequestHandler):
            def _responder(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                u = urlsplit(self.path)
                if falso.caido:
                    return self._responder(503, {"error": "caído"})
                if self.headers.get("Authorization") != TOKEN:
                    return self._responder(200, {"status": 401, "message": "Unauthorized"})
                items = {"/naps": falso.naps, "/contracts": falso.contratos, "/clients": falso.clientes,
                         "/olts": [{"id": U(900), "name": "OLT - CARCA"}]}.get(u.path)
                if items is None:
                    return self._responder(404, {"detail": "Not Found"})
                if u.path.strip("/") in falso.vacias:
                    items = []
                q = parse_qs(u.query)
                pagina = int(q.get("page", ["1"])[0])
                por = min(int(q.get("per_page", ["20"])[0]), 3)  # fuerza varias páginas
                total = max(1, -(-len(items) // por))
                self._responder(200, {"status": 200, "meta": {"pagination": {
                    "total_records": len(items), "total_pages": total, "current_page": pagina}},
                    "data": items[(pagina - 1) * por:pagina * por]})

            def do_POST(self):
                u = urlsplit(self.path)
                largo = int(self.headers.get("Content-Length") or 0)
                cuerpo = json.loads(self.rfile.read(largo) or b"{}")
                falso.posts += 1
                if falso.caido:
                    return self._responder(503, {"error": "caído"})
                if self.headers.get("Authorization") != TOKEN:
                    return self._responder(200, {"status": 401, "message": "Unauthorized"})
                if u.path != "/naps":
                    return self._responder(404, {"detail": "Not Found"})
                campos = cuerpo.get("nap") if falso.pide_envoltorio else cuerpo
                time.sleep(falso.lento)
                if isinstance(campos, dict) and campos.get("name") in falso.rechazar:
                    return self._responder(200, {"status": 422, "message": "Invalid record",
                                                 "errors": {"name": ["ya está en uso"]}})
                # Como el Wispro real (20-12-2026): name, latitude y longitude obligatorios, capacity > 0.
                campos_ok = campos if isinstance(campos, dict) else {}
                errores = {k: ["blank"] for k in ("longitude", "latitude", "name") if not campos_ok.get(k)}
                if not (isinstance(campos_ok.get("capacity"), int) and campos_ok["capacity"] > 0):
                    errores["capacity"] = ["greater_than"]
                if errores:
                    return self._responder(200, {"status": 400, "meta": {}, "message": "Invalid record", "errors": errores})
                falso._n += 1
                nap = {"id": U(5000 + falso._n), "public_id": 100 + falso._n, "name": campos["name"],
                       "details": campos.get("details"), "capacity": campos.get("capacity"), "olt_id": None,
                       "fbp": None, "latitude": str(campos.get("latitude")), "longitude": str(campos.get("longitude"))}
                falso.naps.append(nap)
                falso.creadas.append(campos)
                self._responder(200, {"status": 200, "data": nap})

            def log_message(self, *a):
                pass

        self.port = puerto_libre()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", self.port), H)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.port}"

    def cerrar(self):
        self.httpd.shutdown()
        self.httpd.server_close()


# Carcarañá
LAT0, LON0 = -32.8570, -61.1550


def nap_w(n, nombre, lat, lon, capacidad=16):
    return {"id": U(n), "public_id": n, "name": nombre, "capacity": capacidad, "olt_id": U(900), "fbp": None,
            "latitude": str(lat), "longitude": str(lon)}


def cliente_w(n, nombre):
    return {"id": U(100 + n), "public_id": 500 + n, "name": nombre}


def contrato_w(n, cliente, nap=None, sn=None, lat=None, lon=None, estado="enabled"):
    return {"id": U(200 + n), "public_id": 1000 + n, "client_id": U(100 + cliente), "state": estado,
            "nap_id": U(nap) if nap else None, "ont_serial_number": sn, "interface_gpon": None,
            "latitude": None if lat is None else str(lat), "longitude": None if lon is None else str(lon),
            "address_street": "Belgrano", "address_number": str(800 + n)}


class SincronizacionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = os.path.join(cls.tmp.name, "red.db")
        cls.config = os.path.join(cls.tmp.name, "integraciones.json")
        cls.store = api.Store(cls.db)
        api.Handler.store = cls.store
        api.Handler.integraciones = api.Integraciones(cls.config)
        api.Handler.secreto = ""
        cls.integ = api.Handler.integraciones
        cls.port = puerto_libre()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", cls.port), api.Handler)
        cls.httpd.daemon_threads = True
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.w = WisproFalso()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.w.cerrar()
        cls.tmp.cleanup()

    def setUp(self):
        # Cada prueba con sus redes: con la misma cuenta de Wispro en varias redes, cada una
        # trae solo lo de sus cajas (eso se prueba aparte).
        api.guardar_config(self.config, {"redes": {}})
        w = self.w
        w.caido, w.pide_envoltorio, w.posts, w.lento = False, False, 0, 0.0
        w.rechazar.clear()
        w.vacias.clear()
        w.creadas.clear()
        w.naps[:] = [nap_w(1, "C01", LAT0, LON0)]
        w.clientes[:] = [cliente_w(1, "Gómez Ana"), cliente_w(2, "Pereyra Luis"), cliente_w(3, "Sin Nada"),
                         cliente_w(4, "Candia Carmen")]
        w.contratos[:] = [
            contrato_w(1, 1, sn="HWTC00000001", lat=LAT0 - 0.003, lon=LON0 - 0.003),  # sin caja, con ubicación
            contrato_w(2, 2, nap=1, sn="HWTC00000002"),  # con caja, sin ubicación: al lado de la caja
            contrato_w(3, 3),  # sin caja ni ubicación: no se puede ubicar
            contrato_w(4, 4, nap=1, sn="HWTC00000004", lat=LAT0 + 0.0004, lon=LON0, estado="disabled"),
        ]

    # ------------------------------------------------------------- ayudas

    def red(self, nombre, sincronizar=True, naps=False, cada=None):
        red = self.ok("POST", "/api/redes", {"nombre": nombre}, status=201)["red"]["id"]
        data = api.leer_config(self.config)
        wispro = {"token": TOKEN, "url": self.w.url}
        if sincronizar:
            wispro["sincronizar"] = {"activo": True, "naps": naps}
            if cada is not None:
                wispro["sincronizar"]["cada_s"] = cada
        data["redes"][str(red)] = {"wispro": wispro}
        api.guardar_config(self.config, data)
        os.utime(self.config, ns=(time.time_ns(), time.time_ns() + 1))
        return red

    def pedir(self, method, path, body=None, redes=None):
        h = {"Host": "traza.ejemplo", "X-Usuario": "ana"}
        if redes is not None:
            h["X-Redes"] = redes
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.status, json.loads(res.read() or b"null")
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"null")

    def ok(self, method, path, body=None, status=200):
        code, data = self.pedir(method, path, body)
        self.assertEqual(code, status, data)
        return data

    def elemento(self, red, tipo, nombre, lon, lat, **datos):
        return self.ok("POST", "/api/elementos", {"red": red, "tipo": tipo, "nombre": nombre, "lon": lon, "lat": lat,
                                                  "datos": datos}, status=201)["elemento"]

    def clientes(self, red) -> dict:
        """{wispro_contrato o nombre: properties + coords} de los clientes de la red."""
        out = {}
        for f in self.ok("GET", f"/api/red?red={red}")["elementos"]["features"]:
            p = f["properties"]
            if p["tipo"] == "cliente":
                p = dict(p, coords=f["geometry"]["coordinates"])
                out[p["datos"].get("wispro_contrato") or p["nombre"]] = p
        return out

    def sinc(self, red):
        return self.integ.sincronizar(self.store, red)

    # ------------------------------------------------------------- altas

    def test_altas_con_y_sin_caja(self):
        red = self.red("Altas")
        res = self.sinc(red)
        self.assertIsNone(res["error"])
        self.assertEqual(res["altas"], 3)
        cl = self.clientes(red)
        self.assertEqual(set(cl), {U(201), U(202), U(204)})
        ana = cl[U(201)]
        self.assertEqual(ana["nombre"], "Gómez Ana")
        self.assertEqual(ana["estado"], "activo")
        self.assertEqual(ana["datos"]["wispro_estado"], "habilitado")
        self.assertEqual(ana["datos"]["ont"], "HWTC00000001")
        self.assertEqual(ana["datos"]["contrato"], "1001")
        self.assertEqual(ana["datos"]["direccion"], "Belgrano 801")
        self.assertNotIn("nap_puerto", ana["datos"])  # todavía sin caja en Wispro
        self.assertEqual(ana["coords"], [round(LON0 - 0.003, 7), round(LAT0 - 0.003, 7)])
        self.assertNotIn("ubicacion_aprox", ana["datos"])
        luis = cl[U(202)]  # sin ubicación: al lado de su caja
        self.assertEqual(luis["datos"]["ubicacion_aprox"], "caja")
        self.assertEqual(luis["datos"]["nap_puerto"], "C01")
        self.assertLess(api.haversine_m(luis["coords"], [LON0, LAT0]), 40)
        self.assertGreater(api.haversine_m(luis["coords"], [LON0, LAT0]), 2)  # no encima de la caja
        carmen = cl[U(204)]
        self.assertEqual(carmen["estado"], "instalado")
        self.assertEqual(carmen["datos"]["wispro_estado"], "deshabilitado")
        omitidos = {o["motivo"]: o for o in res["omitidos"]}
        self.assertEqual(omitidos["no tiene ubicación ni caja en Wispro"]["ejemplos"], ["Sin Nada #1003"])
        # Una segunda vuelta no agrega ni cambia nada (ni gasta una versión).
        v = self.store.version()
        res = self.sinc(red)
        self.assertEqual((res["altas"], res["cambios"], res["bajas"]), (0, 0, 0))
        self.assertEqual(self.store.version(), v)
        self.assertEqual(len(self.clientes(red)), 3)

    def test_dos_vueltas_a_la_vez_no_duplican(self):
        red = self.red("A la vez")
        hilos = [threading.Thread(target=self.sinc, args=(red,)) for _ in range(4)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(len(self.clientes(red)), 3)

    def test_dudoso_no_se_agrega(self):
        red = self.red("Dudoso")
        # Dos "Candia Carmen" dibujadas cerca del contrato 4: no se sabe cuál es; no se agrega otra.
        self.elemento(red, "cliente", "Candia Carmen", LON0, LAT0 + 0.0004)
        self.elemento(red, "cliente", "Candia Carmen", LON0 + 0.0001, LAT0 + 0.0004)
        res = self.sinc(red)
        self.assertEqual(res["altas"], 2)
        motivos = {o["motivo"] for o in res["omitidos"]}
        self.assertIn("podría ser un cliente que ya está en el mapa: se confirma desde su caja", motivos)

    # ------------------------------------------------------------- vínculo y cambios

    def test_vincula_por_ont_sin_pisar_lo_cargado_a_mano(self):
        red = self.red("Vínculo")
        a = self.elemento(red, "cliente", "Ana (casa)", LON0 - 0.0031, LAT0 - 0.0031, ont="48575443 00000001",
                          notas_tecnico="perro")
        res = self.sinc(red)
        self.assertEqual(res["vinculados"], 1)
        self.assertEqual(res["altas"], 2)
        p = self.clientes(red)[U(201)]
        self.assertEqual(p["id"], a["id"])
        self.assertEqual(p["nombre"], "Ana (casa)")  # su nombre no vino de Wispro: queda
        self.assertEqual(p["datos"]["ont"], "48575443 00000001")  # tampoco la ONT
        self.assertEqual(p["datos"]["direccion"], "Belgrano 801")  # lo vacío se completa
        self.assertEqual(p["datos"]["wispro_estado"], "habilitado")
        self.assertEqual(p["datos"]["notas_tecnico"], "perro")
        # Wispro cambia el nombre: no se toca (no lo trajo Wispro); el estado sí.
        self.w.clientes[0]["name"] = "Gómez Ana María"
        self.w.contratos[0]["state"] = "alerted"
        self.sinc(red)
        p = self.clientes(red)[U(201)]
        self.assertEqual(p["nombre"], "Ana (casa)")
        self.assertEqual(p["datos"]["wispro_estado"], "alertado")

    def test_cambios_en_wispro_llegan_al_mapa(self):
        red = self.red("Cambios")
        self.elemento(red, "nap", "C01", LON0, LAT0)
        self.sinc(red)
        # En la semana: a Ana le asignan la caja C01, cambia de nombre, se deshabilita y se ubica mejor.
        c = self.w.contratos[0]
        c["nap_id"], c["state"] = U(1), "disabled"
        c["latitude"], c["longitude"] = str(LAT0 - 0.002), str(LON0 - 0.002)
        self.w.clientes[0]["name"] = "Gómez Ana María"
        res = self.sinc(red)
        self.assertEqual(res["cambios"], 1)
        self.assertEqual(res["movidos"], 1)
        p = self.clientes(red)[U(201)]
        self.assertEqual(p["nombre"], "Gómez Ana María")
        self.assertEqual(p["datos"]["nap_puerto"], "C01")
        self.assertEqual(p["estado"], "instalado")
        self.assertEqual(p["datos"]["wispro_estado"], "deshabilitado")
        self.assertEqual(p["coords"], [round(LON0 - 0.002, 7), round(LAT0 - 0.002, 7)])
        # Luis tenía ubicación aproximada (al lado de la caja); Wispro le carga la suya: se mueve y deja de ser aproximada.
        self.w.contratos[1]["latitude"], self.w.contratos[1]["longitude"] = str(LAT0 + 0.001), str(LON0 + 0.001)
        self.sinc(red)
        luis = self.clientes(red)[U(202)]
        self.assertEqual(luis["coords"], [round(LON0 + 0.001, 7), round(LAT0 + 0.001, 7)])
        self.assertNotIn("ubicacion_aprox", luis["datos"])
        # Un técnico lo pone en su casa (lo mueve a mano): Wispro cambia la ubicación y ya no se lo mueve.
        self.ok("PUT", f"/api/elementos/{luis['id']}", {"lon": LON0 + 0.0012, "lat": LAT0 + 0.0011,
                                                         "version": luis["version"]})
        self.w.contratos[1]["latitude"] = str(LAT0 + 0.0015)
        res = self.sinc(red)
        self.assertEqual(res["movidos"], 0)
        self.assertEqual(self.clientes(red)[U(202)]["coords"], [round(LON0 + 0.0012, 7), round(LAT0 + 0.0011, 7)])

    def test_baja_no_borra(self):
        red = self.red("Baja")
        self.sinc(red)
        del self.w.contratos[0]
        res = self.sinc(red)
        self.assertEqual(res["bajas"], 1)
        p = self.clientes(red)[U(201)]
        self.assertEqual(p["datos"]["wispro_estado"], "baja")
        self.assertEqual(self.sinc(red)["bajas"], 0)  # se cuenta una vez

    def test_falla_de_wispro_no_toca_nada(self):
        red = self.red("Falla")
        self.sinc(red)
        v = self.store.version()
        self.w.caido = True
        res = self.sinc(red)
        self.assertTrue(res["error"])
        self.assertEqual(self.store.version(), v)
        self.assertEqual(len(self.clientes(red)), 3)

    # ------------------------------------------------------------- NAPs a Wispro

    def red_con_cajas(self, nombre, **kw):
        red = self.red(nombre, **kw)
        self.w.naps.append(nap_w(2, "Vieja", LAT0 + 0.01, LON0 + 0.01))
        cajas = {
            "C01": self.elemento(red, "nap", "C01", LON0 + 0.0001, LAT0),  # mismo nombre que en Wispro
            "C02": self.elemento(red, "nap", "C02", LON0 + 0.02, LAT0 + 0.02, puertos="8"),  # nueva
            "C03": self.elemento(red, "nap", "C03", LON0 + 0.0104, LAT0 + 0.01),  # a 40 m de «Vieja»: dudosa
            "C04": self.elemento(red, "nap", "C04", LON0 - 0.02, LAT0 - 0.02),  # nueva
        }
        return red, cajas

    def test_naps_a_wispro(self):
        red, cajas = self.red_con_cajas("NAPs", sincronizar=False)
        previa = self.integ.naps_a_wispro(self.store, red, aplicar=False)
        self.assertEqual(self.w.posts, 0)
        self.assertEqual(sorted(x["nombre"] for x in previa["crear"]), ["C02", "C04"])
        self.assertEqual([x["nombre"] for x in previa["por_nombre"]], ["C01"])
        self.assertEqual([(x["nombre"], x["nap"]) for x in previa["dudosas"]], [("C03", "Vieja")])
        res = self.integ.naps_a_wispro(self.store, red, aplicar=True, limite=1, pausa=0)
        self.assertEqual(len(res["creadas"]), 1)
        res = self.integ.naps_a_wispro(self.store, red, aplicar=True, pausa=0)
        self.assertEqual(len(res["creadas"]), 1)
        self.assertEqual(self.w.posts, 2)
        c02 = next(c for c in self.w.creadas if c["name"] == "C02")
        self.assertEqual(c02["capacity"], 8)
        self.assertAlmostEqual(float(c02["latitude"]), LAT0 + 0.02, places=6)
        self.assertAlmostEqual(float(c02["longitude"]), LON0 + 0.02, places=6)
        self.assertIn("traza", c02["details"])
        c04 = next(c for c in self.w.creadas if c["name"] == "C04")
        self.assertEqual(c04["capacity"], api.CAPACIDAD_NAP)  # sin bocas cargadas en traza: Wispro exige > 0
        datos = {r["nombre"]: api.datos_de(r) for r in self.store.naps_red(red)}
        self.assertEqual(datos["C01"]["wispro_nap"], U(1))  # vinculada por el nombre
        self.assertTrue(api.UUID.fullmatch(datos["C02"]["wispro_nap"]))
        self.assertNotIn("wispro_nap", datos["C03"])
        # Ya no queda nada por crear.
        res = self.integ.naps_a_wispro(self.store, red, aplicar=True, pausa=0)
        self.assertEqual((res["creadas"], self.w.posts), ([], 2))

    def test_naps_con_envoltorio(self):
        red, _ = self.red_con_cajas("Envoltorio", sincronizar=False)
        self.w.pide_envoltorio = True
        res = self.integ.naps_a_wispro(self.store, red, aplicar=True, pausa=0)
        self.assertEqual(sorted(x["nombre"] for x in res["creadas"]), ["C02", "C04"])
        self.assertEqual(len(self.w.creadas), 2)  # una sola vez cada una

    def test_naps_con_falla_se_detiene(self):
        red, _ = self.red_con_cajas("Falla NAP", sincronizar=False)
        self.w.caido = True
        with self.assertRaises(api.IntegracionError):
            self.integ.naps_a_wispro(self.store, red, aplicar=True, pausa=0)
        self.assertEqual(self.w.creadas, [])

    def test_la_rutina_pasa_las_naps_si_se_pidio(self):
        red, _ = self.red_con_cajas("Rutina sin NAPs")
        self.assertEqual(self.sinc(red)["naps_creadas"], 0)
        self.assertEqual(self.w.creadas, [])
        red, _ = self.red_con_cajas("Rutina con NAPs", naps=True)
        res = self.sinc(red)
        self.assertEqual(res["naps_creadas"], 2)
        # Luis y Carmen (caja C01 en Wispro) quedan con su caja; la vuelta siguiente no crea nada.
        self.assertEqual(self.sinc(red)["naps_creadas"], 0)

    # ------------------------------------------------------------- configuración, rutina y API

    def test_configuracion(self):
        red = self.red("Config", cada=10)
        cfg = self.integ.sincronizacion(red)
        self.assertEqual(cfg, {"activo": True, "cada_s": api.SINC_MINIMO_S, "naps": False})
        red2 = self.red("Config 2")
        self.assertEqual(self.integ.sincronizacion(red2)["cada_s"], api.SINC_S)
        red3 = self.red("Config 3", sincronizar=False)
        self.assertIsNone(self.integ.sincronizacion(red3))

    def test_rutina_respeta_el_periodo_y_espera_tras_fallas(self):
        red = self.red("Rutina", cada=120)
        rutina = api.Sincronizador(self.integ, self.store)
        corridas = []
        rutina.correr = lambda red_id: corridas.append(red_id) or {"error": None}
        rutina.vuelta(1000.0, [red])
        rutina.vuelta(1060.0, [red])
        self.assertEqual(corridas, [red])
        rutina.vuelta(1121.0, [red])
        self.assertEqual(corridas, [red, red])
        # Con fallas, espera más cada vez (hasta 10 minutos).
        rutina.correr = lambda red_id: corridas.append(red_id) or {"error": "Wispro no respondió a tiempo"}
        rutina.vuelta(1300.0, [red])
        rutina.vuelta(1421.0, [red])  # 120 s después de una falla: todavía no
        self.assertEqual(len(corridas), 3)
        rutina.vuelta(1541.0, [red])
        self.assertEqual(len(corridas), 4)
        self.assertLessEqual(rutina.espera(red), api.SINC_ESPERA_MAX_S)

    def test_estado_por_api(self):
        red = self.red("Estado")
        self.assertEqual(self.ok("GET", f"/api/integracion/sincronizacion?red={red}")["ultima"], None)
        self.sinc(red)
        data = self.ok("GET", f"/api/integracion/sincronizacion?red={red}")
        self.assertTrue(data["activa"])
        self.assertEqual(data["cada_s"], api.SINC_S)
        self.assertEqual(data["ultima"]["altas"], 3)
        self.assertIn("cuando", data["ultima"])
        code, _ = self.pedir("GET", f"/api/integracion/sincronizacion?red={red}", redes=str(red + 100))
        self.assertEqual(code, 403)

    def test_comandos(self):
        red = self.red("Comandos", sincronizar=False)
        self.elemento(red, "nap", "C09", LON0 + 0.03, LAT0 + 0.03)

        def correr(*args):
            return subprocess.run([sys.executable, "-I", API_PY, "--db", self.db, "integraciones", *args,
                                   "--archivo", self.config], capture_output=True, text=True, timeout=60,
                                  stdin=subprocess.DEVNULL)

        r = correr("sincronizar", str(red), "on", "--cada", "90", "--naps")
        self.assertEqual(r.returncode, 0, r.stderr)
        cfg = api.leer_config(self.config)["redes"][str(red)]["wispro"]["sincronizar"]
        self.assertEqual(cfg, {"activo": True, "cada_s": 90, "naps": True})
        self.assertEqual(api.leer_config(self.config)["redes"][str(red)]["wispro"]["token"], TOKEN)
        r = correr("naps-a-wispro", str(red))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Se crearían en Wispro: 1", r.stdout)
        self.assertEqual(self.w.posts, 0)
        r = correr("sincronizar", str(red), "ahora")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Clientes agregados: 3", r.stdout)
        self.assertIn("NAPs creadas en Wispro: 1", r.stdout)
        r = correr("sincronizar", str(red), "off")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(api.leer_config(self.config)["redes"][str(red)]["wispro"]["sincronizar"]["activo"])

    # ------------------------------------------------------------- lo que encontró la revisión

    def test_editado_a_mano_ya_no_lo_pisa_wispro(self):
        red = self.red("A mano")
        self.sinc(red)
        ana = self.clientes(red)[U(201)]
        datos = dict(ana["datos"], direccion="Belgrano 801 (fondo)")
        self.ok("PUT", f"/api/elementos/{ana['id']}", {"nombre": "Ana corregida", "estado": "baja", "datos": datos,
                                                        "version": ana["version"]})
        self.w.contratos[0]["address_number"] = "999"
        self.w.contratos[0]["ont_serial_number"] = "HWTC00000009"
        self.sinc(red)
        p = self.clientes(red)[U(201)]
        self.assertEqual((p["nombre"], p["estado"], p["datos"]["direccion"]), ("Ana corregida", "baja", "Belgrano 801 (fondo)"))
        self.assertEqual(p["datos"]["ont"], "HWTC00000009")  # lo que no se tocó sigue a Wispro

    def test_movido_a_mano_deja_de_ser_aproximado(self):
        red = self.red("Aprox")
        self.sinc(red)
        luis = self.clientes(red)[U(202)]
        self.ok("PUT", f"/api/elementos/{luis['id']}", {"lon": LON0 + 0.0005, "lat": LAT0, "version": luis["version"]})
        self.assertNotIn("ubicacion_aprox", self.clientes(red)[U(202)]["datos"])

    def test_borrado_a_mano_no_vuelve(self):
        red = self.red("Borrado")
        self.sinc(red)
        ana = self.clientes(red)[U(201)]
        self.ok("DELETE", f"/api/elementos/{ana['id']}?version={ana['version']}")
        res = self.sinc(red)
        self.assertEqual(res["altas"], 0)
        self.assertNotIn(U(201), self.clientes(red))
        self.assertIn("su cliente se borró del mapa a mano: no se vuelve a agregar", {o["motivo"] for o in res["omitidos"]})

    def test_lectura_incompleta_no_toca_nada(self):
        red = self.red("Incompleta")
        self.sinc(red)
        v = self.store.version()
        for coleccion in ("clients", "naps"):
            self.w.vacias = {coleccion}
            res = self.sinc(red)
            self.assertTrue(res["error"], coleccion)
            self.assertEqual(self.store.version(), v, coleccion)
        self.assertEqual(self.clientes(red)[U(201)]["datos"]["abonado"], "501")

    def test_naps_no_se_crean_si_wispro_no_lista_las_vinculadas(self):
        red, _ = self.red_con_cajas("NAPs perdidas", naps=True)
        self.assertEqual(self.sinc(red)["naps_creadas"], 2)
        self.w.vacias = {"naps"}
        self.w.contratos[:] = [c for c in self.w.contratos if not c["nap_id"]]  # que no la frene la otra regla
        res = self.integ.naps_a_wispro(self.store, red, aplicar=True, pausa=0)
        self.assertEqual(res["creadas"], [])
        self.assertTrue(res["bloqueo"])
        self.assertEqual(self.w.posts, 2)
        res = self.sinc(red)
        self.assertTrue(res["error_naps"])
        self.assertEqual(self.w.posts, 2)

    def test_naps_desde_dos_procesos_a_la_vez(self):
        red, _ = self.red_con_cajas("Dos procesos", sincronizar=False)
        self.w.lento = 0.2
        otra = api.Integraciones(self.config)  # como el comando, con su propio objeto
        hilos = [threading.Thread(target=i.naps_a_wispro, args=(self.store, red), kwargs={"aplicar": True, "pausa": 0})
                 for i in (self.integ, otra)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(sorted(c["name"] for c in self.w.creadas), ["C02", "C04"])

    def test_una_nap_rechazada_no_frena_las_otras(self):
        red, _ = self.red_con_cajas("Rechazada", naps=True)
        self.w.rechazar = {"C02"}
        res = self.sinc(red)
        self.assertIsNone(res["error"])
        self.assertEqual(res["naps_creadas"], 1)
        self.assertEqual([c["name"] for c in self.w.creadas], ["C04"])
        self.assertIn("cajas que Wispro no aceptó crear", {o["motivo"] for o in res["omitidos"]})
        rechazo = next(o for o in res["omitidos"] if o["motivo"] == "cajas que Wispro no aceptó crear")
        self.assertIn("name: ya está en uso", rechazo["ejemplos"][0])  # dice qué campo
        self.assertEqual(self.w.posts, 2)  # «ya está en uso» no se reintenta dentro de «nap»
        rutina = api.Sincronizador(self.integ, self.store)
        rutina.vuelta(0.0, [red])
        self.assertEqual(rutina.fallas[red], 0)

    def test_cajas_proyectadas_y_nombres_repetidos(self):
        red = self.red("Proyectadas", sincronizar=False)
        self.ok("POST", "/api/elementos", {"red": red, "tipo": "nap", "nombre": "C50", "estado": "proyectado",
                                            "lon": LON0 + 0.05, "lat": LAT0}, status=201)
        self.elemento(red, "nap", "C01", LON0 + 0.0001, LAT0)
        self.elemento(red, "nap", "C-01", LON0 + 0.0002, LAT0)  # la misma clave que C01
        plan = self.integ.naps_a_wispro(self.store, red, aplicar=True, pausa=0)
        self.assertEqual(plan["crear"], [])
        self.assertEqual(sorted(d["nombre"] for d in plan["repetidas"]), ["C-01", "C01"])
        self.assertTrue(all("wispro_nap" not in api.datos_de(r) for r in self.store.naps_red(red)))
        self.assertEqual(self.w.posts, 0)

    def test_comando_limite_y_banderas(self):
        red = self.red("Banderas")

        def correr(*args):
            return subprocess.run([sys.executable, "-I", API_PY, "--db", self.db, "integraciones", *args,
                                   "--archivo", self.config], capture_output=True, text=True, timeout=60,
                                  stdin=subprocess.DEVNULL)

        self.assertIn("1 o más", correr("naps-a-wispro", str(red), "--aplicar", "--limite", "0").stderr)
        self.assertIn("no los dos", correr("sincronizar", str(red), "on", "--naps", "--sin-naps").stderr)
        data = api.leer_config(self.config)
        data["redes"][str(red)]["wispro"]["sincronizar"]["cada_s"] = "30"
        api.guardar_config(self.config, data)
        self.assertEqual(correr("sincronizar", str(red)).returncode, 0)
        self.assertEqual(correr("sincronizar", str(red), "off").returncode, 0)
        self.assertEqual(self.w.posts, 0)


if __name__ == "__main__":
    unittest.main()
