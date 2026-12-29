#!/usr/bin/env python3
"""El laboratorio de las altas: un Wispro simulado que se comporta como el real (respuestas tomadas
el 28/12/2026): autorizar la ONT, la MAC de la WAN que Wispro trae solo un rato después y
«Aplicar cambios» del MikroTik. Nada de esto toca el Wispro real.

  python3 -m unittest pruebas/test_altas.py -v
"""

import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_integraciones as base  # noqa: E402
from olt_falsa import OltFalsa  # noqa: E402
import test_tecnicos as tecnicos  # noqa: E402

U, TOKEN, api = base.U, base.TOKEN, base.api
SERIE, MAC = "48575443AABBCCDD", "48:27:C5:D3:6F:E8"
OLT, MIKROTIK = U(900), U(950)


class Laboratorio:
    """Lo que guardan Wispro, la OLT y el MikroTik, con demoras cortas."""

    def __init__(self, falso):
        self.falso, self.candado = falso, threading.Lock()
        self.tarda_mac, self.tarda_aplicar = 0.2, 0.2
        self.autoriza, self.trae_mac, self.aplica = "bien", True, "succeed"
        self.estado, self.aplicaciones, self.a_la_vez, self.maximo = "succeed", [], 0, 0
        self.sueltas = [{"frame": "0", "board": "15", "port": "11", "number": "5", "serial": SERIE, "interface": "0/15/11:5",
                         "authorized": False, "online": None, "description": "", "nni_type": None},
                        {"frame": "0", "board": "15", "port": "2", "number": "1", "serial": "4857544300000001",
                         "interface": "0/15/2:1", "authorized": True, "online": True, "description": "de otro cliente"}]
        self.contratos = {n: self.contrato(n) for n in (957, 958)}
        r, e = falso.rutas, falso.escrituras
        falso.escritos.clear()
        r[f"/olts/{OLT}/onts_from_olt"] = lambda q, h: (200, self.sueltas)  # una lista sola, sin «data»
        r["/mikrotiks/" + MIKROTIK] = lambda q, h: (200, {"status": 200, "data": {
            "id": MIKROTIK, "apply_changes_state": self.estado, "user": "wispro", "pass": "clave-del-router"}})
        for c in self.contratos.values():
            r[f"/contracts/{c['id']}"] = lambda q, h, c=c: (200, {"status": 200, "data": dict(c)})
            e[("PUT", f"/contracts/{c['id']}")] = lambda d, c=c: (c.update(d), (200, {"status": 200, "data": dict(c)}))[1]
        e[("POST", f"/olts/{OLT}/onts/authorize_or_reconfigure")] = self.autorizar
        e[("PUT", f"/mikrotiks/{MIKROTIK}/apply_changes")] = self.aplicar

    @staticmethod
    def contrato(n):
        return {"id": U(3000 + n), "public_id": n, "client_id": U(101), "state": "enabled", "ip": f"10.46.0.{n - 900}",
                "olt_id": OLT, "server_configuration_id": MIKROTIK, "mikrotik_interface_id": U(960), "plan_id": U(970),
                "dhcp_enabled": True, "olt_wan_provisioning": True, "ont_id": None, "ont_serial_number": None,
                "interface_gpon": None, "ont_number": None, "mac_address": None, "nap_id": None, "address_street": "Belgrano",
                "address_number": "10", "latitude": "-26.1801", "longitude": "-58.1661", "wifi_password": "clave-wifi", "pppoe_password": "clave-ppp"}

    def autorizar(self, d):
        ont = d["ont"]
        c = next(c for c in self.contratos.values() if c["id"] == ont["contract_id"])
        if self.autoriza == "rechaza":
            return 200, {"status": 400, "message": "ont_not_found"}
        c.update(ont_id=U(990), ont_serial_number=ont["serial"], interface_gpon="0/15/11", ont_number="5")
        if self.trae_mac:
            threading.Timer(self.tarda_mac, lambda: c.update(mac_address=c["mac_address"] or MAC)).start()
        if self.autoriza == "sin respuesta":  # lo hizo, pero contesta mal
            return 500, {"message": "Server error"}
        return 200, {"id": c["id"], "ont_id": U(990), "feedback": "ONT autorizada correctamente"}

    def aplicar(self, d):
        with self.candado:
            self.a_la_vez += 1
            self.maximo = max(self.maximo, self.a_la_vez)
            self.estado = "processing"
            self.aplicaciones.append(time.monotonic())

        def fin():
            with self.candado:
                self.a_la_vez -= 1
                self.estado = self.aplica
        threading.Timer(self.tarda_aplicar, fin).start()
        return 200, {"status": 200, "data": {"id": MIKROTIK, "apply_changes_state": "processing"}}


class AltasTest(tecnicos.TecnicosTest):
    def setUp(self):
        for nombre, valor in (("ALTA_CADA", 0.05), ("ALTA_ESPERA_MAC", 1.5), ("ALTA_ESPERA_APLICAR", 1.5), ("ALTA_SIN_CAMBIO", 0.5)):
            self.addCleanup(setattr, api, nombre, getattr(api, nombre))
            setattr(api, nombre, valor)
        self.lab = Laboratorio(self.wispro)
        contratos = [dict(c) for c in base.CONTRATOS] + list(self.lab.contratos.values())
        antes = self.wispro.rutas["/contracts"]
        self.addCleanup(self.wispro.rutas.__setitem__, "/contracts", antes)
        self.wispro.rutas["/contracts"] = lambda q, h: (200, {"status": 200, "meta": {}, "data": [dict(c) for c in contratos]})
        self.r = self.red(f"Altas {self.id()}")

    def ver(self, n=957):
        return self.ok("GET", f"/api/tecnicos/alta?red={self.r}&contrato={n}")

    def seguir(self, n=957, **mas):
        return self.pedir("POST", "/api/tecnicos/alta", {"red": self.r, "contrato": n, **mas})

    def hasta_que_pare(self, n=957):
        for _ in range(200):
            d = self.ver(n)
            if not d["haciendo"]:
                return d
            time.sleep(0.05)
        self.fail(f"no terminó: {d}")

    def rutas_escritas(self):
        return [(m, r) for m, r, _ in self.wispro.escritos]

    ONT = {"serie": SERIE, "interfaz": "0/15/11:5"}

    def test_lista(self):
        d = self.ok("GET", f"/api/tecnicos/altas?red={self.r}")
        self.assertTrue(d["habilitado"])
        self.assertEqual([(a["contrato"], a["paso"]) for a in d["altas"]], [(958, "ont"), (957, "ont")])
        self.assertEqual([a["vieja"] for a in d["altas"]], [False, False])
        self.assertEqual(self.con_redes(f"/api/tecnicos/altas?red={self.r}", str(self.r)), (200, {"habilitado": False, "altas": [], "errores": []}))
        self.assertEqual(self.con_redes(f"/api/tecnicos/alta?red={self.r}&contrato=957", str(self.r))[0], 403)

    def test_las_viejas_van_aparte(self):
        self.lab.contratos[957]["created_at"] = "2026-11-29T10:00:00.000-03:00"  # de la migración: nunca tuvo ONT
        self.lab.contratos[958]["created_at"] = api.now_iso()
        api.Handler.integraciones._cache.clear()
        d = self.ok("GET", f"/api/tecnicos/altas?red={self.r}")
        self.assertEqual([(a["contrato"], a["vieja"]) for a in d["altas"]], [(958, False), (957, True)])

    def test_alta_completa(self):
        d = self.ver()
        self.assertEqual((d["paso"], d["faltan"], d["haciendo"], d["falla"]), ("ont", [], None, None))
        self.assertEqual(self.ok("GET", f"/api/tecnicos/alta/onts?red={self.r}&contrato=957")["onts"],
                         [{"serie": SERIE, "interfaz": "0/15/11:5"}])  # solo las que no están autorizadas
        code, d = self.seguir(**self.ONT)
        self.assertEqual((code, d["haciendo"]), (202, "ont"))
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], d["falla"], d["mac"], d["ip"]), ("listo", None, MAC, "10.46.0.57"))
        self.assertEqual(d["ont"], {"serie": SERIE, "interfaz": "0/15/11", "numero": "5"})
        self.assertEqual(self.rutas_escritas(), [("POST", f"/olts/{OLT}/onts/authorize_or_reconfigure"),
                                                 ("PUT", f"/mikrotiks/{MIKROTIK}/apply_changes")])
        self.assertEqual(self.wispro.escritos[0][2], {"ont": {"contract_id": U(3957), "serial": SERIE, "interface": "0/15/11:5"}})
        self.assertNotRegex(str(d), "clave-")
        self.assertEqual(self.seguir()[0], 409)  # ya está: no se aplica de nuevo
        self.assertEqual(len(self.lab.aplicaciones), 1)

    def test_ont_que_ya_no_aparece(self):
        self.lab.sueltas = self.lab.sueltas[1:]
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual(d["paso"], "ont")
        self.assertIn("ya no aparece", d["falla"])
        self.assertEqual(self.wispro.escritos, [])

    def test_wispro_rechaza_la_ont(self):
        self.lab.autoriza = "rechaza"
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], len(self.wispro.escritos)), ("ont", 1))
        self.assertIn("ont_not_found", d["falla"])

    def test_la_autorizo_pero_contesto_mal(self):
        # No se repite: se lee cómo quedó y se sigue.
        self.lab.autoriza = "sin respuesta"
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], d["falla"]), ("listo", None))
        self.assertEqual(len([r for r in self.rutas_escritas() if r[0] == "POST"]), 1)

    def test_la_mac_no_llega_y_se_carga_a_mano(self):
        self.lab.trae_mac = False
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual(d["paso"], "mac")
        self.assertIn("MAC", d["falla"])
        self.assertEqual(self.lab.aplicaciones, [])  # sin MAC no se aplica: el router no reservaría la IP
        self.assertEqual(self.seguir(mac="48:27:C5")[0], 400)
        self.assertEqual(self.seguir(mac="FF:FF:FF:FF:FF:FF")[0], 400)
        self.assertEqual(self.seguir(mac="4827-c5d3-6fe8")[0], 202)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], d["mac"]), ("listo", MAC))

    # --- el perfil TR-069, que Wispro deja cargar solo antes de autorizar la ONT
    def con_perfil(self):
        ruta = os.path.join(os.path.dirname(self.config), "acs.json")
        self.addCleanup(os.unlink, ruta)
        api.guardar_config(ruta, {"red": self.r, "url": "http://127.0.0.1:9", "id": "a", "clave": "b", "perfil": "PerfilACS"})
        c = self.lab.contratos[957]
        self.orden = []
        put = ("PUT", f"/contracts/{c['id']}")
        guardar, autorizar = self.wispro.escrituras[put], self.lab.autorizar

        def poner(d):
            if "ont_custom_tr069_profile" in d:
                self.orden.append(d["ont_custom_tr069_profile"])
                if c["ont_id"]:
                    return 200, {"status": 400, "errors": {"ont_custom_tr069_profile": ["cannot_change_if_contract_has_an_authorized_ont"]}}
            return guardar(d)
        self.wispro.escrituras[put] = poner
        self.wispro.escrituras[("POST", f"/olts/{OLT}/onts/authorize_or_reconfigure")] = lambda d: (self.orden.append("autoriza"), autorizar(d))[1]

    def test_el_perfil_va_antes_de_autorizar(self):
        self.con_perfil()
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], self.orden), ("listo", ["PerfilACS", "autoriza"]))

    def test_si_no_autoriza_se_prueba_sin_el_perfil(self):
        self.con_perfil()
        self.lab.autoriza = "rechaza"
        self.seguir(**self.ONT)
        self.assertEqual(self.hasta_que_pare()["paso"], "ont")
        self.assertIsNone(self.lab.contratos[957]["ont_custom_tr069_profile"])
        self.lab.autoriza = "bien"
        self.seguir(**self.ONT)
        self.assertEqual(self.hasta_que_pare()["paso"], "listo")
        self.assertEqual(self.orden, ["PerfilACS", "autoriza", None, "autoriza"])

    def test_wispro_no_toma_el_perfil(self):
        self.con_perfil()
        self.wispro.escrituras[("PUT", f"/contracts/{U(3957)}")] = lambda d: (200, {"status": 400, "message": "no"})
        self.seguir(**self.ONT)
        self.assertEqual(self.hasta_que_pare()["paso"], "listo")

    # --- la MAC que da la OLT
    def con_olt(self, serie=SERIE, mac=MAC):
        """La OLT de la red, cargada en traza, con esa ONT en 0/15/11:5."""
        olt = OltFalsa(api, placas={15: "H901GPHF"}, puertos_con_onts=0)
        self.addCleanup(olt.cerrar)
        self.indice = f"{olt.pon[11][0]}.5"
        olt.onts[self.indice] = {"sn": bytes.fromhex(serie), "descripcion": "", "en_linea": True, "causa": -1, "cayo": None,
                                 "distancia": 500, "rx": -2100, "macs": {0: mac, 1: "48:27:C5:FF:FF:FE"} if mac else {}}
        integ = api.Handler.integraciones
        with open(self.config, encoding="utf-8") as fh:
            antes = fh.read()
        d = api.json.loads(antes)
        self.addCleanup(api.guardar_config, self.config, api.json.loads(antes))
        d["redes"][str(self.r)]["olts"] = [{"id": "9f3a1c0b", "nombre": "OLT", "host": "127.0.0.1", "leer": True,
                                            "snmp": {"puerto": olt.puerto, "community": olt.community}}]
        api.guardar_config(self.config, d)
        self.assertEqual(len(integ.equipos(self.r)), 1)
        self.lab.trae_mac = False
        return olt

    def otro_con_la_mac(self, **mas):
        self.lab.contratos[958].update(mac_address=MAC.lower(), ont_id=U(991), **mas)

    def test_la_mac_se_lee_de_la_olt(self):
        self.con_olt()
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], d["falla"], d["mac"]), ("listo", None, MAC))
        self.assertIn(("PUT", f"/contracts/{U(3957)}", {"mac_address": MAC}), self.wispro.escritos)

    def test_la_olt_dice_si_tomo_la_ip(self):
        olt = self.con_olt()
        self.lab.contratos[957].update(ont_id=U(990), ont_serial_number=SERIE, interface_gpon="0/15/11", ont_number="5", mac_address=MAC)
        for ip, dice in ((None, None), ("0.0.0.0", False), ("10.46.0.57", True)):
            olt.onts[self.indice]["ip"] = ip
            self.assertEqual(self.ver()["tomo_la_ip"], dice)
        olt.cerrar()
        self.assertIsNone(self.ver()["tomo_la_ip"])

    def test_la_olt_la_da_un_rato_despues(self):
        olt = self.con_olt(mac=None)
        threading.Timer(0.4, lambda: olt.onts[self.indice].update(macs={0: MAC})).start()
        self.seguir(**self.ONT)
        self.assertEqual(self.hasta_que_pare()["mac"], MAC)

    def test_en_ese_lugar_hay_otra_ont(self):
        self.con_olt(serie="4857544300000009")
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], d["mac"]), ("mac", None))

    def test_la_olt_no_contesta_y_la_trae_wispro(self):
        self.con_olt().cerrar()
        self.lab.trae_mac = True
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], d["falla"]), ("listo", None))

    def test_ont_reutilizada(self):
        self.con_olt()
        self.otro_con_la_mac(state="disabled")
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual(d["paso"], "mac")
        self.assertEqual({k: d["mac_en"][k] for k in ("mac", "contrato", "estado", "se_puede")}, {"mac": MAC, "contrato": 958, "estado": "deshabilitado", "se_puede": True})
        self.assertTrue(d["mac_en"]["nombre"])
        self.assertEqual(self.lab.contratos[958]["mac_address"], MAC.lower())  # sin permiso no se toca el otro contrato
        self.assertEqual(self.seguir(sacar_de=391)[0], 202)  # otro número: no vale
        self.assertEqual(self.hasta_que_pare()["paso"], "mac")
        self.assertEqual(self.lab.contratos[958]["mac_address"], MAC.lower())
        self.assertEqual(self.seguir(sacar_de=958)[0], 202)
        d = self.hasta_que_pare()
        self.assertEqual((d["paso"], d["mac"], d["mac_en"]), ("listo", MAC, None))
        self.assertIsNone(self.lab.contratos[958]["mac_address"])
        self.assertEqual(len(self.lab.aplicaciones), 1)

    def test_ont_reutilizada_de_un_contrato_activo(self):
        # La dio la OLT: es de esta ONT, así que en el otro contrato ya no sirve. Escrita a mano puede ser un error.
        self.con_olt()
        self.otro_con_la_mac()
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual((d["mac_en"]["estado"], d["mac_en"]["se_puede"]), ("activo", True))
        self.seguir(sacar_de=958)
        self.assertEqual(self.hasta_que_pare()["paso"], "listo")

    def test_wispro_no_deja_sacarla(self):
        self.con_olt()
        self.otro_con_la_mac(state="disabled")
        self.wispro.escrituras[("PUT", f"/contracts/{U(3958)}")] = lambda d: (200, {"status": 200, "data": {}})
        self.lab.contratos[957].update(ont_id=U(990), ont_serial_number=SERIE, interface_gpon="0/15/11", ont_number="5")
        self.seguir(sacar_de=958)
        d = self.hasta_que_pare()
        self.assertIn("sacala ahí", d["falla"])
        self.assertIsNone(self.lab.contratos[957]["mac_address"])

    def test_mac_a_mano_de_otro_contrato(self):
        self.lab.trae_mac = False
        self.otro_con_la_mac()
        self.lab.contratos[957].update(ont_id=U(990))
        self.seguir(mac=MAC)
        d = self.hasta_que_pare()
        self.assertIn("#958", d["falla"])
        self.assertFalse(d["mac_en"]["se_puede"])
        self.seguir(mac=MAC, sacar_de=958)
        self.assertEqual(self.hasta_que_pare()["paso"], "mac")
        self.assertEqual(self.wispro.escritos, [])

    def test_aplicar_que_falla_y_se_reintenta(self):
        self.lab.aplica = "failed"
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual(d["paso"], "servidor")
        self.assertIn("MikroTik", d["falla"])
        self.lab.aplica = "succeed"
        self.assertEqual(self.seguir()[0], 202)  # sigue desde ahí: no autoriza otra vez
        self.assertEqual(self.hasta_que_pare()["paso"], "listo")
        self.assertEqual(len([r for r in self.rutas_escritas() if r[0] == "POST"]), 1)

    def test_aplicar_que_no_termina(self):
        self.lab.tarda_aplicar = 4
        self.seguir(**self.ONT)
        d = self.hasta_que_pare()
        self.assertEqual(d["paso"], "servidor")
        self.assertIn("todavía", d["falla"])

    def test_otro_esta_aplicando(self):
        self.lab.estado = "processing"
        self.lab.contratos[957].update(ont_id=U(990))
        self.assertEqual(self.ver()["paso"], "mac")
        self.seguir(mac=MAC)
        d = self.hasta_que_pare()
        self.assertEqual(d["paso"], "servidor")
        self.assertIn("aplicando", d["falla"])
        self.assertEqual(self.lab.aplicaciones, [])

    def test_dos_toques_y_dos_tecnicos(self):
        self.assertEqual(self.seguir(**self.ONT)[0], 202)
        self.assertEqual(self.seguir(**self.ONT)[0], 409)
        self.lab.contratos[958].update(ont_id=U(991))
        self.assertEqual(self.seguir(958, mac="48:27:C5:00:00:01")[0], 202)
        self.assertEqual((self.hasta_que_pare()["paso"], self.hasta_que_pare(958)["paso"]), ("listo", "listo"))
        self.assertEqual(self.lab.maximo, 1)  # de a uno

    def test_contrato_incompleto(self):
        self.lab.contratos[958].update(mikrotik_interface_id=None)  # varias altas reales no la tienen
        self.assertEqual(self.ver(958)["paso"], "ont")
        self.lab.contratos[957].update(ip=None, dhcp_enabled=False)
        d = self.ver()
        self.assertEqual(d["paso"], "datos")
        self.assertEqual(d["faltan"], ["la dirección IP", "habilitar DHCP"])
        self.assertEqual(self.seguir(**self.ONT)[0], 409)
        self.assertEqual(self.wispro.escritos, [])

    def test_ont_obligatoria_y_contrato_de_antes(self):
        self.assertEqual(self.seguir()[0], 400)
        self.assertEqual(self.seguir(serie=SERIE, interfaz="0/15; rm")[0], 400)
        self.assertEqual(self.seguir(99999, **self.ONT)[0], 404)
        # Uno que ya funciona no es un alta: desde acá no se toca.
        self.wispro.rutas[f"/contracts/{U(201)}"] = lambda q, h: (200, {"status": 200, "data": {
            **self.lab.contrato(391), "id": U(201), "ont_id": U(1), "mac_address": MAC, "start_date": "2024-01-01", "created_at": "2024-01-01"}})
        self.assertEqual(self.seguir(391)[0], 409)

    def test_caja_nap(self):
        d = self.ver()
        self.assertIsNone(d["nap"])
        self.assertEqual(d["naps"][0]["nombre"], "P5C4")  # la más cercana primero
        nap = d["naps"][0]["id"]
        self.assertEqual(self.pedir("POST", "/api/tecnicos/alta/nap", {"red": self.r, "contrato": 957, "nap": nap})[0], 200)
        self.assertEqual(self.wispro.escritos, [("PUT", f"/contracts/{U(3957)}", {"nap_id": nap})])
        self.assertEqual(self.ver()["nap"], "P5C4")
        self.assertEqual(self.pedir("POST", "/api/tecnicos/alta/nap", {"red": self.r, "contrato": 957, "nap": U(77777)})[0], 400)


# Las pruebas de las clases de las que hereda no se repiten acá.
for _n in dir(AltasTest):
    if _n.startswith("test_") and _n not in AltasTest.__dict__:
        setattr(AltasTest, _n, None)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(AltasTest)


if __name__ == "__main__":
    unittest.main()
