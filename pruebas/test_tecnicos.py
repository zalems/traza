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

U, TOKEN, api = base.U, base.TOKEN, base.api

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
        self.assertEqual({r["numero"] for r in d["reclamos"]}, {1, 2, 4})  # los finalizados siguen hasta que se cierran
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

    def test_clientes_para_el_agente(self):
        red = self.red("Agente")
        d = self.ok("GET", f"/api/agente/clientes?red={red}")
        por = {c["contrato"]: c for c in d["clientes"]}
        ficha = self.ok("GET", f"/api/tecnicos/clientes?red={red}&q=391")["clientes"][0]
        self.assertEqual(set(por[391]), {"contrato", "estado", "telefonos", "nap", "interfaz", "ont"})  # nada que diga quién es ni dónde vive
        self.assertEqual((por[391]["estado"], por[391]["nap"], por[391]["ont"]), (ficha["estado"], ficha["nap"], ficha["ont"]))
        self.assertIn(ficha["telefono"], por[391]["telefonos"])
        self.assertEqual(d["errores"], [])
        self.assertTrue(d["leido"])
        texto = json.dumps(d)
        for secreto in ("secreto", TOKEN, "ana@ejemplo.com", ficha["nombre"], ficha["direccion"], ficha["sn"]):
            self.assertNotIn(secreto, texto)
        otra = self.red("Agente ajena")
        self.assertEqual(self.con_redes(f"/api/agente/clientes?red={otra}", str(red))[0], 403)
        self.assertEqual(self.pedir("POST", "/api/agente/clientes", {"red": red})[0], 404)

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


JPEG = b"\xff\xd8\xff\xe0" + b"imagen" * 50 + b"\xff\xd9"


class CompletarTest(TecnicosTest):
    """Lo que la app escribe: notas y cierre en Wispro, imágenes en traza."""

    def setUp(self):
        self.o = U(602)  # la orden 2: pendiente, de Nino, del reclamo 2
        w = self.wispro
        w.escritos.clear()
        w.pedidos.clear()
        self.antes = [dict(x) for x in ORDENES]
        w.rutas["/order/feedback_kinds"] = lambda q, h: (200, {"status": 200, "data": [
            {"id": U(811), "name": "Finalizada", "default": True}, {"id": U(812), "name": "Otro", "default": True}]})
        w.rutas[f"/order/orders/{self.o}/feedbacks"] = lambda q, h: (200, {"status": 200, "data": [
            {"id": U(821), "body": "<p>Fui y no había nadie</p>", "created_at": "2026-12-28T09:00:00.000-03:00", "feedback_kind_id": U(812)}]})
        w.escrituras[("POST", f"/order/orders/{self.o}/feedbacks")] = lambda c: (200, {"status": 200, "data": {"id": U(822)}})

        def finalizar(c):
            next(x for x in ORDENES if x["id"] == self.o)["state"] = "finalized"
            return 200, {"status": 200, "data": {"id": self.o, "state": "finalized"}}

        w.escrituras[("PATCH", f"/order/orders/{self.o}/finalize")] = finalizar
        self.cierra = "closed"

        def cerrar(c):
            next(x for x in ORDENES if x["id"] == self.o)["state"] = self.cierra
            return 200, {"status": 200, "data": {"id": self.o}}

        w.escrituras[("PATCH", f"/order/orders/{self.o}/close")] = cerrar
        self.r = self.red(f"Completar {self.id()}")

    def tearDown(self):
        ORDENES[:] = self.antes

    def foto(self, cuerpo=JPEG, orden=None, tipo="image/jpeg", red=None, **cab):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/tecnicos/foto?red={red or self.r}&orden={orden or self.o}", data=cuerpo, method="POST",
            headers={"Host": "traza.ejemplo", "X-Usuario": "nino", "Content-Type": tipo, **cab})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read())

    def ver(self, orden=None):
        return self.ok("GET", f"/api/tecnicos/orden?red={self.r}&orden={orden or self.o}")

    def test_ver_lo_cargado(self):
        # Las de una orden abierta vienen con la orden; Wispro contestó 500 al pedirlas aparte.
        next(x for x in ORDENES if x["id"] == self.o)["feedbacks"] = [
            {"id": U(821), "body": "<p>Fui y no había nadie</p>", "created_at": "2026-12-28T09:00:00.000-03:00"}]
        d = self.ver()
        self.assertEqual((d["errores"], d["abierta"], d["fotos"]), ([], True, []))
        self.assertEqual(self.wispro.contar(f"/order/orders/{self.o}/feedbacks"), 0)
        self.assertEqual(d["notas"], [{"id": U(821), "texto": "Fui y no había nadie", "cuando": "2026-12-28T09:00:00.000-03:00"}])
        self.assertEqual(self.pedir("GET", f"/api/tecnicos/orden?red={self.r}&orden=../../etc")[0], 400)

    def test_notas_que_wispro_no_entrega(self):
        cerrada = U(604)
        pedidos = []
        self.wispro.rutas[f"/order/orders/{cerrada}/feedbacks"] = lambda q, h: (pedidos.append(q), (500, {"message": "Server error"}))[1]
        d = self.ver(cerrada)
        self.assertEqual((d["notas"], d["errores"]), ([], ["Wispro no entregó las notas de esta orden: se ven en Wispro."]))
        self.assertEqual(pedidos, [{}])  # sin paginar

    def test_reclamo_reabierto(self):
        # Al reabrirlo, Wispro lo pasa a pendiente y deja la fecha en que se había cerrado.
        r = self.reclamo_falso(4)
        r.update(state="pending", closed_at="2026-12-29T18:36:00.000-03:00")
        d = self.ok("GET", f"/api/tecnicos/agenda?red={self.r}&fresca=1")
        self.assertIn(4, [x["numero"] for x in d["reclamos"]])
        self.ok("POST", "/api/tecnicos/terminar", {"red": self.r, "reclamo": r["id"], "texto": "Listo", "tecnico": U(502)})
        self.assertEqual(r["state"], "closed")

    def test_ver_un_reclamo_cerrado(self):
        # El enlace que queda en Wispro se abre después de cerrar: no es una orden, no se piden sus notas.
        r = self.reclamo_falso(4)
        r.update(state="closed", closed_at="2026-12-28T11:17:00.000-03:00", description="No anda.\n\n[28/12/2026 11:17] Cambié la ficha")
        d = self.ver(r["id"])
        self.assertEqual((d["errores"], d["abierta"]), ([], False))
        self.assertEqual([n["texto"] for n in d["notas"]], ["No anda.\n\n[28/12/2026 11:17] Cambié la ficha"])
        self.assertEqual(self.wispro.contar(f"/order/orders/{r['id']}/feedbacks"), 0)

    def reclamo_falso(self, n):
        r = next(x for x in RECLAMOS if x["public_id"] == n)
        antes = dict(r)
        self.addCleanup(lambda: (r.clear(), r.update(antes)))
        self.wispro.consultas.clear()

        def put(c):
            r.update({k: v for k, v in c.items() if k in ("state", "description")})
            return 200, {"status": 200, "data": dict(r)}

        self.wispro.escrituras[("PUT", f"/help_desk/issues/{r['id']}")] = put
        self.crea = "bien"

        def crear(c):
            if self.crea == "rechaza":
                return 200, {"status": 422, "errors": {"base": ["no se puede"]}}
            ORDENES.append(orden(90, **{"start_at": None, "end_at": None, "employee_id": None, **c["order"]}))
            return (500, {"message": "boom"}) if self.crea == "contesta mal" else (200, {"status": 200, "data": dict(ORDENES[-1])})

        cambiar = lambda **mas: lambda c: (next(x for x in ORDENES if x["id"] == U(690)).update({**c.get("order", {}), **mas}), (200, {"status": 200, "data": {}}))[1]  # noqa: E731
        self.wispro.escrituras[("POST", "/order/orders")] = crear
        for paso, mas in (("schedule", {}), ("finalize", {"state": "finalized"}), ("close", {"state": "closed"})):
            self.wispro.escrituras[("PATCH", f"/order/orders/{U(690)}/{paso}")] = cambiar(**mas)
        return r

    def test_cerrar_un_reclamo(self):
        r = self.reclamo_falso(4)  # «finalizado»: falta cerrarlo
        self.assertEqual(self.foto(orden=r["id"])[0], 201)
        datos = {"red": self.r, "reclamo": r["id"], "texto": "Se cambió <la> ONT", "tecnico": U(502)}
        self.assertEqual(self.pedir("POST", "/api/tecnicos/terminar", {**datos, "texto": " "})[0], 400)
        self.ok("POST", "/api/tecnicos/terminar", datos)
        # Lo escrito va en una orden del ticket, con su técnico; la descripción del ticket no se toca.
        o = f"/order/orders/{U(690)}"
        self.assertEqual([(m, x) for m, x, _ in self.wispro.escritos], [("POST", "/order/orders"), ("PATCH", o + "/schedule"), ("PATCH", o + "/finalize"),
                                                                        ("PATCH", o + "/close"), ("PUT", f"/help_desk/issues/{r['id']}")])
        crea, agenda, fin, _, ticket = [c for _, _, c in self.wispro.escritos]
        self.assertEqual({k: crea["order"].get(k) for k in ("state", "kind", "ticketable_id", "ticketable_type", "description")},
                         {"state": "pending", "kind": "technical", "ticketable_id": r["id"], "ticketable_type": "HelpDesk", "description": "Reclamo 4"})
        self.assertEqual(agenda["order"]["employee_id"], U(502))
        self.assertTrue(agenda["order"]["start_at"] < agenda["order"]["end_at"])
        self.assertEqual((fin["order"], fin["feedback"]["creatable_id"]), ({"result": "success"}, U(502)))
        for t in ("Se cambió <la> ONT", "Nino Técnico, desde la app (usuario ana)", f"/app/#reclamos/{r['id']}/{self.r}"):
            self.assertIn(t, fin["feedback"]["body"])
        self.assertEqual(ticket, {"state": "closed"})
        self.assertEqual(self.wispro.consultas[-1], {"state": ["closed"]})  # la referencia lo pide en la dirección
        d = self.ok("GET", f"/api/tecnicos/agenda?red={self.r}")
        self.assertNotIn(4, [x["numero"] for x in d["reclamos"]])
        self.assertEqual(self.pedir("POST", "/api/tecnicos/terminar", datos)[0], 409)

    def test_la_orden_del_reclamo_lleva_el_contrato(self):
        r = self.reclamo_falso(1)
        r["assignable_id"] = None
        self.crea = "contesta mal"  # la hizo igual: no se crea otra
        self.ok("POST", "/api/tecnicos/terminar", {"red": self.r, "reclamo": r["id"], "texto": "Listo", "tecnico": U(501)})
        crea = self.wispro.escritos[0][2]
        self.assertEqual((crea["order"]["orderable_id"], crea["order"]["orderable_type"]), (U(203), "Contract"))
        self.assertEqual([x for m, x, _ in self.wispro.escritos if m == "POST"], ["/order/orders"])
        self.assertEqual(self.wispro.escritos[-1][2], {"state": "closed", "assignable_id": U(501)})

    def test_reclamo_que_ya_tuvo_su_orden(self):
        r = self.reclamo_falso(4)
        ORDENES.append(orden(80, state="closed", ticketable_id=r["id"], ticketable_type="HelpDesk"))
        nota = ("POST", f"/order/orders/{U(680)}/feedbacks")
        self.wispro.escrituras[nota] = lambda c: (200, {"status": 200, "data": {"id": U(1)}})
        self.ok("POST", "/api/tecnicos/terminar", {"red": self.r, "reclamo": r["id"], "texto": "Listo"})
        self.assertEqual([(m, x) for m, x, _ in self.wispro.escritos], [nota, ("PUT", f"/help_desk/issues/{r['id']}")])

    def test_si_wispro_no_deja_crear_la_orden(self):
        r = self.reclamo_falso(4)
        self.crea = "rechaza"
        d = self.ok("POST", "/api/tecnicos/terminar", {"red": self.r, "reclamo": r["id"], "texto": "Se cambió <la> ONT", "tecnico": U(502)})
        self.assertIn("descripción", d["avisos"][0])  # no se pierde: va donde antes
        c = self.wispro.escritos[-1][2]
        self.assertEqual(c["state"], "closed")
        self.assertTrue(c["description"].startswith("Sin internet\n\n"), c)  # lo que había sigue
        self.assertIn("Se cambió <la> ONT", c["description"])
        self.assertIn("Nino Técnico, desde la app (usuario ana)", c["description"])

    def test_nota_en_un_reclamo_con_html(self):
        r = self.reclamo_falso(1)
        self.ok("POST", "/api/tecnicos/nota", {"red": self.r, "reclamo": r["id"], "texto": "a <b> c\nd"})
        c = self.wispro.escritos[0][2]
        self.assertNotIn("state", c)
        self.assertTrue(c["description"].startswith("<p>Se corta &amp; vuelve</p>"))
        self.assertIn("a &lt;b&gt; c<br>d", c["description"])

    def test_reclamo_con_una_orden_abierta(self):
        r = self.reclamo_falso(2)
        st, d = self.pedir("POST", "/api/tecnicos/terminar", {"red": self.r, "reclamo": r["id"], "texto": "Listo"})
        self.assertEqual((st, self.wispro.escritos), (409, []))
        self.assertIn("orden 2", d["error"])

    def test_reclamo_que_wispro_no_cierra(self):
        r = self.reclamo_falso(4)
        self.wispro.escrituras[("PUT", f"/help_desk/issues/{r['id']}")] = lambda c: (200, {"status": 200, "data": {}})
        st, d = self.pedir("POST", "/api/tecnicos/terminar", {"red": self.r, "reclamo": r["id"], "texto": "Listo"})
        self.assertEqual(st, 502)
        self.assertIn("sigue abierto", d["error"])

    def test_nota(self):
        self.ok("POST", "/api/tecnicos/nota", {"red": self.r, "orden": self.o, "texto": " Cambié el conector ", "tecnico": U(502)})
        (metodo, ruta, cuerpo), = self.wispro.escritos
        self.assertEqual((metodo, ruta), ("POST", f"/order/orders/{self.o}/feedbacks"))
        self.assertEqual(cuerpo["feedback"]["feedback_kind_id"], U(812))
        self.assertEqual(cuerpo["feedback"]["body"], "Cambié el conector\n\nNino Técnico, desde la app (usuario ana)")
        for malo in ({"texto": "  "}, {"texto": "x" * 3001}, {"texto": 5}, {"orden": "x"}):
            datos = {"red": self.r, "orden": self.o, "texto": "a", **malo}
            self.assertEqual(self.pedir("POST", "/api/tecnicos/nota", datos)[0], 400, malo)
        self.assertEqual(len(self.wispro.escritos), 1)

    def test_fotos(self):
        st, d = self.foto()
        self.assertEqual(st, 201, d)
        f, = self.ver()["fotos"]
        self.assertEqual((f["id"], f["usuario"]), (d["foto"]["id"], "nino"))
        url = f"/api/tecnicos/foto?red={self.r}&orden={self.o}&foto={f['id']}"
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{url}", headers={"X-Usuario": "ana"})
        with urllib.request.urlopen(req) as res:
            self.assertEqual((res.read(), res.headers["Content-Type"], res.headers["Content-Disposition"]), (JPEG, "image/jpeg", "inline"))
            self.assertEqual(res.headers["X-Content-Type-Options"], "nosniff")
        # Con una imagen, la nota puede ir sin texto y lleva el enlace.
        self.ok("POST", "/api/tecnicos/nota", {"red": self.r, "orden": self.o, "texto": ""})
        self.assertIn(f"https://traza.ejemplo/app/#ordenes/{self.o}/{self.r}", self.wispro.escritos[0][2]["feedback"]["body"])
        self.ok("DELETE", url)
        self.assertEqual(self.ver()["fotos"], [])
        self.assertEqual(self.pedir("GET", url)[0], 404)

    def test_fotos_que_no_van(self):
        self.assertEqual(self.foto(b"<html>")[0], 400)
        self.assertEqual(self.foto(tipo="text/html")[0], 415)
        self.assertEqual(self.foto(JPEG + b"x" * api.MAX_FOTO)[0], 413)
        self.assertEqual(self.foto(orden=U(604))[0], 409)  # terminada
        self.assertEqual(self.foto(orden=U(699))[0], 409)  # no existe
        self.assertEqual(self.foto(orden="..%2F..")[0], 400)
        self.assertEqual(self.foto(Origin="https://otro.ejemplo")[0], 403)
        otra = self.red("Fotos ajenas")
        self.assertEqual(self.foto(red=otra, **{"X-Redes": str(self.r)})[0], 403)
        for foto in ("..%2Fred.db", "x", ""):
            self.assertIn(self.pedir("GET", f"/api/tecnicos/foto?red={self.r}&orden={self.o}&foto={foto}")[0], (400, 404))
        for _ in range(api.MAX_FOTOS):
            self.assertEqual(self.foto()[0], 201)
        self.assertEqual(self.foto()[0], 409)

    def test_terminar(self):
        self.foto()
        self.ok("GET", f"/api/tecnicos/agenda?red={self.r}")
        datos = {"red": self.r, "orden": self.o, "texto": "Quedó andando", "tecnico": U(501)}
        self.assertEqual(self.pedir("POST", "/api/tecnicos/terminar", {**datos, "resultado": "quizas"})[0], 400)
        self.assertEqual(self.pedir("POST", "/api/tecnicos/terminar", {**datos, "resultado": "success", "texto": ""})[0], 400)
        self.assertEqual(self.wispro.escritos, [])
        self.ok("POST", "/api/tecnicos/terminar", {**datos, "resultado": "failure"})
        (metodo, ruta, c), (metodo2, ruta2, c2) = self.wispro.escritos
        self.assertEqual((metodo, ruta), ("PATCH", f"/order/orders/{self.o}/finalize"))
        self.assertEqual((metodo2, ruta2), ("PATCH", f"/order/orders/{self.o}/close"))  # finalizada no alcanza: Wispro la sigue mostrando
        self.assertTrue(c2["feedback"]["body"].startswith("Orden cerrada"))
        self.assertEqual(c["order"], {"result": "failure"})
        self.assertEqual((c["feedback"]["creatable_id"], c["feedback"]["creatable_type"]), (U(501), "Employee"))
        self.assertTrue(c["feedback"]["body"].startswith("Quedó andando\n\nImágenes: https://traza.ejemplo/app/#ordenes/"))
        # Se ve enseguida, sin esperar a que venza lo guardado, y no se puede terminar dos veces.
        d = self.ok("GET", f"/api/tecnicos/agenda?red={self.r}")
        self.assertNotIn(2, [o["numero"] for o in d["ordenes"]])
        self.assertEqual(self.pedir("POST", "/api/tecnicos/terminar", {**datos, "resultado": "success"})[0], 409)
        self.assertEqual(len(self.wispro.escritos), 2)
        d = self.ver()  # las imágenes se siguen viendo
        self.assertEqual((d["abierta"], len(d["fotos"])), (False, 1))

    def test_dice_si_wispro_no_la_cerro(self):
        datos = {"red": self.r, "orden": self.o, "texto": "Listo", "resultado": "success"}
        ruta, bien = ("PATCH", f"/order/orders/{self.o}/finalize"), self.wispro.escrituras[("PATCH", f"/order/orders/{self.o}/finalize")]
        self.wispro.escrituras[ruta] = lambda c: (200, {"status": 200, "data": {}})  # contesta que sí y no hace nada
        st, d = self.pedir("POST", "/api/tecnicos/terminar", datos)
        self.assertEqual(st, 502)
        self.assertIn("sigue abierta", d["error"])
        self.wispro.escrituras[ruta], self.cierra = bien, "finalized"
        self.assertTrue(self.ok("POST", "/api/tecnicos/terminar", datos)["avisos"][0].startswith("La orden quedó finalizada"))

    def test_ya_finalizada_no_se_cierra_de_nuevo(self):  # si Wispro está configurado para cerrarla solo
        def finalizar(c):
            next(x for x in ORDENES if x["id"] == self.o)["state"] = "closed"
            return 200, {"status": 200, "data": {}}
        self.wispro.escrituras[("PATCH", f"/order/orders/{self.o}/finalize")] = finalizar
        self.assertEqual(self.ok("POST", "/api/tecnicos/terminar", {"red": self.r, "orden": self.o, "texto": "Listo", "resultado": "success"})["avisos"], [])
        self.assertEqual(len(self.wispro.escritos), 1)

    def test_terminar_firma_el_asignado(self):
        self.ok("POST", "/api/tecnicos/terminar", {"red": self.r, "orden": self.o, "texto": "Listo", "resultado": "success", "tecnico": U(999)})
        self.assertEqual(self.wispro.escritos[0][2]["feedback"]["creatable_id"], U(502))

    def test_terminar_sin_respuesta(self):
        datos = {"red": self.r, "orden": self.o, "texto": "Listo", "resultado": "success"}
        ruta = ("PATCH", f"/order/orders/{self.o}/finalize")
        self.wispro.escrituras[ruta] = lambda c: (200, {"status": 422, "errors": {"base": ["no se puede"]}})
        st, d = self.pedir("POST", "/api/tecnicos/terminar", datos)
        self.assertEqual(st, 502)
        self.assertIn("no se puede", d["error"])
        self.wispro.escrituras[ruta] = lambda c: (504, {})
        st, d = self.pedir("POST", "/api/tecnicos/terminar", datos)
        self.assertEqual(st, 502)
        self.assertIn("No se sabe", d["error"])
        self.assertEqual(len(self.wispro.escritos), 2)  # una vez cada una: no se reintenta solo

    def test_sin_poder_comprobar_no_escribe(self):
        antes = self.wispro.rutas["/order/orders"]
        self.wispro.rutas["/order/orders"] = lambda q, h: (200, {"status": 500, "message": "boom"})
        try:
            st, _ = self.pedir("POST", "/api/tecnicos/terminar", {"red": self.r, "orden": self.o, "texto": "Listo", "resultado": "success"})
        finally:
            self.wispro.rutas["/order/orders"] = antes
        self.assertEqual((st, self.wispro.escritos), (502, []))


# Lo heredado de la clase base ya corre en test_integraciones.py.
for _n in dir(base.IntegracionesTest):
    if _n.startswith("test_") and _n not in TecnicosTest.__dict__:
        setattr(TecnicosTest, _n, None)


for _n in dir(TecnicosTest):
    if _n.startswith("test_") and _n not in CompletarTest.__dict__:
        setattr(CompletarTest, _n, None)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(loader.loadTestsFromTestCase(c) for c in (TecnicosTest, CompletarTest))


if __name__ == "__main__":
    unittest.main()
