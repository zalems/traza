#!/usr/bin/env python3
"""Muestra cómo responde Wispro a lo que lee la app de los técnicos: órdenes, reclamos,
categorías y empleados. Solo consulta (GET). No muestra nombres, teléfonos, direcciones ni
descripciones: de cada campo, el tipo y en cuántos registros viene cargado; de los estados
y los tipos, sus valores. El token se lee de la configuración de traza y no se muestra.

Uso, en el servidor:
    sudo python3 herramientas/muestras-tecnicos.py RED      (RED: el número de la red)
"""

import collections
import importlib.util
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTAS = ("/order/orders", "/installation_orders", "/help_desk/issues", "/help_desk/categories", "/employees",
         "/sale_desk/prospects", "/sale_desk/leads")
VALORES = {"state", "status", "result", "kind", "ticketable_type", "orderable_type"}  # listas cerradas de Wispro


def resumir(items: list) -> list:
    campos = {}
    for x in items:
        for k, v in x.items():
            c = campos.setdefault(k, {"tipos": collections.Counter(), "valores": collections.Counter()})
            if v not in (None, "", [], {}):
                c["tipos"][type(v).__name__] += 1
                if isinstance(v, dict):
                    c["valores"].update(f".{s}" for s in v)
                elif k in VALORES:
                    c["valores"][str(v)[:40]] += 1
    return [f"  {k}: {dict(c['tipos']) or 'siempre vacío'}" + (f"  {dict(c['valores'])}" if c["valores"] else "")
            for k, c in sorted(campos.items())]


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        print(__doc__)
        return 2
    spec = importlib.util.spec_from_file_location("ftth_api", os.path.join(RAIZ, "api", "ftth-api.py"))
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    ruta = os.environ.get("FTTH_INTEGRACIONES", "/srv/ftth/data/integraciones.json")
    w = api.Integraciones(ruta).wispro(int(sys.argv[1]))
    if w is None:
        print(f"La red {sys.argv[1]} no está conectada con Wispro en {ruta} (¿falta sudo?).")
        return 1
    for r in RUTAS:
        try:
            data = w.get(r, page=1, per_page=100)
        except api.IntegracionError as err:
            print(f"\n{r}: {err}")
            continue
        items = [x for x in data.get("data") or [] if isinstance(x, dict)]
        total = ((data.get("meta") or {}).get("pagination") or {}).get("total_records")
        print(f"\n{r}: {total} en total, miré {len(items)}")
        print("\n".join(resumir(items)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
