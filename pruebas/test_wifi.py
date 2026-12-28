#!/usr/bin/env python3
"""El laboratorio del WiFi: un ACS simulado según la guía de la API del ACS real (v3.93.1, 28/12/2026).
Nada de esto toca el ACS ni las ONT reales.

  python3 -m unittest pruebas/test_wifi.py -v
"""

import base64
import hashlib
import json
import os
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_altas as altas  # noqa: E402
import test_integraciones as base  # noqa: E402

U, api = base.U, base.api
SN_ACS, SN = "48575443AABBCCDD", "HWTCAABBCCDD"  # como lo da el ACS y como lo tiene Wispro


class FalsoAcs(base.Falso):
    """Aplica los cambios un rato después de aceptarlos, como cuando la ONT responde."""

    def __init__(self):
        super().__init__("ACS")
        self.tokens, self.acepta, self.tarda, self.esta, self.muestra_clave = [], True, 0.2, True, True
        self.rechaza, self.steering, self.en_linea, self.ip, self.sin_id = set(), False, True, "10.46.0.57", False
        self.reglas_clave = {"minLength": 8, "maxLength": 63, "requireNumbers": True, "requireUppercase": True, "requireLowercase": True,
                             "requireSpecialChars": False, "forbiddenChars": ["?", "\""]}
        self.reglas_nombre = {"minLength": 1, "maxLength": 32, "allowWhiteSpace": True, "forbiddenChars": ["ñ", "%"]}
        self.wifi = {self.idd(1): self.interfaz("2.4", 1, "HUAWEI-1"), self.idd(2): self.interfaz("2.4", 2, "Visitas", False),
                     self.idd(5): self.interfaz("5.8", 5, "HUAWEI-1-5G")}
        self.escrituras[("POST", "/api/v2/token/oauth")] = self.token
        self.rutas["/api/v2/devices/views/natural"] = self.con_token(self.lista)
        self.rutas[f"/api/v2/devices/{SN_ACS}/wifi"] = self.con_token(self.ver_wifi)
        for i in self.wifi:
            self.escrituras[("PATCH", f"/api/v2/devices/{SN_ACS}/wifi/{i}")] = lambda d, i=i: self.cambiar(i, d)

    @staticmethod
    def idd(n):
        return base64.b64encode(f"1,{n}".encode()).decode()

    def interfaz(self, banda, n, ssid, activa=True):
        return {"path": f"InternetGatewayDevice.LANDevice.1.WLANConfiguration.{n}.", "id": self.idd(n), "ssid": ssid,
                "password": "clave-de-antes", "enable": activa, "channel": 11, "bandWidth": banda, "isMesh": False,
                "passwordRules": self.reglas_clave}

    def token(self, d):
        if not self.acepta or d != {"client_id": "id-traza", "client_secret": "ACSSK-secreta"}:
            return 401, {"message": "Invalid credentials"}
        self.tokens.append(f"jwt-{len(self.tokens)}")
        return 200, {"access_token": self.tokens[-1], "token_type": "Bearer", "expires_in": 3600}

    def con_token(self, fn):
        return lambda q, h: fn(q) if self.tokens and h.get("Authorization") == f"Bearer {self.tokens[-1]}" else (401, {"message": "Invalid Token"})

    def lista(self, q):
        if int(q["pagination[currentPage]"][0]) < 1:
            return 400, {"message": "Invalid parameters"}
        buscado = q["search[search]"][0]
        hay = [{"serialNumber": s, "deviceInfo": {"ips": [self.ip], "wifi_2_4": []}, "ip": self.ip, "status": self.en_linea,
                "lastInform": "2026-12-28T20:00:00.000Z", "customer": {"name": "No se muestra"}}
               for s in ("48575443AABBCCDE", SN_ACS) if buscado in s and (self.esta or s != SN_ACS)]
        return 200, {"hasNextPage": False, "hasPreviousPage": False, "registers": hay, "tags": []}

    def ver_wifi(self, q):
        redes = [{**r, "password": r["password"] if self.muestra_clave else ""} for r in self.wifi.values()]
        if self.sin_id:  # así viene el IC405WSG y otros modelos (salida real del 28/12/2026): sin id, clave ni sus reglas
            redes = [{k: v for k, v in r.items() if k not in ("id", "password", "passwordRules")} for r in redes]
        d = {b: [r for r in redes if r["bandWidth"] == b] for b in ("2.4", "5.8")}
        d["ssidRules"] = self.reglas_nombre
        return 200, {**d, "bandSteering": {"enabled": True}} if self.steering else d

    def cambiar(self, i, d):
        if i in self.rechaza:
            return 400, {"message": "Invalid parameters", "errors": ["password: rejected"]}
        if self.tarda is not None:
            threading.Timer(self.tarda, lambda: self.wifi[i].update(d)).start()
        return 200, {}


class WifiTest(altas.AltasTest):
    def setUp(self):
        super().setUp()
        for nombre, valor in (("WIFI_CADA", 0.05), ("WIFI_ESPERA", 1.0)):
            self.addCleanup(setattr, api, nombre, getattr(api, nombre))
            setattr(api, nombre, valor)
        self.acs = FalsoAcs()
        self.addCleanup(self.acs.cerrar)
        self.ruta_acs = os.path.join(os.path.dirname(self.config), "acs.json")
        self.guardar(self.acs.url)
        self.addCleanup(lambda: os.path.exists(self.ruta_acs) and os.unlink(self.ruta_acs))
        self.lab.contratos[957].update(ont_id=U(990), ont_serial_number=SN, mac_address=altas.MAC)

    def guardar(self, url, huella=None):
        with open(self.ruta_acs, "w", encoding="utf-8") as fh:
            json.dump({"red": self.r, "url": url, "huella": huella, "id": "id-traza", "clave": "ACSSK-secreta"}, fh)

    def ver_wifi(self, n=957):
        return self.ok("GET", f"/api/tecnicos/wifi?red={self.r}&contrato={n}")

    def cambiar(self, **mas):
        return self.pedir("POST", "/api/tecnicos/wifi", {"red": self.r, "contrato": 957, "nombre": "Casa Ríos", "clave": "Clave1234", **mas})

    def al_terminar(self):
        for _ in range(100):
            d = self.ver_wifi()
            if not d["haciendo"]:
                return d
            time.sleep(0.05)
        self.fail("no terminó")

    def parches(self):
        return [(r.rsplit("/", 1)[1], d) for m, r, d in self.acs.escritos if m == "PATCH"]

    def test_ver(self):
        d = self.ver_wifi()
        self.assertEqual((d["estado"], d["haciendo"], d["falla"]), ("listo", False, None))
        self.assertEqual(d["redes"], [{"banda": "2.4", "nombre": "HUAWEI-1", "activa": True, "principal": True},
                                      {"banda": "2.4", "nombre": "Visitas", "activa": False, "principal": False},
                                      {"banda": "5", "nombre": "HUAWEI-1-5G", "activa": True, "principal": True}])
        self.assertNotRegex(str(d), "clave-de-antes|No se muestra|jwt|ACSSK")
        self.ver_wifi()
        self.assertEqual(len(self.acs.tokens), 1)  # el permiso se reutiliza

    def test_la_ont_en_linea_y_su_ip(self):
        self.assertEqual(self.ver_wifi()["ont"], {"en_linea": True, "visto": "2026-12-28T20:00:00.000Z", "tomo_la_ip": True})
        self.acs.ip, self.acs.en_linea = "192.168.100.1", False
        d = self.ver_wifi()["ont"]
        self.assertEqual((d["en_linea"], d["tomo_la_ip"]), (False, False))

    def test_reglas_de_la_ont(self):
        self.assertEqual(self.ver_wifi()["reglas"], "De 8 a 63 caracteres, con un número, una mayúscula y una minúscula. No acepta: ? \"")
        for mal, dice in (({"clave": "clave1234"}, "mayúscula"), ({"clave": "ClaveSinNumero"}, "número"), ({"clave": "Clave123?"}, "?"),
                          ({"nombre": "Peña"}, "ñ")):
            code, d = self.cambiar(**mal)
            self.assertEqual(code, 400, mal)
            self.assertIn(dice, d["error"])
        self.acs.reglas_nombre = {**self.acs.reglas_nombre, "allowWhiteSpace": False}
        self.assertIn("espacios", self.cambiar()[1]["error"])
        self.assertEqual(self.parches(), [])

    def test_modelo_que_viene_sin_id(self):
        self.acs.sin_id = True
        d = self.ver_wifi()
        self.assertEqual([(r["banda"], r["nombre"], r["principal"]) for r in d["redes"]], [("2.4", "HUAWEI-1", True), ("2.4", "Visitas", False), ("5", "HUAWEI-1-5G", True)])
        self.assertEqual(d["reglas"], "De 8 a 63 caracteres.")
        self.assertEqual(self.cambiar()[0], 202)
        d = self.al_terminar()
        self.assertEqual([i for i, _ in self.parches()], [self.acs.idd(1), self.acs.idd(5)])
        self.assertEqual({r["nombre"] for r in d["redes"] if r["principal"]}, {"Casa Ríos"})
        # el nombre se ve cambiado, la clave no se puede ver: no se da por confirmada
        self.assertFalse(d["confirmado"])
        self.assertIn("no deja ver la clave", d["falla"])

    def test_solo_quien_administra(self):
        self.assertEqual(self.con_redes(f"/api/tecnicos/wifi?red={self.r}&contrato=957", str(self.r))[0], 403)

    def test_cambiar_las_dos_bandas(self):
        with self.assertLogs(api.log, "INFO") as reg:
            self.assertEqual(self.cambiar()[0], 202)
            d = self.al_terminar()
        self.assertEqual((d["falla"], d["confirmado"]), (None, True))
        self.assertEqual(self.parches(), [(self.acs.idd(1), {"ssid": "Casa Ríos", "password": "Clave1234"}),
                                          (self.acs.idd(5), {"ssid": "Casa Ríos", "password": "Clave1234"})])
        self.assertNotIn("Clave1234", "".join(reg.output) + str(d))

    def test_nombre_aparte_para_5(self):
        self.cambiar(nombre5="Casa Ríos 5G")
        self.al_terminar()
        self.assertEqual([d["ssid"] for _, d in self.parches()], ["Casa Ríos", "Casa Ríos 5G"])

    def test_con_band_steering_va_una_sola_vez(self):
        self.acs.steering = True
        self.cambiar(nombre5="Otra")
        self.assertTrue(self.al_terminar()["confirmado"])
        self.assertEqual(len(self.parches()), 1)

    def test_la_ont_no_responde(self):
        self.acs.tarda = None
        self.cambiar()
        d = self.al_terminar()
        self.assertFalse(d["confirmado"])
        self.assertIn("todavía no lo confirmó", d["falla"])
        self.assertEqual(len(self.parches()), 2)  # no se repite solo

    def test_el_acs_no_muestra_la_clave(self):
        self.acs.muestra_clave = False
        self.cambiar()
        d = self.al_terminar()  # el nombre nuevo se ve, pero no hay cómo comprobar la clave
        self.assertFalse(d["confirmado"])
        self.assertIn("no deja ver la clave", d["falla"])

    def test_una_banda_rechazada(self):
        self.acs.rechaza.add(self.acs.idd(5))
        self.cambiar()
        d = self.al_terminar()
        self.assertFalse(d["confirmado"])
        self.assertIn("5 GHz", d["falla"])
        self.assertIn("rejected", d["falla"])

    def test_no_esta_en_el_acs(self):
        self.acs.esta = False
        self.assertEqual(self.ver_wifi()["estado"], "no_esta")
        self.assertEqual(self.cambiar()[0], 409)
        self.assertEqual(self.ver_wifi(958)["estado"], "sin_ont")
        self.assertEqual(self.parches(), [])

    def test_sin_acs_cargado(self):
        os.unlink(self.ruta_acs)
        self.assertEqual(self.ver_wifi()["estado"], "sin_acs")
        self.guardar(self.acs.url)
        self.r = self.red(f"Otra {self.id()}")  # el ACS es de una sola red
        self.assertEqual(self.ver_wifi()["estado"], "sin_acs")

    def test_datos_que_no_sirven(self):
        for mal in ({"nombre": ""}, {"nombre": "a" * 33}, {"nombre": "ñ" * 17}, {"nombre": "a\nb"}, {"clave": "corta"},
                    {"clave": "a" * 64}, {"clave": "conñandú1"}, {"clave": None}, {"nombre5": "a" * 33}):
            self.assertEqual(self.cambiar(**mal)[0], 400, mal)
        self.assertEqual(self.parches(), [])

    def test_dos_toques(self):
        self.assertEqual((self.cambiar()[0], self.cambiar()[0]), (202, 409))

    def test_token_vencido_y_clave_mala(self):
        self.ver_wifi()
        self.acs.tokens.append("lo-renovaron")  # el que tiene traza ya no vale: pide otro y sigue
        self.assertEqual(self.ver_wifi()["estado"], "listo")
        self.acs.acepta = False
        self.guardar(self.acs.url + "/")  # cambió el archivo: se olvida del permiso anterior
        for _ in range(3):
            self.assertEqual(self.pedir("GET", f"/api/tecnicos/wifi?red={self.r}&contrato=957")[0], 502)
        # El ACS bloquea al cliente que se equivoca seguido: se intenta una sola vez.
        self.assertEqual(sum(r.endswith("/token/oauth") for _, r, _ in self.acs.escritos), 3)

    @unittest.skipUnless(shutil.which("openssl"), "sin openssl")
    def test_certificado_cambiado_no_recibe_la_clave(self):
        llegaron = []

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                llegaron.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(401)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *a):
                pass

        with tempfile.TemporaryDirectory() as d:
            pem = os.path.join(d, "a.pem")
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", pem, "-out", pem + ".crt",
                            "-subj", "/CN=acs", "-days", "2"], check=True, capture_output=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(pem + ".crt", pem)
            srv.handle_error = lambda *a: None  # el que no reconoce el certificado corta: es lo que se espera
            srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
            with open(pem + ".crt", encoding="utf-8") as fh:
                buena = hashlib.sha256(ssl.PEM_cert_to_DER_cert(fh.read())).hexdigest()
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        for huella, n in (("0" * 64, 0), (None, 0), (buena, 1)):
            self.guardar(f"https://127.0.0.1:{srv.server_port}", huella)
            self.assertEqual(self.pedir("GET", f"/api/tecnicos/wifi?red={self.r}&contrato=957")[0], 502)
            self.assertEqual(len(llegaron), n)


# Las pruebas de las clases de las que hereda no se repiten acá.
for _n in dir(WifiTest):
    if _n.startswith("test_") and _n not in WifiTest.__dict__:
        setattr(WifiTest, _n, None)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(WifiTest)


if __name__ == "__main__":
    unittest.main()
