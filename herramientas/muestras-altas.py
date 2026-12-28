#!/usr/bin/env python3
"""Qué entrega Wispro para hacer un alta desde la app: contratos, ONT, MikroTik, planes y ACS.
Solo consulta (GET): no escribe nada. No muestra nombres, claves, direcciones ni el token.
Uso, en el servidor y desde la carpeta del repositorio: python3 herramientas/muestras-altas.py RED IP_DEL_ACS"""
import importlib.util, os, re, socket, sys
def cargar(nombre, ruta):
    s = importlib.util.spec_from_file_location(nombre, ruta); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
api = cargar("ftth_api", "api/ftth-api.py"); mu = cargar("muestras", "herramientas/muestras-tecnicos.py")
w = api.Integraciones(os.environ.get("FTTH_INTEGRACIONES", "/srv/ftth/data/integraciones.json")).wispro(int(sys.argv[1]))
def pedir(ruta, **q):
    # Aparte de w.get: algunas rutas contestan una lista sola.
    try: _, d = api.pedir_json(w.url + ruta + ("?" + api.urlencode(q) if q else ""), {"Authorization": w.token}, api.ESPERA_WISPRO, api.TOTAL_WISPRO)
    except api.IntegracionError as err: return str(err)
    if isinstance(d, dict) and d.get("status") not in (None, 200): return f"respondio {d['status']}"
    return d.get("data", d) if isinstance(d, dict) else d
def ver(titulo, d):
    if isinstance(d, str): print(titulo, "->", d); return []
    items = [x for x in (d if isinstance(d, list) else [d]) if isinstance(x, dict)]
    print(f"{titulo} -> {type(d).__name__}, {len(d)}"); print("\n".join(mu.resumir(items))); return items
cs = ver("== 1. Contratos (todos)", pedir("/contracts", per_page=2000))
altas = sorted((c for c in cs if (c.get("public_id") or 0) >= 937), key=lambda c: c["public_id"])[-12:]
print("\n== 2. Ultimas altas: solo opciones, si o no")
sirve = re.compile(r"olt_|ont_|wan|tr069|acs|box|wifi|ssid|dhcp|catv|interface|nap|state|mac_address|traffic")
for c in altas:
    print(" #%s" % c["public_id"], "; ".join(f"{k}={v if isinstance(v, bool) or k in ('state', 'ont_custom_tr069_profile') else ('si' if v not in (None, '', []) else '-')}" for k, v in sorted(c.items()) if sirve.search(k)))
olts = ver("\n== 3. OLT", pedir("/olts"))
for o in olts[:2]:
    print("  ", {k: v for k, v in o.items() if isinstance(v, bool)})
    ver("   ONT sin contrato (cache)", pedir(f"/olts/{o['id']}/onts_from_olt"))
    if altas: ver("   ONT de la ultima alta", pedir(f"/olts/{o['id']}/onts_from_olt", contract_id=altas[-1]["id"]))
if altas:
    ver("   contracts/ID", pedir(f"/contracts/{altas[-1]['id']}")); ver("   status_ont", pedir(f"/contracts/{altas[-1]['id']}/status_ont"))
print()
for m in ver("== 4. MikroTik", pedir("/mikrotiks"))[:2]:
    ver("   interfaces", pedir(f"/mikrotiks/{m['id']}/interfaces"))
    ips = pedir(f"/mikrotiks/{m['id']}/free_ips", ip_cont="10.46.0."); print("   IP libres:", len(ips) if isinstance(ips, list) else ips)
print()
for r in ("/plans", "/clients", "/sale_desk/prospects"): ver("== 5. " + r, pedir(r, per_page=100))
print("\n== 6. ACS en la API de Wispro")
for r in ("/no-existe", "/acs", "/acs_servers", "/boxes", "/wispro_boxes", "/wisprobox", "/wisprobox/boxes", "/tr069_profiles"): ver("  " + r, pedir(r))
print("\n== 7. Feedbacks con etiquetas HTML")
fs = [f for o in w.todo("/order/orders") for f in o.get("feedbacks") or [] if isinstance(f, dict)]
print("  total", len(fs), "| con HTML", sum(bool(re.search(r"<\w+", str(f.get("body")))) for f in fs)); print("\n".join(mu.resumir(fs)))
print("\n== 8. El ACS visto desde este servidor")
for p in (80, 443, 3002, 4444, 7777):
    try: socket.create_connection((sys.argv[2], p), 3).close(); print("  puerto", p, "abierto")
    except OSError as err: print("  puerto", p, "->", err)
