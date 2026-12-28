#!/usr/bin/env python3
"""Pruebas de la app de los técnicos (/api/tecnicos/…): la agenda (órdenes y reclamos
abiertos de Wispro) y el buscador de clientes. Contra el Wispro y el panel falsos de
test_integraciones.py; nada de esto escribe en Wispro.

  python3 -m unittest pruebas/test_tecnicos.py -v
"""

import json
import os
import sys
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_integraciones as base  # noqa: E402

U, TOKEN = base.U, base.TOKEN

EMPLEADOS = [{"id": U(501), "public_id": 1, "name": "Franco Técnico", "phone_mobile": "3476000001"},
             {"id": U(502), "public_id": 2, "name": "Nino Técnico"}]


def orden(n, **campos):
    return {"id": U(600 + n), "sequential_id": n, "state": "pending", "result": "not_set", "kind": "technical",
            "description": f"Orden {n}", "ticketable_id": None, "ticketable_type": None, "orderable_id": None,
            "orderable_type": None, "start_at": "2026-12-28T09:00:00.000-03:00", "end_at": "2026-12-28T10:00:00.000-03:00",
            "created_at": "2026-12-20T10:00:00.000-03:00", "employee_id": U(501), "feedbacks": [], **campos}


def reclamo(n, **campos):
    return {"id": U(700 + n), "public_id": n, "client_id": None, "contract_id": None, "category_id": U(801),
            "assignable_id": U(501), "title": f"Reclamo {n}", "description": "Sin internet", "state": "assigned",
            "assigned_at": None, "finalized_at": None, "closed_at": None,
            "priority": "high", "expires_at": "2026-12-30T12:00:00.000-03:00",
            "created_at": "2026-12-27T16:25:16.290-03:00", **campos}
CATEGORIAS = [{"id": U(801), "name": "Soporte", "level": "low"}]


ORDENES = [
    orden(1, orderable_id=U(201), orderable_type="Contract", kind="installation"),
    orden(2, ticketable_id=U(702), ticketable_type="HelpDesk::Issue", employee_id=U(502),
          start_at="2026-12-28T08:00:00.000-03:00"),
    orden(3, state="to_reschedule", start_at=None, end_at=None, employee_id=None, kind="resignation"),
    orden(4, state="finalized"),
    orden(5, orderable_id=U(901), orderable_type="Prospect", ticketable_type="SaleDesk", kind="installation",
          start_at="2026-12-28T11:00:00.000-03:00"),
    orden(6, orderable_id=U(902), orderable_type="Prospect", kind="installation", start_at="2026-12-28T12:00:00.000-03:00"),
    orden(7, orderable_id=U(903), orderable_type="Prospect", kind="installation", start_at="2026-12-28T13:00:00.000-03:00"),
]
PROSPECTOS = [
    {"id": U(901), "public_id": 1, "lead_id": U(951), "contract_id": None, "state": "captured", "services": [],
     "gps_point": {"street": "Belgrano", "number": "1250", "city": "Carcarañá", "latitude": "-32.8567", "longitude": "-61.1534"}},
    # Como vienen hoy: el punto en el mapa, sin calle.
    {"id": U(903), "public_id": 3, "lead_id": U(999), "contract_id": None, "state": "captured",
     "gps_point": {"street": None, "number": None, "city": None, "latitude": "-32.85", "longitude": "-61.15"}},
    {"id": U(902), "public_id": 2, "lead_id": U(952), "contract_id": U(201), "state": "captured", "gps_point": None},
]
INTERESADOS = [{"id": U(951), "public_id": 1, "name": "Suárez Carla", "phone": "3476 400111", "phone_mobile": None,
                "email": "carla@ejemplo.com", "national_identification_number": "30111222"}]
RECLAMOS = [
    reclamo(1, contract_id=U(203), client_id=U(103), description="<p>Se corta &amp; vuelve</p><script>x()</script>"),
    reclamo(2, client_id=U(102)),
    reclamo(3, state="closed", closed_at="2026-12-27T18:00:00.000-03:00"),
    reclamo(4, state="finalized"),
]


class TecnicosTest(base.IntegracionesTest):
    """Hereda el servidor y los falsos; las pruebas de la clase base no se repiten."""

    @classmethod
    def cargar_falsos(cls):
        super().cargar_falsos()

        def coleccion(items, filtro=None):
            def fn(q, headers):
                if headers.get("Authorization") != TOKEN:
                    return 200, {"status": 401, "message": "Unauthorized"}
                lista = [x for x in items if not filtro or filtro not in q or x["state"] == q[filtro][0]]
                return 200, {"status": 200, "meta": {"pagination": {"total_records": len(lista), "total_pages": 1}}, "data": lista}
            return fn

        w = cls.wispro.rutas
        w["/order/orders"] = coleccion(ORDENES, "status_eq")
        w["/help_desk/issues"] = coleccion(RECLAMOS)
        w["/sale_desk/prospects"] = coleccion(PROSPECTOS)
        w["/help_desk/categories"] = coleccion(CATEGORIAS)
        w["/sale_desk/leads"] = coleccion(INTERESADOS)
        w["/employees"] = coleccion(EMPLEADOS)
        base_clientes = [dict(c) for c in base.CLIENTES]
        base_clientes[0].update(phone_mobile="+54 9 3476 15-123456", phone="", email="ana@ejemplo.com")
        w["/clients"] = coleccion(base_clientes)
        contratos = [dict(c) for c in base.CONTRATOS]
        next(c for c in contratos if c["public_id"] == 391).update(
            ip="10.46.0.7", start_date="2026-12-01", address_additional_data="Depto 2, portón verde", wifi_password="secreto-wifi")
        w["/contracts"] = coleccion(contratos)

    def red(self, nombre, **kw):
        red = self.ok("POST", "/api/redes", {"nombre": nombre}, status=201)["red"]["id"]
        self.configurar(red, **kw)
        return red

    def con_redes(self, path, redes):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", headers={"X-Usuario": "franco", "X-Redes": redes})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read())

    def test_agenda(self):
        d = self.ok("GET", f"/api/tecnicos/agenda?red={self.red('Agenda')}")
        self.assertEqual(d["errores"], [])
        self.assertEqual(d["empleados"], [{"id": U(501), "nombre": "Franco Técnico"}, {"id": U(502), "nombre": "Nino Técnico"}])
        # Por hora; las que no tienen fecha, al final; las terminadas no van.
        self.assertEqual([o["numero"] for o in d["ordenes"]], [2, 1, 5, 6, 7, 3])
        por = {o["numero"]: o for o in d["ordenes"]}
        self.assertEqual((por[1]["tipo"], por[1]["tecnico"], por[1]["estado"]), ("installation", "Franco Técnico", "pending"))
        ficha = por[1]["cliente"]
        self.assertEqual((ficha["nombre"], ficha["contrato"], ficha["direccion"]), ("Gómez, Ana", 391, "San Martín 101"))
        self.assertEqual(ficha["telefono"], "+54 9 3476 15-123456")
        self.assertEqual((ficha["nap"], ficha["ubicacion"]), ("P5C4", [-58.1655, -26.1795]))
        self.assertEqual((ficha["ont"]["nivel"], ficha["ont"]["rx"]), ("bien", -21.3))
        # La orden que salió de un reclamo toma de ahí el cliente, y su único contrato.
        self.assertEqual((por[2]["reclamo"], por[2]["cliente"]["nombre"], por[2]["cliente"]["contrato"]), (2, "Pereyra Luis Alberto", 392))
        self.assertIsNone(por[3]["cliente"])
        self.assertIsNone(por[3]["tecnico"])

    def test_datos_del_detalle(self):
        d = self.ok("GET", f"/api/tecnicos/agenda?red={self.red('Detalle')}")
        o = next(x for x in d["ordenes"] if x["numero"] == 1)
        self.assertEqual(o["creado"], "2026-12-20T10:00:00.000-03:00")
        c = o["cliente"]
        self.assertEqual((c["ip"], c["alta"], c["referencia"]), ("10.46.0.7", "2026-12-01", "Depto 2, portón verde"))
        r = d["reclamos"][0]
        self.assertEqual((r["categoria"], r["prioridad"], r["vence"]), ("Soporte", "high", "2026-12-30T12:00:00.000-03:00"))

    def test_reclamos(self):
        d = self.ok("GET", f"/api/tecnicos/agenda?red={self.red('Reclamos')}")
        self.assertEqual({r["numero"] for r in d["reclamos"]}, {1, 2})  # los cerrados y terminados no
        r = next(x for x in d["reclamos"] if x["numero"] == 1)
        self.assertEqual(r["descripcion"], "Se corta & vuelve")  # sin etiquetas ni lo que traiga un script
        self.assertEqual((r["titulo"], r["tecnico"], r["cliente"]["contrato"]), ("Reclamo 1", "Franco Técnico", 405))
        self.assertEqual(r["cliente"]["ont"]["causa"], "LOS")
        self.assertEqual((r["cliente"]["ont"]["nivel"], r["cliente"]["ont"]["motivo"]), ("caida", "fibra"))

    def test_no_salen_claves(self):
        red = self.red("Claves")
        for ruta in (f"/api/tecnicos/agenda?red={red}", f"/api/tecnicos/clientes?red={red}&q=gomez"):
            texto = json.dumps(self.ok("GET", ruta))
            self.assertNotIn("secreto", texto)
            self.assertNotIn(TOKEN, texto)
            self.assertNotIn("ana@ejemplo.com", texto)
            self.assertNotIn("carla@ejemplo.com", texto)

    def test_buscar_clientes(self):
        red = self.red("Buscar")
        q = lambda t: [c["contrato"] for c in self.ok("GET", f"/api/tecnicos/clientes?red={red}&q={t}")["clientes"]]  # noqa: E731
        self.assertEqual(q("ana%20gomez"), [391])  # en cualquier orden y sin tildes
        self.assertEqual(q("405"), [405])
        self.assertEqual(q("90BCF28A"), [391])
        self.assertEqual(q("san%20martin%20102"), [392])
        self.assertEqual(q("nadie"), [])
        self.assertEqual(self.pedir("GET", f"/api/tecnicos/clientes?red={red}&q=%235")[0], 200)  # el contrato 5, abierto desde una lista
        d = self.ok("GET", f"/api/tecnicos/clientes?red={red}&q=martin")
        self.assertFalse(d["mas"])
        self.assertEqual(self.pedir("GET", f"/api/tecnicos/clientes?red={red}&q=a")[0], 400)

    def test_falla_una_lectura(self):
        red = self.red("Falla")
        antes = self.wispro.rutas["/help_desk/issues"]
        self.wispro.rutas["/help_desk/issues"] = lambda q, h: (200, {"status": 500, "message": "boom"})
        try:
            d = self.ok("GET", f"/api/tecnicos/agenda?red={red}")
        finally:
            self.wispro.rutas["/help_desk/issues"] = antes
        self.assertEqual(len(d["ordenes"]), 6)
        self.assertEqual(d["reclamos"], [])
        self.assertTrue(any("reclamos" in e for e in d["errores"]), d["errores"])

    def test_orden_de_un_prospecto(self):
        red = self.red("Prospectos")
        por = {o["numero"]: o["cliente"] for o in self.ok("GET", f"/api/tecnicos/agenda?red={red}")["ordenes"]}
        p = por[5]
        self.assertTrue(p["prospecto"])
        self.assertEqual((p["direccion"], p["ubicacion"]), ("Belgrano 1250, Carcarañá", [-61.1534, -32.8567]))
        self.assertEqual((p["contrato"], p["ont"]), (None, None))
        self.assertEqual((p["nombre"], p["telefono"]), ("Suárez Carla", "3476 400111"))
        self.assertNotIn("30111222", json.dumps(por))
        self.assertEqual((por[7]["nombre"], por[7]["direccion"], por[7]["ubicacion"]), (None, None, [-61.15, -32.85]))
        self.assertEqual(por[6]["contrato"], 391)  # el que ya tiene contrato muestra la ficha del contrato

    def test_falla_prospectos(self):
        red = self.red("Falla prospectos")
        antes = self.wispro.rutas.pop("/sale_desk/prospects")
        try:
            d = self.ok("GET", f"/api/tecnicos/agenda?red={red}")
        finally:
            self.wispro.rutas["/sale_desk/prospects"] = antes
        self.assertEqual(len(d["ordenes"]), 6)
        self.assertTrue(any("prospectos" in e for e in d["errores"]), d["errores"])

    def test_no_repite_lecturas(self):
        red = self.red("Caché")
        antes = self.wispro.contar("/help_desk/issues")
        for _ in range(3):
            self.ok("GET", f"/api/tecnicos/agenda?red={red}")
        self.assertEqual(self.wispro.contar("/help_desk/issues") - antes, 1)

    def test_sin_wispro_y_permisos(self):
        red = self.red("Sin Wispro", wispro=False)
        d = self.ok("GET", f"/api/tecnicos/agenda?red={red}")
        self.assertFalse(d["configurada"]["wispro"])
        self.assertEqual((d["ordenes"], d["reclamos"], d["empleados"]), ([], [], []))
        otra = self.red("Ajena")
        self.assertEqual(self.con_redes(f"/api/tecnicos/agenda?red={otra}", str(red))[0], 403)
        self.assertEqual(self.con_redes(f"/api/tecnicos/clientes?red={otra}&q=gomez", str(red))[0], 403)
        self.assertEqual(self.con_redes(f"/api/tecnicos/agenda?red={otra}", str(otra))[0], 200)
        self.assertEqual(self.pedir("POST", "/api/tecnicos/agenda", {"red": otra})[0], 404)


# Lo heredado de la clase base ya corre en test_integraciones.py.
for _n in dir(base.IntegracionesTest):
    if _n.startswith("test_") and _n not in TecnicosTest.__dict__:
        setattr(TecnicosTest, _n, None)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(TecnicosTest)


if __name__ == "__main__":
    unittest.main()
