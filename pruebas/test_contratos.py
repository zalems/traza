#!/usr/bin/env python3
"""El laboratorio para cargar el cliente y el contrato de un interesado desde la app: un Wispro
simulado que crea como el real (campos de las altas reales, salida del 29/12/2026).
Nada de esto toca el Wispro real.

  python3 -m unittest pruebas/test_contratos.py -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_altas as altas  # noqa: E402
import test_integraciones as base  # noqa: E402
import test_tecnicos as tecnicos  # noqa: E402

U, api = base.U, base.api
OLT, MIKROTIK = altas.OLT, altas.MIKROTIK
PLANES = [{"id": U(970), "name": "PLAN FULL 20 M"}, {"id": U(971), "name": "PLAN PREMIUM 50 M"}, {"id": U(972), "name": "Dedicado viejo"}]
ORDEN, PROSPECTO = U(605), U(901)
FIJOS = {"server_configuration_id": MIKROTIK, "mikrotik_interface_id": U(960), "olt_id": OLT, "navigation_vlan": "10",
         "netmask": "255.255.255.255", "dhcp_enabled": True, "olt_enabled": True, "olt_wan_provisioning": True,
         "olt_traffic_control_enabled": True, "server_traffic_control_enabled": True, "automatic_catv_control_enabled": True}


class ContratosTest(altas.AltasTest):
    def setUp(self):
        super().setUp()
        r, e = self.wispro.rutas, self.wispro.escrituras
        antes = {k: r.get(k) for k in ("/contracts", "/clients", "/plans", "/sale_desk/prospects")}
        self.addCleanup(lambda: [r.__setitem__(k, v) if v else r.pop(k, None) for k, v in antes.items()])
        self.contratos = [self.dado(n) for n in range(940, 946)]
        self.contratos[0].update(plan_id=U(972), mikrotik_interface_id=None, automatic_catv_control_enabled=False)  # la excepción no manda
        self.clientes = [{"id": U(4000 + c["public_id"]), "public_id": c["public_id"], "name": f"Cliente {c['public_id']}",
                          "national_identification_number": str(20000000 + c["public_id"]), "phone_mobile": f"+54 9 3476 15-000{c['public_id']}"}
                         for c in self.contratos]
        for c in self.clientes:
            c.update(kind_person="other", vat_condition="fantasy", city="CARCARAÑÁ")
        self.clientes[0]["kind_person"] = "physical"
        self.prospecto = {**tecnicos.PROSPECTOS[0], "services": [{"kind": "plan", "serviceable_type": "Plan", "serviceable_id": U(971), "invoicing_discount_id": None}]}
        self.libres = ["10.46.0.40", "10.46.0.75", "10.46.0.76"]
        self.falla, self.ignora, self.ignora_cliente = {}, set(), set()
        lista = lambda f: lambda q, h: (200, {"status": 200, "meta": {}, "data": [dict(x) for x in f()]})
        r["/contracts"], r["/clients"], r["/plans"] = lista(lambda: self.contratos), lista(lambda: self.clientes), lista(lambda: PLANES)
        r["/sale_desk/prospects"] = lista(lambda: [self.prospecto, *tecnicos.PROSPECTOS[1:]])
        r[f"/sale_desk/prospects/{PROSPECTO}"] = lambda q, h: (200, {"status": 200, "data": dict(self.prospecto)})
        self.addCleanup(lambda: r.pop(f"/sale_desk/prospects/{PROSPECTO}", None))
        r[f"/mikrotiks/{MIKROTIK}/free_ips"] = lambda q, h: (200, self.libres if q.get("ip_cont") == ["10.46.0."] else [])
        e[("POST", "/clients")] = self.crear_cliente
        e[("POST", "/contracts")] = self.crear_contrato
        e[("PATCH", f"/sale_desk/prospects/{PROSPECTO}")] = self.vincular
        self.addCleanup(lambda: [e.pop(k, None) for k in (("POST", "/clients"), ("POST", "/contracts"), ("PATCH", f"/sale_desk/prospects/{PROSPECTO}"))])
        self.wispro.escritos.clear()

    @staticmethod
    def dado(n):
        return {**altas.Laboratorio.contrato(n), **FIJOS, "client_id": U(4000 + n), "ont_id": U(5000 + n), "ont_serial_number": f"48575443AAAA0{n}",
                "mac_address": f"48:27:C5:00:0{n // 100}:{n % 100:02d}", "address_city": "Carcarañá", "address_state": "Santa Fe", "address_country": "AR",
                "latitude": "-32.8560", "longitude": "-61.1500"}

    def crear_cliente(self, d):
        if self.falla.get("cliente") == "rechaza":
            return 200, {"status": 400, "message": "Invalid record", "errors": {"national_identification_number": ["taken"]}}
        c = {"id": U(6001), "public_id": 1200, **{k: v for k, v in d.items() if k not in self.ignora_cliente}}
        self.clientes.append(c)
        self.wispro.rutas[f"/clients/{U(6001)}"] = lambda q, h: (200, {"status": 200, "data": dict(c)})
        self.wispro.escrituras[("PUT", f"/clients/{U(6001)}")] = lambda d: ((400, {"message": "no"}) if self.falla.get("editar") else
                                                                            (c.update(d), (200, {"status": 200, "data": dict(c)}))[1])
        return (500, {"message": "Server error"}) if self.falla.get("cliente") == "contesta mal" else (200, {"status": 200, "data": c})

    def crear_contrato(self, d):
        if self.falla.get("contrato") == "rechaza":
            return 200, {"status": 400, "message": "Invalid record", "errors": {"plan": ["inválido"]}}
        if self.falla.get("ip") == d["ip"]:
            return 200, {"status": 400, "message": "Invalid record", "errors": {"ip": ["ya está en uso"]}}
        c = {**dict.fromkeys(self.dado(968)), "id": U(6968), "public_id": 968, "state": "enabled",
             **{k: v for k, v in d.items() if k not in self.ignora}}
        self.contratos.append(c)
        self.wispro.rutas[f"/contracts/{U(6968)}"] = lambda q, h: (200, {"status": 200, "data": dict(c)})
        self.wispro.escrituras[("PUT", f"/contracts/{U(6968)}")] = lambda d: (c.update(d), (200, {"status": 200, "data": dict(c)}))[1]
        return (500, {"message": "Server error"}) if self.falla.get("contrato") == "contesta mal" else (200, {"status": 200, "data": c})

    def vincular(self, d):
        if self.falla.get("vinculo"):
            return 500, {"message": "Server error"}
        if not self.falla.get("vinculo callado"):
            self.prospecto.update(d["prospect"])
        return 200, {"status": 200, "data": self.prospecto}

    DATOS = {"nombre": "Suárez Carla", "documento": "30.111.222", "telefono": "3476 400111", "calle": "Belgrano", "numero": "1250",
             "ciudad": "Carcarañá", "plan": U(971)}

    def datos(self, orden=ORDEN):
        return self.ok("GET", f"/api/tecnicos/contrato?red={self.r}&orden={orden}&refrescar=1")

    def cargar(self, orden=ORDEN, **mas):
        return self.pedir("POST", "/api/tecnicos/contrato", {"red": self.r, "orden": orden, **self.DATOS, **mas})

    def posts(self):
        return [r for m, r in self.rutas_escritas() if m == "POST"]

    def test_lo_que_ya_se_sabe(self):
        d = self.datos()
        self.assertEqual((d["contrato"], d["impide"]), (None, None))
        self.assertEqual(d["datos"], {"nombre": "Suárez Carla", "documento": "30111222", "telefono": "3476 400111", "calle": "Belgrano",
                                      "numero": "1250", "ciudad": "Carcarañá", "plan": U(971), "correo": "carla@ejemplo.com", "cuit": "", "persona": "other",
                                      "iva": "fantasy"})
        self.assertEqual([p["nombre"] for p in d["planes"]], ["PLAN FULL 20 M", "PLAN PREMIUM 50 M"])  # los que se usan y el que pidió
        self.assertEqual(self.wispro.escritos, [])

    def test_carga_todo(self):
        code, d = self.cargar()
        self.assertEqual((code, d), (201, {"contrato": 968, "avisos": []}))
        cliente, contrato, vinculo = self.wispro.escritos
        self.assertEqual(cliente, ("POST", "/clients", {"name": "Suárez Carla", "national_identification_number": "30111222", "phone_mobile": "3476 400111",
                                                        "street": "Belgrano", "number": "1250", "city": "Carcarañá", "state": "Santa Fe",
                                                        "latitude": "-32.8567", "longitude": "-61.1534"}))
        self.assertEqual(contrato[2], {**FIJOS, "client_id": U(6001), "plan_id": U(971), "state": "enabled", "ip": "10.46.0.75",  # la .40 ya es de otro contrato
                                       "latitude": "-32.8567", "longitude": "-61.1534", "address_street": "Belgrano", "address_number": "1250",
                                       "address_city": "Carcarañá", "address_state": "Santa Fe", "address_country": "AR"})
        self.assertEqual(vinculo, ("PATCH", f"/sale_desk/prospects/{PROSPECTO}", {"prospect": {"contract_id": U(6968)}}))
        # y queda listo para el alta
        self.assertEqual((self.ver(968)["paso"], self.ver(968)["cliente"]["nombre"]), ("ont", "Suárez Carla"))
        orden = next(o for o in self.ok("GET", f"/api/tecnicos/agenda?red={self.r}")["ordenes"] if o["id"] == ORDEN)
        self.assertEqual(orden["cliente"]["contrato"], 968)
        self.assertEqual(self.cargar()[1]["contrato"], 968)  # otro toque no carga otro
        self.assertEqual(self.posts(), ["/clients", "/contracts"])

    # --- la orden de un alta que ya se hizo

    def orden(self):
        api.Handler.integraciones._cache.clear()
        a = self.ok("GET", f"/api/tecnicos/agenda?red={self.r}&refrescar=1")
        return next(o for o in a["ordenes"] if o["id"] == ORDEN)

    def test_wispro_dice_que_si_pero_no_vincula(self):
        self.falla["vinculo callado"] = True
        code, d = self.cargar()
        self.assertEqual((code, len(d["avisos"])), (201, 1))
        self.assertIn("Mesa de ventas", d["avisos"][0])
        c = self.orden()["cliente"]  # la app igual sabe que ya tiene contrato
        self.assertEqual((c["contrato"], c["vinculado"]), (968, False))

    def test_prueba_las_otras_formas_de_vincular(self):
        # El real (29/12/2026) contesta que sí a {"prospect": {"contract_id"}} y no lo guarda.
        servicio = self.prospecto["services"][0]
        servicio["id"] = U(980)
        for toma in (lambda d: d.get("contract_id"), lambda d: (d.get("prospect") or {}).get("services_attributes", [{}])[0].get("contract_id")):
            self.prospecto["contract_id"], intentos = None, []
            self.wispro.escrituras[("PATCH", f"/sale_desk/prospects/{PROSPECTO}")] = lambda d: (
                intentos.append(d), self.prospecto.update(contract_id=toma(d)), (200, {"status": 200, "data": dict(self.prospecto)}))[2]
            self.assertTrue(api.Integraciones._vincular(api.Handler.integraciones.wispro(self.r), self.prospecto, U(6968)))
            self.assertEqual(self.prospecto["contract_id"], U(6968))
        self.assertEqual(intentos[-1], {"prospect": {"contract_id": U(6968), "services_attributes": [{"id": U(980), "contract_id": U(6968)}]}})

    def test_la_oficina_hizo_el_contrato_aparte(self):
        self.clientes[1]["name"] = "CARLA, Suarez"
        self.contratos[1]["created_at"] = "2026-12-19T10:00:00.000-03:00"
        self.assertIsNone(self.orden()["cliente"]["contrato"])  # uno de antes no es el de esta alta
        self.contratos[1]["created_at"] = "2026-12-29T09:00:00.000-03:00"
        c = self.orden()["cliente"]
        self.assertEqual((c["contrato"], c["vinculado"]), (941, False))
        self.assertEqual((self.datos()["contrato"], self.cargar()[1]["contrato"]), (941, 941))
        self.assertEqual(self.wispro.escritos, [])
        self.contratos[2].update(created_at="2026-12-29T09:00:00.000-03:00", client_id=U(4941))
        self.assertIsNone(self.orden()["cliente"]["contrato"])  # con dos no se adivina

    def test_al_cerrar_la_orden_se_vincula(self):
        self.clientes[1]["national_identification_number"] = "30.111.222"
        self.contratos[1]["created_at"] = "2026-12-29T09:00:00.000-03:00"
        fin = ("PATCH", f"/order/orders/{ORDEN}/finalize")
        orden = next(o for o in tecnicos.ORDENES if o["id"] == ORDEN)
        self.addCleanup(orden.update, state="pending")
        self.wispro.escrituras[fin] = lambda d: (orden.update(state="closed"), (200, {"status": 200, "data": {}}))[1]
        self.addCleanup(lambda: self.wispro.escrituras.pop(fin, None))
        cerrar = lambda: self.pedir("POST", "/api/tecnicos/terminar", {"red": self.r, "orden": ORDEN, "resultado": "success", "texto": "Instalado"})[0]
        self.assertEqual(cerrar(), 200)
        self.assertEqual(self.wispro.escritos[0], ("PATCH", f"/sale_desk/prospects/{PROSPECTO}", {"prospect": {"contract_id": self.contratos[1]["id"]}}))
        self.assertEqual(self.rutas_escritas()[1], fin)
        self.wispro.escritos.clear()
        self.prospecto["contract_id"] = None
        self.falla["vinculo"] = True
        orden["state"] = "pending"
        self.assertEqual(cerrar(), 200)  # si no se puede vincular, la orden se cierra igual

    # --- un alta desde cero

    PUNTO = {"latitud": -32.8571, "longitud": -61.1540}

    def nueva(self, **mas):
        return self.pedir("POST", "/api/tecnicos/contrato", {"red": self.r, "nueva": True, **self.DATOS, "correo": "carla@ejemplo.com",
                                                             "persona": "other", "iva": "fantasy", **self.PUNTO, **mas})

    def test_nueva_lo_que_pide(self):
        d = self.ok("GET", f"/api/tecnicos/contrato?red={self.r}&nueva=1")
        self.assertEqual((d["contrato"], d["impide"]), (None, None))
        self.assertEqual(d["datos"], {"nombre": "", "documento": "", "telefono": "", "correo": "", "cuit": "", "calle": "", "numero": "", "ciudad": "CARCARAÑÁ",
                                      "plan": None, "persona": "other", "iva": "fantasy"})
        self.assertEqual(d["opciones"], {"persona": ["other", "physical"], "iva": ["fantasy"]})
        self.assertEqual(len(d["planes"]), 1)

    def test_nueva_carga_todo_sin_interesado(self):
        self.assertEqual(self.nueva(plan=U(970)), (201, {"contrato": 968, "avisos": []}))
        self.assertEqual(self.posts(), ["/clients", "/contracts"])
        self.assertEqual(len(self.wispro.escritos), 2)  # ni lead ni prospecto
        cliente, contrato = self.wispro.escritos
        self.assertEqual(cliente[2], {"name": "Suárez Carla", "national_identification_number": "30111222", "phone_mobile": "3476 400111", "email": "carla@ejemplo.com",
                                      "kind_person": "other", "vat_condition": "fantasy", "street": "Belgrano", "number": "1250",
                                      "city": "Carcarañá", "state": "Santa Fe", "latitude": "-32.8571", "longitude": "-61.154"})
        self.assertEqual((contrato[2]["latitude"], contrato[2]["ip"], contrato[2]["plan_id"]), ("-32.8571", "10.46.0.75", U(970)))
        self.assertEqual(self.ver(968)["paso"], "ont")
        self.assertEqual(self.nueva(plan=U(970))[1]["contrato"], 968)  # otro toque no carga otro
        self.assertEqual(self.posts(), ["/clients", "/contracts"])
        self.contratos[-1]["ont_id"] = U(1)  # ya instalada: otro contrato de la misma persona se pregunta
        self.assertEqual(self.nueva(plan=U(970))[1]["parecidos"][0]["contratos"], [968])

    def test_nueva_se_retoma(self):
        self.falla["contrato"] = "rechaza"
        self.assertEqual(self.nueva(plan=U(970))[0], 502)
        self.falla.clear()
        self.assertEqual(self.nueva(plan=U(970))[0], 201)
        self.assertEqual(self.posts(), ["/clients", "/contracts", "/contracts"])

    def test_nueva_datos_mal(self):
        for mal, dice in (({"latitud": None}, "ubicación"), ({"latitud": 99}, "ubicación"), ({"latitud": -34.6, "longitud": -58.4}, "lejos"),
                          ({"correo": "carla"}, "correo"), ({"cuit": "30-123"}, "CUIT"), ({"iva": "cualquiera"}, "IVA"), ({"persona": 3}, "persona"), ({"plan": U(1)}, "plan")):
            code, d = self.nueva(**{"plan": U(970), **mal})
            self.assertEqual(code, 400, mal)
            self.assertIn(dice, d["error"])
        self.assertEqual(self.nueva(plan=U(970), correo="")[0], 201)  # el correo puede faltar

    def test_nueva_completa_lo_que_wispro_no_tomo(self):
        self.ignora_cliente = {"vat_condition", "email"}
        self.assertEqual(self.nueva(plan=U(970)), (201, {"contrato": 968, "avisos": []}))
        self.assertIn(("PUT", f"/clients/{U(6001)}", {"email": "carla@ejemplo.com", "vat_condition": "fantasy"}), self.wispro.escritos)

    def test_nueva_con_cuit(self):
        self.assertEqual(self.nueva(plan=U(970), cuit="27-30111222-4")[0], 201)
        self.assertEqual(self.wispro.escritos[0][2]["taxpayer_identification_number"], "27301112224")

    def test_la_ciudad_es_la_de_los_clientes(self):
        for c in self.contratos:  # las altas nuevas traen el departamento, no la ciudad
            c["address_city"] = "San Lorenzo"
        self.assertEqual(self.ok("GET", f"/api/tecnicos/contrato?red={self.r}&nueva=1&refrescar=1")["datos"]["ciudad"], "CARCARAÑÁ")

    def test_nueva_avisa_lo_que_no_quedo(self):
        self.ignora_cliente, self.falla["editar"] = {"vat_condition"}, True
        code, d = self.nueva(plan=U(970))
        self.assertEqual((code, d["contrato"], len(d["avisos"])), (201, 968, 1))
        self.assertIn("condición de IVA", d["avisos"][0])

    def test_datos_mal(self):
        for mal, dice in (({"nombre": " "}, "nombre"), ({"documento": "12"}, "documento"), ({"telefono": "123"}, "teléfono"), ({"calle": ""}, "calle"),
                          ({"ciudad": None}, "ciudad"), ({"plan": U(99999)}, "plan"), ({"plan": None}, "plan")):
            code, d = self.cargar(**mal)
            self.assertEqual(code, 400, mal)
            self.assertIn(dice, d["error"])
        self.assertEqual(self.cargar(orden=U(601))[0], 409)  # ya es de un contrato
        self.assertEqual(self.cargar(orden=U(77777))[0], 409)
        self.assertEqual(self.cargar(orden="../x")[0], 400)
        self.assertEqual(self.wispro.escritos, [])

    def test_cliente_que_ya_existe(self):
        self.clientes[1]["national_identification_number"] = "30.111.222"
        code, d = self.cargar()
        self.assertEqual((code, d["parecidos"]), (200, [{"id": U(4941), "nombre": "Cliente 941", "por": "documento", "contratos": [941]}]))
        self.assertEqual(self.cargar(cliente="nuevo")[0], 409)  # el mismo documento no se carga dos veces
        self.assertEqual(self.wispro.escritos, [])
        self.assertEqual(self.cargar(cliente=U(4941))[0], 201)
        self.assertEqual(self.posts(), ["/contracts"])
        self.assertEqual(self.wispro.escritos[0][2]["client_id"], U(4941))

    def test_mismo_telefono_puede_ser_otra_persona(self):
        self.clientes[1]["phone_mobile"] = "+54 9 3476 15-400111"
        self.clientes[2]["phone_mobile"] = "+54 9 3476 400111"
        code, d = self.cargar()
        self.assertEqual((code, [(p["nombre"], p["por"]) for p in d["parecidos"]]), (200, [("Cliente 941", "teléfono"), ("Cliente 942", "teléfono")]))
        self.assertEqual(self.cargar(cliente="nuevo")[0], 201)

    def test_la_oficina_ya_lo_habia_cargado(self):
        self.clientes[1]["national_identification_number"] = "30111222"
        self.contratos[1].update(ont_id=None, mac_address=None)
        code, d = self.cargar(cliente=U(4941))
        self.assertEqual(code, 409)
        self.assertIn("#941", d["error"])
        self.assertEqual(self.wispro.escritos, [])

    def test_los_campos_van_dentro(self):
        e = self.wispro.escrituras
        for ruta, dentro, campo in (("/clients", "client", "name"), ("/contracts", "contract", "ip")):
            de = e[("POST", ruta)]
            e[("POST", ruta)] = lambda d, de=de, dentro=dentro, campo=campo: de(d[dentro]) if dentro in d else (
                200, {"status": 400, "message": "Invalid record", "errors": {campo: ["blank"]}})
        self.assertEqual(self.cargar(), (201, {"contrato": 968, "avisos": []}))
        self.assertEqual(self.posts(), ["/clients", "/clients", "/contracts", "/contracts"])
        self.assertEqual(len(self.clientes), 7)

    def test_wispro_rechaza(self):
        self.falla["cliente"] = "rechaza"
        code, d = self.cargar()
        self.assertEqual(code, 502)
        self.assertIn("national_identification_number: taken", d["error"])
        self.assertEqual(self.posts(), ["/clients"])

    def test_falla_el_contrato_y_se_retoma(self):
        self.falla["contrato"] = "rechaza"
        self.assertEqual(self.cargar()[0], 502)
        self.falla.clear()
        self.assertEqual(self.cargar()[0], 201)  # usa el cliente que ya había cargado, sin preguntar
        self.assertEqual(self.posts(), ["/clients", "/contracts", "/contracts"])

    def test_lo_hizo_pero_contesto_mal(self):
        self.falla.update(cliente="contesta mal", contrato="contesta mal")
        self.assertEqual(self.cargar(), (201, {"contrato": 968, "avisos": []}))
        self.assertEqual(self.posts(), ["/clients", "/contracts"])

    def test_ip_tomada_en_el_medio(self):
        self.falla["ip"] = "10.46.0.75"
        self.assertEqual(self.cargar()[0], 201)
        self.assertEqual(self.contratos[-1]["ip"], "10.46.0.76")

    def test_sin_ip_libre(self):
        self.libres = ["10.46.0.40"]
        code, d = self.cargar()
        self.assertEqual(code, 409)
        self.assertIn("IP", d["error"])
        self.assertEqual(self.wispro.escritos, [])

    def test_completa_lo_que_wispro_no_tomo(self):
        self.ignora = {"navigation_vlan", "address_city"}
        self.assertEqual(self.cargar(), (201, {"contrato": 968, "avisos": []}))
        self.assertEqual(self.wispro.escritos[2], ("PUT", f"/contracts/{U(6968)}", {"navigation_vlan": "10", "address_city": "Carcarañá"}))

    def test_no_se_vincula_con_el_interesado(self):
        self.falla["vinculo"] = True
        code, d = self.cargar()
        self.assertEqual((code, d["contrato"], len(d["avisos"])), (201, 968, 1))
        self.assertEqual(self.datos()["contrato"], 968)  # la app igual sabe cuál es
        self.assertEqual(self.cargar()[1]["contrato"], 968)
        self.assertEqual(self.posts(), ["/clients", "/contracts"])

    def test_lo_que_tiene_que_cargar_la_oficina(self):
        self.prospecto["services"].append({"kind": "recurring_item", "serviceable_type": "Item", "serviceable_id": U(1)})
        self.assertIn("oficina", self.datos()["impide"])
        self.assertEqual(self.cargar()[0], 409)
        self.prospecto["services"] = [{"kind": "plan", "serviceable_type": "Plan", "serviceable_id": U(971), "invoicing_discount_id": U(5)}]
        self.assertIn("oficina", self.datos()["impide"])
        self.prospecto.update(services=[], gps_point=None)
        self.assertIn("ubicación", self.datos()["impide"])
        self.assertEqual(self.wispro.escritos, [])

    def test_solo_quien_administra(self):
        self.assertEqual(self.con_redes(f"/api/tecnicos/contrato?red={self.r}&orden={ORDEN}", str(self.r))[0], 403)


for _n in dir(ContratosTest):
    if _n.startswith("test_") and _n not in ContratosTest.__dict__:
        setattr(ContratosTest, _n, None)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(ContratosTest)


if __name__ == "__main__":
    unittest.main()
