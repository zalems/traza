#!/usr/bin/env python3
"""Prueba si Wispro muestra imágenes dentro de un texto. ESCRIBE en Wispro, solo en la orden 2 y el
ticket 2 (de prueba): les agrega un cuadrado verde y el ícono de la app. No se repite.
Uso, en el servidor y desde la carpeta del repositorio: python3 herramientas/prueba-imagen-wispro.py RED DOMINIO"""
import base64, importlib.util, os, struct, sys, zlib
s = importlib.util.spec_from_file_location("ftth_api", "api/ftth-api.py"); api = importlib.util.module_from_spec(s); s.loader.exec_module(api)
w = api.Integraciones(os.environ.get("FTTH_INTEGRACIONES", "/srv/ftth/data/integraciones.json")).wispro(int(sys.argv[1]))
def parte(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
png = b"\x89PNG\r\n\x1a\n" + parte(b"IHDR", struct.pack(">IIBBBBB", 120, 120, 8, 2, 0, 0, 0)) + parte(b"IDAT", zlib.compress((b"\0" + b"\x00\xaa\x44" * 120) * 120)) + parte(b"IEND", b"")
img = '<p>Prueba de imagen desde traza</p><p><img src="data:image/png;base64,%s" width="120"></p><p><img src="https://%s/assets/ui/tecnicos-192.png" width="120"></p>' % (base64.b64encode(png).decode(), sys.argv[2])
def uno(base, campo, n): return next(x for x in w.todo(base) if str(x.get(campo)) == n)
def hacer(titulo, *a):
    try: w._pedir(*a); print(titulo, "-> aceptado")
    except api.IntegracionError as err: print(titulo, "->", err)
o = uno("/order/orders", "sequential_id", "2"); r = uno("/help_desk/issues", "public_id", "2")
if "Prueba de imagen" in str(r.get("description")): raise SystemExit("Ya estaba hecha: no se repite.")
print("Descripcion anterior del ticket 2:", repr(r.get("description")))
hacer("Orden 2, feedback", f"{w.url}/order/orders/{o['id']}/feedbacks", "POST", {"feedback": {"body": img}})
hacer("Ticket 2, descripcion", f"{w.url}/help_desk/issues/{r['id']}", "PUT", {"description": str(r.get("description") or "") + img})
r = uno("/help_desk/issues", "public_id", "2"); o = uno("/order/orders", "sequential_id", "2")
print("Quedo la imagen en el ticket:", "<img" in str(r.get("description")), "| en la orden:", any("<img" in str(f.get("body")) for f in o.get("feedbacks") or []))
