#!/usr/bin/env python3
"""API de la red FTTH: redes, elementos, cables y cartas de empalme.

Un solo archivo, sin dependencias fuera de la biblioteca estándar. Guarda todo
en SQLite y atiende en 127.0.0.1 detrás de nginx, que solo deja pasar pedidos
con sesión y agrega tres cabeceras: X-Usuario y X-Redes (las obtiene de
ftth-auth.py: quién es y qué redes puede ver, "*" todas, "1,3" esas, "-"
ninguna; sin la cabecera, todas) y X-Ftth-Secreto, una clave que comparten
nginx y este servicio para que ningún otro programa de la máquina pueda
hablarle a la API haciéndose pasar por nginx. Todo lo que es de una red que el
usuario no puede ver responde 403.

  GET    /api/salud                    el servicio está vivo (sin sesión): esquema de la base y, con
                                       la clave de nginx, el código del programa que atiende
  GET    /api/yo                       quién está conectado, si administra y qué redes ve
  GET    /api/redes                    redes (una por cliente o despliegue) que el usuario puede ver
  POST   /api/redes                    {nombre} (solo quien administra)
  PUT    /api/redes/ID                 {nombre} (solo quien administra)
  GET    /api/red?red=ID               toda la red (GeoJSON, equipos y uniones) y la versión actual;
                                       red=todas: todas juntas, cada objeto con su red (solo administra)
  GET    /api/cambios?red=ID&desde=V   lo que cambió después de la versión V (incluye bajas); red=todas idem
  POST   /api/elementos                {red, tipo, nombre, estado, lon, lat, datos, notas}
  PUT    /api/elementos/ID             los mismos campos y carta, todos opcionales; mover = lon y lat.
                                       carta es la disposición de la carta de empalme y llega como
                                       cambio parcial: {lados, orden, pos} (ver carta_field)
  DELETE /api/elementos/ID?version=V   baja lógica; los cables pegados quedan sueltos en ese punto
  POST   /api/cables                   {red, nombre, tipo, fibras, por_tubo, colores, estado, tendido, coords, nodos, datos, notas}
  PUT    /api/cables/ID
  DELETE /api/cables/ID?version=V      también quita las uniones de sus fibras
  POST   /api/cables/ID/cortar         {indice | tramo + punto, version, nombre?, nombre_b?}: lo corta en dos (en una
                                       caja, NAP, botella o nodo, o en una botella nueva), con las fibras que pasaban
                                       empalmadas y las uniones de más adelante en el cable nuevo
  POST   /api/cables/unir              {a, b, version_a, version_b}: vuelve a hacer uno con dos que terminan en el
                                       mismo elemento (queda a; los empalmes directos entre los dos se quitan)
  POST   /api/equipos                  {elemento, tipo, nombre, entradas, salidas, datos, notas}: splitter u OLT
                                       (OLT: datos.desde 0 o 1, cómo se numeran los puertos al mostrarlos;
                                       datos.olt y datos.placa "0/13", la placa real que es, de una OLT que
                                       traza lee: su puerto N es el PON 0/13/N; una placa real va una sola
                                       vez por red)
  PUT    /api/equipos/ID
  DELETE /api/equipos/ID?version=V     también quita las uniones de sus puertos
  POST   /api/fusiones                 {elemento, pares: [{a, b}], tipo}: une fibras y puertos en un elemento
  PUT    /api/fusiones/ID              {a o b, version}: pasa una punta de la unión a otra fibra o puerto
  DELETE /api/fusiones/ID?version=V
  POST   /api/fusiones/borrar          {ids}: quita varias uniones (deshacer)
  GET    /api/historial?red=ID&limite=N   últimos cambios (quién, qué, cuándo)

Wispro y el panel de la OLT (se configuran en el servidor, ver "integraciones"):
  GET    /api/integracion?red=ID       si la red está conectada con Wispro y con el panel de la OLT
  GET    /api/integracion/nap?elemento=ID       la NAP en Wispro, sus contratos, el cliente de traza de
                                       cada uno y la potencia de su ONT (refrescar=1 vuelve a leer;
                                       candidatas=1 suma las NAPs de Wispro con que se puede vincular)
  GET    /api/integracion/cliente?elemento=ID   el contrato de un cliente y su ONT
  GET    /api/integracion/estados?red=ID|todas  el estado de la ONT de cada cliente del mapa, según el
                                       panel de la OLT (para la vista de señal): {clientes: {ID: {estado,
                                       rx, cuando, causa, interfaz, motivo, nap}}, leido, conectadas, errores, olts};
                                       olts: las placas PON de cada OLT con lo que se lee de cada puerto
                                       (emite, ONT, en línea, caídas, tráfico), para las placas vinculadas
  GET    /api/integracion/cajas?red=ID|todas    cada NAP del mapa con su NAP de Wispro (bocas, contratos) y
                                       la lectura de la ONT de cada contrato: {cajas: {ID: {nap (con su
                                       ubicacion en Wispro), lecturas: [{rx, estado, interfaz}], sin_lectura,
                                       contratos: [{id, numero, cliente, estado, puerto, rx, ont, interfaz}]}},
                                       leido, conectadas, errores}
  GET    /api/olt?red=ID               el tablero de la OLT de la red, con lo que leyó el panel: onts (estado,
                                       potencia, última caída, contrato, cliente y caja del mapa), pon (ONT
                                       y en línea por puerto, potencia promedio y peor), resumen, novedades
                                       (PON caído, caídas juntas, caja sin señal, señal crítica, PON que
                                       perdió potencia), recientes (lo que cayó y volvió en dos días)
  GET    /api/olt/ont?red=ID&ont=N[&horas=24|168|720]   la potencia de una ONT en el tiempo y sus eventos
  GET    /api/olt/historia?red=ID[&horas=24|168|720][&olt=NOMBRE&pon=0/1/3]   lo que traza anotó cada 5
                                       minutos (olt.db): ONT y en línea, potencia promedio y peor, de toda
                                       la red o de un puerto PON
  GET    /api/olt/caidas?red=ID[&horas=24|168|720]   las caídas (OLT leídas directo): las de ahora con su
                                       cliente y motivo, grupos por PON, bitácora y reincidentes
  GET    /api/olt/caidas.csv?red=ID[&horas=…]   la bitácora para Excel
  GET    /api/olt/cambios?red=ID[&desde=CURSOR]   para el bot: los cortes que abrieron y cerraron
                                       después del cursor, con el cursor nuevo (sin cursor: solo el cursor)
  GET    /api/integracion/sincronizacion?red=ID   la rutina que sincroniza con Wispro: {activa, cada_s, naps,
                                       ultima: {cuando, altas, vinculados, cambios, movidos, bajas, naps_creadas,
                                       omitidos, error, duracion_s}}
  GET    /api/tecnicos/agenda?red=ID[&refrescar=1]   para la app de los técnicos: {empleados, ordenes (sin
                                       terminar), reclamos (abiertos)} de Wispro, cada uno con la ficha del
                                       cliente (teléfono, dirección, ubicación, caja, ONT). Solo lectura
  GET    /api/tecnicos/orden?red=ID&orden=UUID   lo cargado en una orden o un reclamo (vale el id de cualquiera
                                       de los dos, también en foto): {abierta, notas (de Wispro), fotos}
  POST   /api/tecnicos/nota            {red, orden, texto, tecnico}: agrega una nota a la orden en Wispro
  POST   /api/tecnicos/terminar        {red, orden, resultado (success|failure), texto, tecnico}: la finaliza en Wispro
                                       (nota y terminar con «reclamo» en vez de «orden»: lo escrito se agrega a su
                                       descripción y, en terminar, queda cerrado)
  GET    /api/tecnicos/foto?red=ID&orden=UUID&foto=ID   una imagen (quedan en data/fotos, no en Wispro)
  POST   /api/tecnicos/foto?red=ID&orden=UUID   agrega una (el cuerpo es el JPEG, hasta 1 MB); DELETE la quita
  GET    /api/tecnicos/altas?red=ID[&refrescar=1]   las altas que falta dar: {habilitado, altas, errores}
  GET    /api/tecnicos/alta?red=ID&contrato=N   una: {paso (datos|ont|mac|servidor|listo), faltan, haciendo, falla,
                                         ont, mac, ip, nap, naps, cliente}; por ahora, solo para quien administra
  GET    /api/tecnicos/alta/onts?red=ID&contrato=N   las ONT sin autorizar que ve la OLT del contrato
  POST   /api/tecnicos/alta            {red, contrato, serie, interfaz, mac?, sacar_de?}: hace lo que falte en segundo plano (202);
                                         sacar_de: el contrato que tiene la MAC de esta ONT (reutilizada), para sacársela
  POST   /api/tecnicos/alta/nap        {red, contrato, nap}: la caja NAP del contrato en Wispro
  GET    /api/tecnicos/contrato?red=ID&orden=UUID[&refrescar=1]   lo que se sabe del interesado de una orden de instalación:
                                         {contrato (si ya tiene), impide, datos, planes}
                                         con nueva=1 en lugar de la orden: lo que pide un alta desde cero, sin interesado
  POST   /api/tecnicos/contrato        {red, orden, nombre, documento, telefono, correo?, cuit?, persona?, iva?, calle, numero, ciudad, plan, cliente?}
                                         o {red, nueva: true, …, latitud, longitud}:
                                         crea el cliente y el contrato en Wispro (201 {contrato, avisos}); si se parece a
                                         clientes que ya están, 200 {parecidos} y se repite con cliente = su id o «nuevo»
  GET    /api/tecnicos/wifi?red=ID&contrato=N   el WiFi de su ONT según el ACS, sin las claves: {estado (listo|no_esta|
                                         sin_ont|sin_acs), ont, redes, reglas, una_sola, haciendo, falla, confirmado,
                                         espera (lo que se dejó cargado), solo (cómo salió eso),
                                         pedido (el alta ya cargó el perfil del ACS)}
  POST   /api/tecnicos/wifi            {red, contrato, nombre, nombre5?, clave}: lo cambia en segundo plano (202); si la ONT
                                         no está en el ACS, lo deja cargado y lo pone cuando aparezca. {…, cancelar: true}: lo saca
  GET    /api/tecnicos/clientes?red=ID&q=TEXTO   hasta 30 fichas: por nombre, contrato, dirección, NAP o serie
  GET    /api/agente/clientes?red=ID   para el agente de WhatsApp: {leido (la OLT), wispro_leido, clientes: [{contrato, estado,
                                       telefonos, nap, interfaz, ont}]}. Sin nombre ni dirección. Solo lectura
  POST   /api/integracion/nap/medir    {elemento}: potencia en vivo de las ONTs de la NAP, por Wispro
  POST   /api/integracion/cliente/medir  {elemento}
  POST   /api/integracion/nap/importar {elemento, contratos}: agrega al mapa los clientes que faltan
  POST   /api/integracion/vincular     {cliente, contrato}: confirma que un cliente es el de ese contrato
  POST   /api/integracion/desvincular  {cliente, contrato, deshacer?}: ese cliente no es el de ese contrato
  GET    /api/integracion/importacion?red=N[&olts=A,B][&leer=0]  qué cajas y clientes de Wispro faltan en el mapa
         (sin cambiar nada), de qué OLTs de Wispro; leer=0: con la última lectura de Wispro
  POST   /api/integracion/importacion  {red, cajas, clientes, igual?, olts?}: los agrega de una vez (una versión)
  POST   /api/integracion/importacion/deshacer {red, version}: quita lo que agregó esa importación
  POST   /api/integracion/importacion/quitar {red, olts}: quita lo que se trajo de esas OLTs de Wispro

Extremos de una unión, siempre dentro de un elemento:
  cCABLE:LADO:FIBRA   fibra de un cable; LADO a = el tramo hacia el comienzo del
                      cable, b = el tramo hacia el final (un cable que pasa por el
                      elemento tiene los dos; uno que empieza o termina, uno solo)
  qEQUIPO:e:N         entrada N de un splitter
  qEQUIPO:s:N         salida N de un splitter o puerto PON N de una OLT

PUT y DELETE aceptan la versión que el usuario tenía a la vista: si mientras
tanto alguien cambió ese objeto, la respuesta es 409 con el estado actual.

Uso:
  ftth-api.py serve [--db RUTA] [--port 8901] [--secreto ARCHIVO] [--integraciones ARCHIVO]
  ftth-api.py integraciones ver | wispro RED | panel RED URL [--olt N] | quitar RED [wispro|panel] | probar RED
                           | sincronizar RED [on|off|ahora] [--cada S] [--naps|--sin-naps]
                           | naps-a-wispro RED [--aplicar] [--limite N]
"""

import argparse
import base64
import contextlib
import errno
import fcntl
import getpass
import hashlib
import hmac
import html
import http.client
import json
import logging
import math
import os
import re
import secrets
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from concurrent.futures import TimeoutError as FuturesTimeout
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlencode, urlsplit

MAX_BODY = 256 * 1024
MAX_NOMBRE = 80
TODAS = "todas"  # red=todas: todas las redes juntas, solo para leer y solo para quien administra
MAX_NOTAS = 2000
MAX_DATOS = 8 * 1024
MAX_VERTICES = 2000
MAX_FIBRAS = 864
MAX_POR_TUBO = 48
MAX_PARES = 864
MAX_LADOS = 400
MAX_BLOQUES = 800  # cables y equipos que se pueden acomodar en una carta
MAX_POS = 100000  # coordenadas del modo libre, en píxeles
MAX_CARTA = 96 * 1024

TIPOS_ELEMENTO = ("nodo", "poste", "caja", "nap", "botella", "cliente", "reserva")
TIPOS_CABLE = ("troncal", "distribucion", "bajada")
ESTADOS = ("proyectado", "instalado", "activo", "baja")
TENDIDOS = ("aereo", "subterraneo", "fachada")
# Código de colores de fibras y tubos: TIA-598 (azul, naranja, verde…) o ABNT,
# el de los cables fabricados en Brasil (verde, amarillo, blanco…).
COLORES = ("tia598", "abnt")

# Dónde se arma una carta de empalme (uniones de fibras y equipos adentro).
TIPOS_CON_CARTA = ("nodo", "caja", "nap", "botella")
TIPOS_EQUIPO = ("splitter", "olt")
MODOS_SPLITTER = ("plc", "fbt")
SALIDAS_PLC = (2, 4, 8, 16, 32, 64, 128)
MAX_PUERTOS_OLT = 256
# La placa real que es una placa de OLT de una carta: "0/13" (chasis/slot); su puerto N es el PON 0/13/N.
PLACA_OLT = re.compile(r"[0-9]{1,3}(/[0-9]{1,3}){0,2}")
# El número de una OLT en traza: el de las cargadas (hexadecimal) o el del panel (p1).
ID_OLT = re.compile(r"p[0-9]{1,9}|[0-9a-f]{6,16}")
TIPOS_UNION = ("fusion", "conector")

EXTREMO_CABLE = re.compile(r"c([1-9][0-9]{0,15}):([ab]):([1-9][0-9]{0,3})")
EXTREMO_EQUIPO = re.compile(r"q([1-9][0-9]{0,15}):([es]):([1-9][0-9]{0,3})")
LADO_CARTA = re.compile(r"c([1-9][0-9]{0,15}):([ab])")
# Un bloque de la carta: el lado de un cable (c12:a) o un equipo (q3).
BLOQUE_CARTA = re.compile(r"c[1-9][0-9]{0,15}:[ab]|q[1-9][0-9]{0,15}")
RELACION_FBT = re.compile(r"([1-9][0-9]?)/([1-9][0-9]?)")

# Versión del esquema de la base (PRAGMA user_version). Cada cambio de
# estructura suma un paso en MIGRACIONES.
ESQUEMA = 2


def codigo_propio() -> str:
    """Resumen de este archivo tal como se cargó: el instalador lo compara con el
    instalado para saber que la API que atiende es la nueva (y no una vieja que
    no se reinició)."""
    try:
        with open(os.path.abspath(__file__), "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()[:12]
    except OSError:
        return ""


CODIGO = codigo_propio()

log = logging.getLogger("ftth-api")


class ApiError(Exception):
    def __init__(self, status: int, message: str, extra: dict = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra or {}


# ------------------------------------------------------------------------- base

MIGRACIONES = {
    1: """
CREATE TABLE IF NOT EXISTS meta (
    clave  TEXT PRIMARY KEY,
    valor  INTEGER NOT NULL
);
INSERT OR IGNORE INTO meta (clave, valor) VALUES ('version', 0);

CREATE TABLE IF NOT EXISTS redes (
    id          INTEGER PRIMARY KEY,
    nombre      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    creado      TEXT NOT NULL,
    creado_por  TEXT
);

CREATE TABLE IF NOT EXISTS elementos (
    id              INTEGER PRIMARY KEY,
    red_id          INTEGER NOT NULL REFERENCES redes(id),
    tipo            TEXT NOT NULL,
    nombre          TEXT NOT NULL DEFAULT '',
    estado          TEXT NOT NULL DEFAULT 'instalado',
    lon             REAL NOT NULL,
    lat             REAL NOT NULL,
    datos           TEXT NOT NULL DEFAULT '{}',
    notas           TEXT NOT NULL DEFAULT '',
    creado          TEXT NOT NULL,
    creado_por      TEXT,
    modificado      TEXT NOT NULL,
    modificado_por  TEXT,
    version         INTEGER NOT NULL,
    borrado         TEXT
);
CREATE INDEX IF NOT EXISTS elementos_red_version ON elementos(red_id, version);

CREATE TABLE IF NOT EXISTS cables (
    id              INTEGER PRIMARY KEY,
    red_id          INTEGER NOT NULL REFERENCES redes(id),
    tipo            TEXT NOT NULL,
    nombre          TEXT NOT NULL DEFAULT '',
    fibras          INTEGER NOT NULL DEFAULT 12,
    estado          TEXT NOT NULL DEFAULT 'instalado',
    tendido         TEXT NOT NULL DEFAULT 'aereo',
    coords          TEXT NOT NULL,
    nodos           TEXT NOT NULL,
    largo_m         REAL NOT NULL DEFAULT 0,
    datos           TEXT NOT NULL DEFAULT '{}',
    notas           TEXT NOT NULL DEFAULT '',
    creado          TEXT NOT NULL,
    creado_por      TEXT,
    modificado      TEXT NOT NULL,
    modificado_por  TEXT,
    version         INTEGER NOT NULL,
    borrado         TEXT
);
CREATE INDEX IF NOT EXISTS cables_red_version ON cables(red_id, version);

-- Qué elementos sostienen a qué cables: para que un cable siga a su poste.
CREATE TABLE IF NOT EXISTS anclajes (
    cable_id     INTEGER NOT NULL REFERENCES cables(id),
    elemento_id  INTEGER NOT NULL REFERENCES elementos(id),
    PRIMARY KEY (cable_id, elemento_id)
);
CREATE INDEX IF NOT EXISTS anclajes_elemento ON anclajes(elemento_id);

CREATE TABLE IF NOT EXISTS historial (
    id           INTEGER PRIMARY KEY,
    red_id       INTEGER NOT NULL,
    fecha        TEXT NOT NULL,
    usuario      TEXT,
    accion       TEXT NOT NULL,
    tabla        TEXT NOT NULL,
    registro_id  INTEGER NOT NULL,
    detalle      TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS historial_red ON historial(red_id, id);
""",
    # 0.4.0: estructura de fibras de los cables y cartas de empalme.
    2: """
-- Fibras por tubo (0 = automático: hasta 12 en un tubo, si no tubos de 12) y
-- código de colores de fibras y tubos.
ALTER TABLE cables ADD COLUMN por_tubo INTEGER NOT NULL DEFAULT 0;
ALTER TABLE cables ADD COLUMN colores TEXT NOT NULL DEFAULT 'tia598';

-- Cómo se dibuja la carta de empalme (de qué lado va cada cable).
ALTER TABLE elementos ADD COLUMN carta TEXT NOT NULL DEFAULT '{}';

-- Equipos dentro de un elemento: splitters y OLT.
CREATE TABLE IF NOT EXISTS equipos (
    id              INTEGER PRIMARY KEY,
    red_id          INTEGER NOT NULL REFERENCES redes(id),
    elemento_id     INTEGER NOT NULL REFERENCES elementos(id),
    tipo            TEXT NOT NULL,
    nombre          TEXT NOT NULL DEFAULT '',
    entradas        INTEGER NOT NULL,
    salidas         INTEGER NOT NULL,
    datos           TEXT NOT NULL DEFAULT '{}',
    notas           TEXT NOT NULL DEFAULT '',
    creado          TEXT NOT NULL,
    creado_por      TEXT,
    modificado      TEXT NOT NULL,
    modificado_por  TEXT,
    version         INTEGER NOT NULL,
    borrado         TEXT
);
CREATE INDEX IF NOT EXISTS equipos_red_version ON equipos(red_id, version);
CREATE INDEX IF NOT EXISTS equipos_elemento ON equipos(elemento_id);

-- Uniones (fusiones o conectores) entre dos extremos dentro de un elemento.
CREATE TABLE IF NOT EXISTS fusiones (
    id              INTEGER PRIMARY KEY,
    red_id          INTEGER NOT NULL REFERENCES redes(id),
    elemento_id     INTEGER NOT NULL REFERENCES elementos(id),
    a               TEXT NOT NULL,
    b               TEXT NOT NULL,
    tipo            TEXT NOT NULL DEFAULT 'fusion',
    notas           TEXT NOT NULL DEFAULT '',
    creado          TEXT NOT NULL,
    creado_por      TEXT,
    modificado      TEXT NOT NULL,
    modificado_por  TEXT,
    version         INTEGER NOT NULL,
    borrado         TEXT
);
CREATE INDEX IF NOT EXISTS fusiones_red_version ON fusiones(red_id, version);
CREATE INDEX IF NOT EXISTS fusiones_elemento ON fusiones(elemento_id);
""",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def haversine_m(a, b) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(min(1.0, math.sqrt(h)))


def line_length_m(coords) -> float:
    return sum(haversine_m(coords[i], coords[i + 1]) for i in range(len(coords) - 1))


def lados_en(nodos: list, elemento_id: int) -> set:
    """Lados del cable que hay en un elemento: 'a' (el tramo hacia el comienzo) si
    el cable no empieza ahí, 'b' (hacia el final) si no termina ahí. Si pasa más
    de una vez, cuentan la primera entrada y la última salida."""
    pos = [i for i, n in enumerate(nodos) if n == elemento_id]
    if not pos:
        return set()
    out = set()
    if pos[0] > 0:
        out.add("a")
    if pos[-1] < len(nodos) - 1:
        out.add("b")
    return out


def parse_extremo(value):
    """'c12:a:5' -> ('c', 12, 'a', 5); 'q3:s:2' -> ('q', 3, 's', 2)."""
    if isinstance(value, str):
        for kind, pattern in (("c", EXTREMO_CABLE), ("q", EXTREMO_EQUIPO)):
            m = pattern.fullmatch(value)
            if m and int(m[1]) <= MAX_ENTERO:
                return kind, int(m[1]), m[2], int(m[3])
    shown = value[:40] if isinstance(value, str) else type(value).__name__
    raise ApiError(HTTPStatus.BAD_REQUEST, f"Extremo inválido: {shown}.")


class Store:
    """Acceso a la base. Una conexión por hilo; cada escritura va en una transacción."""

    def __init__(self, path: str):
        self.path = path
        self.local = threading.local()
        self.migrate()
        # Sin conexiones abiertas entre pedidos, SQLite vuelca el WAL a la base
        # al cerrar la última: red.db queda completa por sí sola.
        self.close()

    def conn(self) -> sqlite3.Connection:
        c = getattr(self.local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA busy_timeout=10000")
            self.local.conn = c
        return c

    def close(self):
        """Cierra la conexión del hilo actual (cada pedido corre en un hilo propio)."""
        c = getattr(self.local, "conn", None)
        if c is not None:
            self.local.conn = None
            c.close()

    def migrate(self):
        c = self.conn()
        actual = c.execute("PRAGMA user_version").fetchone()[0]
        if actual > ESQUEMA:
            raise SystemExit(f"La base {self.path} es de una versión más nueva ({actual}) que este programa ({ESQUEMA}).")
        for numero in range(actual + 1, ESQUEMA + 1):
            c.execute("BEGIN IMMEDIATE")
            try:
                for sentencia in MIGRACIONES[numero].split(";\n"):
                    if sentencia.strip():
                        c.execute(sentencia)
                c.execute(f"PRAGMA user_version = {numero}")
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
            log.info("base %s: esquema %d aplicado", self.path, numero)

    # --- transacciones y versión
    def begin(self):
        self.conn().execute("BEGIN IMMEDIATE")

    def commit(self):
        self.conn().execute("COMMIT")

    def rollback(self):
        try:
            self.conn().execute("ROLLBACK")
        except sqlite3.Error:
            pass

    def version(self) -> int:
        return self.conn().execute("SELECT valor FROM meta WHERE clave = 'version'").fetchone()["valor"]

    def next_version(self) -> int:
        c = self.conn()
        c.execute("UPDATE meta SET valor = valor + 1 WHERE clave = 'version'")
        return self.version()

    def log_change(self, red_id, usuario, accion, tabla, registro_id, detalle):
        self.conn().execute(
            "INSERT INTO historial (red_id, fecha, usuario, accion, tabla, registro_id, detalle) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (red_id, now_iso(), usuario, accion, tabla, registro_id, json.dumps(detalle, ensure_ascii=False)),
        )
        log.info("%s %s %s %d (red %d)", usuario, accion, tabla, registro_id, red_id)

    # --- redes
    def networks(self):
        rows = self.conn().execute(
            "SELECT r.id, r.nombre, r.creado, r.creado_por, "
            "(SELECT COUNT(*) FROM elementos e WHERE e.red_id = r.id AND e.borrado IS NULL) AS elementos, "
            "(SELECT COUNT(*) FROM cables c WHERE c.red_id = r.id AND c.borrado IS NULL) AS cables "
            "FROM redes r ORDER BY r.nombre COLLATE NOCASE"
        ).fetchall()
        return [dict(r) for r in rows]

    def red_de(self, tabla: str, registro_id: int):
        """La red de un elemento, cable, equipo o unión (aunque esté borrado); None si no existe."""
        consultas = {
            "elementos": "SELECT red_id FROM elementos WHERE id = ?",
            "cables": "SELECT red_id FROM cables WHERE id = ?",
            "equipos": "SELECT e.red_id FROM equipos q JOIN elementos e ON e.id = q.elemento_id WHERE q.id = ?",
            "fusiones": "SELECT e.red_id FROM fusiones f JOIN elementos e ON e.id = f.elemento_id WHERE f.id = ?",
        }
        row = self.conn().execute(consultas[tabla], (registro_id,)).fetchone()
        return row["red_id"] if row else None

    def network_info(self, red_id: int):
        row = self.conn().execute("SELECT id, nombre, creado, creado_por FROM redes WHERE id = ?", (red_id,)).fetchone()
        return dict(row) if row else None

    def add_network(self, nombre: str, usuario: str):
        self.begin()
        try:
            cur = self.conn().execute(
                "INSERT INTO redes (nombre, creado, creado_por) VALUES (?, ?, ?)", (nombre, now_iso(), usuario)
            )
            red_id = cur.lastrowid
            self.log_change(red_id, usuario, "crear", "redes", red_id, {"nombre": nombre})
            self.commit()
        except sqlite3.IntegrityError:
            self.rollback()
            raise ApiError(HTTPStatus.CONFLICT, "Ya existe una red con ese nombre.")
        except Exception:
            self.rollback()
            raise
        return self.network_info(red_id)

    def rename_network(self, red_id: int, nombre: str, usuario: str):
        self.begin()
        try:
            antes = self.network_info(red_id)
            if antes is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa red.")
            self.conn().execute("UPDATE redes SET nombre = ? WHERE id = ?", (nombre, red_id))
            self.log_change(red_id, usuario, "editar", "redes", red_id, {"nombre": nombre, "antes": antes["nombre"]})
            self.commit()
        except sqlite3.IntegrityError:
            self.rollback()
            raise ApiError(HTTPStatus.CONFLICT, "Ya existe una red con ese nombre.")
        except Exception:
            self.rollback()
            raise
        return self.network_info(red_id)

    # --- lectura de la red
    @staticmethod
    def element_feature(row) -> dict:
        return {
            "type": "Feature",
            "id": row["id"],
            "geometry": {"type": "Point", "coordinates": [row["lon"], row["lat"]]},
            "properties": {
                "id": row["id"],
                "red": row["red_id"],
                "tipo": row["tipo"],
                "nombre": row["nombre"],
                "estado": row["estado"],
                "datos": json.loads(row["datos"] or "{}"),
                "carta": json.loads(row["carta"] or "{}"),
                "notas": row["notas"],
                "creado": row["creado"],
                "creado_por": row["creado_por"],
                "modificado": row["modificado"],
                "modificado_por": row["modificado_por"],
                "version": row["version"],
            },
        }

    @staticmethod
    def cable_feature(row) -> dict:
        return {
            "type": "Feature",
            "id": row["id"],
            "geometry": {"type": "LineString", "coordinates": json.loads(row["coords"])},
            "properties": {
                "id": row["id"],
                "red": row["red_id"],
                "tipo": row["tipo"],
                "nombre": row["nombre"],
                "fibras": row["fibras"],
                "por_tubo": row["por_tubo"],
                "colores": row["colores"],
                "estado": row["estado"],
                "tendido": row["tendido"],
                "largo_m": round(row["largo_m"], 1),
                "nodos": json.loads(row["nodos"]),
                "datos": json.loads(row["datos"] or "{}"),
                "notas": row["notas"],
                "creado": row["creado"],
                "creado_por": row["creado_por"],
                "modificado": row["modificado"],
                "modificado_por": row["modificado_por"],
                "version": row["version"],
            },
        }

    @staticmethod
    def equipo_json(row) -> dict:
        return {
            "id": row["id"],
            "red": row["red_id"],
            "elemento": row["elemento_id"],
            "tipo": row["tipo"],
            "nombre": row["nombre"],
            "entradas": row["entradas"],
            "salidas": row["salidas"],
            "datos": json.loads(row["datos"] or "{}"),
            "notas": row["notas"],
            "creado": row["creado"],
            "creado_por": row["creado_por"],
            "modificado": row["modificado"],
            "modificado_por": row["modificado_por"],
            "version": row["version"],
        }

    @staticmethod
    def fusion_json(row) -> dict:
        return {
            "id": row["id"],
            "red": row["red_id"],
            "elemento": row["elemento_id"],
            "a": row["a"],
            "b": row["b"],
            "tipo": row["tipo"],
            "notas": row["notas"],
            "creado": row["creado"],
            "creado_por": row["creado_por"],
            "modificado": row["modificado"],
            "modificado_por": row["modificado_por"],
            "version": row["version"],
        }

    @staticmethod
    def tombstone(row) -> dict:
        out = {"id": row["id"], "red": row["red_id"], "borrado": True, "modificado_por": row["modificado_por"], "version": row["version"]}
        if "elemento_id" in row.keys():
            out["elemento"] = row["elemento_id"]
        return out

    def network(self, red_id) -> dict:
        """Toda una red; con red_id None, todas juntas (la vista de quien administra)."""
        c = self.conn()
        filtro, params = ("red_id = ? AND", (red_id,)) if red_id is not None else ("", ())
        # Lectura consistente: todo de un mismo momento.
        c.execute("BEGIN")
        try:
            version = self.version()
            rows = {
                tabla: c.execute(
                    f"SELECT * FROM {tabla} WHERE {filtro} borrado IS NULL ORDER BY id", params
                ).fetchall()
                for tabla in ("elementos", "cables", "equipos", "fusiones")
            }
        finally:
            c.execute("COMMIT")
        return {
            "version": version,
            "elementos": {"type": "FeatureCollection", "features": [self.element_feature(r) for r in rows["elementos"]]},
            "cables": {"type": "FeatureCollection", "features": [self.cable_feature(r) for r in rows["cables"]]},
            "equipos": [self.equipo_json(r) for r in rows["equipos"]],
            "fusiones": [self.fusion_json(r) for r in rows["fusiones"]],
        }

    def changes(self, red_id, since: int) -> dict:
        c = self.conn()
        filtro, params = ("red_id = ? AND", (red_id, since)) if red_id is not None else ("", (since,))
        c.execute("BEGIN")
        try:
            version = self.version()
            rows = {
                tabla: c.execute(
                    f"SELECT * FROM {tabla} WHERE {filtro} version > ? ORDER BY version, id", params
                ).fetchall()
                for tabla in ("elementos", "cables", "equipos", "fusiones")
            }
        finally:
            c.execute("COMMIT")
        vivo = {
            "elementos": self.element_feature,
            "cables": self.cable_feature,
            "equipos": self.equipo_json,
            "fusiones": self.fusion_json,
        }
        out = {"version": version}
        for tabla, fn in vivo.items():
            out[tabla] = [self.tombstone(r) if r["borrado"] else fn(r) for r in rows[tabla]]
        return out

    def history(self, red_id: int, limit: int):
        rows = self.conn().execute(
            "SELECT id, fecha, usuario, accion, tabla, registro_id, detalle FROM historial WHERE red_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (red_id, limit),
        ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["detalle"] = json.loads(item["detalle"] or "{}")
            out.append(item)
        return out

    # --- control de concurrencia
    def check_version(self, row, expected, feature_fn):
        """Si el usuario editó una versión vieja, 409 con lo que hay ahora."""
        if expected is not None and expected != row["version"]:
            raise ApiError(
                HTTPStatus.CONFLICT,
                f"Mientras lo tenías abierto, {row['modificado_por'] or 'otro usuario'} lo cambió. "
                "Se cargó la versión actual: revisala y volvé a guardar.",
                {"actual": feature_fn(row)},
            )

    # --- uniones: utilidades
    def _live_fusions(self, where: str, params) -> list:
        return self.conn().execute(f"SELECT * FROM fusiones WHERE borrado IS NULL AND {where} ORDER BY id", params).fetchall()

    def _cable_fusions(self, cable_id: int) -> list:
        """Uniones vivas que usan alguna fibra de un cable (en cualquier elemento)."""
        patron = f"c{cable_id}:%"
        return self._live_fusions("(a LIKE ? OR b LIKE ?)", (patron, patron))

    def _drop_fusions(self, rows, version, t, usuario) -> list:
        """Baja lógica de uniones; devuelve las lápidas para el visor."""
        out = []
        for r in rows:
            self.conn().execute(
                "UPDATE fusiones SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (t, t, usuario, version, r["id"]),
            )
            out.append({"id": r["id"], "borrado": True, "elemento": r["elemento_id"], "modificado_por": usuario,
                        "version": version})
        return out

    def _names(self, element_ids) -> str:
        ids = sorted(set(element_ids))
        if not ids:
            return ""
        marks = ",".join("?" * len(ids))
        rows = self.conn().execute(f"SELECT id, nombre, tipo FROM elementos WHERE id IN ({marks})", ids).fetchall()
        nombres = [r["nombre"] or r["tipo"] for r in rows]
        if len(nombres) <= 1:
            return "".join(nombres)
        return ", ".join(nombres[:-1]) + " y " + nombres[-1]

    # --- elementos
    def get_element(self, element_id: int):
        return self.conn().execute("SELECT * FROM elementos WHERE id = ? AND borrado IS NULL", (element_id,)).fetchone()

    def add_element(self, red_id: int, fields: dict, usuario: str) -> dict:
        t = now_iso()
        self.begin()
        try:
            v = self.next_version()
            cur = self.conn().execute(
                "INSERT INTO elementos (red_id, tipo, nombre, estado, lon, lat, datos, carta, notas, creado, creado_por, "
                "modificado, modificado_por, version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    red_id, fields["tipo"], fields.get("nombre", ""), fields.get("estado", "instalado"),
                    fields["lon"], fields["lat"], json.dumps(fields.get("datos", {}), ensure_ascii=False),
                    json.dumps(merge_carta({}, fields.get("carta", {}))), fields.get("notas", ""), t, usuario, t, usuario, v,
                ),
            )
            element_id = cur.lastrowid
            self.log_change(red_id, usuario, "crear", "elementos", element_id,
                            {"tipo": fields["tipo"], "nombre": fields.get("nombre", "")})
            out = {"elemento": self.element_feature(self.get_element(element_id)), "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def _insertar(self, red_id: int, fields: dict, usuario: str, t: str, version: int, origen: str = None,
                  lote: int = None) -> int:
        cur = self.conn().execute(
            "INSERT INTO elementos (red_id, tipo, nombre, estado, lon, lat, datos, carta, notas, creado, creado_por, "
            "modificado, modificado_por, version) VALUES (?, ?, ?, ?, ?, ?, ?, '{}', ?, ?, ?, ?, ?, ?)",
            (red_id, fields["tipo"], fields.get("nombre", ""), fields.get("estado", "instalado"), fields["lon"],
             fields["lat"], json.dumps(fields.get("datos", {}), ensure_ascii=False), fields.get("notas", ""),
             t, usuario, t, usuario, version),
        )
        detalle = {"tipo": fields["tipo"], "nombre": fields.get("nombre", "")}
        if origen:
            detalle["origen"] = origen
        if lote:
            detalle["lote"] = lote  # para deshacer una importación entera
        self.log_change(red_id, usuario, "crear", "elementos", cur.lastrowid, detalle)
        return cur.lastrowid

    def importar_elementos(self, red_id: int, preparar, usuario: str, origen: str = None, lote: bool = False) -> dict:
        """Agrega los elementos que calcula preparar(), que lee la base dentro de la misma
        transacción: dos pedidos a la vez no agregan dos veces lo mismo. preparar
        devuelve (nuevos, extra); todos van con una sola versión. Con lote=True, esa
        versión queda en el historial como número de la importación (para deshacerla)."""
        t = now_iso()
        self.begin()
        try:
            nuevos, extra = preparar()
            if nuevos:
                v = self.next_version()
                ids = [self._insertar(red_id, f, usuario, t, v, origen, lote=v if lote else None) for f in nuevos]
                out = {"elementos": [self.element_feature(self.get_element(i)) for i in ids], "version": v}
            else:
                out = {"elementos": [], "version": self.version()}
            self.commit()
        except Exception:
            self.rollback()
            raise
        out.update(extra)
        return out

    def importar_clientes(self, red_id: int, preparar, usuario: str, origen: str = None) -> dict:
        """Agrega los clientes que calcula preparar(clientes de la red); devuelve (nuevos, omitidos)."""
        def todo():
            nuevos, omitidos = preparar(self.clientes_red(red_id))
            return nuevos, {"omitidos": omitidos}
        return self.importar_elementos(red_id, todo, usuario, origen)

    def ultima_importacion(self, red_id: int):
        """La última importación de la red de la que queda algo en el mapa:
        {"version", "fecha", "usuario", "elementos"} o None."""
        row = self.conn().execute(
            "SELECT json_extract(h.detalle, '$.lote') AS lote, MIN(h.fecha) AS fecha, MIN(h.usuario) AS usuario, "
            "COUNT(*) AS elementos FROM historial h JOIN elementos e ON e.id = h.registro_id AND e.borrado IS NULL "
            "WHERE h.red_id = ? AND h.tabla = 'elementos' AND h.accion = 'crear' "
            "AND json_extract(h.detalle, '$.lote') IS NOT NULL GROUP BY lote ORDER BY lote DESC LIMIT 1",
            (red_id,)).fetchone()
        if row is None:
            return None
        return {"version": row["lote"], "fecha": row["fecha"], "usuario": row["usuario"], "elementos": row["elementos"]}

    def deshacer_importacion(self, red_id: int, lote: int, usuario: str) -> dict:
        """Quita lo que agregó una importación (la de la versión `lote`), salvo lo que se
        tocó después o lo que ya tiene cables, equipos o uniones."""
        self.begin()
        try:
            ids = [r["registro_id"] for r in self.conn().execute(
                "SELECT registro_id FROM historial WHERE red_id = ? AND tabla = 'elementos' AND accion = 'crear' "
                "AND json_extract(detalle, '$.lote') = ?", (red_id, lote))]
            if not ids:
                raise ApiError(HTTPStatus.NOT_FOUND, "No hay una importación con ese número en esta red.")
            out = self._quitar_importados(red_id, {i: lote for i in ids}, usuario, "deshacer importación")
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def quitar_importados(self, red_id: int, ids, usuario: str, origen: str) -> dict:
        """Quita, de estos elementos, los que agregó una importación y siguen como quedaron
        (lo dibujado a mano, lo que se tocó después o tiene cables, equipos o uniones, queda)."""
        self.begin()
        try:
            lotes = {i: None for i in ids}
            lista = list(lotes)
            for k in range(0, len(lista), 500):
                parte = lista[k:k + 500]
                for r in self.conn().execute(
                        "SELECT registro_id, json_extract(detalle, '$.lote') AS lote FROM historial WHERE red_id = ? "
                        f"AND tabla = 'elementos' AND accion = 'crear' AND registro_id IN ({','.join('?' * len(parte))})",
                        (red_id, *parte)):
                    if r["lote"] is not None:
                        lotes[r["registro_id"]] = r["lote"]
            out = self._quitar_importados(red_id, lotes, usuario, origen)
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def _quitar_importados(self, red_id: int, lotes: dict, usuario: str, origen: str) -> dict:
        """Dentro de una transacción: quita los elementos de `lotes` ({id: número de la
        importación que lo agregó, o None}) que siguen con la versión de su importación y
        no tienen cables, equipos ni uniones. Todo lo quitado va en una versión."""
        v, t = None, now_iso()
        quitados, quedan = [], 0
        for element_id, lote in lotes.items():
            row = self.get_element(element_id)
            if row is None or row["red_id"] != red_id:
                continue  # ya se borró
            ocupado = (self._attached_cables(element_id)
                       or self.conn().execute("SELECT 1 FROM equipos WHERE elemento_id = ? AND borrado IS NULL LIMIT 1",
                                              (element_id,)).fetchone()
                       or self.conn().execute("SELECT 1 FROM fusiones WHERE elemento_id = ? AND borrado IS NULL LIMIT 1",
                                              (element_id,)).fetchone())
            if lote is None or row["version"] != lote or ocupado:
                quedan += 1
                continue
            if v is None:
                v = self.next_version()
            self.conn().execute(
                "UPDATE elementos SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (t, t, usuario, v, element_id))
            self.log_change(red_id, usuario, "borrar", "elementos", element_id,
                            {"tipo": row["tipo"], "nombre": row["nombre"], "antes": self.element_feature(row),
                             "origen": origen, "lote": lote})
            quitados.append({"id": element_id, "borrado": True, "modificado_por": usuario, "version": v})
        return {"elementos": quitados, "version": v if v is not None else self.version(),
                "quitados": len(quitados), "quedan": quedan}

    def vincular_cliente(self, element_id: int, item: dict, usuario: str, vigentes=()) -> dict:
        """Anota en un cliente su contrato de Wispro (y lo que le falte: abonado, ONT,
        dirección; lo que se completó queda anotado, para deshacerlo). Un contrato va
        con un solo cliente, y un cliente con un solo contrato de los que siguen en
        Wispro (vigentes): si no, 409."""
        cid = item["id"].lower()
        self.begin()
        try:
            row = self.get_element(element_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese cliente ya no existe: lo borró otro usuario.")
            datos = datos_de(row)
            antes = str(datos.get("wispro_contrato") or "").lower()
            if antes and antes != cid and antes in vigentes:
                raise ApiError(HTTPStatus.CONFLICT, f"{row['nombre'] or 'Este cliente'} ya está vinculado con otro contrato de "
                               "Wispro. Si ese no es el suyo, primero tocá «No es su contrato» en su ficha.")
            for otro in self.clientes_red(row["red_id"]):
                if otro["id"] != element_id and str(datos_de(otro).get("wispro_contrato") or "").lower() == cid:
                    nombre = otro["nombre"] or "otro cliente"
                    raise ApiError(HTTPStatus.CONFLICT, f"Ese contrato ya está vinculado con {nombre}. Si no es ese, primero "
                                   f"tocá «No es su contrato» en la ficha de {nombre}.")
            llenados = []
            if item["numero"] is not None and str(datos.get("contrato") or "").strip().lstrip("#").strip() != str(item["numero"]):
                datos["contrato"] = str(item["numero"])
                llenados.append("contrato")
            for k, valor in (("abonado", item["cliente_numero"]), ("ont", item["sn"]), ("direccion", item["direccion"])):
                if valor not in (None, "") and not datos.get(k):
                    datos[k] = str(valor)
                    llenados.append(k)
            previos = [k for k in str(datos.get("wispro_llenados") or "").split(",") if k] if antes == cid else []
            datos["wispro_llenados"] = ",".join(dict.fromkeys(previos + llenados))
            datos["wispro_contrato"] = item["id"]
            datos["wispro_no"] = ",".join(u for u in lista_uuid(datos.get("wispro_no")) if u != cid)
            return self._guardar_datos(row, datos, usuario)
        except Exception:
            self.rollback()
            raise

    def desvincular_cliente(self, element_id: int, contrato_id: str, item, usuario: str, deshacer: bool = False) -> dict:
        """El cliente no es el de ese contrato: se quita el vínculo y lo que el vínculo
        había completado (si sigue igual), y se anota para no volver a proponerlo.
        Con deshacer=True solo se borra esa anotación (un «No es» tocado sin querer)."""
        cid = contrato_id.lower()
        self.begin()
        try:
            row = self.get_element(element_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese cliente ya no existe: lo borró otro usuario.")
            datos = datos_de(row)
            if deshacer:
                datos["wispro_no"] = ",".join(u for u in lista_uuid(datos.get("wispro_no")) if u != cid)
                return self._guardar_datos(row, datos, usuario)
            if str(datos.get("wispro_contrato") or "").lower() == cid:
                valores = {} if item is None else {"contrato": item["numero"], "abonado": item["cliente_numero"],
                                                   "ont": item["sn"], "direccion": item["direccion"],
                                                   "nap_puerto": datos.get("nap_puerto")}
                for k in str(datos.get("wispro_llenados") or "").split(","):
                    if k in valores and valores[k] not in (None, "") and str(datos.get(k) or "") == str(valores[k]):
                        datos.pop(k, None)
                datos.pop("wispro_contrato", None)
                datos.pop("wispro_llenados", None)
            no = [u for u in lista_uuid(datos.get("wispro_no")) if u != cid] + [cid]
            datos["wispro_no"] = ",".join(no[-10:])
            return self._guardar_datos(row, datos, usuario)
        except Exception:
            self.rollback()
            raise

    def _guardar_datos(self, row, datos: dict, usuario: str) -> dict:
        """Guarda los datos de un elemento dentro de la transacción abierta y la cierra."""
        datos = datos_field({"datos": datos})
        v = self.next_version()
        t = now_iso()
        self.conn().execute(
            "UPDATE elementos SET datos = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
            (json.dumps(datos, ensure_ascii=False), t, usuario, v, row["id"]))
        self.log_change(row["red_id"], usuario, "editar", "elementos", row["id"],
                        {"tipo": row["tipo"], "nombre": row["nombre"], "antes": self.element_feature(row), "origen": "wispro"})
        out = {"elemento": self.element_feature(self.get_element(row["id"])), "version": v}
        self.commit()
        return out

    def aplicar_sincronizacion(self, red_id: int, preparar, usuario: str) -> dict:
        """Una vuelta de la sincronización con Wispro, en una transacción: preparar()
        lee la red (dentro de la misma transacción: dos vueltas a la vez no agregan dos
        veces lo mismo) y devuelve (nuevos, cambios, extra). Cambios: [{id, nombre?,
        estado?, datos, lonlat?}]. Todo va con una sola versión, y sin nada que hacer
        no se gasta ninguna."""
        t = now_iso()
        self.begin()
        try:
            nuevos, cambios, extra = preparar()
            v = self.next_version() if nuevos or cambios else None
            for f in nuevos:
                self._insertar(red_id, f, usuario, t, v, origen="sincronizacion")
            for c in cambios:
                row = self.get_element(c["id"])
                if row is None or row["red_id"] != red_id:
                    continue
                lonlat = c.get("lonlat") or [row["lon"], row["lat"]]
                datos = datos_field({"datos": c["datos"]})
                self.conn().execute(
                    "UPDATE elementos SET nombre = ?, estado = ?, lon = ?, lat = ?, datos = ?, modificado = ?, "
                    "modificado_por = ?, version = ? WHERE id = ?",
                    (c.get("nombre", row["nombre"]), c.get("estado", row["estado"]), lonlat[0], lonlat[1],
                     json.dumps(datos, ensure_ascii=False), t, usuario, v, row["id"]))
                self.log_change(red_id, usuario, "editar", "elementos", row["id"],
                                {"tipo": row["tipo"], "nombre": row["nombre"], "antes": self.element_feature(row),
                                 "origen": "sincronizacion"})
                if [row["lon"], row["lat"]] != lonlat:
                    self._follow_element(row["id"], lonlat, v, t, usuario)
            self.commit()
        except Exception:
            self.rollback()
            raise
        extra["version"] = v if v is not None else self.version()
        return extra

    def anotar_nap_wispro(self, element_id: int, nap_id: str, usuario: str):
        """Anota en una caja de traza su NAP de Wispro (la creada o la del mismo nombre)."""
        self.begin()
        try:
            row = self.get_element(element_id)
            if row is None:
                self.rollback()
                return None
            datos = datos_de(row)
            if datos.get("wispro_nap") == nap_id:
                self.rollback()
                return None
            datos["wispro_nap"] = nap_id
            return self._guardar_datos(row, datos, usuario)
        except Exception:
            self.rollback()
            raise

    def contratos_borrados(self, red_id: int) -> set:
        """Contratos de Wispro de los clientes que alguien borró del mapa: la sincronización
        no los vuelve a agregar."""
        return {str(r[0]).lower() for r in self.conn().execute(
            "SELECT json_extract(datos, '$.wispro_contrato') FROM elementos WHERE red_id = ? AND tipo = 'cliente' "
            "AND borrado IS NOT NULL AND modificado_por != ? AND json_extract(datos, '$.wispro_contrato') IS NOT NULL",
            (red_id, USUARIO_SINC))}

    def naps_red(self, red_id: int):
        """Las cajas NAP de una red, para saber cuáles de Wispro ya están en el mapa."""
        return self.conn().execute(
            "SELECT id, nombre, estado, lon, lat, datos FROM elementos WHERE red_id = ? AND tipo = 'nap' AND borrado IS NULL",
            (red_id,),
        ).fetchall()

    def clientes_red(self, red_id: int):
        """Los clientes de una red, para cruzarlos con los contratos de Wispro."""
        return self.conn().execute(
            "SELECT id, nombre, estado, lon, lat, datos FROM elementos WHERE red_id = ? AND tipo = 'cliente' AND borrado IS NULL",
            (red_id,),
        ).fetchall()

    def _check_new_type(self, row, tipo: str):
        """Un elemento con carta de empalme no puede pasar a ser de un tipo que no la tiene."""
        if tipo == row["tipo"]:
            return
        equipos = self.conn().execute(
            "SELECT tipo FROM equipos WHERE elemento_id = ? AND borrado IS NULL", (row["id"],)
        ).fetchall()
        uniones = self._live_fusions("elemento_id = ?", (row["id"],))
        nombre = row["nombre"] or row["tipo"]
        if tipo not in TIPOS_CON_CARTA and (equipos or uniones):
            raise ApiError(HTTPStatus.CONFLICT,
                           f"{nombre} tiene armada su carta de empalme ({len(uniones)} uniones, {len(equipos)} equipos): "
                           "quitalas antes de cambiarle el tipo.")
        if tipo != "nodo" and any(e["tipo"] == "olt" for e in equipos):
            raise ApiError(HTTPStatus.CONFLICT, f"{nombre} tiene una OLT, que solo va en un nodo: quitala antes de cambiarle el tipo.")
        if tipo in TIPOS_CON_CARTA and row["tipo"] not in TIPOS_CON_CARTA:
            for cable in self._attached_cables(row["id"]):
                if json.loads(cable["nodos"]).count(row["id"]) > 1:
                    raise ApiError(HTTPStatus.CONFLICT,
                                   f"El cable {cable['nombre'] or cable['id']} pasa dos veces por {nombre}: así no puede tener "
                                   "carta de empalme. Corregí ese cable antes de cambiarle el tipo.")

    def _solo_acomodado(self, row, expected) -> bool:
        """Si desde la versión que el usuario tenía a la vista el elemento solo
        cambió su disposición de carta ("ordenar"), editar sus datos no choca con
        eso: lo que se acomodó queda y lo editado también."""
        if expected is None or expected >= row["version"]:
            return False
        filas = self.conn().execute(
            "SELECT accion, detalle FROM historial WHERE tabla = 'elementos' AND registro_id = ? ORDER BY id DESC LIMIT 500",
            (row["id"],),
        ).fetchall()
        for h in filas:
            if h["accion"] != "ordenar":
                return False
            try:
                antes = json.loads(h["detalle"] or "{}").get("antes") or {}
            except ValueError:
                return False
            version = (antes.get("properties") or {}).get("version")
            if version == expected:
                return True
            if not isinstance(version, int) or version < expected:
                return False
        return False

    def update_element(self, element_id: int, fields: dict, expected, usuario: str) -> dict:
        self.begin()
        try:
            row = self.get_element(element_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese elemento ya no existe: lo borró otro usuario.")
            if "carta" in fields or not self._solo_acomodado(row, expected):
                self.check_version(row, expected, self.element_feature)
            if "tipo" in fields:
                self._check_new_type(row, fields["tipo"])
            v = self.next_version()
            t = now_iso()
            merged = {
                "tipo": fields.get("tipo", row["tipo"]),
                "nombre": fields.get("nombre", row["nombre"]),
                "estado": fields.get("estado", row["estado"]),
                "lon": fields.get("lon", row["lon"]),
                "lat": fields.get("lat", row["lat"]),
                "datos": json.dumps(fields["datos"], ensure_ascii=False) if "datos" in fields else row["datos"],
                "carta": (json.dumps(merge_carta(json.loads(row["carta"] or "{}"), fields["carta"]))
                          if "carta" in fields else row["carta"]),
                "notas": fields.get("notas", row["notas"]),
            }
            if row["tipo"] == "cliente":
                merged["datos"] = soltar_de_wispro(row, merged)
            self.conn().execute(
                "UPDATE elementos SET tipo = ?, nombre = ?, estado = ?, lon = ?, lat = ?, datos = ?, carta = ?, notas = ?, "
                "modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (merged["tipo"], merged["nombre"], merged["estado"], merged["lon"], merged["lat"], merged["datos"],
                 merged["carta"], merged["notas"], t, usuario, v, element_id),
            )
            moved = (merged["lon"], merged["lat"]) != (row["lon"], row["lat"])
            cables = self._follow_element(element_id, [merged["lon"], merged["lat"]], v, t, usuario) if moved else []
            solo_carta = set(fields) == {"carta"}
            # Acomodar la carta pasa seguido: se anota solo la versión y la disposición anteriores.
            antes = ({"id": row["id"], "properties": {"version": row["version"], "carta": json.loads(row["carta"] or "{}")}}
                     if solo_carta else self.element_feature(row))
            self.log_change(row["red_id"], usuario,
                            "mover" if moved else ("ordenar" if solo_carta else "editar"), "elementos", element_id,
                            {"tipo": merged["tipo"], "nombre": merged["nombre"], "antes": antes})
            out = {"elemento": self.element_feature(self.get_element(element_id)), "cables": cables, "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def delete_element(self, element_id: int, expected, usuario: str) -> dict:
        self.begin()
        try:
            row = self.get_element(element_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese elemento ya no existe: lo borró otro usuario.")
            if not self._solo_acomodado(row, expected):
                self.check_version(row, expected, self.element_feature)
            v = self.next_version()
            t = now_iso()
            self.conn().execute(
                "UPDATE elementos SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (t, t, usuario, v, element_id),
            )
            cables = self._detach_element(element_id, v, t, usuario)
            # Con el elemento se va su carta de empalme: uniones y equipos.
            uniones = self._live_fusions("elemento_id = ?", (element_id,))
            fusiones = self._drop_fusions(uniones, v, t, usuario)
            equipos_rows = self.conn().execute(
                "SELECT * FROM equipos WHERE elemento_id = ? AND borrado IS NULL ORDER BY id", (element_id,)
            ).fetchall()
            equipos = []
            for e in equipos_rows:
                self.conn().execute(
                    "UPDATE equipos SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                    (t, t, usuario, v, e["id"]),
                )
                equipos.append({"id": e["id"], "borrado": True, "elemento": element_id, "modificado_por": usuario,
                                "version": v})
            detalle = {"tipo": row["tipo"], "nombre": row["nombre"], "antes": self.element_feature(row)}
            if uniones or equipos_rows:
                detalle["carta"] = {"fusiones": [self.fusion_json(r) for r in uniones],
                                    "equipos": [self.equipo_json(r) for r in equipos_rows]}
            self.log_change(row["red_id"], usuario, "borrar", "elementos", element_id, detalle)
            self.commit()
        except Exception:
            self.rollback()
            raise
        return {"ok": True, "elementos": [{"id": element_id, "borrado": True, "modificado_por": usuario, "version": v}],
                "cables": cables, "fusiones": fusiones, "equipos": equipos, "version": v}

    def _attached_cables(self, element_id: int):
        return self.conn().execute(
            "SELECT c.* FROM cables c JOIN anclajes a ON a.cable_id = c.id "
            "WHERE a.elemento_id = ? AND c.borrado IS NULL ORDER BY c.id",
            (element_id,),
        ).fetchall()

    def _follow_element(self, element_id, lonlat, version, t, usuario):
        """Los puntos de cable pegados a un elemento se mueven con él."""
        out = []
        for row in self._attached_cables(element_id):
            coords = json.loads(row["coords"])
            nodos = json.loads(row["nodos"])
            for i, node in enumerate(nodos):
                if node == element_id:
                    coords[i] = lonlat
            self.conn().execute(
                "UPDATE cables SET coords = ?, largo_m = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (json.dumps(coords), line_length_m(coords), t, usuario, version, row["id"]),
            )
            out.append(self.cable_feature(self.get_cable(row["id"])))
        return out

    def _detach_element(self, element_id, version, t, usuario):
        """Al borrar un elemento, los cables que pasaban por él quedan sueltos en ese punto."""
        out = []
        for row in self._attached_cables(element_id):
            nodos = [None if node == element_id else node for node in json.loads(row["nodos"])]
            self.conn().execute(
                "UPDATE cables SET nodos = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (json.dumps(nodos), t, usuario, version, row["id"]),
            )
            out.append(self.cable_feature(self.get_cable(row["id"])))
        self.conn().execute("DELETE FROM anclajes WHERE elemento_id = ?", (element_id,))
        return out

    # --- cables
    def get_cable(self, cable_id: int):
        return self.conn().execute("SELECT * FROM cables WHERE id = ? AND borrado IS NULL", (cable_id,)).fetchone()

    def _anchor(self, red_id: int, coords: list, nodos: list):
        """Comprueba que cada punto pegado lo esté a un elemento vivo de la misma red y
        lo ubica exactamente sobre él (la posición del elemento manda)."""
        ids = sorted({n for n in nodos if n is not None})
        if not ids:
            return coords
        marks = ",".join("?" * len(ids))
        rows = self.conn().execute(
            f"SELECT id, lon, lat, tipo, nombre FROM elementos WHERE red_id = ? AND borrado IS NULL AND id IN ({marks})",
            (red_id, *ids),
        ).fetchall()
        where = {r["id"]: [r["lon"], r["lat"]] for r in rows}
        missing = [i for i in ids if i not in where]
        if missing:
            raise ApiError(HTTPStatus.CONFLICT,
                           "El cable pasa por un elemento que ya no existe (lo borró otro usuario).",
                           {"faltan": missing})
        # En la carta de empalme cada cable tiene un lado de entrada y uno de
        # salida por elemento: no puede pasar dos veces por la misma caja.
        for r in rows:
            if r["tipo"] in TIPOS_CON_CARTA and nodos.count(r["id"]) > 1:
                raise ApiError(HTTPStatus.BAD_REQUEST,
                               f"El cable pasa dos veces por {r['nombre'] or r['tipo']}. Si va y vuelve, "
                               "dibujalo como dos cables que empiezan o terminan ahí.")
        anchored = [where[n] if n is not None else coords[i] for i, n in enumerate(nodos)]
        if all(p == anchored[0] for p in anchored):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Los puntos del cable quedan todos en el mismo lugar.")
        return anchored

    def _save_anchors(self, cable_id: int, nodos: list):
        c = self.conn()
        c.execute("DELETE FROM anclajes WHERE cable_id = ?", (cable_id,))
        for element_id in sorted({n for n in nodos if n is not None}):
            c.execute("INSERT INTO anclajes (cable_id, elemento_id) VALUES (?, ?)", (cable_id, element_id))

    def add_cable(self, red_id: int, fields: dict, usuario: str) -> dict:
        t = now_iso()
        self.begin()
        try:
            coords = self._anchor(red_id, fields["coords"], fields["nodos"])
            v = self.next_version()
            cur = self.conn().execute(
                "INSERT INTO cables (red_id, tipo, nombre, fibras, por_tubo, colores, estado, tendido, coords, nodos, "
                "largo_m, datos, notas, creado, creado_por, modificado, modificado_por, version) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    red_id, fields.get("tipo", "distribucion"), fields.get("nombre", ""), fields.get("fibras", 12),
                    fields.get("por_tubo", 0), fields.get("colores", "tia598"),
                    fields.get("estado", "instalado"), fields.get("tendido", "aereo"), json.dumps(coords),
                    json.dumps(fields["nodos"]), line_length_m(coords),
                    json.dumps(fields.get("datos", {}), ensure_ascii=False), fields.get("notas", ""),
                    t, usuario, t, usuario, v,
                ),
            )
            cable_id = cur.lastrowid
            self._save_anchors(cable_id, fields["nodos"])
            self.log_change(red_id, usuario, "crear", "cables", cable_id,
                            {"tipo": fields.get("tipo", "distribucion"), "nombre": fields.get("nombre", "")})
            out = {"cable": self.cable_feature(self.get_cable(cable_id)), "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def _check_cable_fusions(self, cable_id: int, fibras: int, nodos):
        """Un cambio de fibras o de trazado no puede dejar uniones colgando de una
        fibra o de un lado del cable que ya no existe."""
        sin_fibra, sin_lado = [], []
        for f in self._cable_fusions(cable_id):
            for ext in (f["a"], f["b"]):
                kind, ident, lado, n = parse_extremo(ext)
                if kind != "c" or ident != cable_id:
                    continue
                if n > fibras:
                    sin_fibra.append(f)
                elif nodos is not None and lado not in lados_en(nodos, f["elemento_id"]):
                    sin_lado.append(f)
        if sin_fibra:
            raise ApiError(HTTPStatus.CONFLICT,
                           f"Hay uniones en fibras que dejarían de existir (en {self._names(f['elemento_id'] for f in sin_fibra)}): "
                           "quitalas en la carta de empalme antes de bajar la cantidad de fibras.",
                           {"fusiones": [f["id"] for f in sin_fibra]})
        if sin_lado:
            raise ApiError(HTTPStatus.CONFLICT,
                           f"El cable tiene uniones en {self._names(f['elemento_id'] for f in sin_lado)} que con este "
                           "trazado quedarían sin cable: quitalas en la carta de empalme antes de sacarlo de ahí.",
                           {"fusiones": [f["id"] for f in sin_lado]})

    def update_cable(self, cable_id: int, fields: dict, expected, usuario: str) -> dict:
        self.begin()
        try:
            row = self.get_cable(cable_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese cable ya no existe: lo borró otro usuario.")
            self.check_version(row, expected, self.cable_feature)
            if "coords" in fields:
                nodos = fields["nodos"]
                coords = self._anchor(row["red_id"], fields["coords"], nodos)
            else:
                coords, nodos = json.loads(row["coords"]), json.loads(row["nodos"])
            fibras = fields.get("fibras", row["fibras"])
            if fibras < row["fibras"] or "coords" in fields:
                self._check_cable_fusions(cable_id, fibras, nodos if "coords" in fields else None)
            if "coords" in fields:
                self._save_anchors(cable_id, nodos)
            v = self.next_version()
            t = now_iso()
            self.conn().execute(
                "UPDATE cables SET tipo = ?, nombre = ?, fibras = ?, por_tubo = ?, colores = ?, estado = ?, tendido = ?, "
                "coords = ?, nodos = ?, largo_m = ?, datos = ?, notas = ?, modificado = ?, modificado_por = ?, version = ? "
                "WHERE id = ?",
                (
                    fields.get("tipo", row["tipo"]), fields.get("nombre", row["nombre"]), fibras,
                    fields.get("por_tubo", row["por_tubo"]), fields.get("colores", row["colores"]),
                    fields.get("estado", row["estado"]), fields.get("tendido", row["tendido"]), json.dumps(coords),
                    json.dumps(nodos), line_length_m(coords),
                    json.dumps(fields["datos"], ensure_ascii=False) if "datos" in fields else row["datos"],
                    fields.get("notas", row["notas"]), t, usuario, v, cable_id,
                ),
            )
            self.log_change(row["red_id"], usuario, "trazar" if "coords" in fields else "editar", "cables", cable_id,
                            {"tipo": fields.get("tipo", row["tipo"]), "nombre": fields.get("nombre", row["nombre"]),
                             "antes": self.cable_feature(row)})
            out = {"cable": self.cable_feature(self.get_cable(cable_id)), "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def delete_cable(self, cable_id: int, expected, usuario: str) -> dict:
        self.begin()
        try:
            row = self.get_cable(cable_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese cable ya no existe: lo borró otro usuario.")
            self.check_version(row, expected, self.cable_feature)
            v = self.next_version()
            t = now_iso()
            self.conn().execute(
                "UPDATE cables SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (t, t, usuario, v, cable_id),
            )
            self.conn().execute("DELETE FROM anclajes WHERE cable_id = ?", (cable_id,))
            uniones = self._cable_fusions(cable_id)
            fusiones = self._drop_fusions(uniones, v, t, usuario)
            detalle = {"tipo": row["tipo"], "nombre": row["nombre"], "antes": self.cable_feature(row)}
            if uniones:
                detalle["fusiones"] = [self.fusion_json(r) for r in uniones]
            self.log_change(row["red_id"], usuario, "borrar", "cables", cable_id, detalle)
            self.commit()
        except Exception:
            self.rollback()
            raise
        return {"ok": True, "cables": [{"id": cable_id, "borrado": True, "modificado_por": usuario, "version": v}],
                "fusiones": fusiones, "version": v}

    # --- cortar un cable en dos y volver a unirlos
    def _renombrar_carta(self, element_id, cambios: dict, version, t, usuario):
        """Cambia en la disposición de la carta de un elemento las claves de un cable
        ("c12:a" -> "c40:a"): de qué lado va, en qué orden y dónde quedó. None si no cambia nada."""
        row = self.get_element(element_id)
        if row is None:
            return None
        carta = json.loads(row["carta"] or "{}")
        if not isinstance(carta, dict) or not carta:
            return None
        nueva = {}
        cambio = False
        for key, value in carta.items():
            if key == "lados" and isinstance(value, dict):
                nueva[key] = {cambios.get(k, k): v for k, v in value.items()}
            elif key == "orden" and isinstance(value, list):
                nueva[key] = [cambios.get(k, k) for k in value]
            elif key == "pos" and isinstance(value, dict):
                nueva[key] = {cambios.get(k, k): v for k, v in value.items()}
            else:
                nueva[key] = value
            cambio = cambio or nueva[key] != value
        if not cambio:
            return None
        self.conn().execute(
            "UPDATE elementos SET carta = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
            (json.dumps(nueva), t, usuario, version, element_id),
        )
        return self.element_feature(self.get_element(element_id))

    def _origen_corte(self, element_id) -> bool:
        """El elemento lo agregó un corte de cable (una botella puesta por traza)."""
        row = self.conn().execute(
            "SELECT detalle FROM historial WHERE tabla = 'elementos' AND registro_id = ? AND accion = 'crear' ORDER BY id LIMIT 1",
            (element_id,),
        ).fetchone()
        return bool(row) and json.loads(row["detalle"] or "{}").get("origen") == "corte"

    def cortar_cable(self, cable_id: int, data: dict, expected, usuario: str) -> dict:
        """Corta un cable en dos: el primer pedazo sigue siendo el mismo cable y el
        segundo es uno nuevo, con las mismas fibras. El corte va en un punto del cable
        (indice) o en un punto nuevo sobre un tramo (tramo, punto). Si ahí hay una caja,
        NAP, botella o nodo, se corta en ella; si no (un poste o un punto suelto), se
        agrega una botella. Las fibras que pasaban de largo quedan empalmadas en el
        corte y las uniones de más adelante pasan al cable nuevo: la luz sigue igual."""
        t = now_iso()
        self.begin()
        try:
            row = self.get_cable(cable_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese cable ya no existe: lo borró otro usuario.")
            self.check_version(row, expected, self.cable_feature)
            red_id = row["red_id"]
            coords, nodos = json.loads(row["coords"]), json.loads(row["nodos"])
            if data.get("tramo") is not None:
                i = data["tramo"]
                if not 0 <= i < len(coords) - 1:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Ese tramo no es del cable.")
                lon, lat = data["punto"]
                coords.insert(i + 1, [lon, lat])
                nodos.insert(i + 1, None)
                k = i + 1
            else:
                k = data["indice"]
            if not 0 < k < len(coords) - 1:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Ahí termina el cable: no hay nada que cortar.")
            v = self.next_version()
            elementos = {}
            nuevo_elemento = None
            x = nodos[k]
            elemento = self.get_element(x) if x is not None else None
            if elemento is None or elemento["tipo"] not in TIPOS_CON_CARTA:
                # Un corte va en una caja de empalme: en un poste, la botella va colgada de él.
                lon, lat = (elemento["lon"], elemento["lat"]) if elemento is not None else coords[k]
                nombre = data.get("nombre") or "Corte"
                x = self._insertar(red_id, {"tipo": "botella", "nombre": nombre, "lon": lon, "lat": lat}, usuario, t, v,
                                   origen="corte")
                nodos[k] = x
                coords[k] = [lon, lat]
                nuevo_elemento = x
            elif nodos.count(x) > 1:
                raise ApiError(HTTPStatus.BAD_REQUEST, "El cable pasa dos veces por ese elemento.")
            coords_a, nodos_a = coords[:k + 1], nodos[:k + 1]
            coords_b, nodos_b = coords[k:], nodos[k:]
            self._anchor(red_id, coords_a, nodos_a)
            self._anchor(red_id, coords_b, nodos_b)
            datos = json.loads(row["datos"] or "{}")
            datos_b = {key: val for key, val in datos.items() if key != "reserva"}  # la reserva queda en el primero
            nombre_b = data.get("nombre_b") or (f"{row['nombre']} (2)"[:MAX_NOMBRE] if row["nombre"] else "")
            cur = self.conn().execute(
                "INSERT INTO cables (red_id, tipo, nombre, fibras, por_tubo, colores, estado, tendido, coords, nodos, "
                "largo_m, datos, notas, creado, creado_por, modificado, modificado_por, version) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (red_id, row["tipo"], nombre_b, row["fibras"], row["por_tubo"], row["colores"], row["estado"],
                 row["tendido"], json.dumps(coords_b), json.dumps(nodos_b), line_length_m(coords_b),
                 json.dumps(datos_b, ensure_ascii=False), row["notas"], t, usuario, t, usuario, v),
            )
            b_id = cur.lastrowid
            self.conn().execute(
                "UPDATE cables SET coords = ?, nodos = ?, largo_m = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (json.dumps(coords_a), json.dumps(nodos_a), line_length_m(coords_a), t, usuario, v, cable_id),
            )
            self._save_anchors(cable_id, nodos_a)
            self._save_anchors(b_id, nodos_b)
            # Las uniones de más adelante (y las del lado de salida en el corte) pasan al cable nuevo.
            despues = {n for j, n in enumerate(nodos) if n is not None and j > k}
            fusiones = []
            usadas = set()
            for f in self._cable_fusions(cable_id):
                nuevo = {}
                for key in ("a", "b"):
                    kind, ident, lado, n = parse_extremo(f[key])
                    if kind == "c" and ident == cable_id and (f["elemento_id"] in despues or (f["elemento_id"] == x and lado == "b")):
                        nuevo[key] = f"c{b_id}:{lado}:{n}"
                fa, fb = nuevo.get("a", f["a"]), nuevo.get("b", f["b"])
                if f["elemento_id"] == x:
                    usadas.update((fa, fb))
                if nuevo:
                    self.conn().execute(
                        "UPDATE fusiones SET a = ?, b = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                        (fa, fb, t, usuario, v, f["id"]),
                    )
                    fusiones.append(self.fusion_json(self.get_fusion(f["id"])))
            # Las fibras que pasaban de largo por el corte quedan empalmadas.
            empalmadas = 0
            for n in range(1, row["fibras"] + 1):
                a, b = f"c{cable_id}:a:{n}", f"c{b_id}:b:{n}"
                if a in usadas or b in usadas:
                    continue
                cur = self.conn().execute(
                    "INSERT INTO fusiones (red_id, elemento_id, a, b, tipo, notas, creado, creado_por, modificado, "
                    "modificado_por, version) VALUES (?, ?, ?, ?, 'fusion', '', ?, ?, ?, ?, ?)",
                    (red_id, x, a, b, t, usuario, t, usuario, v),
                )
                fusiones.append(self.fusion_json(self.get_fusion(cur.lastrowid)))
                empalmadas += 1
            # La disposición de las cartas: el cable nuevo donde estaba el viejo.
            for e in sorted(despues | {x}):
                cambios = {f"c{cable_id}:b": f"c{b_id}:b"} if e == x else {f"c{cable_id}:a": f"c{b_id}:a", f"c{cable_id}:b": f"c{b_id}:b"}
                feat = self._renombrar_carta(e, cambios, v, t, usuario)
                if feat:
                    elementos[e] = feat
            if nuevo_elemento is not None:
                elementos[nuevo_elemento] = self.element_feature(self.get_element(nuevo_elemento))
            nombre_x = self.get_element(x)["nombre"] or "el corte"
            self.log_change(red_id, usuario, "cortar", "cables", cable_id,
                            {"nombre": row["nombre"], "nuevo": b_id, "elemento": x, "empalmadas": empalmadas,
                             "antes": self.cable_feature(row)})
            self.log_change(red_id, usuario, "crear", "cables", b_id,
                            {"tipo": row["tipo"], "nombre": nombre_b, "origen": "corte", "de": cable_id})
            out = {
                "cables": [self.cable_feature(self.get_cable(cable_id)), self.cable_feature(self.get_cable(b_id))],
                "elementos": list(elementos.values()),
                "fusiones": fusiones,
                "corte": {"elemento": x, "nombre": nombre_x, "nuevo": b_id, "botella": nuevo_elemento, "empalmadas": empalmadas},
                "version": v,
            }
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def unir_cables(self, a_id: int, b_id: int, version_a, version_b, usuario: str) -> dict:
        """Vuelve a hacer un solo cable con dos que terminan en el mismo elemento (lo
        contrario de cortar): queda el primero, con el trazado de los dos. Los empalmes
        de fibra con fibra entre los dos se quitan (la fibra pasa de largo) y las demás
        uniones del segundo pasan al primero. Si el elemento era la botella que puso el
        corte y queda vacía, se quita."""
        t = now_iso()
        self.begin()
        try:
            ra, rb = self.get_cable(a_id), self.get_cable(b_id)
            if ra is None or rb is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Uno de los cables ya no existe: lo borró otro usuario.")
            if a_id == b_id:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Es el mismo cable.")
            self.check_version(ra, version_a, self.cable_feature)
            self.check_version(rb, version_b, self.cable_feature)
            if ra["red_id"] != rb["red_id"]:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Los cables son de redes distintas.")
            for campo, texto in (("fibras", "cantidad de fibras"), ("por_tubo", "cantidad de fibras por tubo"),
                                 ("colores", "código de colores")):
                if ra[campo] != rb[campo]:
                    raise ApiError(HTTPStatus.BAD_REQUEST, f"Los cables tienen distinta {texto}: no se pueden unir.")
            ca, na = json.loads(ra["coords"]), json.loads(ra["nodos"])
            cb, nb = json.loads(rb["coords"]), json.loads(rb["nodos"])
            # Dónde se tocan: una punta de cada uno sobre el mismo elemento. El primero no se da vuelta.
            x = None
            for xa in (na[-1], na[0]):
                if xa is not None and xa in (nb[0], nb[-1]):
                    x = xa
                    break
            if x is None:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Los cables no terminan en el mismo elemento: no se pueden unir.")
            vuelta = (na[-1] == x and nb[-1] == x) or (na[0] == x and nb[0] == x)
            if vuelta:
                cb, nb = cb[::-1], nb[::-1]
            if na[-1] == x:
                coords, nodos = ca + cb[1:], na + nb[1:]
            else:
                coords, nodos = cb + ca[1:], nb + na[1:]
            coords = self._anchor(ra["red_id"], coords, nodos)
            v = self.next_version()
            flip = {"a": "b", "b": "a"}
            # Las uniones del segundo pasan al primero (con los lados dados vuelta si se dio vuelta).
            fusiones, quitadas = [], []
            for f in self._cable_fusions(b_id):
                nuevo = {}
                for key in ("a", "b"):
                    kind, ident, lado, n = parse_extremo(f[key])
                    if kind == "c" and ident == b_id:
                        nuevo[key] = f"c{a_id}:{flip[lado] if vuelta else lado}:{n}"
                fa, fb = nuevo.get("a", f["a"]), nuevo.get("b", f["b"])
                pa, pb = parse_extremo(fa), parse_extremo(fb)
                directa = (f["elemento_id"] == x and pa[0] == pb[0] == "c" and pa[1] == pb[1] == a_id
                           and pa[3] == pb[3] and pa[2] != pb[2])
                if directa:
                    quitadas.append(f)
                    continue
                self.conn().execute(
                    "UPDATE fusiones SET a = ?, b = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                    (fa, fb, t, usuario, v, f["id"]),
                )
                fusiones.append(self.fusion_json(self.get_fusion(f["id"])))
            fusiones += self._drop_fusions(quitadas, v, t, usuario)
            datos = json.loads(ra["datos"] or "{}")
            reserva = (datos.get("reserva") or 0) + (json.loads(rb["datos"] or "{}").get("reserva") or 0)
            if reserva:
                datos["reserva"] = reserva
            self.conn().execute(
                "UPDATE cables SET coords = ?, nodos = ?, largo_m = ?, datos = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (json.dumps(coords), json.dumps(nodos), line_length_m(coords), json.dumps(datos, ensure_ascii=False),
                 t, usuario, v, a_id),
            )
            self.conn().execute(
                "UPDATE cables SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (t, t, usuario, v, b_id),
            )
            self.conn().execute("DELETE FROM anclajes WHERE cable_id = ?", (b_id,))
            self._save_anchors(a_id, nodos)
            elementos = {}
            for e in sorted({n for n in nb if n is not None}):
                cambios = {f"c{b_id}:{lado}": f"c{a_id}:{flip[lado] if vuelta else lado}" for lado in ("a", "b")}
                feat = self._renombrar_carta(e, cambios, v, t, usuario)
                if feat:
                    elementos[e] = feat
            # La botella que puso el corte, si quedó vacía, se va: el cable pasa sin cortarse.
            quitado = None
            elemento = self.get_element(x)
            vacia = (elemento is not None and self._origen_corte(x)
                     and not self._live_fusions("elemento_id = ?", (x,))
                     and not self.conn().execute("SELECT 1 FROM equipos WHERE elemento_id = ? AND borrado IS NULL", (x,)).fetchone()
                     and [c["id"] for c in self._attached_cables(x)] == [a_id])
            if vacia:
                self.conn().execute(
                    "UPDATE elementos SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                    (t, t, usuario, v, x),
                )
                nodos = [None if n == x else n for n in nodos]
                self.conn().execute("UPDATE cables SET nodos = ? WHERE id = ?", (json.dumps(nodos), a_id))
                self.conn().execute("DELETE FROM anclajes WHERE elemento_id = ?", (x,))
                self.log_change(ra["red_id"], usuario, "borrar", "elementos", x,
                                {"tipo": elemento["tipo"], "nombre": elemento["nombre"], "origen": "unir",
                                 "antes": self.element_feature(elemento)})
                quitado = {"id": x, "red": ra["red_id"], "borrado": True, "modificado_por": usuario, "version": v}
                elementos.pop(x, None)
            self.log_change(ra["red_id"], usuario, "unir", "cables", a_id,
                            {"nombre": ra["nombre"], "con": b_id, "elemento": x, "empalmes_quitados": len(quitadas),
                             "antes": self.cable_feature(ra), "otro": self.cable_feature(rb)})
            self.log_change(ra["red_id"], usuario, "borrar", "cables", b_id,
                            {"tipo": rb["tipo"], "nombre": rb["nombre"], "origen": "unir", "con": a_id})
            out = {
                "cables": [self.cable_feature(self.get_cable(a_id)),
                           {"id": b_id, "red": ra["red_id"], "borrado": True, "modificado_por": usuario, "version": v}],
                "elementos": list(elementos.values()) + ([quitado] if quitado else []),
                "fusiones": fusiones,
                "union": {"elemento": x, "empalmes_quitados": len(quitadas), "botella_quitada": quitado is not None},
                "version": v,
            }
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    # --- equipos (splitters y OLT)
    def get_equipo(self, equipo_id: int):
        return self.conn().execute("SELECT * FROM equipos WHERE id = ? AND borrado IS NULL", (equipo_id,)).fetchone()

    @staticmethod
    def _check_equipo(elemento, eq: dict):
        """Combinaciones válidas de tipo, puertos y datos, y dónde puede ir cada equipo."""
        nombre = elemento["nombre"] or elemento["tipo"]
        if elemento["tipo"] not in TIPOS_CON_CARTA:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"{nombre} no lleva equipos: solo nodos, cajas, NAP y botellas.")
        datos = eq["datos"]
        if eq["tipo"] == "olt":
            if elemento["tipo"] != "nodo":
                raise ApiError(HTTPStatus.BAD_REQUEST, "Una OLT va en un nodo.")
            if eq["entradas"] != 0 or not 1 <= eq["salidas"] <= MAX_PUERTOS_OLT:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"Una OLT tiene de 1 a {MAX_PUERTOS_OLT} puertos PON.")
            potencia = datos.get("potencia")
            if potencia is not None and (isinstance(potencia, (bool, str)) or not -10 <= potencia <= 15):
                raise ApiError(HTTPStatus.BAD_REQUEST, "La potencia de la OLT va de -10 a 15 dBm.")
            # desde: cómo se numeran los puertos al mostrarlos (0 en Huawei, 1 en las demás); por dentro van de 1 a N.
            if "desde" in datos and (isinstance(datos["desde"], bool) or datos["desde"] not in (0, 1)):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Los puertos de la OLT se numeran desde 0 o desde 1.")
            # olt y placa: la placa real que es este equipo, de una OLT que traza lee (su nombre y "0/13"). Su
            # puerto N pasa a ser el PON 0/13/N, con lo que se lee de él. olt_id: el número de esa OLT en
            # traza, para seguir encontrándola si le cambian el nombre.
            if any(k in datos for k in ("olt", "placa", "olt_id")):
                olt, placa = datos.get("olt"), datos.get("placa")
                if not isinstance(olt, str) or len(olt) > 80:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Para vincular la placa falta decir de qué OLT es.")
                if not isinstance(placa, str) or not PLACA_OLT.fullmatch(placa):
                    raise ApiError(HTTPStatus.BAD_REQUEST, "La placa real se indica con su chasis y su slot: 0/13.")
                if "olt_id" in datos and (not isinstance(datos["olt_id"], str) or not ID_OLT.fullmatch(datos["olt_id"])):
                    raise ApiError(HTTPStatus.BAD_REQUEST, "olt_id no es el número de una OLT.")
            return
        modo = datos.get("modo", "plc")
        if modo not in MODOS_SPLITTER:
            raise ApiError(HTTPStatus.BAD_REQUEST, "El splitter es PLC (balanceado) o FBT (desbalanceado).")
        if modo == "plc":
            if eq["entradas"] not in (1, 2) or eq["salidas"] not in SALIDAS_PLC:
                raise ApiError(HTTPStatus.BAD_REQUEST,
                               "Un splitter PLC tiene 1 o 2 entradas y 2, 4, 8, 16, 32, 64 o 128 salidas.")
            if "relacion" in datos:
                raise ApiError(HTTPStatus.BAD_REQUEST, "La relación de potencias es solo para splitters desbalanceados.")
        else:
            m = RELACION_FBT.fullmatch(str(datos.get("relacion", "")))
            if eq["entradas"] != 1 or eq["salidas"] != 2 or not m or int(m[1]) + int(m[2]) != 100:
                raise ApiError(HTTPStatus.BAD_REQUEST,
                               "Un splitter desbalanceado tiene 1 entrada, 2 salidas y una relación como 10/90.")
        if "conectores" in datos and not isinstance(datos["conectores"], bool):
            raise ApiError(HTTPStatus.BAD_REQUEST, "conectores tiene que ser sí o no.")

    def _check_placa_libre(self, red_id: int, eq: dict, propio=None):
        """Una placa real va una sola vez en el mapa de una red: si no, no se sabría cuál de las dos lleva su luz."""
        datos = eq["datos"]
        if eq["tipo"] != "olt" or "placa" not in datos:
            return
        for row in self.conn().execute(
                "SELECT q.id, q.nombre, q.datos, e.nombre AS donde FROM equipos q JOIN elementos e ON e.id = q.elemento_id "
                "WHERE q.red_id = ? AND q.tipo = 'olt' AND q.borrado IS NULL AND e.borrado IS NULL", (red_id,)):
            otro = json.loads(row["datos"] or "{}")
            if row["id"] == propio or otro.get("placa") != datos["placa"]:
                continue
            if ((otro.get("olt_id") is not None and otro.get("olt_id") == datos.get("olt_id"))
                    or normalizado(otro.get("olt")) == normalizado(datos["olt"])):
                raise ApiError(HTTPStatus.CONFLICT,
                               f"La placa {datos['placa']} de {datos['olt']} ya está en el mapa: es "
                               f"«{row['nombre'] or 'una placa sin nombre'}», en {row['donde'] or 'un nodo'}.")

    def add_equipo(self, element_id: int, fields: dict, usuario: str) -> dict:
        t = now_iso()
        self.begin()
        try:
            elemento = self.get_element(element_id)
            if elemento is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese elemento ya no existe: lo borró otro usuario.")
            eq = {
                "tipo": fields["tipo"],
                "nombre": fields.get("nombre", ""),
                "entradas": fields.get("entradas", 0 if fields["tipo"] == "olt" else 1),
                "salidas": fields.get("salidas", 16 if fields["tipo"] == "olt" else 8),
                "datos": fields.get("datos", {}),
                "notas": fields.get("notas", ""),
            }
            self._check_equipo(elemento, eq)
            self._check_placa_libre(elemento["red_id"], eq)
            v = self.next_version()
            cur = self.conn().execute(
                "INSERT INTO equipos (red_id, elemento_id, tipo, nombre, entradas, salidas, datos, notas, creado, creado_por, "
                "modificado, modificado_por, version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (elemento["red_id"], element_id, eq["tipo"], eq["nombre"], eq["entradas"], eq["salidas"],
                 json.dumps(eq["datos"], ensure_ascii=False), eq["notas"], t, usuario, t, usuario, v),
            )
            equipo_id = cur.lastrowid
            self.log_change(elemento["red_id"], usuario, "crear", "equipos", equipo_id,
                            {"tipo": eq["tipo"], "nombre": eq["nombre"], "elemento": element_id})
            out = {"equipos": [self.equipo_json(self.get_equipo(equipo_id))], "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def update_equipo(self, equipo_id: int, fields: dict, expected, usuario: str) -> dict:
        self.begin()
        try:
            row = self.get_equipo(equipo_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese equipo ya no existe: lo borró otro usuario.")
            self.check_version(row, expected, self.equipo_json)
            if "tipo" in fields and fields["tipo"] != row["tipo"]:
                raise ApiError(HTTPStatus.BAD_REQUEST, "El tipo de equipo no se cambia: borralo y agregá otro.")
            elemento = self.get_element(row["elemento_id"])
            eq = {
                "tipo": row["tipo"],
                "nombre": fields.get("nombre", row["nombre"]),
                "entradas": fields.get("entradas", row["entradas"]),
                "salidas": fields.get("salidas", row["salidas"]),
                "datos": fields["datos"] if "datos" in fields else json.loads(row["datos"] or "{}"),
                "notas": fields.get("notas", row["notas"]),
            }
            self._check_equipo(elemento, eq)
            self._check_placa_libre(row["red_id"], eq, equipo_id)
            # Achicar un equipo no puede dejar uniones en puertos que ya no existen.
            colgadas = []
            for f in self._live_fusions("elemento_id = ? AND (a LIKE ? OR b LIKE ?)",
                                        (row["elemento_id"], f"q{equipo_id}:%", f"q{equipo_id}:%")):
                for ext in (f["a"], f["b"]):
                    kind, ident, lado, n = parse_extremo(ext)
                    if kind == "q" and ident == equipo_id and n > (eq["entradas"] if lado == "e" else eq["salidas"]):
                        colgadas.append(f["id"])
            if colgadas:
                raise ApiError(HTTPStatus.CONFLICT,
                               "Hay uniones en puertos que dejarían de existir: quitalas antes de achicar el equipo.",
                               {"fusiones": colgadas})
            v = self.next_version()
            t = now_iso()
            self.conn().execute(
                "UPDATE equipos SET nombre = ?, entradas = ?, salidas = ?, datos = ?, notas = ?, modificado = ?, "
                "modificado_por = ?, version = ? WHERE id = ?",
                (eq["nombre"], eq["entradas"], eq["salidas"], json.dumps(eq["datos"], ensure_ascii=False), eq["notas"],
                 t, usuario, v, equipo_id),
            )
            self.log_change(row["red_id"], usuario, "editar", "equipos", equipo_id,
                            {"tipo": row["tipo"], "nombre": eq["nombre"], "antes": self.equipo_json(row)})
            out = {"equipos": [self.equipo_json(self.get_equipo(equipo_id))], "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def delete_equipo(self, equipo_id: int, expected, usuario: str) -> dict:
        self.begin()
        try:
            row = self.get_equipo(equipo_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese equipo ya no existe: lo borró otro usuario.")
            self.check_version(row, expected, self.equipo_json)
            v = self.next_version()
            t = now_iso()
            self.conn().execute(
                "UPDATE equipos SET borrado = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (t, t, usuario, v, equipo_id),
            )
            uniones = self._live_fusions("elemento_id = ? AND (a LIKE ? OR b LIKE ?)",
                                         (row["elemento_id"], f"q{equipo_id}:%", f"q{equipo_id}:%"))
            fusiones = self._drop_fusions(uniones, v, t, usuario)
            self.log_change(row["red_id"], usuario, "borrar", "equipos", equipo_id,
                            {"tipo": row["tipo"], "nombre": row["nombre"], "antes": self.equipo_json(row),
                             "fusiones": [self.fusion_json(r) for r in uniones]})
            self.commit()
        except Exception:
            self.rollback()
            raise
        return {"ok": True,
                "equipos": [{"id": equipo_id, "borrado": True, "elemento": row["elemento_id"], "modificado_por": usuario,
                             "version": v}],
                "fusiones": fusiones, "version": v}

    # --- uniones
    def get_fusion(self, fusion_id: int):
        return self.conn().execute("SELECT * FROM fusiones WHERE id = ? AND borrado IS NULL", (fusion_id,)).fetchone()

    def _check_extremo(self, elemento, parsed, cables: dict, equipos: dict):
        """El extremo existe en este elemento: un lado de un cable que llega acá
        (y una fibra que el cable tiene) o un puerto de un equipo de acá."""
        kind, ident, lado, n = parsed
        if kind == "c":
            if ident not in cables:
                row = self.get_cable(ident)
                if row is None or row["red_id"] != elemento["red_id"]:
                    raise ApiError(HTTPStatus.CONFLICT, "Uno de los cables ya no existe (lo borró otro usuario).",
                                   {"recargar": True})
                cables[ident] = (row, lados_en(json.loads(row["nodos"]), elemento["id"]))
            row, lados = cables[ident]
            if lado not in lados:
                raise ApiError(HTTPStatus.CONFLICT,
                               f"El cable {row['nombre'] or ident} ya no llega a {elemento['nombre'] or 'este elemento'} así "
                               "(alguien cambió su trazado). Se cargó la carta actual.",
                               {"recargar": True})
            if n > row["fibras"]:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"El cable {row['nombre'] or ident} tiene {row['fibras']} fibras.")
            return row
        if ident not in equipos:
            row = self.get_equipo(ident)
            if row is None or row["elemento_id"] != elemento["id"]:
                raise ApiError(HTTPStatus.CONFLICT, "Uno de los equipos ya no existe (lo borró otro usuario).",
                               {"recargar": True})
            equipos[ident] = row
        row = equipos[ident]
        limite = row["entradas"] if lado == "e" else row["salidas"]
        if n > limite:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"{row['nombre'] or 'El equipo'} no tiene ese puerto.")
        return row

    def add_fusiones(self, element_id: int, pares: list, tipo, usuario: str) -> dict:
        t = now_iso()
        self.begin()
        try:
            elemento = self.get_element(element_id)
            if elemento is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese elemento ya no existe: lo borró otro usuario.")
            if elemento["tipo"] not in TIPOS_CON_CARTA:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Solo los nodos, las cajas, las NAP y las botellas tienen carta de empalme.")
            cables, equipos, vistos, filas = {}, {}, set(), []
            for a, b in pares:
                pa, pb = parse_extremo(a), parse_extremo(b)
                if a == b:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Un extremo no se puede unir consigo mismo.")
                if pa[0] == "q" and pb[0] == "q" and pa[1] == pb[1]:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "No se pueden unir dos puertos del mismo equipo.")
                for ext in (a, b):
                    if ext in vistos:
                        raise ApiError(HTTPStatus.BAD_REQUEST, "Un mismo extremo aparece en dos uniones.")
                    vistos.add(ext)
                ra = self._check_extremo(elemento, pa, cables, equipos)
                rb = self._check_extremo(elemento, pb, cables, equipos)
                con_conector = any(
                    p[0] == "q" and json.loads(r["datos"] or "{}").get("conectores") for p, r in ((pa, ra), (pb, rb))
                )
                filas.append((a, b, tipo or ("conector" if con_conector else "fusion")))
            ocupadas = [f for f in self._live_fusions("elemento_id = ?", (element_id,))
                        if f["a"] in vistos or f["b"] in vistos]
            if ocupadas:
                quien = ocupadas[0]["creado_por"] or "otro usuario"
                raise ApiError(HTTPStatus.CONFLICT,
                               f"Una de esas fibras o puertos ya está unida (la unió {quien}). Se cargó la carta actual.",
                               {"fusiones": [self.fusion_json(f) for f in ocupadas]})
            v = self.next_version()
            ids = []
            for a, b, tipo_union in filas:
                cur = self.conn().execute(
                    "INSERT INTO fusiones (red_id, elemento_id, a, b, tipo, notas, creado, creado_por, modificado, "
                    "modificado_por, version) VALUES (?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?)",
                    (elemento["red_id"], element_id, a, b, tipo_union, t, usuario, t, usuario, v),
                )
                ids.append(cur.lastrowid)
                self.log_change(elemento["red_id"], usuario, "crear", "fusiones", cur.lastrowid,
                                {"elemento": element_id, "a": a, "b": b, "tipo": tipo_union})
            marks = ",".join("?" * len(ids))
            rows = self.conn().execute(f"SELECT * FROM fusiones WHERE id IN ({marks}) ORDER BY id", ids).fetchall()
            out = {"fusiones": [self.fusion_json(r) for r in rows], "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out

    def delete_fusiones(self, ids: list, expected, usuario: str) -> dict:
        """Quita uniones. Con una sola y su versión, controla que nadie la haya
        cambiado; las que ya no existen se saltean (deshacer varias)."""
        self.begin()
        try:
            rows = [r for r in (self.get_fusion(i) for i in ids) if r is not None]
            if not rows and len(ids) == 1:
                raise ApiError(HTTPStatus.NOT_FOUND, "Esa unión ya no existe: la quitó otro usuario.")
            if expected is not None and len(rows) == 1:
                self.check_version(rows[0], expected, self.fusion_json)
            fusiones, v = [], None
            if rows:
                v = self.next_version()
                t = now_iso()
                fusiones = self._drop_fusions(rows, v, t, usuario)
                for r in rows:
                    self.log_change(r["red_id"], usuario, "borrar", "fusiones", r["id"],
                                    {"elemento": r["elemento_id"], "a": r["a"], "b": r["b"], "tipo": r["tipo"]})
            self.commit()
        except Exception:
            self.rollback()
            raise
        return {"ok": True, "fusiones": fusiones, "version": v if v is not None else self.version()}

    def update_fusion(self, fusion_id: int, cambios: dict, expected, usuario: str) -> dict:
        """Pasa una punta (o las dos) de una unión a otra fibra o puerto del
        mismo elemento, sin quitarla y volver a hacerla."""
        t = now_iso()
        self.begin()
        try:
            row = self.get_fusion(fusion_id)
            if row is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Esa unión ya no existe: la quitó otro usuario.")
            self.check_version(row, expected, self.fusion_json)
            elemento = self.get_element(row["elemento_id"])
            if elemento is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Ese elemento ya no existe: lo borró otro usuario.")
            a, b = cambios.get("a", row["a"]), cambios.get("b", row["b"])
            pa, pb = parse_extremo(a), parse_extremo(b)
            if a == b:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Un extremo no se puede unir consigo mismo.")
            if pa[0] == "q" and pb[0] == "q" and pa[1] == pb[1]:
                raise ApiError(HTTPStatus.BAD_REQUEST, "No se pueden unir dos puertos del mismo equipo.")
            cables, equipos = {}, {}
            ra = self._check_extremo(elemento, pa, cables, equipos)
            rb = self._check_extremo(elemento, pb, cables, equipos)
            nuevos = {x for x in (a, b) if x not in (row["a"], row["b"])}
            ocupadas = [f for f in self._live_fusions("elemento_id = ? AND id != ?", (row["elemento_id"], fusion_id))
                        if f["a"] in nuevos or f["b"] in nuevos]
            if ocupadas:
                quien = ocupadas[0]["creado_por"] or "otro usuario"
                raise ApiError(HTTPStatus.CONFLICT,
                               f"Esa fibra o puerto ya está unida (la unió {quien}). Se cargó la carta actual.",
                               {"fusiones": [self.fusion_json(f) for f in ocupadas]})
            if (a, b) == (row["a"], row["b"]):
                self.rollback()
                return {"fusiones": [self.fusion_json(row)], "version": self.version()}
            # Si en la unión hay (o había) un equipo, el tipo se recalcula como al unir.
            tipo = row["tipo"]
            if any(parse_extremo(x)[0] == "q" for x in (row["a"], row["b"], a, b)):
                con_conector = any(
                    p[0] == "q" and json.loads(r["datos"] or "{}").get("conectores") for p, r in ((pa, ra), (pb, rb))
                )
                tipo = "conector" if con_conector else "fusion"
            v = self.next_version()
            self.conn().execute(
                "UPDATE fusiones SET a = ?, b = ?, tipo = ?, modificado = ?, modificado_por = ?, version = ? WHERE id = ?",
                (a, b, tipo, t, usuario, v, fusion_id),
            )
            self.log_change(row["red_id"], usuario, "editar", "fusiones", fusion_id,
                            {"elemento": row["elemento_id"], "a": a, "b": b, "tipo": tipo,
                             "antes": {"a": row["a"], "b": row["b"], "tipo": row["tipo"]}})
            out = {"fusiones": [self.fusion_json(self.get_fusion(fusion_id))], "version": v}
            self.commit()
        except Exception:
            self.rollback()
            raise
        return out


# ------------------------------------------------------------------ validación

def text_field(data: dict, key: str, limit: int, required=False):
    if key not in data:
        if required:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Falta {key}.")
        return None
    value = data[key]
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{key} tiene que ser texto.")
    value = check_text(value, key).strip()
    if len(value) > limit:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{key} es demasiado largo (máximo {limit} caracteres).")
    return value


def choice_field(data: dict, key: str, choices, required=False):
    value = text_field(data, key, 40, required)
    if value is None:
        return None
    if value not in choices:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{key} inválido. Opciones: {', '.join(choices)}.")
    return value


MAX_ENTERO = 2 ** 53  # lo que cabe sin pérdida en SQLite y en JavaScript


ENTERO = re.compile(r"-?[0-9]{1,19}")


def int_value(value, name: str):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{name} tiene que ser un número entero.")
    if isinstance(value, str) and not ENTERO.fullmatch(value):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{name} tiene que ser un número entero.")
    number = int(value)
    if abs(number) > MAX_ENTERO:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{name} está fuera de rango.")
    return number


def int_field(data: dict, key: str, low: int, high: int, required=False):
    if key not in data:
        if required:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Falta {key}.")
        return None
    value = int_value(data[key], key)
    if not low <= value <= high:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{key} tiene que estar entre {low} y {high}.")
    return value


def check_text(value: str, name: str) -> str:
    """Rechaza texto que no se puede guardar como UTF-8 (por ejemplo, surrogates sueltos)."""
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{name} tiene caracteres inválidos.")
    return value


def constante_invalida(nombre):
    raise ValueError(f"constante no admitida: {nombre}")


def coord_pair(lon, lat):
    if isinstance(lon, bool) or isinstance(lat, bool):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Coordenadas inválidas.")
    try:
        lon, lat = float(lon), float(lat)
    except (TypeError, ValueError, OverflowError):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Coordenadas inválidas.")
    if not (math.isfinite(lon) and math.isfinite(lat)) or not (-180 <= lon <= 180 and -85 <= lat <= 85):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Coordenadas fuera de rango.")
    return [round(lon, 7), round(lat, 7)]


def datos_field(data: dict):
    if "datos" not in data:
        return None
    value = data["datos"]
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ApiError(HTTPStatus.BAD_REQUEST, "datos tiene que ser un objeto.")
    clean = {}
    for key, item in value.items():
        if not isinstance(key, str) or not key or len(key) > 40:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Nombre de campo inválido en datos.")
        check_text(key, "datos")
        if isinstance(item, str):
            item = check_text(item, key).strip()[:500]
        elif isinstance(item, int) and not isinstance(item, bool) and abs(item) > MAX_ENTERO:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"El campo {key} está fuera de rango.")
        elif isinstance(item, float) and not math.isfinite(item):
            raise ApiError(HTTPStatus.BAD_REQUEST, f"El campo {key} no es un número válido.")
        elif item is None or isinstance(item, (bool, int, float)):
            pass
        else:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"El campo {key} de datos tiene un valor no admitido.")
        if item not in ("", None):
            clean[key] = item
    if len(json.dumps(clean, ensure_ascii=False)) > MAX_DATOS:
        raise ApiError(HTTPStatus.BAD_REQUEST, "datos es demasiado grande.")
    return clean


def soltar_de_wispro(row, merged: dict) -> str:
    """Al editar a mano un cliente, lo que se cambió deja de venir de Wispro (sale de
    wispro_llenados: la sincronización ya no lo pisa), y si se lo movió, su ubicación
    deja de ser aproximada. Devuelve los datos (JSON) que se guardan."""
    try:
        datos = json.loads(merged["datos"] or "{}")
    except ValueError:
        return merged["datos"]
    if not isinstance(datos, dict):
        return merged["datos"]
    viejos = datos_de(row)
    llenados = [k for k in str(datos.get("wispro_llenados") or "").split(",") if k]
    quedan = []
    for k in llenados:
        if k == "nombre":
            cambio = merged["nombre"] != row["nombre"]
        elif k == "estado":
            cambio = merged["estado"] != row["estado"]
        else:
            cambio = str(datos.get(k) or "") != str(viejos.get(k) or "")
        if not cambio:
            quedan.append(k)
    if quedan != llenados:
        if quedan:
            datos["wispro_llenados"] = ",".join(quedan)
        else:
            datos.pop("wispro_llenados", None)
    if (merged["lon"], merged["lat"]) != (row["lon"], row["lat"]):
        datos.pop("ubicacion_aprox", None)
    return json.dumps(datos, ensure_ascii=False)


def bloque_carta(key, campo: str) -> str:
    if not isinstance(key, str) or not BLOQUE_CARTA.fullmatch(key):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"carta.{campo} inválido.")
    return key


def carta_field(data: dict):
    """Disposición de la carta de empalme, la misma para todos. Es solo
    presentación y llega como cambio parcial (lo que no viene queda como estaba):
      lados  {c12:a: i|d}       de qué lado se dibuja cada cable (reemplaza los anteriores)
      orden  [c12:a, q3, ...]   de arriba abajo, en las columnas (reemplaza)
      pos    {c12:a: [x, y]}    dónde quedó cada bloque en el modo libre: se suma a lo que
                                había; null en un bloque lo quita, pos: null las quita todas
    Columnas o libre lo elige cada dispositivo y no se guarda acá.
    carta: null vuelve a la disposición automática. Las claves desconocidas se descartan."""
    if "carta" not in data:
        return None
    value = data["carta"]
    if value is None:
        return {"_vaciar": True}
    if not isinstance(value, dict):
        raise ApiError(HTTPStatus.BAD_REQUEST, "carta tiene que ser un objeto.")
    patch = {}
    if "lados" in value:
        lados = {} if value["lados"] is None else value["lados"]
        if not isinstance(lados, dict) or len(lados) > MAX_LADOS:
            raise ApiError(HTTPStatus.BAD_REQUEST, "carta.lados inválido.")
        clean = {}
        for key, side in lados.items():
            if not isinstance(key, str) or not LADO_CARTA.fullmatch(key) or side not in ("i", "d"):
                raise ApiError(HTTPStatus.BAD_REQUEST, "carta.lados inválido.")
            clean[key] = side
        patch["lados"] = clean
    if "orden" in value:
        orden = [] if value["orden"] is None else value["orden"]
        if not isinstance(orden, list) or len(orden) > MAX_BLOQUES:
            raise ApiError(HTTPStatus.BAD_REQUEST, "carta.orden inválido.")
        clean = []
        for key in orden:
            if bloque_carta(key, "orden") in clean:
                raise ApiError(HTTPStatus.BAD_REQUEST, "carta.orden inválido.")
            clean.append(key)
        patch["orden"] = clean
    if "pos" in value:
        pos = value["pos"]
        if pos is None:
            patch["pos"] = None
        else:
            if not isinstance(pos, dict) or len(pos) > MAX_BLOQUES:
                raise ApiError(HTTPStatus.BAD_REQUEST, "carta.pos inválido.")
            clean = {}
            for key, xy in pos.items():
                bloque_carta(key, "pos")
                if xy is None:
                    clean[key] = None
                    continue
                if (not isinstance(xy, list) or len(xy) != 2
                        or any(isinstance(n, bool) or not isinstance(n, (int, float))
                               or (isinstance(n, float) and not math.isfinite(n)) or abs(n) > MAX_POS for n in xy)):
                    raise ApiError(HTTPStatus.BAD_REQUEST, "carta.pos inválido.")
                clean[key] = [int(round(xy[0])), int(round(xy[1]))]
            patch["pos"] = clean
    return patch


def merge_carta(guardada: dict, patch: dict) -> dict:
    """Aplica un cambio parcial de carta_field sobre la disposición guardada."""
    if patch.get("_vaciar"):
        return {}
    out = dict(guardada) if isinstance(guardada, dict) else {}
    for key in ("lados", "orden"):
        if key in patch:
            if patch[key]:
                out[key] = patch[key]
            else:
                out.pop(key, None)
    if "pos" in patch:
        pos = {} if patch["pos"] is None else dict(out.get("pos") or {})
        for key, xy in (patch["pos"] or {}).items():
            if xy is None:
                pos.pop(key, None)
            else:
                pos[key] = xy
        if pos:
            out["pos"] = pos
        else:
            out.pop("pos", None)
    if len(out.get("pos") or {}) > MAX_BLOQUES or len(json.dumps(out)) > MAX_CARTA:
        raise ApiError(HTTPStatus.BAD_REQUEST, "La disposición de la carta es demasiado grande.")
    return out


def version_field(value):
    """Versión que el usuario tenía a la vista (opcional)."""
    if value is None or value == "":
        return None
    return int_value(value, "version")


def element_fields(data: dict, creating: bool) -> dict:
    out = {}
    tipo = choice_field(data, "tipo", TIPOS_ELEMENTO, required=creating)
    if tipo is not None:
        out["tipo"] = tipo
    for key, limit in (("nombre", MAX_NOMBRE), ("notas", MAX_NOTAS)):
        value = text_field(data, key, limit)
        if value is not None:
            out[key] = value
    estado = choice_field(data, "estado", ESTADOS)
    if estado is not None:
        out["estado"] = estado
    if creating or "lon" in data or "lat" in data:
        if "lon" not in data or "lat" not in data:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Faltan lon y lat.")
        out["lon"], out["lat"] = coord_pair(data["lon"], data["lat"])
    datos = datos_field(data)
    if datos is not None:
        out["datos"] = datos
    carta = carta_field(data)
    if carta is not None:
        out["carta"] = carta
    return out


def cable_fields(data: dict, creating: bool) -> dict:
    out = {}
    for key, choices in (("tipo", TIPOS_CABLE), ("estado", ESTADOS), ("tendido", TENDIDOS), ("colores", COLORES)):
        value = choice_field(data, key, choices)
        if value is not None:
            out[key] = value
    for key, limit in (("nombre", MAX_NOMBRE), ("notas", MAX_NOTAS)):
        value = text_field(data, key, limit)
        if value is not None:
            out[key] = value
    fibras = int_field(data, "fibras", 1, MAX_FIBRAS)
    if fibras is not None:
        out["fibras"] = fibras
    por_tubo = int_field(data, "por_tubo", 0, MAX_POR_TUBO)
    if por_tubo is not None:
        out["por_tubo"] = por_tubo
    if creating or "coords" in data or "nodos" in data:
        coords = data.get("coords")
        if not isinstance(coords, list) or len(coords) < 2:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Un cable necesita al menos dos puntos.")
        if len(coords) > MAX_VERTICES:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Demasiados puntos (máximo {MAX_VERTICES}).")
        clean = []
        for pair in coords:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Coordenadas inválidas.")
            clean.append(coord_pair(pair[0], pair[1]))
        nodos = data.get("nodos")
        if nodos is None:
            nodos = [None] * len(clean)
        if not isinstance(nodos, list) or len(nodos) != len(clean):
            raise ApiError(HTTPStatus.BAD_REQUEST, "nodos tiene que tener un valor por punto.")
        nodos = list(nodos)
        for node in nodos:
            if node is not None and not (isinstance(node, int) and not isinstance(node, bool) and 0 < node <= MAX_ENTERO):
                raise ApiError(HTTPStatus.BAD_REQUEST, "nodos inválidos.")
        # Dos puntos seguidos sobre el mismo elemento son el mismo punto.
        i = 1
        while i < len(nodos):
            if nodos[i] is not None and nodos[i] == nodos[i - 1]:
                del nodos[i], clean[i]
            else:
                i += 1
        if len(clean) < 2:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Los dos puntos del cable están sobre el mismo elemento.")
        if all(clean[i] == clean[0] for i in range(len(clean))):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Los puntos del cable están todos en el mismo lugar.")
        out["coords"], out["nodos"] = clean, nodos
    datos = datos_field(data)
    if datos is not None:
        out["datos"] = datos
    return out


def corte_fields(data: dict) -> dict:
    """Dónde cortar un cable: {indice} (un punto que ya tiene) o {tramo, punto: [lon, lat]}
    (uno nuevo sobre ese tramo); nombre de la botella si hace falta y del cable nuevo."""
    out = {}
    if data.get("tramo") is not None:
        out["tramo"] = int_value(data["tramo"], "tramo")
        punto = data.get("punto")
        if not isinstance(punto, (list, tuple)) or len(punto) != 2:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Falta el punto del corte.")
        out["punto"] = list(coord_pair(punto[0], punto[1]))
    elif data.get("indice") is not None:
        out["indice"] = int_value(data["indice"], "indice")
    else:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Falta dónde cortar (indice, o tramo y punto).")
    for key in ("nombre", "nombre_b"):
        value = text_field(data, key, MAX_NOMBRE)
        if value:
            out[key] = value
    return out


def equipo_fields(data: dict, creating: bool) -> dict:
    out = {}
    tipo = choice_field(data, "tipo", TIPOS_EQUIPO, required=creating)
    if tipo is not None:
        out["tipo"] = tipo
    for key, limit in (("nombre", MAX_NOMBRE), ("notas", MAX_NOTAS)):
        value = text_field(data, key, limit)
        if value is not None:
            out[key] = value
    for key, high in (("entradas", 2), ("salidas", MAX_PUERTOS_OLT)):
        value = int_field(data, key, 0, high)
        if value is not None:
            out[key] = value
    datos = datos_field(data)
    if datos is not None:
        out["datos"] = datos
    return out


def pares_field(data: dict) -> list:
    pares = data.get("pares")
    if not isinstance(pares, list) or not pares:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Faltan los pares a unir.")
    if len(pares) > MAX_PARES:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"Demasiadas uniones juntas (máximo {MAX_PARES}).")
    out = []
    for par in pares:
        if not isinstance(par, dict) or not isinstance(par.get("a"), str) or not isinstance(par.get("b"), str):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Cada par es {a, b}.")
        out.append((par["a"], par["b"]))
    return out


def ids_field(data: dict) -> list:
    ids = data.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > MAX_PARES:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Faltan las uniones a quitar.")
    out = []
    for value in ids:
        number = int_value(value, "ids")
        if number <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "ids inválidos.")
        if number not in out:
            out.append(number)
    return out


# --------------------------------------------------------------- integraciones
#
# Wispro (el sistema de gestión del ISP) y el panel de la OLT (SmartOLT libre):
# traza solo los lee. Cada red puede tener los suyos en integraciones.json, junto
# a la base y con permisos 600, así el token de Wispro nunca pasa por el visor:
#   {"redes": {"1": {"wispro": {"token": "…"},
#                    "panel": {"url": "http://10.10.0.230:8080", "olts": [1]}}}}
# Lo leído se guarda un rato en memoria (VIVE_*) para no pedirlo en cada ficha.

WISPRO_URL = "https://www.cloud.wispro.co/api/v1"
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
SN_EN_TEXTO = re.compile(r"(?<![0-9A-Za-z])([0-9A-Fa-f]{8}[-\s]?[0-9A-Fa-f]{8}|[A-Za-z]{4}[-\s]?[0-9A-Fa-f]{8})(?![0-9A-Za-z])")
VIVE_WISPRO = 300  # s: NAPs, contratos y clientes de Wispro
VIVE_PANEL = 60  # s: ONTs del panel (el panel las lee cada 2 minutos)
VIVE_HISTORIA = 300  # s: serie y eventos de una ONT
VIVE_EN_VIVO = 60  # s: una medición en vivo por Wispro no se repite antes
MUESTRA_EN_VIVO = 900  # s: y se sigue mostrando hasta este tiempo
VIVE_FALLA = 30  # s: después de una falla no se reintenta enseguida (no hace esperar a cada ficha)
REFRESCO_MINIMO = 15  # s: "Actualizar" no vuelve a pedir lo que se trajo hace menos
ESPERA_WISPRO, TOTAL_WISPRO = 20, 30  # s: por cada lectura del socket y por pedido completo
ESPERA_PANEL, TOTAL_PANEL = 8, 12
PLAZO_DATOS = 35  # s que un pedido del visor espera a Wispro y al panel (nginx corta a los 60)
PLAZO_HISTORIA = 8  # s para la historia de las ONTs de una caja; lo que no llega, se ve después
PLAZO_MEDIR = 40  # s para las mediciones en vivo de una caja (contando lo que tardó leer Wispro)
VIVE_ACCION = 1800  # s: medir, agregar o vincular usan la última lectura de Wispro si es de hace menos
MAX_CONTRATOS_NAP = 128
MAX_EN_VIVO = 64
MAX_PAGINAS = 100
CERCA_M = 300  # un cliente de traza y un contrato con el mismo nombre, a lo sumo a esta distancia
NUMERO_CERCA_M = 2000  # un cliente con el número de un contrato o de abonado, a lo sumo a esta distancia
CANDIDATAS_M = 1500  # NAPs de Wispro que se ofrecen para vincular una caja, hasta esta distancia
LEJOS_CAJA_M = 2000  # un contrato ubicado más lejos que esto de su caja no se agrega al mapa
DUDA_CAJA_M = 150  # la NAP de Wispro más cercana a una caja del mapa sin vincular, a menos de esto, podría ser esa caja
MAX_IMPORTACION = 5000  # elementos que se agregan de una vez al traer una red de Wispro
ESTADOS_WISPRO = {"enabled": "activo", "alerted": "activo", "degraded": "activo", "disabled": "instalado"}
# Sincronización con Wispro (ver «sincronización con Wispro», más abajo)
SINC_S = 120  # s entre vueltas, por defecto
SINC_MINIMO_S = 60  # y lo mínimo que se acepta
SINC_ESPERA_MAX_S = 600  # tras fallas seguidas se espera el doble cada vez, hasta esto
SINC_NAPS_POR_VUELTA = 20  # NAPs que se crean en Wispro en una vuelta de la rutina
SINC_PAUSA_NAP_S = 0.5  # entre una NAP creada y la siguiente
SINC_BAJAS_MAX = 0.2  # si de una vez "desaparecen" más contratos que esto (y más de 5), no se marcan
USUARIO_SINC = "wispro-sync"
CAPACIDAD_NAP = 16  # bocas de una caja que se crea en Wispro sin las suyas cargadas en traza (Wispro exige > 0)
ESTADO_WISPRO_TEXTO = {"enabled": "habilitado", "alerted": "alertado", "degraded": "degradado",
                       "disabled": "deshabilitado"}
AL_LADO_M = (12, 18, 24)  # un cliente sin ubicación va a esta distancia de su caja (no encima)

# Las lecturas de Wispro y del panel corren en estos hilos: un pedido del visor las
# espera un plazo y, si no llegan, responde con lo que tiene; la lectura sigue y
# queda para el próximo pedido.
_HILOS = ThreadPoolExecutor(max_workers=24, thread_name_prefix="integracion")
# Las colecciones de Wispro van en hilos aparte: una lectura que corre en _HILOS no
# espera nunca a tareas de su mismo grupo, así no se traba con mucha carga.
_HILOS_WISPRO = ThreadPoolExecutor(max_workers=8, thread_name_prefix="integracion-wispro")


# Las OLT que se leen directo: una lectura puede tardar minutos y no tiene que ocupar los hilos de arriba.
_HILOS_OLT = ThreadPoolExecutor(max_workers=8, thread_name_prefix="lector-olt")


class IntegracionError(Exception):
    """Una falla al leer Wispro o el panel, con un mensaje para el usuario."""

    def __init__(self, message: str, codigo: int = None):
        super().__init__(message)
        self.codigo = codigo


def normalizado(texto) -> str:
    """Minúsculas y sin tildes."""
    s = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower().strip()


def palabras(texto) -> set:
    """Las palabras de un nombre que sirven para compararlo (sin 'de', 'la'…)."""
    return {p for p in re.split(r"[^a-z0-9]+", normalizado(texto)) if len(p) >= 3}


def parecido(a: set, b: set) -> float:
    """Qué parte del nombre más corto está en el otro (de 0 a 1)."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def mismo_nombre(a: set, b: set) -> bool:
    return parecido(a, b) >= 0.75 and len(a & b) >= min(2, len(a), len(b))


def clave_caja(nombre) -> str:
    """'NAP-031', 'nap 31' y 'Nap31' son la misma caja ('NAP31'). Entre dos números
    el separador cuenta: 'NAP 1-2' ('NAP1-2') no es 'NAP12'."""
    partes = re.findall(r"[A-Z]+|\d+", normalizado(nombre).upper())
    out = ""
    for i, p in enumerate(partes):
        if p.isdigit():
            if i and partes[i - 1].isdigit():
                out += "-"
            p = str(int(p))
        out += p
    return out


def sn_canonico(valor):
    """El número de serie de una ONT en una sola forma, 'HWTC90BCF28A'. Acepta el
    hexadecimal de 16 cifras ('4857544390BCF28A', como lo da la OLT) y el de
    fabricante y 8 cifras ('HWTC-90BCF28A')."""
    if valor in (None, ""):
        return None
    t = re.sub(r"[^0-9A-Za-z]", "", str(valor)).upper()
    if re.fullmatch(r"[0-9A-F]{16}", t):
        try:
            fabricante = bytes.fromhex(t[:8]).decode("ascii")
        except (ValueError, UnicodeDecodeError):
            fabricante = ""
        return fabricante + t[8:] if re.fullmatch(r"[A-Z0-9]{4}", fabricante) else t
    return t if 8 <= len(t) <= 32 else None


def sns_en_texto(texto) -> list:
    """Los números de serie que aparecen en un texto libre ('HG8145V5 · 48575443…')."""
    return [s for s in (sn_canonico(m) for m in SN_EN_TEXTO.findall(str(texto or ""))) if s]


def numero_de_descripcion(texto):
    """'#394 Gómez Ana' -> 394: el número de contrato con que Wispro describe la ONT."""
    m = re.match(r"\s*#\s*(\d{1,9})(?!\d)", str(texto or ""))
    return int(m.group(1)) if m else None


def numero(valor):
    """'-27.69' -> -27.69; '-', '' o cualquier otra cosa -> None."""
    if valor is None or isinstance(valor, bool):
        return None
    try:
        n = float(str(valor).strip().replace(",", "."))
    except ValueError:
        return None
    return n if math.isfinite(n) else None


def interfaz_pon(valor):
    """'0/19/3' o 'GPON 0/19/3:5' -> '0/19/3' (marco, placa y puerto)."""
    partes = re.findall(r"\d+", str(valor or ""))
    return "/".join(str(int(p)) for p in partes[:3]) if len(partes) >= 3 else None


def ubicacion(lat, lon):
    """[lon, lat] si son coordenadas que sirven (no 0,0), si no None."""
    la, lo = numero(lat), numero(lon)
    if la is None or lo is None or (abs(la) < 1e-6 and abs(lo) < 1e-6) or not (-85 <= la <= 85 and -180 <= lo <= 180):
        return None
    return [round(lo, 7), round(la, 7)]


# Cómo puede llamar Wispro al puerto de la NAP donde está conectado un contrato (no todas las
# cuentas lo cargan: en ALVATIC cada contrato tiene solo su NAP).
CAMPOS_PUERTO_NAP = ("nap_port", "nap_port_number", "port_number")


def puerto_nap(c: dict):
    """El puerto de la NAP de un contrato de Wispro (1, 2…), si Wispro lo tiene; si no, None."""
    for k in CAMPOS_PUERTO_NAP:
        n = numero(c.get(k))
        if n is not None and n.is_integer() and 0 <= n <= 1024:
            return int(n)
    return None


def texto_corto(valor, limite: int):
    s = str(valor or "").strip()
    return s[:limite] or None


def hace_texto(iso) -> str:
    """'hace 7 min', 'hace 3 h', 'hace 8 días'."""
    horas = horas_desde(iso)
    if horas is None:
        return "antes"
    if horas < 1 / 60:
        return "recién"
    if horas < 1:
        return f"hace {round(horas * 60)} min"
    if horas < 48:
        return f"hace {round(horas)} h"
    return f"hace {round(horas / 24)} días"


def motivo_de(err) -> str:
    """Una falla de red, en palabras."""
    r = getattr(err, "reason", None) or err
    if isinstance(r, (TimeoutError, socket.timeout)) or "timed out" in str(r):
        return "no respondió a tiempo"
    if isinstance(r, ConnectionRefusedError):
        return "rechazó la conexión (¿está andando?)"
    if isinstance(r, socket.gaierror):
        return "no se encontró su dirección"
    if isinstance(r, ssl.SSLError):
        return "hubo un problema con su certificado HTTPS"
    if isinstance(r, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, http.client.HTTPException)):
        return "cortó la conexión"
    if isinstance(r, OSError) and r.errno in (errno.EHOSTUNREACH, errno.ENETUNREACH):
        return "no se llega a su dirección"
    return "no responde"


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    """Una redirección no se sigue: podría llevar el token de Wispro a otro lado."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_ABRIDOR = urllib.request.build_opener(urllib.request.ProxyHandler({}), _SinRedireccion)


def pedir_json(url: str, cabeceras: dict = None, espera: float = 10, total: float = 20,
               limite: int = 48 * 1024 * 1024, metodo: str = "GET", cuerpo=None):
    """Un pedido que devuelve JSON (GET, o con `cuerpo` un POST/PUT de JSON), con
    `espera` segundos por lectura y `total` para todo el pedido. Devuelve
    (estado HTTP, datos) o lanza IntegracionError."""
    fin = time.monotonic() + total
    extra = {}
    data = None
    if cuerpo is not None:
        data = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        extra["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=metodo,
                                 headers={"Accept": "application/json", "User-Agent": "traza-ftth",
                                          **extra, **(cabeceras or {})})
    try:
        with _ABRIDOR.open(req, timeout=espera) as res:
            estado = res.status
            partes, tam = [], 0
            while True:
                if time.monotonic() > fin:
                    raise IntegracionError("no respondió a tiempo")
                parte = res.read1(65536)
                if not parte:
                    break
                tam += len(parte)
                if tam > limite:
                    raise IntegracionError("respondió algo demasiado grande")
                partes.append(parte)
            cuerpo = b"".join(partes)
    except urllib.error.HTTPError as err:
        estado = err.code
        try:
            cuerpo = err.read(256 * 1024)
        except (OSError, http.client.HTTPException):
            cuerpo = b""
    except IntegracionError:
        raise
    except (OSError, http.client.HTTPException, ValueError) as err:
        raise IntegracionError(motivo_de(err)) from None
    try:
        return estado, json.loads(cuerpo.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        if estado != 200:
            raise IntegracionError(f"respondió {estado}", estado) from None
        raise IntegracionError("respondió algo que no es JSON") from None


class Wispro:
    """La API pública de Wispro. Responde 200 aun con errores (el estado real va
    en el cuerpo) y entrega las colecciones de a páginas."""

    def __init__(self, token: str, url: str = WISPRO_URL):
        self.token = token
        self.url = (url or WISPRO_URL).rstrip("/")

    def get(self, ruta: str, **params) -> dict:
        consulta = urlencode(params)
        return self._pedir(f"{self.url}{ruta}{'?' + consulta if consulta else ''}")

    def _pedir(self, url: str, metodo: str = "GET", cuerpo=None) -> dict:
        estado, data = pedir_json(url, {"Authorization": self.token}, ESPERA_WISPRO, TOTAL_WISPRO,
                                  metodo=metodo, cuerpo=cuerpo)
        real = data.get("status") if isinstance(data, dict) and isinstance(data.get("status"), int) else estado
        if 401 in (estado, real):
            raise IntegracionError("no aceptó el token", 401)
        if estado not in (200, 201) or real not in (200, 201):
            detalle = ""
            if isinstance(data, dict):
                errores = data.get("errors")
                if isinstance(errores, dict):
                    # Con el nombre del campo: "capacity: blank" dice qué falta; "blank" solo, no.
                    detalle = "; ".join(f"{k}: {x}" for k, v in errores.items() for x in (v if isinstance(v, list) else [v]))
                detalle = detalle or str(data.get("message") or "")
            raise IntegracionError(f"respondió {real}" + (f": {detalle[:200]}" if detalle else ""), real)
        if not isinstance(data, dict):
            raise IntegracionError("respondió algo inesperado")
        return data

    def todo(self, ruta: str, **filtros) -> list:
        """Una colección completa, página por página (con los filtros que acepte Wispro)."""
        out = []
        for pagina in range(1, MAX_PAGINAS + 1):
            data = self.get(ruta, page=pagina, per_page=1000, **filtros)
            items = data.get("data")
            if not isinstance(items, list):
                raise IntegracionError("respondió algo inesperado")
            out.extend(x for x in items if isinstance(x, dict))
            total = ((data.get("meta") or {}).get("pagination") or {}).get("total_pages")
            if not items or not isinstance(total, int) or pagina >= total:
                return out
        log.warning("Wispro %s: más de %d páginas, se leyeron las primeras", ruta, MAX_PAGINAS)
        return out

    def crear_nap(self, campos: dict) -> dict:
        """Crea una caja NAP en Wispro (POST /naps: name, details, capacity, latitude,
        longitude) y devuelve la NAP creada. La referencia no dice si los campos van
        sueltos o dentro de "nap": se prueba sueltos y, si Wispro los rechaza (400 o
        422: no se creó nada), dentro de "nap"."""
        try:
            data = self._pedir(f"{self.url}/naps", "POST", campos)
        except IntegracionError as err:
            # Solo si no vio el nombre (los campos van en otro lado); por otra falla no se reintenta.
            if err.codigo not in (400, 422) or not re.search(r"name: [^;]*(blank|blanco)", str(err)):
                raise
            try:
                data = self._pedir(f"{self.url}/naps", "POST", {"nap": campos})
            except IntegracionError as err2:
                # Las dos respuestas: la primera (campos sueltos) suele ser la que dice qué falta.
                raise IntegracionError(f"{err} (con los campos dentro de «nap»: {str(err2).removeprefix('respondió ')})",
                                       err2.codigo) from None
        nap = data.get("data") if isinstance(data.get("data"), dict) else data
        if not isinstance(nap.get("id"), str) or not UUID.fullmatch(nap["id"]):
            raise IntegracionError("creó la NAP pero no devolvió su id (se va a encontrar por el nombre)")
        return nap

    def crear(self, ruta: str, dentro: str, campos: dict, hallar) -> dict:
        """Crea algo y lo devuelve. La referencia no dice si los campos van sueltos o dentro de `dentro`:
        si sueltos no vio ninguno («blank»), van dentro (como en crear_nap). Si contestó mal sin decir que lo rechaza, puede haberlo creado igual:
        hallar() lo busca, para no crearlo dos veces."""
        try:
            try:
                d = self._pedir(self.url + ruta, "POST", campos).get("data")
            except IntegracionError as err:
                if err.codigo not in (400, 422) or not re.search(r"\b(name|client|plan|ip)\w*: [^;]*(blank|blanco)", str(err)):
                    raise
                d = self._pedir(self.url + ruta, "POST", {dentro: campos}).get("data")
            if isinstance(d, dict) and isinstance(d.get("id"), str) and UUID.fullmatch(d["id"]):
                return d
            falla = IntegracionError("respondió algo inesperado")
        except IntegracionError as err:
            if err.codigo in (400, 401, 403, 404, 409, 422):
                raise
            falla = err
        hay = hallar()
        if hay is None:
            raise falla
        return hay

    def total(self, ruta: str):
        """Cuántos hay en una colección, sin traerla."""
        data = self.get(ruta, page=1, per_page=1)
        return ((data.get("meta") or {}).get("pagination") or {}).get("total_records")

    def estado_ont(self, contrato_id: str) -> dict:
        """La ONT de un contrato, que Wispro lee en ese momento de la OLT."""
        try:
            data = self.get(f"/contracts/{contrato_id}/status_ont")
        except IntegracionError as err:
            if err.codigo in (400, 404, 412, 422):
                texto = str(err)
                if "blanco" in texto or "not found" in texto.lower():
                    return {"error": "sin ONT vinculada en Wispro"}
                return {"error": texto}
            raise
        anidado = data.get("data") if isinstance(data.get("data"), dict) else {}
        for cand in (data.get("olt"), anidado.get("olt"), anidado, data):
            if isinstance(cand, dict) and ("rx_power" in cand or "serial_number" in cand):
                return medida_wispro(cand)
        return {"error": "Wispro no devolvió la potencia"}


class Panel:
    """El panel de la OLT (SmartOLT libre): las ONTs con su última lectura, la
    historia de cada una y los umbrales."""

    def __init__(self, url: str, olts=None):
        self.url = url.rstrip("/")
        lista = olts if isinstance(olts, list) else [olts] if olts is not None else []
        self.olts_red = [int(x) for x in lista
                         if (isinstance(x, int) and not isinstance(x, bool)) or (isinstance(x, str) and x.isdigit())]

    def get(self, ruta: str, **params):
        consulta = urlencode(params)
        estado, data = pedir_json(f"{self.url}{ruta}{'?' + consulta if consulta else ''}", None, ESPERA_PANEL, TOTAL_PANEL)
        if estado != 200:
            raise IntegracionError(f"respondió {estado}", estado)
        return data

    def olts(self) -> list:
        data = self.get("/api/olts")
        return [o for o in (data if isinstance(data, list) else []) if isinstance(o, dict)]

    def onts(self, olt_id: int) -> list:
        """Todas las ONTs de una OLT. Se pide de a 500 hasta que no vengan nuevas
        (sirve aunque el panel entregue menos por página o ignore el desplazamiento)."""
        out, vistas, desde = [], set(), 0
        for _ in range(MAX_PAGINAS):
            data = self.get(f"/api/olts/{olt_id}/onts", limit=500, offset=desde)
            items = data if isinstance(data, list) else (data.get("items") if isinstance(data, dict) else None)
            if not isinstance(items, list):
                raise IntegracionError("respondió algo inesperado")
            nuevas = [x for x in items if isinstance(x, dict) and (x.get("id"), x.get("sn")) not in vistas]
            if not nuevas:
                break
            vistas.update((x.get("id"), x.get("sn")) for x in nuevas)
            out.extend(nuevas)
            desde += len(items)
        return out

    def historia(self, ont_id: int) -> dict:
        serie = self.get(f"/api/onts/{ont_id}/series", hours=168, buckets=42)
        eventos = self.get(f"/api/onts/{ont_id}/events", limit=20)
        return {"tendencia": tendencia_panel(serie), "eventos": eventos_panel(eventos)}

    def serie(self, ont_id: int, horas: int) -> dict:
        """La potencia de una ONT en el tiempo, su tendencia y sus eventos."""
        serie = self.get(f"/api/onts/{ont_id}/series", hours=horas, buckets=96)
        try:
            eventos = self.get(f"/api/onts/{ont_id}/events", limit=50)
        except IntegracionError:
            eventos = []
        return {"horas": horas, "puntos": puntos_panel(serie), "tendencia": tendencia_panel(serie),
                "eventos": eventos_panel(eventos, 50)}

    def umbrales(self):
        data = self.get("/api/thresholds")
        return data if isinstance(data, dict) else None

    def chasis(self, olt_id: int):
        """Las placas de una OLT, slot por slot, con los puertos de las de PON."""
        data = self.get(f"/api/olts/{olt_id}/chassis")
        return data if isinstance(data, dict) else None

    def interfaces(self, olt_id: int):
        """Los puertos de una OLT (PON y de subida) con su estado y lo que pasa por cada uno."""
        data = self.get(f"/api/olts/{olt_id}/interfaces")
        return data if isinstance(data, list) else None


def medida_panel(ont: dict, olt_nombre=None) -> dict:
    """Lo que el panel sabe de una ONT, como lo usa traza."""
    slot, port = ont.get("slot"), ont.get("port")
    marco = ont.get("frame") if isinstance(ont.get("frame"), int) else 0
    ok = all(isinstance(x, int) and not isinstance(x, bool) for x in (slot, port))
    return {
        "fuente": "panel",
        "panel_id": ont.get("id") if isinstance(ont.get("id"), int) else None,
        "olt": texto_corto(olt_nombre, 80),
        "sn": sn_canonico(ont.get("sn")),
        "interfaz": f"{marco}/{slot}/{port}" if ok else None,
        "ont_id": ont.get("ont_id") if isinstance(ont.get("ont_id"), int) else None,
        "estado": texto_corto(ont.get("run_state"), 30),
        "rx": numero(ont.get("rx_power_dbm")),
        "tx": numero(ont.get("tx_power_dbm")),
        "rx_estado": texto_corto(ont.get("rx_status"), 30),
        "cuando": texto_corto(ont.get("last_seen"), 40),
        "ultima_caida": texto_corto(ont.get("last_down_time"), 40),
        "causa": texto_corto(ont.get("last_down_cause"), 60),
        "tecnologia": texto_corto(ont.get("technology"), 40),
        "descripcion": texto_corto(ont.get("description"), 120),
        "distancia": numero(ont.get("distance_m")),
    }


def medida_wispro(o: dict) -> dict:
    return {
        "fuente": "wispro",
        "sn": sn_canonico(o.get("serial_number")),
        "interfaz": interfaz_pon(o.get("ont_interface")),
        "rx": numero(o.get("rx_power")),
        "tx": numero(o.get("tx_power")),
        "temperatura": numero(o.get("temperature")),
        "rx_estado": texto_corto(o.get("status_rx_power"), 30),
        "cuando": now_iso(),
    }


def tendencia_panel(serie):
    t = serie.get("trend") if isinstance(serie, dict) else None
    if not isinstance(t, dict):
        return None
    muestras = t.get("samples") if isinstance(t.get("samples"), int) else None
    return {"muestras": muestras, "rx_min": numero(t.get("rx_min")), "rx_max": numero(t.get("rx_max")),
            "rx_prom": numero(t.get("rx_avg")), "db_semana": numero(t.get("rx_db_per_week")),
            "desde": texto_corto(t.get("first_at"), 40), "hasta": texto_corto(t.get("last_at"), 40)}


def eventos_panel(eventos, limite: int = 20) -> list:
    out = []
    for e in eventos if isinstance(eventos, list) else []:
        if not isinstance(e, dict):
            continue
        det = e.get("details") if isinstance(e.get("details"), dict) else {}
        out.append({"cuando": texto_corto(e.get("occurred_at"), 40), "tipo": texto_corto(e.get("event_type"), 40),
                    "causa": texto_corto(det.get("cause") or det.get("reason") or det.get("down_cause"), 60)})
    return out[:limite]


def momento(valor):
    """Un instante como lo da el panel ('2026-10-14T13:00:00Z', con o sin zona, o
    segundos desde 1970) en segundos desde 1970; None si no se entiende."""
    if isinstance(valor, bool) or valor in (None, ""):
        return None
    if isinstance(valor, (int, float)):
        v = float(valor)
        if v > 1e11:  # milisegundos
            v /= 1000
        return v if 1e9 < v < 4e9 else None
    try:
        d = datetime.fromisoformat(str(valor).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def iso_de(segundos) -> str:
    return datetime.fromtimestamp(segundos, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


TIEMPO_PUNTO = ("t", "ts", "time", "at", "bucket", "bucket_start", "start", "timestamp", "sampled_at")
RX_PUNTO = ("rx_avg", "rx", "rx_power_dbm", "rx_dbm", "rx_power", "rx_mean", "avg")


def puntos_panel(serie) -> list:
    """Los puntos de la serie de una ONT como [{t, rx, min, max}], del más viejo al
    más nuevo, para dibujarla. Se toman el instante y la potencia de los campos que
    traiga cada punto (objeto o par [instante, potencia]); lo que no se entiende se saltea."""
    puntos = serie.get("points") if isinstance(serie, dict) else serie
    out = []
    for p in puntos if isinstance(puntos, list) else []:
        if isinstance(p, dict):
            t = next((momento(p[k]) for k in TIEMPO_PUNTO if momento(p.get(k)) is not None), None)
            rx = next((numero(p[k]) for k in RX_PUNTO if numero(p.get(k)) is not None), None)
            bajo, alto = numero(p.get("rx_min")), numero(p.get("rx_max"))
        elif isinstance(p, (list, tuple)) and len(p) >= 2:
            t, rx, bajo, alto = momento(p[0]), numero(p[1]), None, None
        else:
            continue
        if t is None or rx is None or not -60 <= rx <= 20:
            continue
        out.append({"t": iso_de(t), "rx": round(rx, 2), "min": bajo, "max": alto})
    out.sort(key=lambda x: x["t"])
    return out[-1000:]


class DatosWispro:
    """Una lectura completa de Wispro (NAPs, contratos, clientes y OLTs), con índices."""

    def __init__(self, naps: list, contratos: list, clientes: list, olts: list):
        self.cuando = now_iso()
        self.naps = naps
        self.naps_por_id = {n.get("id"): n for n in naps}
        self.contratos = contratos
        self.por_nap, self.por_id, self.por_sn, self.por_numero, self.por_cliente = {}, {}, {}, {}, {}
        self.clientes = {c.get("id"): c for c in clientes}
        for c in contratos:
            self.por_nap.setdefault(c.get("nap_id"), []).append(c)
            self.por_id[c.get("id")] = c
            sn = sn_canonico(c.get("ont_serial_number"))
            if sn:
                self.por_sn.setdefault(sn, []).append(c)
            if c.get("public_id") is not None:
                self.por_numero.setdefault(str(c["public_id"]), []).append(c)
            numero_cliente = (self.clientes.get(c.get("client_id")) or {}).get("public_id")
            if numero_cliente is not None:
                self.por_cliente.setdefault(str(numero_cliente), []).append(c)
        self.olts = {o.get("id"): o for o in olts}

    def nap(self, n: dict, distancia=None, por=None) -> dict:
        olt = self.olts.get(n.get("olt_id")) or {}
        fbp = n.get("fbp")
        return {
            "id": n.get("id"),
            "nombre": texto_corto(n.get("name"), 80) or "",
            "capacidad": n.get("capacity") if isinstance(n.get("capacity"), int) else None,
            "contratos": len(self.por_nap.get(n.get("id"), [])),
            "fbp": interfaz_pon(fbp) or texto_corto(fbp, 20),
            "olt": texto_corto(olt.get("name"), 80),
            "ubicacion": ubicacion(n.get("latitude"), n.get("longitude")),
            "distancia_m": round(distancia) if distancia is not None else None,
            "por": por,
        }

    def contrato(self, c: dict) -> dict:
        cli = self.clientes.get(c.get("client_id")) or {}
        calle = " ".join(str(x).strip() for x in (c.get("address_street"), c.get("address_number")) if x not in (None, ""))
        if not calle:
            calle = " ".join(str(x).strip() for x in (cli.get("street"), cli.get("number")) if x not in (None, ""))
        return {
            "id": c.get("id"),
            "numero": c.get("public_id") if isinstance(c.get("public_id"), int) else None,
            "estado": texto_corto(c.get("state"), 20),
            "cliente": texto_corto(cli.get("name"), 120) or "",
            "cliente_numero": cli.get("public_id") if isinstance(cli.get("public_id"), int) else None,
            "direccion": texto_corto(calle or cli.get("address"), 200),
            "ubicacion": ubicacion(c.get("latitude"), c.get("longitude")) or ubicacion(cli.get("latitude"), cli.get("longitude")),
            "sn": sn_canonico(c.get("ont_serial_number")),
            "interfaz": interfaz_pon(c.get("interface_gpon")),
            "nap": c.get("nap_id"),
            "puerto": puerto_nap(c),
        }


# ------------------------------------------------- la app de los técnicos
# Las órdenes y los reclamos de Wispro, solo para mirar. La orden de un alta apunta a un prospecto
# (/sale_desk/prospects) y su nombre y teléfono están en el interesado (/sale_desk/leads, por lead_id).
# Lo que falte o venga distinto queda en None y no voltea la lista.

VIVE_AGENDA = 60  # s
MAX_FICHAS = 30
ORDEN_ABIERTA = ("pending", "to_reschedule")
# Al terminar la última orden de un reclamo, Wispro lo pasa a «finalizado»: falta cerrarlo.
RECLAMO_TERMINADO = ("closed",)


def texto_plano(valor, limite: int = 2000):
    """Un texto de Wispro sin etiquetas HTML (las descripciones pueden traerlas)."""
    t = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", str(valor or ""))
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", t)
    t = html.unescape(re.sub(r"<[^<>]*>", "", t)).replace("\xa0", " ")
    t = "\n".join(re.sub(r"[ \t]+", " ", linea).strip() for linea in t.splitlines())
    return texto_corto(re.sub(r"\n{3,}", "\n\n", t), limite)


def telefono_de(cli: dict):
    """El celular del cliente o, si no tiene, el fijo."""
    for campo in ("phone_mobile", "phone"):
        t = texto_corto(cli.get(campo), 60)
        if t and len(re.sub(r"\D", "", t)) >= 6:
            return t
    return None


class DatosAgenda:
    """Una lectura de empleados, órdenes abiertas y reclamos. Lo que no se pudo leer queda vacío
    y anotado en avisos; si no se pudo leer nada, se lanza la falla."""

    def __init__(self, w):
        self.cuando = now_iso()
        self.avisos = []
        pedidos = {"los empleados": [_HILOS_WISPRO.submit(w.todo, "/employees")],
                   "las órdenes": [_HILOS_WISPRO.submit(w.todo, "/order/orders", status_eq=e) for e in ORDEN_ABIERTA],
                   "los reclamos": [_HILOS_WISPRO.submit(w.todo, "/help_desk/issues")],
                   "los prospectos": [_HILOS_WISPRO.submit(w.todo, "/sale_desk/prospects")],
                   "los interesados": [_HILOS_WISPRO.submit(w.todo, "/sale_desk/leads")],
                   "las categorías": [_HILOS_WISPRO.submit(w.todo, "/help_desk/categories")]}
        leido, falla = {}, None
        for nombre, tareas in pedidos.items():
            try:
                leido[nombre] = [x for t in tareas for x in t.result()]
            except IntegracionError as err:
                falla = err
                self.avisos.append(f"Wispro, {nombre}: {err}.")
        if not leido:
            raise falla
        self.empleados = [e for e in leido.get("los empleados", []) if e.get("id")]
        self.sin_ordenes, self.sin_reclamos = "las órdenes" not in leido, "los reclamos" not in leido
        # (si Wispro ignorara el filtro, vendrían todas y repetidas)
        ordenes = {o.get("id"): o for o in leido.get("las órdenes", []) if o.get("state") in ORDEN_ABIERTA}
        self.ordenes = list(ordenes.values())
        self.reclamos = leido.get("los reclamos", [])
        self.prospectos = {p["id"]: p for p in leido.get("los prospectos", []) if p.get("id")}
        self.categorias = {c["id"]: c.get("name") for c in leido.get("las categorías", []) if c.get("id")}
        self.interesados = {x["id"]: x for x in leido.get("los interesados", []) if x.get("id")}


def reclamo_abierto(r: dict) -> bool:
    # Uno reabierto vuelve a pendiente y conserva la fecha en que se había cerrado: manda el estado.
    return r["state"] not in RECLAMO_TERMINADO if r.get("state") else not r.get("closed_at")


class FichasTecnicos:
    """La ficha de un cliente como la usa un técnico en la calle: a quién llamar, adónde ir, en qué
    caja está y cómo llega su señal. No lleva claves, documentos ni correos."""

    def __init__(self, dw, dp):
        self.dw, self.dp = dw, dp
        self.umbrales = umbrales_de(dp.umbrales) if dp is not None else None
        self.de_cliente = {}
        for c in dw.contratos if dw is not None else []:
            self.de_cliente.setdefault(c.get("client_id"), []).append(c)
        self.ont_de = {}
        for m in dp.onts if dp is not None and dw is not None else []:
            c = contrato_de_ont(dw, m)
            if c is not None:
                self.ont_de.setdefault(c.get("id"), m)

    def ont(self, contrato_id):
        m = self.ont_de.get(contrato_id)
        if m is None:
            return None
        nivel = nivel_ont(m, self.umbrales)
        return {"nivel": nivel, "rx": m["rx"], "interfaz": m["interfaz"], "cuando": m["cuando"],
                "motivo": tipo_causa(m["causa"]) if nivel == "caida" else None,
                "causa": texto_corto(m["causa"], 80) if nivel == "caida" else None, "ultima_caida": m["ultima_caida"]}

    def contrato(self, c: dict) -> dict:
        d = self.dw.contrato(c)
        cli = self.dw.clientes.get(c.get("client_id")) or {}
        return {"nombre": d["cliente"], "contrato": d["numero"], "estado": d["estado"], "direccion": d["direccion"],
                "telefono": telefono_de(cli), "ubicacion": d["ubicacion"],
                "nap": texto_corto((self.dw.naps_por_id.get(d["nap"]) or {}).get("name"), 80), "puerto": d["puerto"],
                "sn": d["sn"], "ont": self.ont(c.get("id")), "ip": texto_corto(c.get("ip"), 60),
                "alta": texto_corto(c.get("start_date"), 40), "referencia": texto_corto(c.get("address_additional_data"), 200)}

    def buscar(self, *ids):
        """La ficha de lo primero que se reconozca (un contrato o un cliente); None si nada."""
        if self.dw is None:
            return None
        for i in ids:
            if not i:
                continue
            if i in self.dw.por_id:
                return self.contrato(self.dw.por_id[i])
            cli = self.dw.clientes.get(i)
            if cli is not None:
                suyos = self.de_cliente.get(i, [])
                if len(suyos) == 1:
                    return self.contrato(suyos[0])
                calle = " ".join(str(x).strip() for x in (cli.get("street"), cli.get("number")) if x not in (None, ""))
                # Con varios contratos no se adivina de cuál se trata.
                return {"nombre": texto_corto(cli.get("name"), 120) or "", "contrato": None, "estado": None,
                        "direccion": texto_corto(calle or cli.get("address"), 200), "telefono": telefono_de(cli),
                        "ubicacion": ubicacion(cli.get("latitude"), cli.get("longitude")), "nap": None, "puerto": None,
                        "sn": None, "ont": None, "contratos": len(suyos)}
        return None


def contrato_de_prospecto(p: dict, interesado: dict, dw, anotado=None, desde=None):
    """(el contrato de un interesado o None, si Wispro los tiene vinculados). La mesa de ventas no se entera de un
    contrato hecho aparte: sin el vínculo, es el que cargó la app o el único hecho después a nombre de la misma persona.
    desde: cuándo se creó la orden (el prospecto no trae su fecha)."""
    if dw is None:
        return None, False
    if p.get("contract_id") in dw.por_id:
        return dw.por_id[p["contract_id"]], True
    if anotado in dw.por_id:
        return dw.por_id[anotado], False
    desde, documento = momento(desde), solo_digitos(interesado.get("national_identification_number"))
    nombre = palabras_de(interesado.get("name"))
    if desde is None or not (len(documento) >= 7 or len(nombre) >= 2):
        return None, False
    suyos = {i for i, cli in dw.clientes.items() if (len(documento) >= 7 and solo_digitos(cli.get("national_identification_number")) == documento)
             or (len(nombre) >= 2 and palabras_de(cli.get("name")) == nombre)}
    hechos = [c for c in dw.contratos if c.get("client_id") in suyos and (momento(c.get("created_at")) or 0) >= desde]
    return (hechos[0] if len(hechos) == 1 else None), False


def palabras_de(nombre) -> list:
    """Las palabras de un nombre en cualquier orden: «Suárez, Carla» y «Carla Suarez» son lo mismo."""
    return sorted(re.findall(r"[a-z0-9]+", normalizado(nombre or "")))


def ficha_prospecto(p: dict, interesado: dict) -> dict:
    """La ficha de quien todavía no tiene contrato: la orden de un alta apunta al prospecto."""
    g = p.get("gps_point") if isinstance(p.get("gps_point"), dict) else {}
    calle = " ".join(str(x).strip() for x in (g.get("street"), g.get("number")) if x not in (None, ""))
    lugar = ", ".join(x for x in (calle, str(g.get("city") or "").strip()) if x)
    return {"prospecto": True, "nombre": texto_corto(interesado.get("name"), 120), "contrato": None, "estado": None, "direccion": texto_corto(lugar, 200),
            "telefono": telefono_de(interesado), "ubicacion": ubicacion(g.get("latitude"), g.get("longitude")), "nap": None, "puerto": None,
            "sn": None, "ont": None}


def agenda_json(da: DatosAgenda, fichas: FichasTecnicos, anotados: dict) -> dict:
    """anotados: {prospecto: el contrato que le cargó la app}."""
    def cliente(o, r, p):
        ficha = fichas.buscar(o.get("orderable_id"), o.get("ticketable_id"), r.get("contract_id"), r.get("client_id"))
        if ficha is not None or not p:
            return ficha
        interesado = da.interesados.get(p.get("lead_id")) or {}
        c, vinculado = contrato_de_prospecto(p, interesado, fichas.dw, anotados.get(p["id"]), o.get("created_at"))
        return {**fichas.contrato(c), "vinculado": vinculado} if c else ficha_prospecto(p, interesado)

    nombres = {e["id"]: texto_corto(e.get("name"), 80) or "Sin nombre" for e in da.empleados}
    por_id = {r.get("id"): r for r in da.reclamos}
    ordenes = []
    for o in da.ordenes:
        r = por_id.get(o.get("ticketable_id")) or por_id.get(o.get("orderable_id")) or {}
        p = da.prospectos.get(o.get("orderable_id"))
        ordenes.append({
            "id": o.get("id"), "numero": o.get("sequential_id"), "tipo": texto_corto(o.get("kind"), 30),
            "estado": o.get("state"), "inicio": texto_corto(o.get("start_at"), 40), "fin": texto_corto(o.get("end_at"), 40),
            "tecnico_id": o.get("employee_id"), "tecnico": nombres.get(o.get("employee_id")),
            "creado": texto_corto(o.get("created_at"), 40),
            "descripcion": texto_plano(o.get("description")), "reclamo": r.get("public_id"),
            "cliente": cliente(o, r, p)})
    ordenes.sort(key=lambda o: (momento(o["inicio"]) is None, momento(o["inicio"]) or 0, str(o["numero"])))
    reclamos = [{
        "id": r.get("id"), "numero": r.get("public_id"), "titulo": texto_plano(r.get("title"), 200),
        "descripcion": texto_plano(r.get("description")), "estado": texto_corto(r.get("state"), 30),
        "categoria": texto_corto(da.categorias.get(r.get("category_id")), 80), "prioridad": texto_corto(r.get("priority"), 30),
        "vence": texto_corto(r.get("expires_at"), 40),
        "creado": texto_corto(r.get("created_at"), 40), "tecnico_id": r.get("assignable_id"),
        "tecnico": nombres.get(r.get("assignable_id")), "cliente": fichas.buscar(r.get("contract_id"), r.get("client_id"))}
        for r in da.reclamos if reclamo_abierto(r)]
    reclamos.sort(key=lambda r: -(momento(r["creado"]) or 0))
    empleados = sorted(({"id": i, "nombre": n} for i, n in nombres.items()), key=lambda e: normalizado(e["nombre"]))
    return {"leido": da.cuando, "empleados": empleados, "ordenes": ordenes, "reclamos": reclamos}


# Las imágenes de una orden: Wispro no las recibe, así que quedan en data/fotos/RED/ORDEN/ y la nota
# de Wispro lleva el enlace. El nombre dice cuándo y quién: 1798459200000-1a2b3c4d-franco.jpg

MAX_FOTO = 1_000_000  # bytes (nginx corta en 1 MB); la app las achica antes de mandarlas
MAX_FOTOS = 20
MAX_NOTA = 3000
FOTO_ID = re.compile(r"(\d{13})-[0-9a-f]{8}-([a-z0-9_.-]{1,64})")


class Fotos:
    def __init__(self, carpeta: str):
        self.carpeta = carpeta

    def _de(self, red_id: int, orden: str) -> str:
        if not UUID.fullmatch(orden):  # va en una ruta de archivo
            raise ApiError(HTTPStatus.BAD_REQUEST, "Orden inválida.")
        return os.path.join(self.carpeta, str(int(red_id)), orden.lower())

    def _archivo(self, red_id: int, orden: str, foto: str) -> str:
        if not FOTO_ID.fullmatch(foto):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Imagen inválida.")
        return os.path.join(self._de(red_id, orden), foto + ".jpg")

    def lista(self, red_id: int, orden: str) -> list:
        try:
            nombres = sorted(os.listdir(self._de(red_id, orden)))
        except FileNotFoundError:
            return []
        hay = [FOTO_ID.fullmatch(n[:-4]) for n in nombres if n.endswith(".jpg")]
        return [{"id": m.group(0), "cuando": iso_de(int(m.group(1)) / 1000), "usuario": m.group(2)} for m in hay if m]

    def guardar(self, red_id: int, orden: str, contenido: bytes, usuario: str) -> dict:
        if not (contenido.startswith(b"\xff\xd8\xff") and len(contenido) > 100):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Eso no es una imagen JPEG.")
        if len(self.lista(red_id, orden)) >= MAX_FOTOS:
            raise ApiError(HTTPStatus.CONFLICT, f"La orden ya tiene {MAX_FOTOS} imágenes.")
        quien = re.sub(r"[^a-z0-9_.-]", "_", normalizado(usuario))[:64] or "_"
        foto = f"{int(time.time() * 1000):013d}-{os.urandom(4).hex()}-{quien}"
        destino = self._archivo(red_id, orden, foto)
        os.makedirs(os.path.dirname(destino), mode=0o700, exist_ok=True)
        with open(destino + ".parte", "wb") as fh:
            fh.write(contenido)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(destino + ".parte", destino)
        return next(f for f in self.lista(red_id, orden) if f["id"] == foto)

    def leer(self, red_id: int, orden: str, foto: str) -> bytes:
        try:
            with open(self._archivo(red_id, orden, foto), "rb") as fh:
                return fh.read()
        except FileNotFoundError:
            raise ApiError(HTTPStatus.NOT_FOUND, "Esa imagen no está.") from None

    def borrar(self, red_id: int, orden: str, foto: str):
        try:
            os.remove(self._archivo(red_id, orden, foto))
        except FileNotFoundError:
            pass


# El alta desde la app: autorizar la ONT, esperar la MAC de su WAN (Wispro la trae sola de la OLT, en
# unos dos minutos) y aplicar los cambios en el MikroTik, que recién ahí reserva la IP del contrato.
# La API de Wispro no dice si la ONT ya tomó la IP. Mientras se prueba, solo para quien administra.

ALTAS_SOLO_ADMINISTRA = True
ALTA_CADA = 4  # s entre lecturas
ALTA_ESPERA_MAC = 300
ALTA_ESPERA_APLICAR = 240
ALTA_SIN_CAMBIO = 20  # si el estado del MikroTik no llegó a cambiar en este tiempo, ya había terminado
ALTA_OLT_ESPERA, ALTA_OLT_TOTAL = 90, 120  # s: autorizar una ONT tarda lo que tarde la OLT
ALTA_VISIBLE = 7 * 86400  # s que un alta sin terminar queda en la lista
# (la interfaz del MikroTik no: 5 de las 23 altas reales de diciembre no la tienen)
ALTA_FALTAN = (("ip", "la dirección IP"), ("server_configuration_id", "el servidor"), ("olt_id", "la OLT"), ("plan_id", "el plan"),
               ("dhcp_enabled", "habilitar DHCP"), ("olt_wan_provisioning", "habilitar el aprovisionamiento de la WAN"))


# Cargar el cliente y el contrato de un interesado: lo que no elige el técnico (servidor, OLT, VLAN, opciones)
# va como en las últimas altas. Si alguna se cargó distinta no manda: vale lo de la mayoría.
CONTRATO_COMO_LOS_OTROS = ("server_configuration_id", "mikrotik_interface_id", "olt_id", "navigation_vlan", "netmask", "dhcp_enabled", "olt_enabled",
                           "olt_wan_provisioning", "olt_traffic_control_enabled", "server_traffic_control_enabled", "automatic_catv_control_enabled")
CONTRATO_MUESTRA = 20  # cuántas altas se miran
PLAN_EN_USO = 5  # contratos que tiene que tener un plan para ofrecerse
CONTRATO_PIDE = (("nombre", "el nombre", 120), ("calle", "la calle", 120), ("numero", "el número de la casa", 20), ("ciudad", "la ciudad", 80))


# Los datos de facturación de un cliente: las opciones son las que ya usan los clientes de Wispro.
CONTRATO_FACTURA = (("persona", "kind_person", "el tipo de persona"), ("iva", "vat_condition", "la condición de IVA"))
CONTRATO_LEJOS = 60_000  # m: más lejos que esto de las otras altas, la ubicación está mal


def modelo_contrato(contratos: list) -> dict:
    """Lo que comparten las últimas altas: {campos fijos, address_state, address_country, address_city, red_ip ('10.46.0.')}."""
    ultimas = sorted((c for c in contratos if c.get("dhcp_enabled") and c.get("ont_id") and isinstance(c.get("public_id"), int)),
                     key=lambda c: -c["public_id"])[:CONTRATO_MUESTRA]

    def comun(valores):
        hay = Counter(v for v in valores if v not in (None, ""))
        return hay.most_common(1)[0][0] if hay else None

    m = {k: comun(c.get(k) for c in ultimas) for k in (*CONTRATO_COMO_LOS_OTROS, "address_state", "address_country", "address_city")}
    m["red_ip"] = comun(x[1] for c in ultimas for x in [re.match(r"(\d+\.\d+\.\d+\.)\d+", str(c.get("ip") or ""))] if x)
    return m


def solo_digitos(valor) -> str:
    return re.sub(r"\D", "", str(valor or ""))


def mac_canonica(valor):
    """'48:27:C5:D3:6F:E8' de cualquier forma de escribirla; None si no es la de un equipo."""
    t = re.sub(r"[\s:.-]", "", str(valor or "")).upper()
    if not re.fullmatch(r"[0-9A-F]{12}", t) or int(t[:2], 16) & 1 or not int(t, 16):
        return None
    return ":".join(t[i:i + 2] for i in range(0, 12, 2))


def wan_de_la_ont(eq: dict, c: dict):
    """(MAC, IP) de la WAN que Wispro creó en la ONT de un contrato, según la OLT; (None, None) si en ese lugar hay otra ONT.
    Medido el 29/12/2026: con esa MAC en el contrato, la ONT toma la IP del contrato. Una ONT con una WAN de antes
    puede tener otra MAC, que es la que figura en algunos contratos cargados a mano."""
    lugar, n = (interfaz_pon(c.get("interface_gpon")) or "").split("/"), str(c.get("ont_number") or "")
    sn = sn_canonico(c.get("ont_serial_number"))
    if len(lugar) != 3 or not n.isdigit() or not sn:
        return None, None
    marco, placa, puerto = (int(x) for x in lugar)
    ont = f"{0xFA000000 + (marco << 19) + (placa << 13) + (puerto << 8)}.{int(n)}"
    with Snmp(eq["host"], eq["snmp"]["puerto"], eq["snmp"]["community"], plazo=10) as s:
        serie, mac, ip = s._pedir(0xA0, [f"{HW_ONT_CONFIG}.3.{ont}", f"{HW_ONT_IP}.4.{ont}.0", f"{HW_ONT_IP}.2.{ont}.0"])
    if serie[1] != 0x04 or sn_canonico(serie[2].hex()) != sn:
        return None, None
    return mac_canonica(mac[2].hex()) if mac[1] == 0x04 else None, snmp_valor(ip[1], ip[2]) if ip[1] == 0x40 else None


ALTA_VIEJA = 15 * 86400  # s: un contrato sin ONT hecho hace más (los de la migración, los de prueba) va aparte


def faltan_alta(c: dict) -> list:
    return ([] if c.get("state") == "enabled" else ["habilitar el contrato"]) + [n for campo, n in ALTA_FALTAN if not c.get(campo)]


# El WiFi, por el ACS (WisproBox = IXC ACS): su API pide un permiso con el ID y la clave del cliente API
# (data/acs.json: {red, url, huella, id, clave, perfil?}; perfil: el TR-069 de la OLT que apunta al ACS) y acepta los cambios al instante, pero los aplica cuando la ONT contesta.

WIFI_CADA = 4  # s entre lecturas
WIFI_ESPERA = 90
ESPERA_CADA, ESPERA_CADA_DESPUES = 60, 600  # s entre búsquedas de una ONT que no está en el ACS: la primera hora y después
ESPERA_VENCE = 7 * 86400
ESPERA_INTENTOS = 3  # veces que se manda si el ACS no lo toma
ESPERA_REGLAS = "Clave de 8 a 63 letras y números, con una mayúscula, una minúscula y un número. Sin espacios, signos, acentos ni eñes."
ACS_PAUSA = 900  # s sin volver a pedir el permiso si no lo dio: bloquea al cliente que insiste


class Acs:
    def __init__(self, cfg: dict):
        self.cfg, self.url = cfg, urlsplit(cfg["url"].rstrip("/"))
        self._candado = threading.Lock()
        self._permiso, self._vence, self._rechazo = None, 0.0, None

    def _pedir(self, metodo: str, ruta: str, cuerpo=None, permiso=None):
        """(estado, datos). El certificado del ACS no está a su nombre: se comprueba que sea el mismo de
        cuando se cargó la clave, y antes de mandar nada."""
        sitio, puerto = self.url.hostname, self.url.port
        if self.url.scheme == "https":
            ctx = ssl.create_default_context()
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
            con = http.client.HTTPSConnection(sitio, puerto, timeout=20, context=ctx)
        else:
            con = http.client.HTTPConnection(sitio, puerto, timeout=20)
        try:
            con.connect()
            if self.url.scheme == "https":
                huella = hashlib.sha256(con.sock.getpeercert(True)).hexdigest()
                if not hmac.compare_digest(huella, str(self.cfg.get("huella") or "")):
                    raise IntegracionError("cambió de certificado: hay que volver a cargar su clave en el servidor")
            cab = {"Accept": "application/json", "User-Agent": "traza-ftth"}
            if cuerpo is not None:
                cab["Content-Type"] = "application/json"
            if permiso:
                cab["Authorization"] = f"Bearer {permiso}"
            con.request(metodo, self.url.path + ruta, json.dumps(cuerpo).encode() if cuerpo is not None else None, cab)
            res = con.getresponse()
            texto = res.read(8 * 1024 * 1024)
        except (OSError, http.client.HTTPException) as err:
            raise IntegracionError(motivo_de(err)) from None
        finally:
            con.close()
        try:
            return res.status, json.loads(texto) if texto.strip() else {}
        except ValueError:
            return res.status, None

    def _dar_permiso(self, viejo=None) -> str:
        with self._candado:
            ahora = time.monotonic()
            if self._permiso and self._permiso != viejo and ahora < self._vence:
                return self._permiso
            if self._rechazo is not None and ahora - self._rechazo < ACS_PAUSA:
                raise IntegracionError("no aceptó la clave de traza", 401)
            estado, d = self._pedir("POST", "/api/v2/token/oauth", {"client_id": self.cfg["id"], "client_secret": self.cfg["clave"]})
            if estado != 200 or not isinstance(d, dict) or not isinstance(d.get("access_token"), str):
                if estado in (400, 401, 403):
                    self._rechazo = ahora
                    raise IntegracionError("no aceptó la clave de traza", 401)
                raise IntegracionError(f"respondió {estado} al pedir el permiso", estado)
            vale = d["expires_in"] if isinstance(d.get("expires_in"), (int, float)) else 600
            self._permiso, self._vence, self._rechazo = d["access_token"], ahora + max(30, vale - 300), None
            return self._permiso

    def pedir(self, metodo: str, ruta: str, cuerpo=None):
        permiso = self._dar_permiso()
        estado, d = self._pedir(metodo, ruta, cuerpo, permiso)
        if estado == 401:  # venció: no llegó a hacer nada
            estado, d = self._pedir(metodo, ruta, cuerpo, self._dar_permiso(permiso))
        if estado not in (200, 201, 202, 204):
            detalle = "; ".join(str(e) for e in d["errors"]) if isinstance(d, dict) and isinstance(d.get("errors"), list) else \
                d.get("message") if isinstance(d, dict) else None
            detalle = "traza no tiene ese permiso en el ACS" if estado == 403 else texto_corto(detalle, 160)
            raise IntegracionError(f"respondió {estado}" + (f": {detalle}" if detalle else ""), estado)
        return d

    def equipo(self, sn):
        """Esa ONT en el ACS (escribe la serie en hexadecimal, no como Wispro); None si no está."""
        buscada = sn_canonico(sn)

        def equipos(x):
            if isinstance(x, list):
                return [e for e in x if isinstance(e, dict) and e.get("serialNumber")]
            return next((r for v in x.values() if (r := equipos(v))), []) if isinstance(x, dict) else []

        if not buscada:
            return None
        entera = buscada[:4].encode("ascii").hex().upper() + buscada[4:] if len(buscada) == 12 else buscada
        for texto in dict.fromkeys((entera, buscada[-8:])):
            d = self.pedir("GET", "/api/v2/devices/views/natural?" + urlencode({
                "pagination[pageSize]": 50, "pagination[currentPage]": 1, "search[column]": "serialNumber", "search[search]": texto}))
            hay = next((e for e in equipos(d) if sn_canonico(e["serialNumber"]) == buscada), None)
            if hay:
                return hay
        return None

    def wifi(self, serie: str) -> dict:
        """{redes: [{id, banda, ssid, clave, activa, principal}], una_sola}: una_sola, si la ONT junta las dos bandas."""
        d = self.pedir("GET", f"/api/v2/devices/{quote(serie, safe='')}/wifi")
        if not isinstance(d, dict):
            raise IntegracionError("respondió algo inesperado")
        def id_de(r):  # varios modelos vienen sin id: es la ruta escrita en base64 («1,5» = LANDevice.1, WLANConfiguration.5)
            m = re.fullmatch(r"InternetGatewayDevice\.LANDevice\.(\d+)\.WLANConfiguration\.(\d+)\.?", str(r.get("path") or ""))
            return r.get("id") or (base64.b64encode(f"{m[1]},{m[2]}".encode()).decode() if m else None)

        redes = []
        for clave, banda in (("2.4", "2.4"), ("5.8", "5")):
            suyas = [{**r, "id": id_de(r)} for r in d.get(clave) or [] if isinstance(r, dict) and id_de(r) and not r.get("isMesh")]
            suyas.sort(key=lambda r: [int(n) for n in re.findall(r"\d+", str(r.get("path") or ""))])
            principal = next((r for r in suyas if r.get("enable") is not False), None)
            redes += [{"id": str(r["id"]), "banda": banda, "ssid": str(r.get("ssid") or ""), "clave": r.get("password") or None, "reglas": r.get("passwordRules"),
                       "activa": r.get("enable") is not False, "principal": r is principal} for r in suyas]
        juntas = d.get("bandSteering")
        return {"redes": redes, "reglas_nombre": d.get("ssidRules"), "una_sola": isinstance(juntas, dict) and juntas.get("enabled") is True}

    def cambiar_wifi(self, serie: str, red: str, ssid: str, clave: str):
        self.pedir("PATCH", f"/api/v2/devices/{quote(serie, safe='')}/wifi/{quote(red, safe='')}", {"ssid": ssid, "password": clave})


_PIDE_CLAVE = (("requireNumbers", "un número", r"[0-9]"), ("requireUppercase", "una mayúscula", r"[A-Z]"),
               ("requireLowercase", "una minúscula", r"[a-z]"), ("requireSpecialChars", "un signo", r"[^0-9A-Za-z]"))


def reglas_wifi(reglas) -> dict:
    """Lo que acepta la ONT, según el ACS (cada modelo pide lo suyo): {minimo, maximo, pide, prohibidos, espacios}."""
    r = reglas if isinstance(reglas, dict) else {}
    largo = [v if isinstance(v, int) and v > 0 else None for v in (r.get("minLength"), r.get("maxLength"))]
    mal = r.get("forbiddenChars")
    return {"minimo": largo[0], "maximo": largo[1], "pide": [(n, exp) for k, n, exp in _PIDE_CLAVE if r.get(k) is True],
            "prohibidos": [c for c in mal if isinstance(c, str) and c] if isinstance(mal, list) else [], "espacios": r.get("allowWhiteSpace") is not False}


def unir_y(partes: list) -> str:
    return " y ".join(filter(None, [", ".join(partes[:-1]), *partes[-1:]]))


def reglas_en_palabras(reglas) -> str:
    r = reglas_wifi(reglas)
    t = f"De {max(8, r['minimo'] or 8)} a {min(63, r['maximo'] or 63)} caracteres" + (f", con {unir_y([n for n, _ in r['pide']])}" if r["pide"] else "") + "."
    return t + (f" No acepta: {' '.join(r['prohibidos'])}" if r["prohibidos"] else "")


def cumplir_reglas(que: str, texto: str, reglas):
    """400 si la ONT no aceptaría ese nombre o esa clave. Nunca repite la clave en el mensaje."""
    r = reglas_wifi(reglas)
    if (r["minimo"] and len(texto) < r["minimo"]) or (r["maximo"] and len(texto) > r["maximo"]):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"Esta ONT pide {que} de {r['minimo'] or 1} a {r['maximo'] or 63} caracteres.")
    faltan = [n for n, exp in r["pide"] if not re.search(exp, texto)]
    if faltan:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"Esta ONT pide {que} con {unir_y(faltan)}.")
    if not r["espacios"] and re.search(r"\s", texto):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"Esta ONT no acepta {que} con espacios.")
    malos = [c for c in r["prohibidos"] if c in texto]
    if malos:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"Esta ONT no acepta {que} con: {' '.join(malos)}")


def nombre_wifi(valor) -> str:
    t = valor.strip() if isinstance(valor, str) else ""
    if not t or len(t.encode("utf-8")) > 32 or not t.isprintable():
        raise ApiError(HTTPStatus.BAD_REQUEST, "El nombre del WiFi lleva de 1 a 32 letras (las que tienen acento ocupan dos).")
    return t


def sirve_en_espera(nombres, clave: str):
    """Todavía no se sabe qué acepta esa ONT: se pide lo que aceptan todas, para no enterarse cuando el técnico ya se fue."""
    if not all(re.fullmatch(r"[A-Za-z0-9 ._-]+", n) for n in nombres):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Para dejarlo cargado, el nombre lleva solo letras, números, espacios, puntos y guiones, sin acentos ni eñes.")
    if not re.fullmatch(r"(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])[A-Za-z0-9]{8,63}", clave):
        raise ApiError(HTTPStatus.BAD_REQUEST, ESPERA_REGLAS)


def buscar_fichas(dw, fichas: FichasTecnicos, texto: str) -> dict:
    """Los contratos que tienen todas las palabras, en cualquier orden y sin tildes."""
    partes = [p for p in re.split(r"[^a-z0-9]+", normalizado(texto)) if p]
    hallados = []
    for c in dw.contratos:
        d = dw.contrato(c)
        donde = normalizado(" ".join(str(x) for x in (
            d["cliente"], d["numero"], d["direccion"], d["sn"], (dw.naps_por_id.get(d["nap"]) or {}).get("name")) if x))
        if all(p in donde for p in partes):
            exacto = str(d["numero"]) == texto.strip().lstrip("#")
            hallados.append((not exacto, normalizado(d["cliente"]), d["numero"] or 0, c))
    hallados.sort(key=lambda h: h[:3])
    return {"clientes": [fichas.contrato(h[3]) for h in hallados[:MAX_FICHAS]], "mas": len(hallados) > MAX_FICHAS}


class DatosPanel:
    """Una lectura de las ONTs de las OLT de una red (las del panel y las que se
    leen directo), con índices por número de serie y por el número de contrato
    de su descripción. fuentes: de dónde salió cada OLT, con sus placas (para
    dibujar el chasis); avisos: lo que no se pudo leer de alguna."""

    def __init__(self, olts: list, onts_por_olt: dict, umbrales, fuentes=None, directas=(), avisos=()):
        self.cuando = now_iso()
        nombres = {o.get("id"): o.get("name") for o in olts}
        self.olts = [texto_corto(nombres.get(i), 80) or f"OLT {i}" for i in onts_por_olt]
        self.olts += [nombre for nombre, _ in directas]
        self.umbrales = umbrales
        self.fuentes = list(fuentes or [])
        self.avisos = list(avisos)
        por_sn, self.por_numero = {}, {}
        leidas, sin_sn = [], []
        medidas = [medida_panel(ont, nombres.get(olt_id)) for olt_id, onts in onts_por_olt.items() for ont in onts]
        medidas += [m for _, suyas in directas for m in suyas]
        for m in medidas:
            if m["sn"]:
                por_sn.setdefault(m["sn"], []).append(m)
            else:
                sin_sn.append(m)
            n = numero_de_descripcion(m["descripcion"])
            if n is not None:
                self.por_numero.setdefault(n, []).append(m)
            if m["cuando"]:
                leidas.append(m["cuando"])
        # Un número de serie repetido (un registro viejo que quedó al mover la ONT de
        # puerto): vale el que está en línea o, si no, el visto último.
        self.por_sn = {sn: max(lista, key=lambda m: (m["estado"] == "online", m["cuando"] or ""))
                       for sn, lista in por_sn.items()}
        self.leido = max(leidas) if leidas else None
        self.total = len(medidas)
        # Todas las ONT de la red, una vez cada una (para el tablero de la OLT).
        self.onts = list(self.por_sn.values()) + sin_sn
        self.por_id = {m["panel_id"]: m for m in self.onts if m["panel_id"] is not None}

    def ont(self, sn=None, numero_contrato=None, sns_ajenos=()):
        """La ONT de un contrato: por su número de serie o, si el contrato no lo
        tiene, por el número de contrato con que empieza la descripción (salvo
        que la serie de esa ONT sea la de otro contrato)."""
        if sn:
            m = self.por_sn.get(sn)
            return (m, "sn") if m else (None, None)
        lista = [m for m in self.por_numero.get(numero_contrato, []) if not (m["sn"] and m["sn"] in sns_ajenos)]
        return (lista[0], "numero") if len(lista) == 1 else (None, None)


def lista_uuid(texto) -> list:
    """Contratos de Wispro anotados en datos como texto ("uuid,uuid")."""
    return [u.lower() for u in UUID.findall(str(texto or ""))]


def datos_de(row) -> dict:
    """Los datos de un elemento leído de la base (un objeto, aunque estén mal)."""
    try:
        d = json.loads(row["datos"] or "{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


class ClientesTraza:
    """Los clientes de una red de traza, con índices para encontrar el de cada contrato."""

    CELDA = 0.003  # grados, para buscar por cercanía

    def __init__(self, rows):
        self.por_uuid, self.por_sn, self.por_contrato, self.por_abonado = {}, {}, {}, {}
        self.todos, self.grilla = [], {}
        for r in rows:
            d = datos_de(r)
            # "no": contratos que alguien dijo que no son de este cliente.
            ref = {"id": r["id"], "nombre": r["nombre"], "lonlat": [r["lon"], r["lat"]], "palabras": palabras(r["nombre"]),
                   "no": set(lista_uuid(d.get("wispro_no")))}
            u = d.get("wispro_contrato")
            if isinstance(u, str) and UUID.fullmatch(u):
                self.por_uuid.setdefault(u.lower(), []).append(ref)
            for sn in set(sns_en_texto(d.get("ont"))):
                self.por_sn.setdefault(sn, []).append(ref)
            for campo, indice in (("contrato", self.por_contrato), ("abonado", self.por_abonado)):
                v = str(d.get(campo) or "").strip().lstrip("#").strip()
                if v:
                    indice.setdefault(v, []).append(ref)
            self.todos.append(ref)
            self.grilla.setdefault(self._celda(r["lon"], r["lat"]), []).append(ref)

    def _celda(self, lon, lat):
        return (math.floor(lat / self.CELDA), math.floor(lon / self.CELDA))

    def cerca(self, lonlat, radio: float) -> list:
        lon, lat = lonlat
        nlat = math.ceil(radio / (111000 * self.CELDA))
        nlon = math.ceil(radio / (111000 * max(0.1, math.cos(math.radians(lat))) * self.CELDA))
        fila, col = self._celda(lon, lat)
        out = []
        for i in range(fila - nlat, fila + nlat + 1):
            for j in range(col - nlon, col + nlon + 1):
                out.extend(r for r in self.grilla.get((i, j), []) if haversine_m(r["lonlat"], lonlat) <= radio)
        return out


class Cruce:
    """Qué cliente de traza corresponde a cada contrato de Wispro, en toda la red.
    Los criterios van en orden: vinculado a mano, la ONT, el número de contrato,
    el de abonado (si ese cliente de Wispro tiene un solo contrato) y el nombre
    cerca. Un criterio asigna solo si de los dos lados hay una única coincidencia.
    Varios clientes de traza con el mismo vínculo, ONT o contrato (aunque se los
    haya encontrado por criterios distintos) quedan como repetidos; los que
    coinciden en algo sin poder asignarse (un número lejos, un nombre que tienen
    dos), como dudosos: hay que confirmarlos, y mientras tanto ese contrato no se
    agrega al mapa. Un cliente nunca se cruza con un contrato del que alguien dijo
    "no es este" (wispro_no). La vista de la caja, la del cliente, agregar al mapa
    y el comando probar usan este mismo cruce."""

    FUERTES = ("vinculado", "ont", "contrato")
    CRITERIOS = ("vinculado", "ont", "contrato", "abonado", "nombre")

    def __init__(self, dw: DatosWispro, rows):
        self.dw = dw
        self.traza = ClientesTraza(rows)
        self.items = {c.get("id"): dw.contrato(c) for c in dw.contratos if c.get("id")}
        self.lugar_nap = {n.get("id"): ubicacion(n.get("latitude"), n.get("longitude")) for n in dw.naps}
        self.de_contrato = {}  # id de contrato -> {"id", "nombre", "por"} | {"repetidos": […], "por"} | {"dudosos": […]}
        self.de_cliente = {}  # id de cliente de traza -> (id de contrato, por)
        self.dudas_de_cliente = {}  # id de cliente de traza -> [ids de contrato]
        usados = set()
        for criterio in self.CRITERIOS:
            candidatos = {}
            for cid, item in self.items.items():
                if cid in self.de_contrato:
                    continue
                refs = list({r["id"]: r for r in self._candidatos(criterio, item) if r["id"] not in usados}.values())
                if refs:
                    candidatos[cid] = refs
            pedidos = {}
            for cid, refs in candidatos.items():
                for r in refs:
                    pedidos.setdefault(r["id"], []).append(cid)
            for cid, refs in candidatos.items():
                if any(len(pedidos[r["id"]]) > 1 for r in refs):
                    continue  # un cliente de traza que pide más de un contrato: ambiguo
                if len(refs) == 1:
                    self.de_contrato[cid] = {"id": refs[0]["id"], "nombre": refs[0]["nombre"], "por": criterio}
                elif criterio in self.FUERTES:
                    self.de_contrato[cid] = {"repetidos": [{"id": r["id"], "nombre": r["nombre"]} for r in refs],
                                             "por": criterio}
                else:
                    continue
                for r in refs:
                    self.de_cliente[r["id"]] = (cid, criterio)
                    usados.add(r["id"])
        # Un cliente con el vínculo, la ONT o el número de un contrato que ya tiene el
        # suyo (encontrado por otro criterio) es el mismo cliente dibujado dos veces.
        for cid, asignado in list(self.de_contrato.items()):
            extra = {}
            for criterio in self.FUERTES:
                for r in self._candidatos(criterio, self.items[cid]):
                    if r["id"] not in usados and r["id"] not in extra:
                        extra[r["id"]] = (r, criterio)
            if not extra:
                continue
            if "repetidos" in asignado:
                ya, por = asignado["repetidos"], asignado["por"]
            else:
                ya, por = [{"id": asignado["id"], "nombre": asignado["nombre"]}], next(iter(extra.values()))[1]
            self.de_contrato[cid] = {"repetidos": ya + [{"id": r["id"], "nombre": r["nombre"]} for r, _ in extra.values()],
                                     "por": por}
            for rid, (_, criterio) in extra.items():
                self.de_cliente[rid] = (cid, criterio)
                usados.add(rid)
        # Lo que no se pudo asignar pero tiene un cliente de traza con su vínculo, su
        # ONT, su número (aunque esté lejos) o su nombre cerca: queda para confirmar.
        for cid, item in self.items.items():
            if cid in self.de_contrato:
                continue
            refs = {}
            for criterio in self.CRITERIOS:
                for r in self._candidatos(criterio, item, todos=True):
                    if r["id"] not in usados and r["id"] not in refs:
                        duda = {"id": r["id"], "nombre": r["nombre"], "por": criterio}
                        d = self._distancia(r, item)
                        if d is not None and d > NUMERO_CERCA_M:
                            duda["lejos_m"] = round(d)
                        refs[r["id"]] = duda
            if refs:
                self.de_contrato[cid] = {"dudosos": list(refs.values())}
                for rid in refs:
                    self.dudas_de_cliente.setdefault(rid, []).append(cid)

    def _lugares(self, item) -> list:
        """Dónde debería estar el cliente de un contrato: su ubicación en Wispro y la
        de su NAP (si la del contrato está mal cargada, la de la NAP sirve igual)."""
        out = [item["ubicacion"]] if item["ubicacion"] else []
        u = self.lugar_nap.get(item["nap"])
        if u:
            out.append(u)
        return out

    def _distancia(self, ref, item):
        lugares = self._lugares(item)
        return min(haversine_m(ref["lonlat"], u) for u in lugares) if lugares else None

    def _plausible(self, ref, item, pedir_nombre: bool) -> bool:
        """Un número coincide de casualidad seguido (los de contrato y los de cliente
        van por separado): vale si el cliente está cerca del contrato o de su NAP, o,
        sin ubicaciones, si se parecen los nombres."""
        d = self._distancia(ref, item)
        if d is not None:
            return d <= NUMERO_CERCA_M
        return not pedir_nombre or bool(palabras(item["cliente"]) & ref["palabras"])

    def _candidatos(self, criterio: str, item: dict, todos: bool = False) -> list:
        """Los clientes de traza que coinciden con un contrato por un criterio. Con
        todos=True (para los dudosos), también los números lejos y los clientes de
        Wispro con varios contratos. Un «No es» descarta lo dudoso (el abonado, el
        nombre, un número lejos), no lo que coincide de verdad: la ONT o el número de
        contrato cerca, que el técnico anotó (si no es, se corrige el dato)."""
        refs = self._coinciden(criterio, item, todos)
        if criterio in ("vinculado", "ont"):
            return refs
        no = str(item["id"] or "").lower()
        if criterio == "contrato":
            return [r for r in refs if no not in r["no"] or self._plausible(r, item, False)]
        return [r for r in refs if no not in r["no"]]

    def coincidencias(self, cliente_id) -> list:
        """Los contratos con los que coincide algún dato de un cliente del mapa (aunque
        sean de otro cliente o se hayan descartado), con el primer criterio que coincide:
        [(id de contrato, criterio)]. Para explicar en su ficha por qué no se le asignó."""
        out = []
        for cid, item in self.items.items():
            for criterio in self.CRITERIOS:
                if any(r["id"] == cliente_id for r in self._coinciden(criterio, item, True)):
                    out.append((cid, criterio))
                    break
        return out

    def _coinciden(self, criterio: str, item: dict, todos: bool) -> list:
        t = self.traza
        if criterio == "vinculado":
            return t.por_uuid.get(str(item["id"] or "").lower(), [])
        if criterio == "ont":
            return t.por_sn.get(item["sn"], []) if item["sn"] else []
        if criterio == "contrato":
            refs = t.por_contrato.get(str(item["numero"]), []) if item["numero"] is not None else []
            return refs if todos else [r for r in refs if self._plausible(r, item, False)]
        if criterio == "abonado":
            n = item["cliente_numero"]
            if n is None or (not todos and len(self.dw.por_cliente.get(str(n), [])) != 1):
                return []
            refs = t.por_abonado.get(str(n), [])
            return refs if todos else [r for r in refs if self._plausible(r, item, True)]
        if not item["cliente"]:
            return []
        pal = palabras(item["cliente"])
        out = {}
        for lugar in self._lugares(item):
            for r in t.cerca(lugar, CERCA_M):
                if r["id"] not in out and mismo_nombre(pal, r["palabras"]):
                    out[r["id"]] = r
        return list(out.values())

    def en_traza(self, cid: str):
        """Para la ficha: {"id", "nombre", "por"}, {"repetidos": …}, {"dudosos": …} o None."""
        return self.de_contrato.get(cid)


def caja_de_wispro(dw: DatosWispro, row):
    """La NAP de Wispro de una caja de traza: la que se vinculó a mano o, si no
    hay, la única con el mismo nombre. Devuelve (nap, por)."""
    guardada = datos_de(row).get("wispro_nap")
    if isinstance(guardada, str) and guardada in dw.naps_por_id:
        return dw.naps_por_id[guardada], "vinculada"
    clave = clave_caja(row["nombre"])
    iguales = [n for n in dw.naps if clave and clave_caja(n.get("name")) == clave]
    if len(iguales) == 1:
        return iguales[0], "nombre"
    return None, ("perdida" if guardada else None)


def candidatas(dw: DatosWispro, row) -> list:
    """NAPs de Wispro que pueden ser esta caja: las más cercanas y las de nombre parecido."""
    aca = [row["lon"], row["lat"]]
    clave = clave_caja(row["nombre"])
    elegidas = {}
    cerca = []
    for n in dw.naps:
        u = ubicacion(n.get("latitude"), n.get("longitude"))
        d = haversine_m(aca, u) if u else None
        if d is not None and d <= CANDIDATAS_M:
            cerca.append((d, n))
    for d, n in sorted(cerca, key=lambda x: x[0])[:6]:
        elegidas[n.get("id")] = (d, n)
    if len(clave) >= 2:
        for n in dw.naps:
            k = clave_caja(n.get("name"))
            if k and (clave in k or k in clave) and n.get("id") not in elegidas and len(elegidas) < 9:
                u = ubicacion(n.get("latitude"), n.get("longitude"))
                elegidas[n.get("id")] = (haversine_m(aca, u) if u else None, n)
    orden = sorted(elegidas.values(), key=lambda x: (x[0] is None, x[0] or 0))
    return [dw.nap(n, d) for d, n in orden]


# ------------------------------------------------------------ tablero de la OLT
#
# Lo que el panel leyó de la OLT de una red, mirado como red: cuentas, puertos PON
# y novedades (qué se cayó, qué está al límite, qué empeoró).

UMBRALES = {"atencion": -25.0, "critica": -28.0, "alta": -8.0}  # dBm que recibe la ONT (GPON), como en el panel
JUNTAS_S = 180  # ONT de un mismo PON que cayeron con menos de esto entre una y otra: cayeron juntas
MIN_JUNTAS = 3  # cuántas hacen falta para avisarlo
BAJA_PON_DB = 1.0  # un PON cuya potencia promedio bajó esto respecto de antes
VIEJO_PANEL_H = 0.25  # una lectura del panel de hace más de esto ya no es "ahora"
MAX_REFS = 200  # ONT o clientes que se nombran en una novedad


def umbrales_de(u) -> dict:
    """Los umbrales del panel ({"gpon": {"warn", "crit", "high"}}) o, si no los da, los de siempre."""
    g = u.get("gpon") if isinstance(u, dict) and isinstance(u.get("gpon"), dict) else {}
    out = dict(UMBRALES)
    for clave, campo in (("atencion", "warn"), ("critica", "crit"), ("alta", "high")):
        v = numero(g.get(campo))
        if v is not None and -50 < v < 10:
            out[clave] = v
    return out


def nivel_ont(m: dict, u: dict) -> str:
    """caida (sin señal), critica, atencion, alta (satura), bien o sin-dato (en línea, sin lectura)."""
    if m["estado"] != "online":
        return "caida"
    rx = m["rx"]
    if rx is None:
        return "sin-dato"
    if rx <= u["critica"]:
        return "critica"
    if rx <= u["atencion"]:
        return "atencion"
    return "alta" if rx > u["alta"] else "bien"


def tipo_causa(causa) -> str:
    """Por qué cayó una ONT, en cuatro grupos: energia (dying gasp: se quedó sin
    corriente), fibra (LOS, LOF…: dejó de llegarle luz), corte (la desactivaron en
    la OLT: así cortaba el servicio el sistema viejo) u otra (o no se sabe). La que
    desactivó la OLT sola (por un anillo, un ataque de broadcast) no es un corte."""
    t = normalizado(causa)
    if re.search(r"desactivad|deactive ont success|^deactivated$", t):
        return "corte"
    if re.search(r"gasp|power|energ|apag", t):
        return "energia"
    if re.search(r"\blo[sfba]|fibra|fiber", t):
        return "fibra"
    return "otra"


def contrato_de_ont(dw, m: dict):
    """El contrato de Wispro de una ONT del panel: por su número de serie o, si
    ningún contrato lo tiene, por el número con que empieza su descripción
    ('#394 …') cuando ese contrato no tiene serie cargada. None si no hay o hay
    más de uno."""
    lista = dw.por_sn.get(m["sn"], []) if m["sn"] else []
    if not lista:
        n = numero_de_descripcion(m.get("descripcion"))
        if n is not None:
            lista = [c for c in dw.por_numero.get(str(n), []) if not sn_canonico(c.get("ont_serial_number"))]
    return lista[0] if len(lista) == 1 else None


def orden_interfaz(valor) -> list:
    """'0/2/10' -> [0, 2, 10], para ordenar los puertos como números."""
    return [int(x) for x in re.findall(r"\d+", str(valor or ""))] or [10 ** 9]


def db_texto(valor) -> str:
    """-21.34 -> '−21,3' (como se escribe acá)."""
    return f"{valor:.1f}".replace("-", "−").replace(".", ",")


def resumen_pon(onts: list) -> list:
    """Los puertos PON según sus ONT: cuántas tiene, cuántas en línea y la potencia que reciben."""
    grupos = {}
    for o in onts:
        g = grupos.setdefault((o["olt"], o["interfaz"]), {
            "olt": o["olt"], "interfaz": o["interfaz"], "onts": 0, "en_linea": 0, "atencion": 0, "criticas": 0,
            "fibra": 0, "energia": 0, "cortadas": 0, "otras": 0, "ultima_caida": None, "_rx": []})
        g["onts"] += 1
        if o["nivel"] == "caida":
            g[{"fibra": "fibra", "energia": "energia", "corte": "cortadas"}.get(o.get("motivo"), "otras")] += 1
            if momento(o["ultima_caida"]) is not None and (
                    g["ultima_caida"] is None or momento(o["ultima_caida"]) > momento(g["ultima_caida"])):
                g["ultima_caida"] = o["ultima_caida"]
            continue
        g["en_linea"] += 1
        if o["rx"] is not None:
            g["_rx"].append(o["rx"])
        if o["nivel"] == "critica":
            g["criticas"] += 1
        elif o["nivel"] == "atencion":
            g["atencion"] += 1
    out = []
    for g in grupos.values():
        rx = g.pop("_rx")
        g["rx_prom"] = round(sum(rx) / len(rx), 2) if rx else None
        g["rx_min"] = min(rx) if rx else None
        g["rx_max"] = max(rx) if rx else None
        caidas = g["onts"] - g["en_linea"]
        g["estado"] = ("caido" if g["onts"] >= 2 and g["en_linea"] == 0
                       else "parcial" if caidas >= MIN_JUNTAS and caidas * 2 >= g["onts"]
                       else "atencion" if g["criticas"] else "bien")
        out.append(g)
    out.sort(key=lambda g: (str(g["olt"]), orden_interfaz(g["interfaz"])))
    return out


def resumen_onts(onts: list) -> dict:
    niveles = Counter(o["nivel"] for o in onts)
    motivos = Counter(o.get("motivo") for o in onts if o["nivel"] == "caida")
    return {"onts": len(onts), "en_linea": len(onts) - niveles["caida"], "caidas": niveles["caida"],
            "fibra": motivos["fibra"], "energia": motivos["energia"], "cortadas": motivos["corte"], "otras": motivos["otra"],
            "atencion": niveles["atencion"], "criticas": niveles["critica"], "altas": niveles["alta"],
            "sin_dato": niveles["sin-dato"], "con_contrato": sum(1 for o in onts if o.get("contrato") is not None),
            "en_mapa": sum(1 for o in onts if o.get("cliente") is not None)}


def novedades_olt(onts: list, pon: list, nombres_caja: dict, leido, u: dict, historia=None, red_id=None) -> list:
    """Lo que hay para mirar ahora, de lo más grave a lo menos y de lo más nuevo a lo más viejo: la lectura vieja del
    panel, un PON sin ninguna ONT en línea, ONT de un PON que cayeron juntas, una
    caja con todos sus clientes sin señal, ONT con señal crítica y un PON que
    perdió potencia respecto de antes (con el historial propio)."""
    out = []

    def refs(lista) -> dict:
        # Las ONT del panel van por su número en el panel; las leídas directo, por su número de serie.
        return {"cantidad": len(lista), "onts": [o["panel_id"] for o in lista if o["panel_id"] is not None][:MAX_REFS],
                "sns": [o["sn"] for o in lista if o["panel_id"] is None and o["sn"]][:MAX_REFS],
                "clientes": [o["cliente"] for o in lista if o.get("cliente") is not None][:MAX_REFS]}

    def motivo_mayor(lista):
        cuenta = Counter(o.get("motivo") for o in lista)
        motivo, n = cuenta.most_common(1)[0] if cuenta else (None, 0)
        return motivo if motivo in ("fibra", "energia") and n * 2 > len(lista) else None

    horas = horas_desde(leido) if leido else None
    if horas is not None and horas > VIEJO_PANEL_H:
        out.append({"tipo": "lectura-vieja", "nivel": "grave", "desde": leido,
                    "texto": f"La OLT se leyó por última vez {hace_texto(leido)}: lo que se ve puede haber cambiado."})
    por_pon, por_caja = {}, {}
    for o in onts:
        por_pon.setdefault((o["olt"], o["interfaz"]), []).append(o)
        if o.get("caja") is not None:
            por_caja.setdefault(o["caja"], []).append(o)
    sin_senal = {caja for caja, suyas in por_caja.items() if len(suyas) >= 2 and all(o["nivel"] == "caida" for o in suyas)}
    nombradas = set()
    for p in pon:
        suyas = por_pon[(p["olt"], p["interfaz"])]
        caidas = [o for o in suyas if o["nivel"] == "caida"]
        if p["estado"] == "caido":
            motivo = motivo_mayor(caidas)
            porque = {"fibra": " (LOS: corte en la troncal o puerto apagado)",
                      "energia": " (sin energía: corte de luz en la zona)"}.get(motivo, "")
            out.append({"tipo": "pon-caido", "nivel": "grave", "olt": p["olt"], "interfaz": p["interfaz"], "motivo": motivo,
                        "desde": p["ultima_caida"], **refs(caidas),
                        "texto": f"PON {p['interfaz']}: ninguna de sus {len(caidas)} ONT está en línea{porque}"})
            nombradas.update(o["caja"] for o in caidas if o.get("caja") is not None)
            continue
        con_hora = sorted(((momento(o["ultima_caida"]), o) for o in caidas if momento(o["ultima_caida"]) is not None),
                          key=lambda x: x[0])
        grupos, actual = [], []
        for t, o in con_hora:
            if actual and t - actual[-1][0] > JUNTAS_S:
                grupos.append(actual)
                actual = []
            actual.append((t, o))
        grupos.append(actual)
        for grupo in grupos:
            if len(grupo) < MIN_JUNTAS:
                continue
            juntas = [o for _, o in grupo]
            motivo = motivo_mayor(juntas)
            porque = {"fibra": " (LOS: corte de fibra)", "energia": " (sin energía: corte de luz en la zona)"}.get(motivo, "")
            texto = f"PON {p['interfaz']}: {len(juntas)} ONT cayeron juntas{porque}"
            novedad = {"tipo": "caida-grupal", "nivel": "grave" if motivo != "energia" else "atencion", "olt": p["olt"],
                       "interfaz": p["interfaz"], "motivo": motivo, "desde": iso_de(grupo[0][0]), **refs(juntas)}
            de_cajas = {o.get("caja") for o in juntas}
            if len(de_cajas) == 1 and None not in de_cajas:
                caja = next(iter(de_cajas))
                novedad["caja"] = caja
                entera = caja in sin_senal and len(por_caja[caja]) == len(juntas)
                texto += f" · son de {nombres_caja.get(caja) or 'una caja'}" + (" (la caja entera)" if entera else "")
                if entera:
                    nombradas.add(caja)
            novedad["texto"] = texto
            out.append(novedad)
    for caja in sorted(sin_senal - nombradas, key=lambda c: str(nombres_caja.get(c) or "")):
        suyas = por_caja[caja]
        out.append({"tipo": "caja-caida", "nivel": "grave", "caja": caja, "motivo": motivo_mayor(suyas),
                    "desde": max((o["ultima_caida"] for o in suyas if momento(o["ultima_caida"]) is not None),
                                 key=momento, default=None), **refs(suyas),
                    "texto": f"{nombres_caja.get(caja) or 'Una caja'}: sus {len(suyas)} clientes están sin señal"})
    criticas = [o for o in onts if o["nivel"] == "critica"]
    if criticas:
        uno = len(criticas) == 1
        out.append({"tipo": "senal-critica", "nivel": "atencion", **refs(criticas),
                    "texto": f"{len(criticas)} ONT {'recibe' if uno else 'reciben'} {db_texto(u['critica'])} dBm o menos: "
                             f"{'está' if uno else 'están'} al límite"})
    if historia is not None:
        for p in pon:
            if p["rx_prom"] is None or p["estado"] == "caido":
                continue
            for desde_h, hasta_h, cuando in ((24 * 6, 24 * 8, "en una semana"), (20, 30, "desde ayer")):
                antes = historia.antes(red_id, p["olt"], p["interfaz"], desde_h, hasta_h)
                if antes is None:
                    continue
                rx_antes, en_linea_antes = antes
                parecidas = en_linea_antes and abs(p["en_linea"] - en_linea_antes) <= max(1, 0.2 * en_linea_antes)
                if parecidas and rx_antes - p["rx_prom"] >= BAJA_PON_DB:
                    suyas = [o for o in por_pon[(p["olt"], p["interfaz"])] if o["nivel"] != "caida"]
                    out.append({"tipo": "pon-degradado", "nivel": "atencion", "olt": p["olt"], "interfaz": p["interfaz"],
                                "baja": round(rx_antes - p["rx_prom"], 2), **refs(suyas),
                                "texto": f"PON {p['interfaz']}: la potencia promedio bajó {db_texto(rx_antes - p['rx_prom'])} dB "
                                         f"{cuando} (de {db_texto(rx_antes)} a {db_texto(p['rx_prom'])} dBm)"})
                break
    # Primero lo grave y, dentro de cada grupo, lo más reciente (la lectura vieja, antes que todo).
    orden = {"grave": 0, "atencion": 1}
    out.sort(key=lambda n: (orden.get(n["nivel"], 2), n["tipo"] != "lectura-vieja", -(momento(n.get("desde")) or 0)))
    return out


# ------------------------------------------------------- la OLT, leída directo
#
# Además del panel, traza puede leer una OLT por su cuenta, por SNMP v2c (GET y
# GETBULK: no cambia nada en ella). Sirve para las redes que no tienen panel (se
# llega a su OLT por una IP pública) y para lo que el panel no entrega (la
# potencia que emite cada puerto PON). Los equipos de cada red se cargan desde el
# visor (quien administra) y quedan en integraciones.json:
#   {"redes": {"2": {"olts": [{"id": "9f3a1c0b", "nombre": "OLT Centro", "modelo": "EA5800-X2",
#       "host": "203.0.113.20", "snmp": {"puerto": 161, "community": "…"},
#       "consola": {"protocolo": "ssh", "puerto": 22, "usuario": "…", "clave": "…"},
#       "utc": -180, "panel": null, "leer": true}]}}}
# La comunidad y la clave entran por el visor y no vuelven a salir del servidor.
# Por ahora se leen OLT Huawei (MA5800 y EA5800, y la familia anterior: MA5600T, MA5680T, MA5603T,
# MA5683T y MA5608T), con las tablas de HUAWEI-XPON-MIB.

MODELOS_OLT = ("MA5800-X17", "MA5800-X15", "MA5800-X7", "MA5800-X2", "EA5800-X17", "EA5800-X15", "EA5800-X7", "EA5800-X2",
               # La familia anterior (placas H80x): la MA5680T y la MA5600T son el mismo chasis, de 21 pulgadas (ETSI,
               # 16 placas de servicio) o de 19 (IEC, 14); la MA5683T y la MA5603T, el de 6; la MA5608T, el de 2.
               "MA5680T-ETSI", "MA5680T-IEC", "MA5683T", "MA5608T", "MA5600T-ETSI", "MA5600T-IEC", "MA5603T")
# Cada chasis que se sabe dibujar, con el nombre con que se lo muestra cuando no se eligió el modelo
# (el de una MA5800 y el de una EA5800 son el mismo; el de una MA5600T y una MA5680T, también).
CHASIS = {"X17": "MA5800-X17 / EA5800-X17", "X15": "MA5800-X15 / EA5800-X15", "X7": "MA5800-X7 / EA5800-X7",
          "X2": "MA5800-X2 / EA5800-X2", "T21": "MA5600T / MA5680T de 21 pulgadas (ETSI)",
          "T19": "MA5600T / MA5680T de 19 pulgadas (IEC)", "T6": "MA5603T / MA5683T", "T2": "MA5608T"}
HOST_VALIDO = re.compile(r"(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.\-:]*[A-Za-z0-9])?")
MAX_OLTS_RED = 16
UTC_OLT = -180  # minutos: la hora del reloj de la OLT respecto de UTC, si no se indica (Argentina)
LECTURA_S = 60  # cada cuánto se lee el estado de las ONT de una OLT directa
OPTICA_S = 300  # cada cuánto, su potencia, las placas y la óptica de los puertos
PLAZO_LECTURA = 240  # s: una lectura no espera más que esto
VIEJA_LECTURA_S = 6 * 3600  # una lectura directa de hace más de esto ya no se muestra
LECTURAS_S = 900  # el historial de la potencia de cada ONT leída directo: un punto cada tanto
SNMP_SIN_DATO = 2147483647  # lo que Huawei devuelve cuando no hay lectura

SYS_DESCR, SYS_ENCENDIDA, SYS_NOMBRE = "1.3.6.1.2.1.1.1.0", "1.3.6.1.2.1.1.3.0", "1.3.6.1.2.1.1.5.0"
SYS_OBJETO = "1.3.6.1.2.1.1.2.0"  # qué equipo es, según el fabricante (un número por modelo)
IF_ESTADO = "1.3.6.1.2.1.2.2.1.8"  # IF-MIB ifOperStatus
IF_NOMBRE = "1.3.6.1.2.1.31.1.1.1.1"  # ifName: 'GPON 0/18/3', 'ethernet0/9/0'
IF_ENTRA = "1.3.6.1.2.1.31.1.1.1.6"  # ifHCInOctets
IF_SALE = "1.3.6.1.2.1.31.1.1.1.10"  # ifHCOutOctets
IF_VELOCIDAD = "1.3.6.1.2.1.31.1.1.1.15"  # ifHighSpeed (Mb/s)
HW_SLOT = "1.3.6.1.4.1.2011.6.3.3.2.1"  # HUAWEI-DEVICE-MIB hwSlotTable (marco.slot): 3 descripción, 8 estado, 21 placa
HW_XPON = "1.3.6.1.4.1.2011.6.128.1.1.2"  # HUAWEI-XPON-MIB
# hwGponOltEthernetStatisticTable, por ifIndex: lo que pasó por cada puerto PON (15 = octetos recibidos, 30 = enviados).
# En la MA5600T y sus hermanas es de donde sale el tráfico de los puertos GPON: sus contadores estándar (IF-MIB) no se mueven.
HW_PON_TRAFICO = "1.3.6.1.4.1.2011.6.128.1.1.4.21.1"
HW_PON_OPTICA = HW_XPON + ".23.1"  # hwGponOltOpticsDdmInfoTable (ifIndex): 1 °C, 2 tensión (0,01 V), 3 corriente (mA), 4 emite (0,01 dBm)
HW_ONT_CONFIG = HW_XPON + ".43.1"  # hwGponDeviceOntConfigInfoTable (ifIndex.ONT): 3 serie, 9 descripción
HW_ONT_CONTROL = HW_XPON + ".46.1"  # hwGponDeviceOntControlInfoTable: 15 estado (1 en línea), 20 distancia (m), 23 última caída, 24 causa
HW_ONT_IP = HW_XPON + ".49.1"  # hwGponDeviceOntIpConfigInfoTable (ifIndex.ONT.WAN): 2 IP, 4 MAC
HW_ONT_OPTICA = HW_XPON + ".51.1"  # hwGponDeviceOntOpticalDdmInfoTable: 4 recibe (0,01 dBm)
CAUSAS_HUAWEI = {1: "LOS", 2: "LOSi/LOBi", 3: "LOFi", 4: "SFi", 5: "LOAi", 6: "LOAMi", 7: "deactive ONT fails",
                 8: "deactive ONT success", 9: "reset ONT", 10: "re-register ONT", 11: "pop up fail", 13: "dying-gasp",
                 15: "LOKi", 18: "deactived ONT due to the ring", 30: "shut down ONT optical module",
                 31: "reset ONT by ONT command", 32: "reset ONT by ONT reset button", 33: "reset ONT by ONT software",
                 34: "deactived ONT due to broadcast attack", 35: "operator check fail", 37: "a rogue ONT detected by itself"}
ESTADOS_SLOT = {2: "normal", 3: "falla", 5: "sin-confirmar", 7: "ausente", 8: "falla", 9: "falla", 13: "apagada",
                14: "apagada", 15: "apagada", 16: "apagada", 17: "no-coincide", 18: "apagada", 19: "apagada"}
ESTADOS_IF = {1: "up", 2: "down", 6: "ausente"}
NOMBRE_PUERTO = re.compile(r"\s*([A-Za-z][A-Za-z0-9\-_ ]*?)\s*(\d{1,2})/(\d{1,2})/(\d{1,3})\s*")
NOMBRE_PLACA = re.compile(r"H\d{3}[A-Z0-9]{4,5}")
# El tipo de placa suelto ('GPBD', 'SCUN'), por si la OLT lo da sin el 'H801' de adelante.
TIPO_PLACA = re.compile(r"\b(?!GPON\b|EPON\b)(GP[A-Z]{2}|XG[A-Z]{2}|EP[A-Z]{2}|SCU[A-Z]|MCU[A-Z]|MP[LSW][A-Z]|PRT[A-Z]|PI[LS][A-Z]"
                        r"|CI[TU][A-Z]|GIC[A-Z]|X[12]C[A-Z]|NXED)\b")


def nombre_placa(valor):
    """El nombre de una placa en lo que la OLT dice de un slot ('H801GPBD_0_Board' -> 'H801GPBD'); None si no hay."""
    t = str(valor or "").upper()
    m = NOMBRE_PLACA.search(t) or TIPO_PLACA.search(t)
    return m.group(0) if m else None


def ber_largo(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    cuerpo = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(cuerpo)]) + cuerpo


def ber_tlv(tipo: int, contenido: bytes) -> bytes:
    return bytes([tipo]) + ber_largo(len(contenido)) + contenido


def ber_entero(n: int) -> bytes:
    return ber_tlv(0x02, n.to_bytes(n.bit_length() // 8 + 1, "big", signed=True))


def ber_oid(texto: str) -> bytes:
    partes = [int(x) for x in texto.strip(".").split(".")]
    out = bytearray([partes[0] * 40 + partes[1]])
    for p in partes[2:]:
        trozo = [p & 0x7F]
        p >>= 7
        while p:
            trozo.append(0x80 | (p & 0x7F))
            p >>= 7
        out.extend(reversed(trozo))
    return ber_tlv(0x06, bytes(out))


def ber_leer(data: bytes, pos: int):
    """Un elemento BER: (tipo, contenido, posición siguiente)."""
    tipo = data[pos]
    largo = data[pos + 1]
    pos += 2
    if largo & 0x80:
        n = largo & 0x7F
        largo = int.from_bytes(data[pos:pos + n], "big")
        pos += n
    if pos + largo > len(data):
        raise ValueError("respuesta cortada")
    return tipo, data[pos:pos + largo], pos + largo


def ber_oid_texto(contenido: bytes) -> str:
    partes = [contenido[0] // 40, contenido[0] % 40]
    n = 0
    for b in contenido[1:]:
        n = (n << 7) | (b & 0x7F)
        if not b & 0x80:
            partes.append(n)
            n = 0
    return ".".join(map(str, partes))


def snmp_valor(tipo: int, contenido: bytes):
    """El valor de un enlace SNMP: entero, texto (o hexadecimal, si no se puede leer) o None."""
    if tipo == 0x02:
        return int.from_bytes(contenido, "big", signed=True)
    if tipo in (0x41, 0x42, 0x43, 0x46, 0x47):  # Counter32, Gauge32, TimeTicks, Counter64, Unsigned32
        return int.from_bytes(contenido, "big")
    if tipo == 0x04:
        try:
            texto = contenido.decode("utf-8")
        except UnicodeDecodeError:
            return contenido.hex()
        return texto if not texto or texto.isprintable() else contenido.hex()
    if tipo == 0x06:
        return ber_oid_texto(contenido) if contenido else None
    if tipo == 0x40:
        return ".".join(str(b) for b in contenido)
    return None  # NULL, noSuchObject (0x80), noSuchInstance (0x81), endOfMibView (0x82)


class Snmp:
    """Un cliente mínimo de SNMP v2c, solo para leer (GET y GETBULK). `plazo`:
    cuántos segundos puede durar todo lo que se pida con él."""

    def __init__(self, host: str, puerto: int, community: str, espera: float = 3.0, intentos: int = 2, plazo: float = None):
        try:
            familia, tipo, proto, _, destino = socket.getaddrinfo(host, puerto, type=socket.SOCK_DGRAM)[0]
        except (OSError, UnicodeError):
            raise IntegracionError("no se encontró su dirección") from None
        self.sock = socket.socket(familia, tipo, proto)
        try:
            self.sock.connect(destino)
        except OSError as err:
            self.sock.close()
            raise IntegracionError(motivo_de(err)) from None
        self.espera, self.intentos = espera, intentos
        self.community = community.encode("utf-8", "replace")
        self.pedido = int.from_bytes(os.urandom(3), "big")
        self.pedidos = 0
        self.fin = time.monotonic() + plazo if plazo else None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cerrar()

    def cerrar(self):
        self.sock.close()

    def desde(self) -> str:
        """La dirección de este servidor con la que se sale hacia la OLT."""
        try:
            return self.sock.getsockname()[0]
        except OSError:
            return ""

    def _respuesta(self, data: bytes):
        """Los enlaces de la respuesta al último pedido; None si `data` no lo es."""
        try:
            _, cuerpo, _ = ber_leer(data, 0)
            _, _, pos = ber_leer(cuerpo, 0)  # versión
            _, _, pos = ber_leer(cuerpo, pos)  # comunidad
            tipo, pdu, _ = ber_leer(cuerpo, pos)
            _, rid, pos = ber_leer(pdu, 0)
            if tipo != 0xA2 or int.from_bytes(rid, "big", signed=True) != self.pedido:
                return None  # una respuesta vieja
            _, estado, pos = ber_leer(pdu, pos)
            _, _, pos = ber_leer(pdu, pos)
            _, lista, _ = ber_leer(pdu, pos)
            out, pos = [], 0
            while pos < len(lista):
                _, enlace, pos = ber_leer(lista, pos)
                _, oid, p2 = ber_leer(enlace, 0)
                tipo_valor, contenido, _ = ber_leer(enlace, p2)
                out.append((ber_oid_texto(oid), tipo_valor, contenido))
        except (ValueError, IndexError):
            return None  # algo que no es una respuesta SNMP entera
        error = int.from_bytes(estado, "big")
        if error:
            raise IntegracionError(f"respondió con el error SNMP {error}")
        return out

    def _pedir(self, tipo: int, oids: list, no_rep: int = 0, max_rep: int = 0, espera: float = None) -> list:
        if self.fin is not None and time.monotonic() > self.fin:
            raise IntegracionError("está tardando demasiado en responder por SNMP")
        self.pedido = (self.pedido + 1) & 0x7FFFFFFF
        enlaces = ber_tlv(0x30, b"".join(ber_tlv(0x30, ber_oid(o) + b"\x05\x00") for o in oids))
        pdu = ber_tlv(tipo, ber_entero(self.pedido) + ber_entero(no_rep) + ber_entero(max_rep) + enlaces)
        mensaje = ber_tlv(0x30, ber_entero(1) + ber_tlv(0x04, self.community) + pdu)
        falla = None
        for _ in range(self.intentos):
            try:
                self.sock.send(mensaje)
            except OSError as err:  # un rechazo anterior (ICMP) aparece al volver a enviar
                falla = err
                continue
            self.pedidos += 1
            fin = time.monotonic() + (espera or self.espera)
            while True:
                queda = fin - time.monotonic()
                if queda <= 0:
                    break
                self.sock.settimeout(queda)
                try:
                    data = self.sock.recv(65535)
                except socket.timeout:
                    break
                except OSError as err:
                    falla = err
                    break
                filas = self._respuesta(data)
                if filas is not None:
                    return filas
        if isinstance(falla, ConnectionRefusedError):
            raise IntegracionError("rechazó el pedido: en ese puerto no atiende SNMP")
        if falla is not None:
            raise IntegracionError(motivo_de(falla))
        raise IntegracionError("no respondió por SNMP")

    def get(self, oids: list, espera: float = None) -> dict:
        """{oid: valor} de varios objetos (None si el equipo no tiene alguno)."""
        out = {}
        for i in range(0, len(oids), 20):
            for oid, tipo, contenido in self._pedir(0xA0, oids[i:i + 20], espera=espera):
                out[oid] = None if tipo in (0x05, 0x80, 0x81, 0x82) else snmp_valor(tipo, contenido)
        return out

    def recorrer(self, base: str, limite: int = 60000, de_a: int = 40, espera: float = None, crudo: bool = False) -> list:
        """[(índice, valor)] de una columna de una tabla, con GETBULK. Con crudo=True,
        los octetos tal como vienen (números de serie, fechas)."""
        out, actual, prefijo = [], base, base + "."
        while len(out) < limite:
            try:
                filas = self._pedir(0xA5, [actual], 0, de_a, espera)
            except IntegracionError as err:
                # tooBig: la respuesta no le entra al equipo en un mensaje. Se le pide de a menos filas.
                if str(err) == "respondió con el error SNMP 1" and de_a > 1:
                    de_a = max(1, de_a // 4)
                    continue
                raise
            if not filas:
                break
            for oid, tipo, contenido in filas:
                if not oid.startswith(prefijo) or tipo == 0x82:
                    return out
                if tipo not in (0x05, 0x80, 0x81):
                    out.append((oid[len(prefijo):], contenido if crudo else snmp_valor(tipo, contenido)))
            ultimo = filas[-1][0]
            if tuple(int(x) for x in ultimo.split(".")) <= tuple(int(x) for x in actual.split(".")):
                break  # no avanza (o da vueltas)
            actual = ultimo
        return out


def fecha_snmp(crudo, utc_min: int):
    """Un DateAndTime de SNMP (8 u 11 octetos) como instante en UTC. Sin zona (8
    octetos) es la hora del reloj de la OLT, que está `utc_min` minutos de UTC."""
    if not isinstance(crudo, (bytes, bytearray)) or len(crudo) not in (8, 11):
        return None
    anio = int.from_bytes(crudo[0:2], "big")
    try:
        d = datetime(anio, crudo[2], crudo[3], crudo[4], crudo[5], min(crudo[6], 59))
    except ValueError:
        return None  # 0000-00-00: nunca pasó
    if anio < 2000:
        return None
    if len(crudo) == 11:
        utc_min = (-1 if crudo[8:9] == b"-" else 1) * (crudo[9] * 60 + crudo[10])
    return iso_de((d - timedelta(minutes=utc_min)).replace(tzinfo=timezone.utc).timestamp())


def puerto_de_nombre(nombre):
    """'GPON 0/18/3' -> ('pon', 0, 18, 3); 'ethernet0/9/0' -> ('eth', 0, 9, 0); None si no es el puerto de una placa."""
    m = NOMBRE_PUERTO.fullmatch(str(nombre or ""))
    if not m:
        return None
    clase = m.group(1).lower()
    tipo = "pon" if "pon" in clase else "eth" if re.match(r"eth|x?ge|\d+ge", clase) else None
    return (tipo, int(m.group(2)), int(m.group(3)), int(m.group(4))) if tipo else None


def puerto_gpon(indice: int):
    """El ifIndex de un puerto GPON de Huawei como 'marco/placa/puerto' (si tiene esa forma)."""
    if indice & 0xFE000000 != 0xFA000000:
        return None
    resto = indice - 0xFA000000
    return f"{resto >> 19 & 0x3F}/{resto >> 13 & 0x3F}/{resto >> 8 & 0x1F}"


def rol_placa(nombre) -> str:
    """Para qué es una placa de Huawei, por su nombre ('H901GPHF', 'H801SCUN'): pon,
    control, energia, interfaz, uplink, ventilador u otra."""
    n = str(nombre or "").upper()
    tipo = n[4:] if re.match(r"H\d{3}", n) else n
    if tipo[:2] in ("GP", "XG", "XS", "XE", "TW", "CG", "CS", "EP", "TG"):
        return "pon"
    if tipo[:3] == "MPW" or tipo[:2] in ("PR", "PI"):  # PRTE (MA5600T), MPWC (MA5608T), PILA (MA5800)
        return "energia"
    if tipo[:3] in ("SCU", "MCU") or tipo[:2] == "MP":  # SCUN (MA5600T), MCUD (MA5608T), MPLA y MPSC (MA5800)
        return "control"
    return {"CI": "interfaz", "NX": "uplink", "OX": "uplink", "OG": "uplink", "ET": "uplink", "GI": "uplink",
            "X1": "uplink", "X2": "uplink", "SP": "uplink", "FM": "ventilador", "FC": "ventilador"}.get(tipo[:2], "otra")


def estado_placa(texto) -> str:
    """El estado de una placa como lo escribe la OLT ('Normal', 'Active_normal', 'Failed'), en pocos grupos."""
    t = normalizado(texto)
    if not t or "normal" in t and "abnormal" not in t:
        return "normal"
    if re.search(r"fail|fault|abnormal|error|falla", t):
        return "falla"
    if "auto" in t:
        return "sin-confirmar"
    if re.search(r"offline|absent|ausente", t):
        return "ausente"
    return "otro"


def modo_placa(texto):
    """Si una placa de control es la activa o la de reserva, según el estado que escribe la OLT
    ('Active_normal', 'Standby_normal'); None si no lo dice."""
    t = normalizado(texto)
    return "activa" if t.startswith("active") else "reserva" if t.startswith("standby") else None


def chasis_de(modelo, placas: list):
    """Qué chasis es (una clave de CHASIS): por el modelo si se sabe y, si no, por
    dónde tiene las placas de control y de energía. None si no alcanza: solo se
    contesta con algo que un chasis tiene y los demás no.
    MA5800/EA5800 (placas H90x): X17, X15, X7, X2. La familia anterior (placas
    H80x): T21 y T19 (MA5600T y MA5680T, de 21 y de 19 pulgadas), T6 (MA5603T y
    MA5683T) y T2 (MA5608T)."""
    texto = str(modelo or "").upper().replace(" ", "")
    if re.search(r"56[08]3T", texto):
        return "T6"
    if "5608T" in texto:
        return "T2"
    grande = re.search(r"56[08]0T", texto) is not None  # MA5600T o MA5680T: falta saber si de 21 o de 19 pulgadas
    if grande and ("ETSI" in texto or "IEC" in texto):
        return "T21" if "ETSI" in texto else "T19"
    m = None if grande else re.search(r"X-?(17|15|7|2)(?!\d)", texto)
    if m:
        return "X" + m.group(1)
    slots = {p["slot"] for p in placas}
    control = {p["slot"] for p in placas if p["rol"] == "control"}
    energia = {p["slot"] for p in placas if p["rol"] == "energia"}
    if not control and not energia:
        return None
    # De qué familia son las placas manda sobre el nombre que le hayan puesto a la OLT.
    nombres = [str(p.get("nombre") or "").upper() for p in placas]
    viejas = sum(1 for n in nombres if n.startswith("H8") or n[:3] in ("SCU", "MCU", "PRT"))
    nuevas = sum(1 for n in nombres if n.startswith("H9"))
    if viejas > nuevas or (grande and not nuevas):
        if control & {9, 10} or energia & {21, 22}:
            return "T21"
        if energia & {19, 20} or 8 in control or (7 in control and max(slots) > 12):
            return "T19"
        if grande:
            return None
        if 6 in control or energia & {10, 11}:
            return "T6"
        if control & {2, 3} and max(slots) <= 5:
            return "T2"
        return None
    if max(slots) >= 20 or 10 in control or energia & {20, 21}:
        return "X17"
    if control and control <= {3, 4} and max(slots) <= 4:
        return "X2"
    if energia & {18, 19} or (8 in control and max(slots) >= 12):
        return "X15"
    if energia & {10, 11}:
        return "X7"
    return None


def modelo_de(chasis, dice: str = "") -> str:
    """El modelo de la lista que corresponde a un chasis; `dice` es lo que se sabe de
    la familia (lo que la OLT dice ser, o el modelo elegido): el chasis de una
    MA5800 y el de una EA5800 son el mismo, y el de una MA5680T y una MA5600T también."""
    dice = str(dice or "").upper()
    if chasis in ("X17", "X15", "X7", "X2"):
        return ("EA5800-" if "EA58" in dice else "MA5800-") + chasis
    if chasis in ("T21", "T19"):
        return ("MA5600T-" if "5600T" in dice else "MA5680T-") + ("ETSI" if chasis == "T21" else "IEC")
    if chasis == "T6":
        return "MA5603T" if "5603T" in dice else "MA5683T"
    return "MA5608T" if chasis == "T2" else None


def nombre_modelo(modelo) -> str:
    """Un modelo de la lista, como se lo muestra: 'MA5680T-ETSI' -> 'MA5680T de 21 pulgadas (ETSI)'."""
    m = str(modelo or "")
    if m.endswith("-ETSI"):
        return f"{m[:-5]} de 21 pulgadas (ETSI)"
    if m.endswith("-IEC"):
        return f"{m[:-4]} de 19 pulgadas (IEC)"
    return m


def nombre_chasis(modelo, chasis):
    """Cómo se le dice al chasis que se dibuja: el modelo, si se sabe; si no, el que sale de las placas."""
    return nombre_modelo(modelo) if modelo else CHASIS.get(chasis)


def equipo_de(e, red_id=None):
    """Un equipo de integraciones.json, en una forma segura de usar; None si no sirve."""
    if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not re.fullmatch(r"[0-9a-f]{6,16}", e["id"]):
        return None
    host = e.get("host") if isinstance(e.get("host"), str) and HOST_VALIDO.fullmatch(e["host"]) else ""
    snmp = e.get("snmp") if isinstance(e.get("snmp"), dict) else {}
    consola = e.get("consola") if isinstance(e.get("consola"), dict) else {}
    protocolo = consola.get("protocolo") if consola.get("protocolo") in ("ssh", "telnet") else ""

    def puerto(valor, por_defecto):
        return valor if isinstance(valor, int) and not isinstance(valor, bool) and 0 < valor < 65536 else por_defecto

    utc = e.get("utc")
    panel = e.get("panel")
    return {
        "id": e["id"], "red": red_id, "nombre": texto_corto(e.get("nombre"), 60) or "OLT", "host": host,
        "modelo": e.get("modelo") if e.get("modelo") in MODELOS_OLT else "",
        "snmp": {"puerto": puerto(snmp.get("puerto"), 161),
                 "community": snmp.get("community") if isinstance(snmp.get("community"), str) else ""},
        "consola": {"protocolo": protocolo, "puerto": puerto(consola.get("puerto"), 23 if protocolo == "telnet" else 22),
                    "usuario": consola.get("usuario") if isinstance(consola.get("usuario"), str) else "",
                    "clave": consola.get("clave") if isinstance(consola.get("clave"), str) else ""},
        "utc": utc if isinstance(utc, int) and not isinstance(utc, bool) and -720 <= utc <= 840 else UTC_OLT,
        "panel": panel if isinstance(panel, int) and not isinstance(panel, bool) else None,
        "leer": e.get("leer") is not False,
    }


def equipo_field(data: dict, previo: dict = None) -> dict:
    """El equipo que manda el visor, comprobado. La comunidad y la clave vacías
    conservan las guardadas (previo): así editar no obliga a escribirlas de
    nuevo. Pero solo mientras vayan al mismo lugar: si cambia la dirección o el
    puerto hay que escribirlas otra vez (si no, alcanzaría con cambiar la
    dirección para que el servidor le mande a otro equipo lo que tiene guardado)."""
    e = data.get("equipo")
    if not isinstance(e, dict):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Faltan los datos de la OLT.")

    def texto(clave, limite, rotulo):
        v = e.get(clave, "")
        if v is None:
            v = ""
        if not isinstance(v, str) or len(v) > limite or any(ord(c) < 32 for c in v):
            raise ApiError(HTTPStatus.BAD_REQUEST, f"{rotulo}: no es un texto válido.")
        return v

    def puerto(clave, por_defecto, rotulo):
        v = e.get(clave)
        if v in (None, ""):
            return por_defecto
        v = int_value(v, clave)
        if not 0 < v < 65536:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"{rotulo}: el puerto va de 1 a 65535.")
        return v

    host = texto("host", 253, "Dirección").strip()
    if not HOST_VALIDO.fullmatch(host):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Indicá la dirección de la OLT: su IP o su nombre (sin http:// ni espacios).")
    nombre = texto("nombre", 60, "Nombre").strip()
    modelo = texto("modelo", 20, "Modelo")
    if modelo and modelo not in MODELOS_OLT:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Ese modelo no está en la lista.")
    protocolo = texto("consola", 10, "Consola")
    if protocolo not in ("", "ssh", "telnet"):
        raise ApiError(HTTPStatus.BAD_REQUEST, "La consola es por SSH, por Telnet o no se usa.")
    puerto_snmp = puerto("snmp_puerto", 161, "SNMP")
    puerto_consola = puerto("consola_puerto", 23 if protocolo == "telnet" else 22, "Consola")
    comunidad = texto("comunidad", 128, "Comunidad")
    usuario = texto("usuario", 64, "Usuario").strip()
    clave = texto("clave", 128, "Clave")
    if previo:
        mismo_lugar = previo["host"].lower() == host.lower()
        if not comunidad and previo["snmp"]["community"]:
            if not (mismo_lugar and previo["snmp"]["puerto"] == puerto_snmp):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Cambió la dirección o el puerto de la OLT: escribí de nuevo la comunidad.")
            comunidad = previo["snmp"]["community"]
        if protocolo and not clave and previo["consola"]["clave"] and usuario == previo["consola"]["usuario"]:
            if not (mismo_lugar and previo["consola"]["protocolo"] == protocolo and previo["consola"]["puerto"] == puerto_consola):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Cambió la dirección o la consola de la OLT: escribí de nuevo la clave.")
            clave = previo["consola"]["clave"]
    utc = e.get("utc", UTC_OLT)
    if isinstance(utc, bool) or not isinstance(utc, int) or not -720 <= utc <= 840:
        raise ApiError(HTTPStatus.BAD_REQUEST, "La hora de la OLT no es válida.")
    panel = e.get("panel")
    if panel is not None and (isinstance(panel, bool) or not isinstance(panel, int) or panel <= 0):
        raise ApiError(HTTPStatus.BAD_REQUEST, "La OLT del panel no es válida.")
    leer = e.get("leer", True)
    if not isinstance(leer, bool):
        raise ApiError(HTTPStatus.BAD_REQUEST, "leer tiene que ser true o false.")
    return {"id": (previo or {}).get("id") or secrets.token_hex(4), "nombre": nombre, "host": host, "modelo": modelo,
            "snmp": {"puerto": puerto_snmp, "community": comunidad},
            "consola": {"protocolo": protocolo, "puerto": puerto_consola,
                        "usuario": usuario if protocolo else "", "clave": clave if protocolo else ""},
            "utc": utc, "panel": panel, "leer": leer}


def leer_huawei(eq: dict, previa: dict = None, completa: bool = True, con_onts: bool = True) -> dict:
    """Una lectura por SNMP de una OLT Huawei: sus puertos (estado y tráfico), sus
    placas, la óptica de cada puerto PON y sus ONT (en línea o no, por qué cayó,
    cuánto recibe). Lo que cambia poco o cuesta leer (de quién es cada ONT, las
    potencias, las placas) se lee con completa=True; si no, se toma de `previa`.
    Lanza IntegracionError si la OLT no responde."""
    empezo = time.monotonic()
    notas = []
    with Snmp(eq["host"], eq["snmp"]["puerto"], eq["snmp"]["community"], plazo=PLAZO_LECTURA) as s:
        sistema = s.get([SYS_DESCR, SYS_NOMBRE, SYS_ENCENDIDA])
        ticks = sistema.get(SYS_ENCENDIDA)
        completa = completa or not previa

        def columna(base, **kw):
            return [(i, v) for i, v in s.recorrer(base, **kw)]

        # --- los puertos de las placas, con su estado y lo que pasó por cada uno
        if completa:
            puertos = {}
            for indice, nombre in columna(IF_NOMBRE, limite=6000):
                p = puerto_de_nombre(nombre)
                if p is not None and indice.isdigit():
                    puertos[int(indice)] = {"nombre": str(nombre).strip(), "tipo": p[0], "marco": p[1], "slot": p[2], "puerto": p[3]}
            for indice, v in columna(IF_VELOCIDAD, limite=6000):
                if indice.isdigit() and int(indice) in puertos and isinstance(v, int):
                    puertos[int(indice)]["velocidad"] = v
        else:
            puertos = {i: {k: p[k] for k in ("nombre", "tipo", "marco", "slot", "puerto", "velocidad") if k in p}
                       for i, p in previa["puertos"].items()}
        for base, campo in ((IF_ESTADO, "estado_n"), (IF_ENTRA, "entra_oct"), (IF_SALE, "sale_oct")):
            for indice, v in columna(base, limite=6000):
                if indice.isdigit() and int(indice) in puertos and isinstance(v, int):
                    puertos[int(indice)][campo] = v
        mono_if = time.monotonic()
        lapso = mono_if - previa["mono_if"] if previa and previa.get("mono_if") else None
        # Lo que pasó por cada puerto PON según la tabla de Huawei. Si la OLT no la contesta,
        # no se le vuelve a pedir hasta la próxima lectura completa.
        trafico_pon, sin_trafico_pon = {}, False
        if completa or not previa.get("sin_trafico_pon"):
            try:
                for col, campo in ((15, "entra_pon"), (30, "sale_pon")):
                    for indice, v in columna(f"{HW_PON_TRAFICO}.{col}", limite=2000):
                        if indice.isdigit() and isinstance(v, int):
                            trafico_pon.setdefault(int(indice), {})[campo] = v
            except IntegracionError:
                trafico_pon, sin_trafico_pon = {}, True
        else:
            sin_trafico_pon = True

        # --- las placas y la óptica de los puertos PON
        if completa:
            placas, optica = {}, {}
            try:
                nombres = columna(HW_SLOT + ".21", limite=400)
                if not any(nombre_placa(v) for _, v in nombres):
                    nombres = columna(HW_SLOT + ".3", limite=400)
                for indice, v in nombres:
                    marco, _, slot = indice.partition(".")
                    if marco == "0" and slot.isdigit() and nombre_placa(v):
                        placas[int(slot)] = {"nombre": nombre_placa(v)}
                for indice, v in columna(HW_SLOT + ".8", limite=400):
                    marco, _, slot = indice.partition(".")
                    if marco == "0" and slot.isdigit() and int(slot) in placas and isinstance(v, int):
                        placas[int(slot)]["estado"] = ESTADOS_SLOT.get(v, "otro")
            except IntegracionError as err:
                placas = {}
                notas.append(f"no entregó sus placas ({err})")
            if not placas and previa and previa.get("placas"):
                # Una tabla que no llega no borra el chasis: quedan las placas de la lectura anterior.
                placas = previa["placas"]
                notas.append("se muestran las placas de la lectura anterior"
                             + (f" ({previa['placas_de'][:16].replace('T', ' ')})" if previa.get("placas_de") else ""))
            try:
                # hwSlotWorkMode (1 principal, 2 de reserva; 255 no corresponde) y hwSlotTemperature (°C).
                for col, campo in ((6, "modo"), (13, "temperatura")):
                    for indice, v in columna(f"{HW_SLOT}.{col}", limite=400) if placas else []:
                        marco, _, slot = indice.partition(".")
                        if marco != "0" or not slot.isdigit() or int(slot) not in placas or not isinstance(v, int):
                            continue
                        if campo == "modo" and v in (1, 2):
                            placas[int(slot)]["modo"] = "activa" if v == 1 else "reserva"
                        elif campo == "temperatura" and -40 <= v <= 150:
                            placas[int(slot)]["temperatura"] = v
            except IntegracionError:
                pass  # sin eso, las placas se ven igual
            try:
                for col, campo, escala in ((4, "tx", 0.01), (1, "temperatura", 1), (2, "tension", 0.01), (3, "corriente", 1)):
                    for indice, v in columna(f"{HW_PON_OPTICA}.{col}", limite=2000):
                        if indice.isdigit() and isinstance(v, int) and v != SNMP_SIN_DATO and abs(v) < 100000:
                            optica.setdefault(int(indice), {})[campo] = round(v * escala, 2)
            except IntegracionError as err:
                notas.append(f"no entregó la óptica de sus puertos PON ({err})")
                if not optica and previa and previa.get("optica"):
                    optica = previa["optica"]
            # Si la OLT no nombra sus puertos como se espera ('GPON 0/1/0'), los PON salen igual
            # de su número de interfaz (los que tienen óptica son los puertos PON).
            for ifindex in optica:
                donde = puerto_gpon(ifindex) if ifindex not in puertos else None
                if donde:
                    marco, slot, numero_puerto = (int(x) for x in donde.split("/"))
                    puertos[ifindex] = {"nombre": f"GPON {donde}", "tipo": "pon", "marco": marco, "slot": slot,
                                        "puerto": numero_puerto}
        else:
            placas, optica = previa.get("placas", {}), previa.get("optica", {})

        # --- el tráfico: cuánto cambió cada contador desde la lectura anterior
        def ritmo(antes, ahora):
            if not lapso or lapso < 5 or antes is None or ahora is None or ahora < antes:
                return None
            return round((ahora - antes) * 8 / lapso)

        for i, p in puertos.items():
            antes = previa["puertos"].get(i, {}) if previa else {}
            estandar = [ritmo(antes.get(c + "_oct"), p.get(c + "_oct")) for c in ("entra", "sale")]
            if p["tipo"] == "pon":
                p.update(trafico_pon.get(i, {}))
            propio = [ritmo(antes.get(c + "_pon"), p.get(c + "_pon")) for c in ("entra", "sale")]
            # De un puerto PON vale la tabla de Huawei si se movió, o si los contadores estándar no dicen nada.
            p["entra"], p["sale"] = propio if any(propio) or all(v is None for v in estandar) else estandar

        # --- las ONT
        onts = {}
        if con_onts:
            for indice, v in columna(HW_ONT_CONTROL + ".15"):
                onts[indice] = {"en_linea": v == 1}
            try:
                # Desactivada en la OLT (ont deactivate): así cortaba el servicio el sistema viejo.
                for indice, v in columna(HW_ONT_CONTROL + ".1"):
                    if indice in onts and v == 2:
                        onts[indice]["desactivada"] = True
            except IntegracionError as err:
                notas.append(f"no dijo qué ONT están desactivadas ({err})")
            for indice, v in columna(HW_ONT_CONTROL + ".24"):
                if indice in onts and isinstance(v, int) and v > 0:
                    onts[indice]["causa"] = CAUSAS_HUAWEI.get(v) or f"causa {v}"
            for indice, v in s.recorrer(HW_ONT_CONTROL + ".23", crudo=True):
                if indice in onts:
                    onts[indice]["ultima_caida"] = fecha_snmp(v, eq.get("utc", UTC_OLT))
            anteriores = previa["onts"] if previa else {}
            if not completa and set(onts) - set(anteriores):
                completa = True  # apareció una ONT: hay que leer de quién es
            if completa:
                for indice, v in s.recorrer(HW_ONT_CONFIG + ".3", crudo=True):
                    if indice in onts:
                        onts[indice]["sn"] = sn_canonico(v.hex())
                for indice, v in columna(HW_ONT_CONFIG + ".9"):
                    if indice in onts:
                        onts[indice]["descripcion"] = texto_corto(v, 120)
                for indice, v in columna(HW_ONT_CONTROL + ".20"):
                    if indice in onts and isinstance(v, int) and 0 <= v < 100000:
                        onts[indice]["distancia"] = v
                try:
                    # La OLT le pregunta la potencia a cada ONT: va de a pocas y con más espera.
                    for indice, v in columna(HW_ONT_OPTICA + ".4", de_a=20, espera=10):
                        if indice in onts and isinstance(v, int) and v != SNMP_SIN_DATO and -6000 < v < 2000:
                            onts[indice]["rx"] = round(v / 100, 2)
                except IntegracionError as err:
                    notas.append(f"no entregó la potencia de las ONT ({err})")
            for indice, o in onts.items():
                antes = anteriores.get(indice, {})
                for campo in ("sn", "descripcion", "distancia", "rx"):
                    if campo not in o and campo in antes:
                        o[campo] = antes[campo]
        pedidos = s.pedidos
    return {"cuando": now_iso(), "mono": time.monotonic(), "mono_if": mono_if,
            "mono_completa": time.monotonic() if completa else (previa or {}).get("mono_completa"),
            "sistema": {"descripcion": texto_corto(sistema.get(SYS_DESCR), 200), "nombre": texto_corto(sistema.get(SYS_NOMBRE), 80),
                        "encendida_s": ticks // 100 if isinstance(ticks, int) else None},
            "puertos": puertos, "placas": placas, "optica": optica, "onts": onts, "con_onts": con_onts, "notas": notas,
            "sin_trafico_pon": sin_trafico_pon,
            "tardo": round(time.monotonic() - empezo, 1), "pedidos": pedidos}


def causa_directa(o: dict):
    """La causa de la caída de una ONT de una lectura directa: si está desactivada en la OLT, eso
    (con la causa que daba antes, si era otra)."""
    causa = o.get("causa")
    if not o.get("desactivada") or o.get("en_linea"):
        return causa
    if causa and tipo_causa(causa) != "corte":
        return f"desactivada en la OLT (antes: {causa})"
    return "desactivada en la OLT"


def medidas_directas(lectura: dict, nombre: str) -> list:
    """Las ONT de una lectura directa, como las del panel (medida_panel)."""
    out = []
    for indice, o in lectura["onts"].items():
        ifindex, _, ont = indice.rpartition(".")
        p = lectura["puertos"].get(int(ifindex)) if ifindex.isdigit() else None
        if p is not None and p["tipo"] == "pon":
            interfaz = f"{p['marco']}/{p['slot']}/{p['puerto']}"
        else:
            interfaz = puerto_gpon(int(ifindex)) if ifindex.isdigit() else None
        out.append({"fuente": "olt", "panel_id": None, "olt": nombre, "sn": o.get("sn"), "interfaz": interfaz,
                    "ont_id": int(ont) if ont.isdigit() else None, "estado": "online" if o.get("en_linea") else "offline",
                    "rx": o.get("rx"), "tx": None, "rx_estado": None, "cuando": lectura["cuando"],
                    "ultima_caida": o.get("ultima_caida"), "causa": causa_directa(o), "tecnologia": "gpon",
                    "descripcion": o.get("descripcion"), "distancia": o.get("distancia")})
    return out


def clave_puerto(tipo, marco, slot, puerto) -> str:
    return f"{tipo}:{marco}/{slot}/{puerto}"


def placas_de_lectura(lectura: dict) -> list:
    """Las placas de una lectura directa, con sus puertos, para dibujar el chasis."""
    por_slot = {slot: {"slot": slot, "nombre": p.get("nombre"), "estado": p.get("estado") or "normal", "detalle": None,
                       "rol": rol_placa(p.get("nombre")), "modo": p.get("modo"), "temperatura": p.get("temperatura"), "puertos": []}
                for slot, p in lectura.get("placas", {}).items()}
    sabidas = set(por_slot)  # los slots con placa, si la OLT entregó la tabla de sus placas
    for ifindex, p in sorted(lectura["puertos"].items()):
        if p["marco"] != 0:
            continue
        # La OLT lista los puertos de un slot aunque no tenga la placa puesta (la de control de
        # reserva): si se sabe qué placas hay y ahí no hay ninguna, no se inventa una.
        if sabidas and p["slot"] not in sabidas and p.get("estado_n") != 1:
            continue
        placa = por_slot.setdefault(p["slot"], {"slot": p["slot"], "nombre": None, "estado": "normal", "detalle": None,
                                                "rol": "pon" if p["tipo"] == "pon" else "uplink", "puertos": []})
        puerto = {"puerto": p["puerto"], "tipo": p["tipo"], "nombre": p["nombre"],
                  "clave": clave_puerto(p["tipo"], p["marco"], p["slot"], p["puerto"]),
                  "estado": ESTADOS_IF.get(p.get("estado_n"), "down"), "velocidad": p.get("velocidad"),
                  "entra": p.get("entra"), "sale": p.get("sale")}
        if p["tipo"] == "pon":
            puerto["interfaz"] = f"{p['marco']}/{p['slot']}/{p['puerto']}"
            puerto.update(lectura.get("optica", {}).get(ifindex, {}))
        placa["puertos"].append(puerto)
    out = sorted(por_slot.values(), key=lambda x: x["slot"])
    for placa in out:
        placa["puertos"].sort(key=lambda x: (x["tipo"], x["puerto"]))
    return out


def placas_de_panel(chasis, interfaces) -> list:
    """Las placas de una OLT según el panel (su chasis y sus interfaces)."""
    entero = lambda v: isinstance(v, int) and not isinstance(v, bool)  # noqa: E731
    roles = {"pon": "pon", "control": "control", "power": "energia", "uplink": "uplink", "gpio": "interfaz",
             "interface": "interfaz", "fan": "ventilador"}
    por_slot, vacios = {}, set()
    for b in (chasis.get("boards") if isinstance(chasis, dict) else None) or []:
        if not isinstance(b, dict) or not entero(b.get("slot_id")):
            continue
        nombre = texto_corto(b.get("board_name"), 20)
        puertos = [p for p in b.get("ports") or [] if isinstance(p, dict) and entero(p.get("port"))]
        if not nombre and not puertos:
            vacios.add(b["slot_id"])  # un slot vacío
            continue
        slot = b["slot_id"]
        rol = roles.get(str(b.get("role") or "").lower()) or rol_placa(nombre)
        por_slot[slot] = {"slot": slot, "nombre": nombre, "estado": estado_placa(b.get("status")),
                          "detalle": texto_corto(b.get("status"), 40), "rol": "pon" if rol == "otra" and puertos else rol,
                          "modo": modo_placa(b.get("status")),
                          "puertos": [{"puerto": p["port"], "tipo": "pon", "nombre": f"GPON 0/{slot}/{p['port']}",
                                       "clave": clave_puerto("pon", 0, slot, p["port"]), "interfaz": f"0/{slot}/{p['port']}",
                                       "estado": None, "velocidad": None, "entra": None, "sale": None} for p in puertos]}
    for i in interfaces if isinstance(interfaces, list) else []:
        if not isinstance(i, dict):
            continue
        p = puerto_de_nombre(i.get("if_name"))
        if p is None or p[1] != 0:
            continue
        tipo, _, slot, numero_puerto = p
        if slot in vacios and str(i.get("oper_status") or "").lower() != "up":
            continue  # los puertos de un slot sin placa (la de control de reserva): no se inventa una
        placa = por_slot.setdefault(slot, {"slot": slot, "nombre": None, "estado": "normal", "detalle": None,
                                           "rol": "pon" if tipo == "pon" else "uplink", "puertos": []})
        puerto = next((x for x in placa["puertos"] if x["tipo"] == tipo and x["puerto"] == numero_puerto), None)
        if puerto is None:
            puerto = {"puerto": numero_puerto, "tipo": tipo, "nombre": texto_corto(i.get("if_name"), 40),
                      "clave": clave_puerto(tipo, 0, slot, numero_puerto)}
            if tipo == "pon":
                puerto["interfaz"] = f"0/{slot}/{numero_puerto}"
            placa["puertos"].append(puerto)
        estado = str(i.get("oper_status") or "").lower()
        puerto.update({"estado": "up" if estado == "up" else "ausente" if estado == "notpresent" else "down",
                       "velocidad": i.get("speed_mbps") if entero(i.get("speed_mbps")) else None,
                       "entra": numero(i.get("in_bps")), "sale": numero(i.get("out_bps"))})
        if i.get("is_uplink") is True:
            puerto["uplink"] = True
    out = sorted(por_slot.values(), key=lambda x: x["slot"])
    for placa in out:
        placa["puertos"].sort(key=lambda x: (x["tipo"], x["puerto"]))
    return out


# --- probar la conexión (lo pide quien administra, desde el visor)

def texto_duracion(segundos) -> str:
    if not isinstance(segundos, (int, float)) or segundos < 0:
        return ""
    if segundos < 3600:
        return f"{round(segundos / 60)} min"
    if segundos < 2 * 86400:
        return f"{round(segundos / 3600)} h"
    return f"{round(segundos / 86400)} días"


def es_privada(host: str) -> bool:
    return bool(re.match(r"(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|127\.|169\.254\.)", host))


def pistas_snmp(eq: dict, desde: str) -> list:
    puerto = eq["snmp"]["puerto"]
    origen = (f"desde {desde}, que es la dirección de este servidor" if desde and es_privada(eq["host"])
              else "desde la IP pública con la que este servidor sale a internet")
    out = ["La comunidad: tiene que ser exactamente la de lectura de la OLT (se ve con «display snmp-agent community read»), "
           "y la OLT tiene que hablar SNMP v2c («snmp-agent sys-info version v2c»). Si la comunidad no coincide, la OLT no contesta nada.",
           f"El permiso: la OLT tiene que aceptar pedidos SNMP {origen}. Una Huawei que filtra SNMP por dirección "
           "(sysman firewall snmp) solo les contesta a los rangos que tiene permitidos: el de este servidor se agrega con "
           "«sysman ip-access snmp DESDE HASTA». Si la comunidad tiene una lista de acceso, que también lo incluya."]
    if not es_privada(eq["host"]):
        out.append(f"El camino: el router que está delante de la OLT tiene que dejar pasar UDP {puerto} hacia ella (un reenvío de puerto, mejor limitado a la IP de este servidor).")
    else:
        out.append(f"El camino: entre este servidor y la OLT no tiene que haber nada que corte UDP {puerto}.")
    return out


def probar_snmp(eq: dict) -> dict:
    """Lee por SNMP lo justo para saber si la OLT responde y qué entrega."""
    puerto = eq["snmp"]["puerto"]
    out = {"que": "snmp", "titulo": f"Lectura por SNMP (UDP {puerto})", "ok": False, "datos": [], "pistas": []}
    if not eq["snmp"]["community"]:
        out["texto"] = "Falta la comunidad de lectura."
        return out
    try:
        s = Snmp(eq["host"], puerto, eq["snmp"]["community"], plazo=28)
    except IntegracionError as err:
        out["texto"] = f"La dirección {eq['host']}: {err}."
        return out
    with s:
        desde = s.desde()
        empezo = time.monotonic()
        try:
            sistema = s.get([SYS_DESCR, SYS_NOMBRE, SYS_ENCENDIDA, SYS_OBJETO])
        except IntegracionError as err:
            out.update({"texto": f"La OLT {err}.", "pistas": pistas_snmp(eq, desde)})
            return out
        ms = round((time.monotonic() - empezo) * 1000)
        nombre = texto_corto(sistema.get(SYS_NOMBRE), 80)
        ticks = sistema.get(SYS_ENCENDIDA)
        out.update({"ok": True, "texto": f"Respondió en {ms} ms.", "nombre": nombre})
        if nombre:
            out["datos"].append(["Nombre", nombre])
        if texto_corto(sistema.get(SYS_DESCR), 120):
            out["datos"].append(["Equipo", texto_corto(sistema.get(SYS_DESCR), 120)])
        if re.fullmatch(r"[0-9.]{5,80}", str(sistema.get(SYS_OBJETO) or "")):
            out["datos"].append(["Identificador", sistema.get(SYS_OBJETO)])
        if isinstance(ticks, int):
            out["datos"].append(["Encendida", f"hace {texto_duracion(ticks // 100)}"])
        falta = []
        placas = []
        try:
            nombres = s.recorrer(HW_SLOT + ".21", limite=400)
            if not any(nombre_placa(v) for _, v in nombres):
                nombres = s.recorrer(HW_SLOT + ".3", limite=400)
            for indice, v in nombres:
                marco, _, slot = indice.partition(".")
                if marco == "0" and slot.isdigit() and nombre_placa(v):
                    placas.append({"slot": int(slot), "nombre": nombre_placa(v), "rol": rol_placa(nombre_placa(v))})
        except IntegracionError:
            pass
        if placas:
            out["datos"].append(["Placas", " · ".join(f"{p['nombre']} en {p['slot']}" for p in placas[:24])])
        else:
            falta.append("las placas")
        pon, primero = 0, None
        try:
            for indice, v in s.recorrer(IF_NOMBRE, limite=6000):
                p = puerto_de_nombre(v)
                if p is not None and p[0] == "pon":
                    pon += 1
                    primero = primero or (indice, f"{p[1]}/{p[2]}/{p[3]}")
                    if not any(x["slot"] == p[2] for x in placas):
                        placas.append({"slot": p[2], "nombre": None, "rol": "pon"})
        except IntegracionError:
            pass
        # El chasis: el que la OLT dice ser en su descripción o en su nombre y, si no lo dice (o no
        # alcanza: una MA5680T puede ser de 21 o de 19 pulgadas), el que sale de dónde tiene las placas.
        dice = f"{sistema.get(SYS_DESCR)} {nombre}".upper().replace(" ", "")
        modelo = next((m for m in MODELOS_OLT if m in dice), None)
        familia = modelo or next((f for f in ("MA5680T", "MA5600T") if f in dice), None)
        chasis = chasis_de(familia, placas)
        elegido = chasis_de(eq.get("modelo"), []) if eq.get("modelo") else None
        if chasis:
            out["modelo"] = modelo or modelo_de(chasis, f"{dice} {eq.get('modelo') or ''}")
            como = "lo dice la OLT" if modelo else "por dónde tiene las placas"
            otro = f"; el modelo elegido es otro: {nombre_modelo(eq['modelo'])}" if elegido and elegido != chasis else ""
            out["datos"].append(["Chasis", f"{nombre_modelo(out['modelo'])} ({como}{otro})"])
        elif familia and not elegido:
            out["datos"].append(["Chasis", f"dice ser una {familia}, pero sin sus placas de control y de energía no se sabe "
                                           "si es la de 21 o la de 19 pulgadas: elegí el modelo"])
        if pon:
            out["datos"].append(["Puertos PON", str(pon)])
        else:
            falta.append("los puertos PON")
        en_linea = None
        try:
            estados = s.recorrer(HW_ONT_CONTROL + ".15", limite=40000)
            if estados:
                en_linea = next((i for i, v in estados if v == 1), None)
                out["datos"].append(["ONT", f"{len(estados)} ({sum(1 for _, v in estados if v == 1)} en línea)"])
            else:
                falta.append("las ONT")
        except IntegracionError:
            falta.append("las ONT")
        try:
            if primero:
                tx = s.get([f"{HW_PON_OPTICA}.4.{primero[0]}"]).get(f"{HW_PON_OPTICA}.4.{primero[0]}")
                if isinstance(tx, int) and tx != SNMP_SIN_DATO:
                    out["datos"].append(["Potencia que emiten los puertos", f"sí: {db_texto(tx / 100)} dBm en {primero[1]}"])
            if en_linea:
                t = time.monotonic()
                rx = s.get([f"{HW_ONT_OPTICA}.4.{en_linea}"], espera=10).get(f"{HW_ONT_OPTICA}.4.{en_linea}")
                if isinstance(rx, int) and rx != SNMP_SIN_DATO:
                    out["datos"].append(["Potencia de las ONT", f"sí: una recibe {db_texto(rx / 100)} dBm (tardó {time.monotonic() - t:.1f} s en decirlo)".replace(".", ",")])
        except IntegracionError:
            pass
        if falta:
            out["parcial"] = True
            out["texto"] += f" Pero no entregó {', '.join(falta)}."
            out["pistas"] = ["Responde lo general y no las tablas de Huawei: la comunidad puede tener una vista limitada "
                             "(snmp-agent mib-view) o la OLT no es una Huawei de las que traza lee "
                             "(MA5800 y EA5800; MA5600T, MA5680T, MA5603T, MA5683T y MA5608T)."]
    return out


def leer_telnet(sock, hasta, plazo: float) -> str:
    """Lee de una sesión Telnet hasta que aparezca `hasta` o se venza el plazo,
    contestando que no a cada opción que el otro lado propone."""
    fin = time.monotonic() + plazo
    texto = b""
    while time.monotonic() < fin:
        sock.settimeout(max(0.05, fin - time.monotonic()))
        try:
            parte = sock.recv(4096)
        except socket.timeout:
            break
        if not parte:
            break
        limpio, i = bytearray(), 0
        while i < len(parte):
            b = parte[i]
            if b != 255 or i + 1 >= len(parte):
                limpio.append(b)
                i += 1
                continue
            orden = parte[i + 1]
            if orden in (251, 252, 253, 254) and i + 2 < len(parte):
                if orden == 253:  # DO -> WONT
                    sock.sendall(bytes([255, 252, parte[i + 2]]))
                elif orden == 251:  # WILL -> DONT
                    sock.sendall(bytes([255, 254, parte[i + 2]]))
                i += 3
            elif orden == 250:  # una subnegociación, hasta IAC SE
                j = parte.find(b"\xff\xf0", i)
                i = len(parte) if j < 0 else j + 2
            else:
                i += 2
        texto += bytes(limpio)
        if hasta.search(texto.decode("latin-1")):
            break
    return texto.decode("latin-1")


PIDE_USUARIO = re.compile(r"(user\s*name|login|usuario)\s*:\s*$", re.I)
PIDE_CLAVE = re.compile(r"(pass\s*word|clave)\s*:\s*$", re.I)
ENTRO = re.compile(r"^\s*([\w.\-()]{1,64})[>#]\s*$", re.M)  # la línea de comandos: 'MA5800-X17>'
NO_ENTRO = re.compile(r"invalid|incorrect|fail|denied|locked|reenter|upper limit", re.I)
FIN_INGRESO = re.compile(f"{ENTRO.pattern}|{NO_ENTRO.pattern}|{PIDE_USUARIO.pattern}", re.I | re.M)


def rechazo_consola(texto: str) -> str:
    if re.search(r"(?i)reenter|upper limit", texto):
        return "La OLT no dejó entrar: ese usuario ya tiene abiertas todas las sesiones que se le permiten."
    if re.search(r"(?i)locked", texto):
        return "La OLT no dejó entrar: el usuario está bloqueado (pasa después de varias claves equivocadas; se destraba solo en unos minutos)."
    return "La OLT no aceptó el usuario o la clave."


def probar_telnet(host: str, puerto: int, usuario: str, clave: str) -> dict:
    try:
        sock = socket.create_connection((host, puerto), timeout=8)
    except (OSError, UnicodeError) as err:
        return {"ok": False, "texto": f"El puerto {puerto} {motivo_de(err)}."}
    try:
        inicio = leer_telnet(sock, PIDE_USUARIO, 8)
        if not PIDE_USUARIO.search(inicio):
            return {"ok": False, "texto": "El puerto respondió, pero no pidió el usuario como lo hace una OLT."
                    if inicio.strip() else "El puerto se abre, pero no muestra nada."}
        if not usuario or not clave:
            return {"ok": True, "parcial": True, "texto": "Responde y pide el usuario. No se probó el ingreso: falta el usuario o la clave."}
        sock.sendall(usuario.encode("utf-8") + b"\r\n")
        if not PIDE_CLAVE.search(leer_telnet(sock, PIDE_CLAVE, 8)):
            return {"ok": False, "texto": "Pidió el usuario, pero después no pidió la clave."}
        sock.sendall(clave.encode("utf-8") + b"\r\n")
        fin = leer_telnet(sock, FIN_INGRESO, 12)
        if NO_ENTRO.search(fin) or PIDE_USUARIO.search(fin):
            return {"ok": False, "texto": rechazo_consola(fin)}
        m = ENTRO.search(fin)
        if not m:
            return {"ok": False, "texto": "Aceptó la conexión, pero no llegó a la línea de comandos."}
        try:  # se sale prolijo: una sesión que queda abierta le ocupa un lugar a la OLT
            sock.sendall(b"quit\r\n")
            leer_telnet(sock, re.compile(r"\(y/n\)"), 2)
            sock.sendall(b"y\r\n")
            leer_telnet(sock, re.compile(r"$^"), 0.5)
        except OSError:
            pass
        return {"ok": True, "texto": f"Entró con el usuario «{usuario}» (la OLT respondió «{m.group(1)}») y salió."}
    except OSError as err:
        return {"ok": False, "texto": f"La sesión se cortó: {motivo_de(err)}."}
    finally:
        sock.close()


_SSH_VIEJOS = None  # los algoritmos viejos que este cliente ssh todavía tiene (los usan las OLT con años)


def opciones_ssh(ssh: str) -> list:
    global _SSH_VIEJOS
    if _SSH_VIEJOS is None:
        out = []
        for consulta, opcion, viejos in (
                ("kex", "KexAlgorithms", ("diffie-hellman-group14-sha1", "diffie-hellman-group-exchange-sha1", "diffie-hellman-group1-sha1")),
                ("key", "HostKeyAlgorithms", ("ssh-rsa",)),
                ("cipher", "Ciphers", ("aes128-cbc", "aes256-cbc", "3des-cbc")),
                ("mac", "MACs", ("hmac-sha1",))):
            try:
                hay = subprocess.run([ssh, "-Q", consulta], capture_output=True, timeout=5, check=False).stdout.decode("ascii", "replace").split()
            except (OSError, subprocess.SubprocessError):
                hay = []
            sirven = [a for a in viejos if a in hay]
            if sirven:
                out += ["-o", f"{opcion}=+{','.join(sirven)}"]
        _SSH_VIEJOS = out
    return _SSH_VIEJOS


def probar_ssh(host: str, puerto: int, usuario: str, clave: str) -> dict:
    try:
        with socket.create_connection((host, puerto), timeout=8) as sock:
            sock.settimeout(8)
            cartel = sock.recv(255).decode("latin-1", "replace").strip().split("\n")[0].strip()
    except (OSError, UnicodeError) as err:
        return {"ok": False, "texto": f"El puerto {puerto} {motivo_de(err)}."}
    if not cartel.startswith("SSH-"):
        return {"ok": False, "texto": f"El puerto {puerto} respondió, pero no habla SSH."}
    if not usuario or not clave:
        return {"ok": True, "parcial": True, "texto": f"Responde ({cartel[:60]}). No se probó el ingreso: falta el usuario o la clave."}
    ssh = shutil.which("ssh")
    if not ssh:
        return {"ok": True, "parcial": True, "texto": f"Responde ({cartel[:60]}). No se pudo probar el ingreso: este servidor no tiene el cliente ssh.",
                "pistas": ["En el servidor: apt install openssh-client"]}
    carpeta = tempfile.mkdtemp(prefix="traza-ssh-")
    try:
        guion = os.path.join(carpeta, "clave")
        with open(guion, "w", encoding="ascii") as fh:
            fh.write('#!/bin/sh\nprintf \'%s\\n\' "$TRAZA_CLAVE_OLT"\n')
        os.chmod(guion, 0o700)
        # La clave va por el entorno del proceso (no por la línea de comandos, que se ve con ps).
        entorno = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": carpeta, "LANG": "C", "DISPLAY": "traza:0",
                   "SSH_ASKPASS": guion, "SSH_ASKPASS_REQUIRE": "force", "TRAZA_CLAVE_OLT": clave}
        orden = [ssh, "-F", "/dev/null", "-p", str(puerto), "-l", usuario, "-tt",
                 "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "GlobalKnownHostsFile=/dev/null",
                 "-o", "PreferredAuthentications=password,keyboard-interactive", "-o", "PubkeyAuthentication=no",
                 "-o", "NumberOfPasswordPrompts=1", "-o", "ConnectTimeout=10", "-o", "LogLevel=VERBOSE",
                 *opciones_ssh(ssh), "--", host]
        try:
            p = subprocess.run(orden, input=b"\nquit\ny\nexit\n", capture_output=True, timeout=22, env=entorno,
                               start_new_session=True, check=False)
            salida, errores = p.stdout, p.stderr
        except subprocess.TimeoutExpired as err:
            salida, errores = err.stdout or b"", err.stderr or b""
        except OSError as err:
            return {"ok": False, "texto": f"No se pudo usar el cliente ssh del servidor: {err.strerror or err}."}
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    salida, errores = salida.decode("latin-1", "replace"), errores.decode("latin-1", "replace")
    if "Authenticated to" in errores:
        m = ENTRO.search(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", salida).replace("\r", ""))
        return {"ok": True, "texto": f"Entró con el usuario «{usuario}»" + (f" (la OLT respondió «{m.group(1)}»)" if m else "") + " y salió."}
    if re.search(r"(?i)permission denied|authentication fail|too many authentication", errores):
        return {"ok": False, "texto": rechazo_consola(errores + salida)}
    if re.search(r"(?i)no matching|unable to negotiate", errores):
        return {"ok": False, "texto": "La OLT habla un SSH que el cliente de este servidor ya no acepta (algoritmos viejos).",
                "pistas": ["Probá por Telnet, o actualizá el SSH de la OLT."]}
    ultima = next((ln.strip() for ln in reversed(errores.splitlines()) if ln.strip()), "")
    return {"ok": False, "texto": f"No se pudo entrar por SSH{': ' + ultima[:160] if ultima else ''}."}


def probar_consola(eq: dict) -> dict:
    c = eq["consola"]
    nombre = {"ssh": "SSH", "telnet": "Telnet"}[c["protocolo"]]
    out = {"que": "consola", "titulo": f"Consola por {nombre} (TCP {c['puerto']})", "datos": [], "pistas": []}
    out.update((probar_ssh if c["protocolo"] == "ssh" else probar_telnet)(eq["host"], c["puerto"], c["usuario"], c["clave"]))
    if not out["ok"] and not out["pistas"] and "puerto" in out.get("texto", "").lower():
        out["pistas"] = [f"Que la OLT tenga habilitado {nombre} y que nada corte TCP {c['puerto']} entre este servidor y ella"
                         + ("." if es_privada(eq["host"]) else " (en el router que está delante, un reenvío de puerto limitado a la IP de este servidor).")]
    return out


def probar_equipo(eq: dict) -> dict:
    """Las pruebas de conexión de un equipo, a la vez: la lectura por SNMP y, si se cargó, la consola."""
    tareas = [_HILOS.submit(probar_snmp, eq)]
    if eq["consola"]["protocolo"]:
        tareas.append(_HILOS.submit(probar_consola, eq))
    pruebas = []
    for tarea, que in zip(tareas, ("snmp", "consola")):
        try:
            pruebas.append(tarea.result(timeout=45))
        except FuturesTimeout:
            pruebas.append({"que": que, "titulo": "Lectura por SNMP" if que == "snmp" else "Consola", "ok": False,
                            "texto": "La prueba tardó demasiado.", "datos": [], "pistas": []})
    snmp = pruebas[0]
    return {"pruebas": pruebas, "detectado": {"nombre": snmp.get("nombre"), "modelo": snmp.get("modelo")}}


class Integraciones:
    """Lo que traza lee de Wispro y del panel de la OLT, red por red, con caché."""

    def __init__(self, ruta: str):
        self.ruta = ruta
        self._candado = threading.Lock()
        self._config = {}
        self._firma = None
        self._cache = {}  # clave -> (cuando, valor)
        self._fallas = {}  # clave -> (cuando, IntegracionError)
        self._candados = {}
        self._lecturas = {}  # (red, id del equipo) -> {lectura, error, firma, intento, leyendo}: lo leído directo de cada OLT
        self._escritura = threading.Lock()  # un cambio de integraciones.json por vez
        self._probando = threading.Lock()  # y una prueba de conexión por vez
        self.despertar = threading.Event()  # para que el lector de las OLT no espere a su turno
        self.tras_lectura = None  # (eq, lectura) -> None: lo llama cada lectura directa buena (el detector de cortes)
        self._sinc_candados = {}  # red -> candado de la sincronización (no se borra al releer la configuración)
        self._altas = {}  # (red, contrato) -> {"haciendo", "falla"}: las altas que se están haciendo
        self._altas_red = {}  # red -> candado: los cambios del MikroTik se aplican de a un alta
        self._wifi = {}  # (red, contrato) -> {"haciendo", "falla", "confirmado"}: los cambios de WiFi
        self._espera_proxima = {}  # clave de wifi-espera.json -> cuándo volver a buscar esa ONT
        self.despertar_wifi = threading.Event()  # la app vio la ONT en el ACS: no se espera al próximo turno
        self._acs = None  # (lo que dice acs.json, Acs)
        self._sinc_ultima = {}  # red -> resultado de la última vuelta de la sincronización con Wispro

    # --- configuración (se relee sola cuando cambia el archivo)
    def config(self) -> dict:
        try:
            st = os.stat(self.ruta)
            firma = (st.st_mtime_ns, st.st_size, st.st_ino)
        except OSError:
            firma = None
        with self._candado:
            if firma != self._firma:
                data = {}
                if firma is not None:
                    try:
                        with open(self.ruta, encoding="utf-8") as fh:
                            data = json.load(fh)
                    except (OSError, ValueError) as err:
                        log.warning("no se pudo leer %s: %s", self.ruta, err)
                self._config = data if isinstance(data, dict) else {}
                self._firma = firma
                # Lo leído con la configuración anterior no sirve (las claves de la caché
                # llevan la firma, así que tampoco lo que esté leyéndose ahora).
                self._cache.clear()
                self._fallas.clear()
                self._candados.clear()
            return self._config

    def de_red(self, red_id: int) -> dict:
        redes = self.config().get("redes")
        cfg = redes.get(str(red_id)) if isinstance(redes, dict) else None
        return cfg if isinstance(cfg, dict) else {}

    def wispro(self, red_id: int):
        c = self.de_red(red_id).get("wispro")
        if isinstance(c, dict) and isinstance(c.get("token"), str) and c["token"].strip():
            return Wispro(c["token"].strip(), c.get("url") or WISPRO_URL)
        return None

    def panel(self, red_id: int):
        c = self.de_red(red_id).get("panel")
        if isinstance(c, dict) and isinstance(c.get("url"), str) and c["url"].startswith(("http://", "https://")):
            return Panel(c["url"], c.get("olts"))
        return None

    def equipos(self, red_id: int) -> list:
        """Las OLT cargadas en una red (con su comunidad y su clave: no salen de acá)."""
        lista = self.de_red(red_id).get("olts")
        out, vistos = [], set()
        for e in lista if isinstance(lista, list) else []:
            eq = equipo_de(e, red_id)
            if eq is not None and eq["id"] not in vistos:
                vistos.add(eq["id"])
                out.append(eq)
        return out[:MAX_OLTS_RED]

    @staticmethod
    def se_lee(eq: dict) -> bool:
        return bool(eq["leer"] and eq["host"] and eq["snmp"]["community"])

    def directas(self, red_id: int) -> list:
        """Las OLT de una red cuyas ONT lee traza por su cuenta (las que no vienen del panel)."""
        con_panel = self.panel(red_id) is not None
        return [e for e in self.equipos(red_id) if self.se_lee(e) and not (con_panel and e["panel"] is not None)]

    def lee_olt(self, red_id: int) -> bool:
        """La red tiene de dónde leer su OLT: el panel o una OLT cargada con su comunidad."""
        return self.panel(red_id) is not None or bool(self.directas(red_id))

    def estado(self, red_id: int) -> dict:
        # "panel": hay lecturas de la OLT, vengan del panel o de leerla directo (el visor pregunta por esto).
        return {"wispro": self.wispro(red_id) is not None, "panel": self.lee_olt(red_id)}

    def olvidar(self, clave):
        """Lo guardado de una clave deja de valer (cambió lo que se lee directo)."""
        with self._candado:
            self._cache.pop((self._firma,) + clave, None)
            self._fallas.pop((self._firma,) + clave, None)

    # --- las OLT que se leen directo: las lee un hilo aparte (lector_olts) y acá queda lo último
    def leer_directas(self, red_ids, minimo: float = LECTURA_S - 3) -> int:
        """Lee por SNMP las OLT a las que les toca (las que no se leyeron en los
        últimos `minimo` segundos): el estado de las ONT cada vez; todo lo demás,
        cada OPTICA_S. Devuelve a cuántas les tocó."""
        ahora = time.monotonic()
        red_ids = list(red_ids)
        tareas, vivos = [], set()
        for r in red_ids:
            con_panel = self.panel(r) is not None
            for eq in self.equipos(r):
                if not self.se_lee(eq):
                    continue
                clave = (r, eq["id"])
                vivos.add(clave)
                vinculado = con_panel and eq["panel"] is not None
                firma = (eq["host"], eq["snmp"]["puerto"], eq["snmp"]["community"], eq["utc"], vinculado)
                with self._candado:
                    e = self._lecturas.get(clave)
                    if e is None or e["firma"] != firma:
                        e = self._lecturas[clave] = {"lectura": None, "error": None, "firma": firma, "intento": None, "leyendo": False}
                    if e["leyendo"] or (e["intento"] is not None and ahora - e["intento"] < minimo):
                        continue
                    e["leyendo"], e["intento"] = True, ahora
                tareas.append((r, _HILOS_OLT.submit(self._leer_directa, eq, e, vinculado)))
        with self._candado:
            for clave in [k for k in self._lecturas if k[0] in red_ids and k not in vivos]:
                del self._lecturas[clave]
        wait([t for _, t in tareas], timeout=PLAZO_LECTURA + 30)
        for r in {r for r, _ in tareas}:
            self.olvidar(("panel", r))
        return len(tareas)

    # Las placas de cada OLT de la última lectura que las trajo, guardadas en disco: si la API se
    # reinicia y la OLT no entrega la tabla de sus placas en la primera lectura, el chasis se
    # sigue viendo dibujado (con la aclaración).
    def _ruta_placas(self) -> str:
        return os.path.join(os.path.dirname(os.path.abspath(self.ruta)), "olt-placas.json")

    def _placas_guardadas(self) -> dict:
        try:
            with open(self._ruta_placas(), encoding="utf-8") as fh:
                datos = json.load(fh)
            return datos if isinstance(datos, dict) else {}
        except (OSError, ValueError):
            return {}

    def _guardar_placas(self, eq: dict, lectura: dict):
        placas = lectura.get("placas") or {}
        if not placas:
            return
        clave = f"{eq['id']}@{eq['host']}"
        datos = self._placas_guardadas()
        nuevo = {"cuando": lectura["cuando"], "placas": {str(k): v for k, v in placas.items()}}
        if datos.get(clave, {}).get("placas") == nuevo["placas"]:
            return
        datos[clave] = nuevo
        ruta = self._ruta_placas()
        try:
            tmp = f"{ruta}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(datos, fh, ensure_ascii=False)
            os.replace(tmp, ruta)
        except OSError as err:
            log.warning("no se pudieron guardar las placas de %s: %s", eq["nombre"], err)

    def _leer_directa(self, eq: dict, e: dict, vinculado: bool):
        previa = e["lectura"]
        if previa is None:
            guardadas = self._placas_guardadas().get(f"{eq['id']}@{eq['host']}")
            if guardadas and guardadas.get("placas"):
                # (la lectura anterior a reiniciar la API: solo sus placas, para no perder el chasis)
                previa = {"placas": {int(k): v for k, v in guardadas["placas"].items() if str(k).isdigit()},
                          "placas_de": guardadas.get("cuando"), "solo_placas": True, "puertos": {}, "onts": {}}
        completa = (previa is None or previa.get("mono_completa") is None
                    or time.monotonic() - previa["mono_completa"] >= OPTICA_S - 5)
        lectura, error = None, None
        try:
            # De una OLT que también está en el panel se leen solo las placas y los puertos: sus ONT las da el panel.
            if previa is not None and previa.get("solo_placas"):
                completa = True
            lectura = leer_huawei(eq, previa, completa, con_onts=not vinculado)
            if lectura.get("placas") and not any("lectura anterior" in n for n in lectura["notas"]):
                self._guardar_placas(eq, lectura)
        except IntegracionError as err:
            error = str(err)
        except Exception:  # noqa: BLE001 - una lectura rara no tiene que voltear al lector
            log.exception("leyendo la OLT %s", eq["nombre"])
            error = "hubo un error al leerla"
        with self._candado:
            if lectura is not None:
                e["lectura"] = lectura
            e["error"], e["leyendo"] = error, False
        if lectura is not None and self.tras_lectura is not None:
            try:
                self.tras_lectura(eq, lectura)
            except Exception:  # noqa: BLE001 - anotar los cortes no tiene que voltear al lector
                log.exception("anotando los cortes de la OLT %s", eq["nombre"])

    def lectura_de(self, red_id: int, eq_id: str) -> dict:
        """{lectura, error} de una OLT que se lee directo (lectura None si todavía no hay o es muy vieja)."""
        with self._candado:
            e = self._lecturas.get((red_id, eq_id))
            lectura, error = (e["lectura"], e["error"]) if e else (None, None)
        if lectura is not None and time.monotonic() - lectura["mono"] > VIEJA_LECTURA_S:
            lectura = None
        return {"lectura": lectura, "error": error, "intentada": bool(e and e["intento"] is not None and not e["leyendo"])}

    # --- caché
    def _guardado(self, clave, vive: float, traer, refrescar=False, respaldo=False, plazo: float = PLAZO_DATOS):
        """Lo que devuelve traer(), guardado `vive` segundos. Si dos pedidos quieren
        lo mismo a la vez, el segundo espera al primero (hasta `plazo`). Una falla
        se recuerda VIVE_FALLA segundos para no hacer esperar a cada ficha. Con
        respaldo=True devuelve (valor, falla): si traerlo falla y hay un valor
        anterior bueno, ese, con la falla para avisarla."""
        pedido = time.monotonic()
        clave = (self._firma,) + clave
        with self._candado:
            candado = self._candados.setdefault(clave, threading.Lock())

        def fallar(err):
            with self._candado:
                hit = self._cache.get(clave)
            if respaldo and hit:
                return hit[1], err
            raise IntegracionError(str(err), err.codigo)

        if not candado.acquire(timeout=plazo):
            return fallar(IntegracionError("está tardando en responder"))
        try:
            with self._candado:
                hit, falla = self._cache.get(clave), self._fallas.get(clave)
            ahora = time.monotonic()
            if hit and (hit[0] >= pedido or (ahora - hit[0] < vive and not (refrescar and ahora - hit[0] >= REFRESCO_MINIMO))):
                return (hit[1], None) if respaldo else hit[1]
            if falla and (falla[0] >= pedido or (ahora - falla[0] < VIVE_FALLA and not (refrescar and ahora - falla[0] >= 3))):
                return fallar(falla[1])
            try:
                valor = traer()
            except IntegracionError as err:
                with self._candado:
                    self._fallas[clave] = (time.monotonic(), err)
                return fallar(err)
            with self._candado:
                self._cache[clave] = (time.monotonic(), valor)
                self._fallas.pop(clave, None)
            return (valor, None) if respaldo else valor
        finally:
            candado.release()

    def _ultimo(self, clave):
        """Lo último bueno que se leyó (sin esperar a una lectura en curso)."""
        hit = self._ultimo_con_edad(clave)
        return hit[0] if hit else None

    def _ultimo_con_edad(self, clave):
        """(lo último bueno que se leyó, hace cuántos segundos) o None."""
        with self._candado:
            hit = self._cache.get((self._firma,) + clave)
        return (hit[1], time.monotonic() - hit[0]) if hit else None

    def datos_wispro(self, red_id: int, refrescar=False):
        """(DatosWispro, falla): la falla, si se devuelve una lectura anterior."""
        w = self.wispro(red_id)
        if w is None:
            return None

        return self._guardado(("wispro", red_id), VIVE_WISPRO, lambda: self._traer_wispro(w), refrescar, respaldo=True)

    @staticmethod
    def _traer_wispro(w) -> "DatosWispro":
        pedidos = {k: _HILOS_WISPRO.submit(w.todo, f"/{k}") for k in ("naps", "contracts", "clients", "olts")}
        naps, contratos, clientes = (pedidos[k].result() for k in ("naps", "contracts", "clients"))
        try:
            olts = pedidos["olts"].result()
        except IntegracionError:
            olts = []
        return DatosWispro(naps, contratos, clientes, olts)

    def wispro_fresco(self, red_id: int):
        """(Wispro, DatosWispro) leídos ahora mismo (sin caché: la sincronización y las
        escrituras no trabajan sobre algo viejo); queda guardado para el visor. Una
        falla se lanza (IntegracionError)."""
        w = self.wispro(red_id)
        if w is None:
            raise IntegracionError("la red no está conectada con Wispro")
        dw = self._traer_wispro(w)
        with self._candado:
            self._cache[(self._firma, "wispro", red_id)] = (time.monotonic(), dw)
            self._fallas.pop((self._firma, "wispro", red_id), None)
        return w, dw

    @staticmethod
    def _leer_panel(p: Panel):
        """Del panel: sus OLT, las ONT de las de esta red, los umbrales y, de cada
        una, sus placas y sus puertos (de dónde sale el dibujo del chasis)."""
        olts = p.olts()
        por_id = {o.get("id"): o for o in olts}
        ids = p.olts_red
        if not ids:
            # Sin decir cuáles, solo si hay una sola: el panel puede tener OLTs de otras empresas.
            if len(olts) != 1:
                raise IntegracionError("tiene varias OLT y no se indicó cuál es de esta red "
                                       "(sudo /srv/ftth/bin/integraciones panel RED URL --olt N)")
            ids = [olts[0].get("id")]
        for i in ids:
            if i not in por_id:
                raise IntegracionError(f"no tiene la OLT {i}")
        onts = {i: p.onts(i) for i in ids}
        try:
            umbrales = p.umbrales()
        except IntegracionError:
            umbrales = None
        fuentes = []
        for i in ids:
            o = por_id[i]
            try:
                chasis, interfaces = p.chasis(i), p.interfaces(i)
            except IntegracionError:
                chasis, interfaces = None, None  # un panel que no las entrega: se sigue sin el dibujo
            # Lo último que el panel pudo leer de la OLT y, si después falló, por qué.
            leyo, fallo = momento(o.get("last_poll_at")), momento(o.get("last_error_at"))
            error = texto_corto(o.get("last_error"), 160) if o.get("last_error") and (leyo is None or (fallo or 0) >= leyo) else None
            fuentes.append({"origen": "panel", "panel": i, "nombre": texto_corto(o.get("name"), 80) or f"OLT {i}",
                            "modelo": texto_corto(o.get("model"), 40), "firmware": texto_corto(o.get("firmware"), 60),
                            "host": texto_corto(o.get("host"), 253), "leido": texto_corto(o.get("last_poll_at"), 40),
                            "error": f"el panel no puede leerla: {error}" if error else None,
                            "placas": placas_de_panel(chasis, interfaces)})
        return olts, onts, umbrales, fuentes

    def datos_panel(self, red_id: int, refrescar=False):
        """(DatosPanel, falla), como datos_wispro: las ONT de las OLT de la red, las
        del panel y las de las OLT que se leen directo (lo último que leyó el lector)."""
        p = self.panel(red_id)
        directas = self.directas(red_id)
        if p is None and not directas:
            return None
        if refrescar and directas:
            self.despertar.set()

        def traer():
            olts, onts, umbrales, fuentes, avisos, falla = [], {}, None, [], [], None
            if p is not None:
                try:
                    olts, onts, umbrales, fuentes = self._leer_panel(p)
                except IntegracionError as err:
                    if not directas:
                        raise
                    falla = err
                    avisos.append(f"Panel de la OLT: {err}.")
            extra = []
            for eq in directas:
                e = self.lectura_de(red_id, eq["id"])
                lectura = e["lectura"]
                fuente = {"origen": "directa", "id": eq["id"], "nombre": eq["nombre"], "modelo": eq["modelo"] or None,
                          "placas": [], "leido": None, "error": e["error"]}
                if lectura is None:
                    avisos.append(f"{eq['nombre']}: {e['error']}." if e["error"] else f"{eq['nombre']}: se está leyendo por primera vez.")
                else:
                    fuente.update({"placas": placas_de_lectura(lectura), "leido": lectura["cuando"], "notas": lectura["notas"],
                                   "encendida_s": lectura["sistema"]["encendida_s"], "descripcion": lectura["sistema"]["descripcion"]})
                    extra.append((eq["nombre"], medidas_directas(lectura, eq["nombre"])))
                    if e["error"]:
                        avisos.append(f"{eq['nombre']}: {e['error']}; se muestra lo leído {hace_texto(lectura['cuando'])}.")
                    for nota in lectura["notas"]:
                        avisos.append(f"{eq['nombre']}: {nota}.")
                fuentes.append(fuente)
            if falla is not None and not extra:
                raise falla
            return DatosPanel(olts, onts, umbrales, fuentes, extra, avisos)

        return self._guardado(("panel", red_id), VIVE_PANEL, traer, refrescar, respaldo=True)

    def historia(self, red_id: int, panel_id: int, refrescar=False):
        p = self.panel(red_id)
        if p is None:
            raise IntegracionError("ya no está configurado")
        return self._guardado(("historia", red_id, panel_id), VIVE_HISTORIA, lambda: p.historia(panel_id), refrescar)

    def en_vivo(self, red_id: int, contrato_id: str, w: Wispro):
        return self._guardado(("vivo", red_id, contrato_id), VIVE_EN_VIVO, lambda: w.estado_ont(contrato_id))

    def en_vivo_guardado(self, red_id: int, contrato_id):
        with self._candado:
            hit = self._cache.get((self._firma, "vivo", red_id, contrato_id))
        if hit and isinstance(hit[1], dict) and "error" not in hit[1] and time.monotonic() - hit[0] < MUESTRA_EN_VIVO:
            return hit[1]
        return None

    def _leer(self, red_id: int, refrescar: bool, out: dict):
        """Wispro y el panel a la vez, esperando a lo sumo PLAZO_DATOS. Lo que falla
        o tarda queda anotado en out["errores"]; si hay una lectura anterior, se usa."""
        tareas = {}
        if self.wispro(red_id) is not None:
            tareas["wispro"] = _HILOS.submit(self.datos_wispro, red_id, refrescar)
        if self.lee_olt(red_id):
            tareas["panel"] = _HILOS.submit(self.datos_panel, red_id, refrescar)
        wait(list(tareas.values()), timeout=PLAZO_DATOS)
        res = {}
        for nombre, etiqueta in (("wispro", "Wispro"), ("panel", "Panel de la OLT")):
            tarea = tareas.get(nombre)
            res[nombre] = None
            if tarea is None:
                continue
            if not tarea.done():
                anterior = self._ultimo((nombre, red_id))
                out["errores"].append(f"{etiqueta}: está tardando en responder"
                                      + (f"; se muestra lo leído {hace_texto(anterior.cuando)}." if anterior else
                                         "; probá «Actualizar» en un momento."))
                res[nombre] = anterior
                continue
            try:
                valor, falla = tarea.result()
            except IntegracionError as err:
                out["errores"].append(f"{etiqueta}: {err}.")
                continue
            if falla:
                out["errores"].append(f"{etiqueta}: {falla}; se muestra lo leído {hace_texto(valor.cuando)}.")
            out["errores"].extend(getattr(valor, "avisos", ()))
            res[nombre] = valor
        return res["wispro"], res["panel"]

    def agenda_tecnicos(self, red_id: int, refrescar: bool) -> dict:
        """Las órdenes y los reclamos abiertos de Wispro, con la ficha de cada cliente."""
        out = {"configurada": self.estado(red_id), "errores": [], "leido": None, "empleados": [], "ordenes": [], "reclamos": []}
        w = self.wispro(red_id)
        if w is None:
            return out
        agenda = _HILOS.submit(self._guardado, ("tecnicos", red_id), VIVE_AGENDA, lambda: DatosAgenda(w), refrescar, True)
        dw, dp = self._leer(red_id, False, out)
        try:
            da, falla = agenda.result(timeout=PLAZO_DATOS)
        except FuturesTimeout:
            da, falla = self._ultimo(("tecnicos", red_id)), IntegracionError("está tardando en responder")
        except IntegracionError as err:
            da, falla = None, err
        if falla is not None:
            out["errores"].append(f"Wispro, órdenes y reclamos: {falla}"
                                  + (f"; se muestra lo leído {hace_texto(da.cuando)}." if da is not None else "."))
        if da is not None:
            out["errores"].extend(da.avisos)
            out.update(agenda_json(da, FichasTecnicos(dw, dp), self._contratos_anotados(red_id)))
        return out

    # --- lo que la app escribe: notas y cierre de una orden

    def _abierto(self, red_id: int, ref: str, fresca: bool):
        """(Wispro, la agenda, la orden o None, el reclamo o None) si es de esta red y sigue abierto;
        si no, no se escribe nada."""
        w = self.wispro(red_id)
        if w is None:
            raise ApiError(HTTPStatus.CONFLICT, "Esta red no está conectada con Wispro.")
        da = DatosAgenda(w) if fresca else self._guardado(("tecnicos", red_id), VIVE_AGENDA, lambda: DatosAgenda(w))
        o = next((o for o in da.ordenes if o.get("id") == ref), None)
        r = next((r for r in da.reclamos if r.get("id") == ref and reclamo_abierto(r)), None)
        if o is None and r is None:
            if da.sin_ordenes or da.sin_reclamos:
                raise IntegracionError("no entregó las órdenes o los reclamos")
            raise ApiError(HTTPStatus.CONFLICT, "Ya no está abierto en Wispro. Actualizá la lista.")
        return w, da, o, r

    def orden_tecnicos(self, red_id: int, ref: str, fotos: Fotos) -> dict:
        """Lo que ya se cargó en una orden o un reclamo, esté abierto o no."""
        out = {"errores": [], "notas": [], "fotos": fotos.lista(red_id, ref), "abierta": False}
        w = self.wispro(red_id)
        if w is None:
            return out
        o = r = cerrado = None
        try:
            _, _, o, r = self._abierto(red_id, ref, False)
            out["abierta"] = True
        except (ApiError, IntegracionError):
            try:
                cerrado = next((x for x in w.todo("/help_desk/issues") if x.get("id") == ref), None)
            except IntegracionError:
                pass
        if cerrado is not None:  # lo que se anotó en un reclamo está en su descripción
            texto = texto_plano(cerrado.get("description"), 20_000)
            out["notas"] = [{"id": ref, "texto": texto, "cuando": texto_corto(cerrado.get("closed_at"), 40)}] if texto else []
        elif r is None:
            notas = o.get("feedbacks") if o else None
            if not isinstance(notas, list):
                try:
                    # Sin paginar: con page y per_page, Wispro contestó 500 (28/12/2026).
                    notas = w.get(f"/order/orders/{ref}/feedbacks").get("data")
                except IntegracionError:
                    out["errores"].append("Wispro no entregó las notas de esta orden: se ven en Wispro.")
            out["notas"] = [{"id": n.get("id"), "texto": texto_plano(n.get("body"), MAX_NOTA + 500),
                             "cuando": texto_corto(n.get("created_at"), 40)}
                            for n in (notas if isinstance(notas, list) else []) if isinstance(n, dict) and n.get("body")]
            out["notas"].sort(key=lambda n: momento(n["cuando"]) or 0)
        return out

    def escribir_tecnicos(self, red_id: int, ref: str, texto: str, tecnico, usuario: str, enlace: str, resultado=None) -> list:
        """Una nota en una orden o un reclamo o, con resultado, su cierre (success o failure en una
        orden, closed en un reclamo). Se manda una sola vez: si Wispro no contesta, no se sabe si
        lo hizo, y repetirlo lo cargaría dos veces. Devuelve los avisos."""
        w, da, o, r = self._abierto(red_id, ref, fresca=True)
        avisos = []
        if (resultado == "closed") != (r is not None) and resultado is not None:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Falta decir si se resolvió o no." if o else "Eso no es una orden.")
        if resultado == "closed":
            if da.sin_ordenes:
                raise IntegracionError("no entregó las órdenes")
            suyas = [str(x.get("sequential_id")) for x in da.ordenes if x.get("ticketable_id") == ref]
            if suyas:
                raise ApiError(HTTPStatus.CONFLICT, f"Este reclamo tiene abierta la orden {', '.join(suyas)}: cerrala primero.")
        nombres = {e["id"]: texto_corto(e.get("name"), 80) or "Sin nombre" for e in da.empleados}
        asignado = o.get("employee_id") if o else r.get("assignable_id")
        firma = next((i for i in (tecnico, asignado) if isinstance(i, str) and i in nombres), None)
        if o is not None and resultado == "success":
            self._vincular_orden(red_id, w, da, o)
        pie = f"{nombres[firma]}, desde la app (usuario {usuario})" if firma else f"Desde la app (usuario {usuario})"
        cuerpo = "\n\n".join(x for x in (texto, enlace and f"Imágenes: {enlace}", pie) if x)
        try:
            if r is not None:
                if resultado == "closed":
                    en_orden, avisos = self._orden_de_reclamo(red_id, w, r, cuerpo, firma, pie)
                    self._escribir_reclamo(w, r, None if en_orden else cuerpo, cerrar=True, tecnico=firma)
                else:
                    self._escribir_reclamo(w, r, cuerpo, cerrar=False)
            elif resultado is None:
                feedback = {"body": cuerpo}
                otro = next((k.get("id") for k in w.todo("/order/feedback_kinds")
                             if re.match(r"otr|other", normalizado(k.get("name") or ""))), None)
                if otro:
                    feedback["feedback_kind_id"] = otro
                w._pedir(f"{w.url}/order/orders/{ref}/feedbacks", "POST", {"feedback": feedback})
            else:
                feedback = {"body": cuerpo, **({"creatable_id": firma, "creatable_type": "Employee"} if firma else {})}
                w._pedir(f"{w.url}/order/orders/{ref}/finalize", "PATCH", {"order": {"result": resultado}, "feedback": feedback})
                avisos = self._cerrar_orden(w, ref, {**feedback, "body": f"Orden cerrada. {pie}"})
        except IntegracionError as err:
            if err.codigo is None or err.codigo >= 500:
                raise ApiError(HTTPStatus.BAD_GATEWAY, f"No se sabe si Wispro lo guardó ({err}). Actualizá y fijate antes de repetirlo.") from None
            raise ApiError(HTTPStatus.BAD_GATEWAY, f"Wispro no lo aceptó: {err}.") from None
        finally:
            with self._candado:  # que la lista muestre enseguida lo que quedó
                self._cache.pop((self._firma, "tecnicos", red_id), None)
        log.info("%s %s de la red %s: %s por %s", "reclamo" if r else "orden", ref, red_id, resultado or "nota", usuario)
        return avisos

    @staticmethod
    def _cerrar_orden(w, ref: str, feedback: dict) -> list:
        """Wispro separa finalizada de cerrada. Con la orden ya finalizada: la cierra, y comprueba cómo quedó."""
        def estado():
            hay = (o.get("state") for e in ("closed", "finalized", *ORDEN_ABIERTA) for o in w.todo("/order/orders", status_eq=e) if o.get("id") == ref)
            return next(hay, None)

        quedo = None
        try:
            quedo = estado()
            if quedo == "finalized":
                w._pedir(f"{w.url}/order/orders/{ref}/close", "PATCH", {"feedback": feedback})
                quedo = estado()
        except IntegracionError as err:
            log.warning("orden %s: finalizada, sin poder cerrarla: Wispro %s", ref, err)
        log.info("orden %s: quedó en Wispro como %s", ref, quedo)
        if quedo in ORDEN_ABIERTA:
            raise ApiError(HTTPStatus.BAD_GATEWAY, "Wispro contestó que sí, pero la orden sigue abierta. Cerrala desde Wispro.")
        return [] if quedo == "closed" else ["La orden quedó finalizada, pero no se pudo comprobar que esté cerrada: miralo en Wispro."]

    @staticmethod
    def _ordenes_de(w, ticket: str) -> list:
        return [o for e in ("closed", "finalized", *ORDEN_ABIERTA) for o in w.todo("/order/orders", status_eq=e) if o.get("ticketable_id") == ticket and o.get("id")]

    def _orden_de_reclamo(self, red_id: int, w, r: dict, cuerpo: str, firma, pie: str) -> tuple:
        """Al cerrar un reclamo, lo escrito va en una orden suya: la API de Wispro no recibe comentarios de un ticket, y sí
        notas de una orden. Usa la que ya tuvo o le crea una, y la cierra. (si quedó en una orden, avisos)."""
        no_quedo = False, ["Wispro no dejó cargar la orden: lo escrito quedó en la descripción del reclamo."]
        try:
            suyas = self._ordenes_de(w, r["id"])
            if suyas:
                ultima = max(suyas, key=lambda o: o.get("sequential_id") or 0)
                w._pedir(f"{w.url}/order/orders/{ultima['id']}/feedbacks", "POST", {"feedback": {"body": cuerpo}})
                return True, []
            dw = self.datos_wispro(red_id)[0]
            c = dw.por_id.get(r.get("contract_id"))
            if c is None:
                de_el = [x for x in dw.contratos if r.get("client_id") and x.get("client_id") == r["client_id"]]
                c = de_el[0] if len(de_el) == 1 else None
            lugar = ubicacion(c.get("latitude"), c.get("longitude")) if c else None
            ahora = datetime.now(timezone(timedelta(hours=-3))).replace(microsecond=0)
            horas = {"start_at": ahora.isoformat(), "end_at": (ahora + timedelta(minutes=30)).isoformat()}
            o = w.crear("/order/orders", "order", {
                "order": {"state": "pending", "kind": "technical", "description": texto_plano(r.get("title"), 200) or "Reclamo",
                          "ticketable_id": r["id"], "ticketable_type": "HelpDesk", **horas,
                          **({"orderable_id": c["id"], "orderable_type": "Contract"} if c else {})},
                **({"gps_point_attributes": {"latitude": lugar[1], "longitude": lugar[0], "street": c.get("address_street") or "", "number": c.get("address_number") or "",
                                             "city": c.get("address_city") or ""}} if lugar else {})}, lambda: next(iter(self._ordenes_de(w, r["id"])), None))
        except IntegracionError as err:
            log.warning("reclamo %s: lo escrito no quedó en una orden: Wispro %s", r.get("public_id"), err)
            return no_quedo
        if firma:
            try:
                w._pedir(f"{w.url}/order/orders/{o['id']}/schedule", "PATCH", {"order": {**horas, "employee_id": firma}})
            except IntegracionError as err:
                log.warning("orden %s: sin asignar: Wispro %s", o["id"], err)
        feedback = {"body": cuerpo, **({"creatable_id": firma, "creatable_type": "Employee"} if firma else {})}
        try:
            w._pedir(f"{w.url}/order/orders/{o['id']}/finalize", "PATCH", {"order": {"result": "success"}, "feedback": feedback})
        except IntegracionError as err:
            log.warning("orden %s: creada, sin poder cerrarla: Wispro %s", o["id"], err)
            raise ApiError(HTTPStatus.BAD_GATEWAY, f"Se creó la orden {o.get('sequential_id') or ''} del reclamo, pero Wispro no la cerró. "
                           "Actualizá: cerrala desde Órdenes y después cerrá el reclamo.") from None
        return True, self._cerrar_orden(w, o["id"], {**feedback, "body": f"Orden cerrada. {pie}"})

    @staticmethod
    def _escribir_reclamo(w, r: dict, cuerpo, cerrar: bool, tecnico=None):
        """Lo que no quedó en una orden se agrega al final de la descripción del reclamo, sin tocar lo que había
        (cuerpo None: no hay nada para agregar). Después se comprueba que haya quedado."""
        antes = str(r.get("description") or "")
        cuando = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
        agregado = f"[{cuando}] {cuerpo}"
        if re.search(r"<(p|div|br|ul|ol|li|span|strong|b|em)\b[^<>]*>", antes, re.I):
            descripcion = antes + "<p>" + html.escape(agregado, quote=False).replace("\n", "<br>") + "</p>"
        else:
            descripcion = f"{antes}\n\n{agregado}".strip()
        campos = {**({"description": descripcion} if cuerpo else {}), **({"state": "closed"} if cerrar else {}),
                  **({"assignable_id": tecnico} if tecnico and not r.get("assignable_id") else {})}
        # La referencia pone el estado en la dirección y los demás campos sueltos: va en los dos lados.
        w._pedir(f"{w.url}/help_desk/issues/{r['id']}{'?state=closed' if cerrar else ''}", "PUT", campos)
        quedo = next((x for x in w.todo("/help_desk/issues") if x.get("id") == r["id"]), {})
        if cerrar and quedo and reclamo_abierto(quedo):
            raise ApiError(HTTPStatus.BAD_GATEWAY, "Wispro contestó que sí, pero el reclamo sigue abierto. Cerralo desde Wispro.")
        if cuerpo and quedo and cuando not in texto_plano(quedo.get("description"), 100_000):
            raise ApiError(HTTPStatus.BAD_GATEWAY, ("El reclamo se cerró, pero" if cerrar else "Wispro contestó que sí, pero")
                           + " no guardó lo escrito. Cargalo desde Wispro.")

    # --- altas
    def _ruta_altas(self) -> str:
        return os.path.join(os.path.dirname(os.path.abspath(self.ruta)), "altas.json")

    def _registro_altas(self) -> dict:
        """Las altas empezadas desde la app: {"RED/CONTRATO": {inicio, usuario, aplicado}}."""
        try:
            with open(self._ruta_altas(), encoding="utf-8") as fh:
                d = json.load(fh)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _contratos_anotados(self, red_id: int) -> dict:
        antes = f"{red_id}/prospecto/"
        return {k[len(antes):]: v.get("contrato") for k, v in self._registro_altas().items() if k.startswith(antes) and isinstance(v, dict)}

    @staticmethod
    def _vincular(w, p: dict, cid: str) -> bool:
        """Le dice a la Mesa de ventas cuál es el contrato del interesado. Wispro contesta que sí aunque no lo guarde:
        se relee después de cada una de las formas que admite su referencia, y el registro dice cuál sirvió."""
        ruta = f"{w.url}/sale_desk/prospects/{p['id']}"
        servicios = [{"id": s["id"], "contract_id": cid} for s in p.get("services") or [] if isinstance(s, dict) and s.get("id")]
        formas = [("dentro", ruta, {"prospect": {"contract_id": cid}}), ("suelto", ruta, {"contract_id": cid}),
                  ("en la dirección", f"{ruta}?{urlencode({'prospect[contract_id]': cid})}", {"prospect": {"contract_id": cid}})]
        if servicios:
            formas.append(("con el servicio", ruta, {"prospect": {"contract_id": cid, "services_attributes": servicios}}))
        for forma, url, cuerpo in formas:
            try:
                w._pedir(url, "PATCH", cuerpo)
                dijo = "contestó que sí, pero no lo guardó"
            except IntegracionError as err:
                dijo = str(err)
                if err.codigo is None:  # no contesta: no se insiste
                    log.warning("interesado %s: sin vincular con su contrato, Wispro %s", p.get("public_id"), dijo)
                    return False
            try:
                quedo = w.get(f"/sale_desk/prospects/{p['id']}").get("data")
            except IntegracionError:
                quedo = None
            if isinstance(quedo, dict) and quedo.get("contract_id") == cid:
                log.info("interesado %s: vinculado con su contrato (%s)", p.get("public_id"), forma)
                return True
            log.warning("interesado %s: sin vincular con su contrato (%s), Wispro %s", p.get("public_id"), forma, dijo)
        return False

    def _vincular_orden(self, red_id: int, w, da, o: dict):
        """Antes de cerrar una instalación: si su interesado no tiene el contrato, se le pone."""
        p = da.prospectos.get(o.get("orderable_id"))
        if p is None or o.get("kind") != "installation":
            return
        try:
            c, vinculado = contrato_de_prospecto(p, da.interesados.get(p.get("lead_id")) or {}, self.datos_wispro(red_id)[0],
                                                 self._contratos_anotados(red_id).get(p["id"]), o.get("created_at"))
        except IntegracionError:
            return
        if c is not None and not vinculado:
            self._vincular(w, p, c["id"])

    def _anotar_alta(self, red_id: int, cid: str, **campos):
        with self._candado:
            d = self._registro_altas()
            d.setdefault(f"{red_id}/{cid}", {}).update(campos)
            guardar_config(self._ruta_altas(), d)

    @staticmethod
    def _paso_alta(c: dict, anotada) -> str:
        if not c.get("ont_id"):
            return "datos" if faltan_alta(c) else "ont"
        if not c.get("mac_address"):
            return "mac"
        return "servidor" if anotada and anotada.get("aplicado") != mac_canonica(c["mac_address"]) else "listo"

    def altas_tecnicos(self, red_id: int, refrescar: bool) -> dict:
        """Los contratos a los que les falta la ONT o la MAC, y las altas empezadas acá sin terminar."""
        out = {"habilitado": True, "altas": [], "errores": []}
        dw, _ = self._leer(red_id, refrescar, out)
        registro, ahora = self._registro_altas(), time.time()
        for c in dw.contratos if dw is not None else []:
            anotada = registro.get(f"{red_id}/{c.get('id')}")
            reciente = anotada and ahora - anotada.get("inicio", 0) < ALTA_VISIBLE
            creado = momento(c.get("created_at"))
            nueva = c.get("state") == "enabled" and c.get("dhcp_enabled") and not (c.get("ont_id") and c.get("mac_address"))
            paso = self._paso_alta(c, anotada)
            if (nueva or reciente) and paso != "listo":
                d = dw.contrato(c)
                out["altas"].append({"contrato": d["numero"], "nombre": d["cliente"], "direccion": d["direccion"], "paso": paso,
                                     "vieja": bool(creado and ahora - creado > ALTA_VIEJA and not reciente)})
        out["altas"].sort(key=lambda a: -(a["contrato"] or 0))
        return out

    def _contrato_alta(self, red_id: int, numero: int):
        """(Wispro, los datos guardados, el contrato leído ahora)."""
        w = self.wispro(red_id)
        if w is None:
            raise ApiError(HTTPStatus.CONFLICT, "Esta red no está conectada con Wispro.")
        for refrescar in (False, True):  # uno recién creado todavía no está en lo guardado
            dw, _ = self.datos_wispro(red_id, refrescar)
            hay = dw.por_numero.get(str(numero))
            if hay:
                return w, dw, self._releer(w, hay[0]["id"])
        raise ApiError(HTTPStatus.NOT_FOUND, "No existe ese contrato en Wispro.")

    @staticmethod
    def _releer(w, cid: str) -> dict:
        c = w.get(f"/contracts/{cid}").get("data")
        if not isinstance(c, dict) or c.get("id") != cid:
            raise IntegracionError("respondió algo inesperado")
        return c

    def alta_tecnicos(self, red_id: int, numero: int) -> dict:
        _, dw, c = self._contrato_alta(red_id, numero)
        with self._candado:
            marcha = dict(self._altas.get((red_id, c["id"])) or {})
        d = dw.contrato(c)
        en = marcha.get("mac_en")
        otro = dw.por_id.get(en["id"]) if en and not c.get("mac_address") else None
        aca = d["ubicacion"]
        cerca = sorted((haversine_m(aca, u), texto_corto(n.get("name"), 80) or "", n["id"]) for n in dw.naps
                       for u in [ubicacion(n.get("latitude"), n.get("longitude"))] if u) if aca else []
        paso = self._paso_alta(c, self._registro_altas().get(f"{red_id}/{c['id']}"))
        ip = self._wan_de_olt(red_id, c)[1] if paso == "listo" else None
        return {"id": c["id"], "cliente": FichasTecnicos(dw, None).contrato(c), "paso": paso,
                "tomo_la_ip": ip == str(c.get("ip")).split("/")[0] if ip else None,  # None: la OLT no lo dice
                "faltan": faltan_alta(c), "haciendo": marcha.get("haciendo"), "falla": marcha.get("falla"),
                "ont": {"serie": texto_corto(c.get("ont_serial_number"), 40), "interfaz": interfaz_pon(c.get("interface_gpon")),
                        "numero": texto_corto(c.get("ont_number"), 10)} if c.get("ont_id") else None,
                "mac_en": {"mac": en["mac"], "contrato": otro.get("public_id"), "nombre": dw.contrato(otro)["cliente"], "se_puede": en["se_puede"],
                           "estado": {"disabled": "deshabilitado"}.get(otro.get("state"), "activo")} if otro else None,
                "mac": mac_canonica(c.get("mac_address")), "ip": texto_corto(c.get("ip"), 60),
                "nap": texto_corto((dw.naps_por_id.get(c.get("nap_id")) or {}).get("name"), 80),
                "naps": [{"id": i, "nombre": n, "metros": round(m)} for m, n, i in cerca[:8]]}

    @staticmethod
    def _onts_sueltas(w, olt_id: str) -> list:
        """Las que la OLT ve conectadas y sin autorizar, leídas de la OLT. Wispro contesta la lista sola."""
        estado, d = pedir_json(f"{w.url}/olts/{olt_id}/onts_from_olt?from_redis=false", {"Authorization": w.token}, 35, 38)
        if isinstance(d, dict):
            d = d.get("data") if d.get("status") in (None, 200) else None
        if estado != 200 or not isinstance(d, list):
            raise IntegracionError("no entregó las ONT sin autorizar", estado)
        return [{"serie": str(o["serial"]), "interfaz": str(o["interface"])} for o in d
                if isinstance(o, dict) and o.get("authorized") is False and o.get("serial") and o.get("interface")]

    def onts_alta(self, red_id: int, numero: int) -> dict:
        w, _, c = self._contrato_alta(red_id, numero)
        if not c.get("olt_id"):
            raise ApiError(HTTPStatus.CONFLICT, "Al contrato le falta la OLT en Wispro.")
        return {"onts": self._onts_sueltas(w, c["olt_id"])}

    def nap_alta(self, red_id: int, numero: int, nap, usuario: str):
        w, dw, c = self._contrato_alta(red_id, numero)
        if nap not in dw.naps_por_id:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Esa caja NAP no está en Wispro.")
        w._pedir(f"{w.url}/contracts/{c['id']}", "PUT", {"nap_id": nap})
        if self._releer(w, c["id"]).get("nap_id") != nap:
            raise ApiError(HTTPStatus.BAD_GATEWAY, "Wispro contestó que sí, pero no guardó la caja NAP.")
        log.info("alta %s de la red %s: caja NAP por %s", numero, red_id, usuario)

    def seguir_alta(self, red_id: int, numero: int, serie, interfaz, mac, sacar_de, usuario: str) -> dict:
        """Hace lo que falte del alta, en segundo plano, desde el paso en que haya quedado."""
        w, _, c = self._contrato_alta(red_id, numero)
        cid = c["id"]
        paso = self._paso_alta(c, self._registro_altas().get(f"{red_id}/{cid}"))
        if paso == "listo":
            raise ApiError(HTTPStatus.CONFLICT, "Este contrato ya tiene su ONT y su MAC.")
        if faltan_alta(c):
            raise ApiError(HTTPStatus.CONFLICT, f"Al contrato le falta en Wispro: {', '.join(faltan_alta(c))}.")
        if paso == "ont" and not (isinstance(serie, str) and re.fullmatch(r"[0-9A-Za-z]{8,32}", serie)
                                  and isinstance(interfaz, str) and re.fullmatch(r"[0-9/:]{5,20}", interfaz)):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Elegí la ONT.")
        if mac is not None:
            mac = mac_canonica(mac)
            if mac is None:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Esa MAC no es válida: son 12 letras o números, como 48:27:C5:D3:6F:E8.")
        with self._candado:
            if (self._altas.get((red_id, cid)) or {}).get("haciendo"):
                raise ApiError(HTTPStatus.CONFLICT, "Esta alta ya se está haciendo.")
            marcha = self._altas[(red_id, cid)] = {"haciendo": paso, "falla": None}
            turno = self._altas_red.setdefault(red_id, threading.Lock())
        try:
            self._anotar_alta(red_id, cid, inicio=int(time.time()), usuario=usuario)
        except OSError:
            marcha["haciendo"] = None
            raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, "No se pudo anotar el alta en el servidor.") from None

        def hacer():
            falla = None
            try:
                self._hacer_alta(w, red_id, cid, serie, interfaz, mac, sacar_de, marcha, turno)
            except (IntegracionError, ApiError) as err:
                falla = str(err) if isinstance(err, ApiError) else f"Wispro {err}."
            except Exception:  # noqa: BLE001 - que no quede «haciendo» para siempre
                log.exception("alta %s de la red %s", numero, red_id)
                falla = "Hubo un error en el servidor."
            self.olvidar(("wispro", red_id))
            log.info("alta %s de la red %s por %s: %s", numero, red_id, usuario, falla or "lista")
            marcha.update(haciendo=None, falla=falla)

        threading.Thread(target=hacer, daemon=True, name=f"alta-{numero}").start()
        return {"haciendo": paso}

    def _hacer_alta(self, w, red_id: int, cid: str, serie, interfaz, mac, sacar_de, marcha: dict, turno):
        def parar(texto):
            raise ApiError(HTTPStatus.CONFLICT, texto)

        c = self._releer(w, cid)
        if not c.get("ont_id"):
            if {"serie": serie, "interfaz": interfaz} not in self._onts_sueltas(w, c["olt_id"]):
                parar("Esa ONT ya no aparece sin autorizar en la OLT. Volvé a buscarla.")
            con_perfil = self._pedir_acs(w, red_id, c)
            pedido = {"ont": {"contract_id": cid, "serial": serie, "interface": interfaz}}
            try:
                estado, d = pedir_json(f"{w.url}/olts/{c['olt_id']}/onts/authorize_or_reconfigure", {"Authorization": w.token},
                                       ALTA_OLT_ESPERA, ALTA_OLT_TOTAL, metodo="POST", cuerpo=pedido)
                real = d.get("status") if isinstance(d, dict) and isinstance(d.get("status"), int) else estado
                dicho = texto_corto((d.get("message") or d.get("feedback")) if isinstance(d, dict) else d, 200) or f"respondió {real}"
            except IntegracionError as err:
                dicho = str(err)
            # Lo que vale es cómo quedó el contrato: no se repite aunque haya contestado mal.
            c = self._releer(w, cid)
            if not c.get("ont_id"):
                if con_perfil:  # por si fue por eso: la próxima va sin el perfil
                    self._anotar_alta(red_id, cid, sin_perfil=True)
                    try:
                        w._pedir(f"{w.url}/contracts/{cid}", "PUT", {"ont_custom_tr069_profile": None})
                    except IntegracionError as err:
                        log.info("no se pudo sacar el perfil TR-069 del contrato %s: %s", c.get("public_id"), err)
                parar(f"Wispro no autorizó la ONT: {dicho}.")
        marcha["haciendo"] = "mac"
        if not c.get("mac_address") and mac:
            self._cargar_mac(w, cid, mac, mac == self._wan_de_olt(red_id, c)[0], sacar_de, marcha, parar)
        fin = time.monotonic() + (30 if mac else ALTA_ESPERA_MAC)
        while not (c := self._releer(w, cid)).get("mac_address"):
            if time.monotonic() > fin:
                parar("Ni la OLT ni Wispro muestran todavía la MAC de la WAN. Fijate que la ONT esté prendida y probá de nuevo, o cargá la MAC a mano.")
            # La da la OLT apenas la ONT levanta la WAN; Wispro demora más, y no la carga si está en otro contrato.
            if not mac and (mac := self._wan_de_olt(red_id, c)[0]):
                self._cargar_mac(w, cid, mac, True, sacar_de, marcha, parar)
                fin = time.monotonic() + 30
                continue
            time.sleep(ALTA_CADA)
        marcha["haciendo"] = "servidor"
        with turno:
            self._aplicar_mikrotik(w, c["server_configuration_id"], parar)
        self._anotar_alta(red_id, cid, aplicado=mac_canonica(c["mac_address"]))

    def _pedir_acs(self, w, red_id: int, c: dict) -> bool:
        """Carga en el contrato el perfil TR-069 que lleva la ONT al ACS. Wispro lo deja solo antes de autorizarla.
        Si no lo toma, el alta sigue igual y queda asignar el WisproBOX a mano."""
        acs = self.acs(red_id)
        perfil = acs.cfg.get("perfil") if acs else None
        if not isinstance(perfil, str) or not perfil or (self._registro_altas().get(f"{red_id}/{c['id']}") or {}).get("sin_perfil"):
            return False
        try:
            if c.get("ont_custom_tr069_profile") != perfil:
                w._pedir(f"{w.url}/contracts/{c['id']}", "PUT", {"ont_custom_tr069_profile": perfil})
        except IntegracionError as err:
            log.info("el contrato %s no tomó el perfil TR-069: Wispro %s", c.get("public_id"), err)
            return False
        log.info("contrato %s: perfil TR-069 cargado antes de autorizar la ONT", c.get("public_id"))
        return True

    def _wan_de_olt(self, red_id: int, c: dict):
        """(MAC, IP) de la WAN según la OLT que tenga esa ONT; (None, None) si no se sabe."""
        for eq in self.equipos(red_id):
            if self.se_lee(eq):
                try:
                    wan = wan_de_la_ont(eq, c)
                except IntegracionError as err:  # queda lo que traiga Wispro
                    log.info("la OLT %s no dio la WAN del contrato %s: %s", eq["nombre"], c.get("public_id"), err)
                    continue
                if any(wan):
                    return wan
        return None, None

    def _cargar_mac(self, w, cid: str, mac: str, de_la_olt: bool, sacar_de, marcha: dict, parar):
        """Pone la MAC en el contrato. Si está en otros, la saca solo del que se dio permiso (`sacar_de`)."""
        for otro in w.todo("/contracts"):
            if otro.get("id") == cid or mac_canonica(otro.get("mac_address")) != mac:
                continue
            # Si la dio la OLT es de esta ONT y en el otro contrato ya no sirve; escrita a mano, puede ser un error.
            puede = de_la_olt or otro.get("state") == "disabled"
            if not puede or sacar_de != otro.get("public_id"):
                marcha["mac_en"] = {"mac": mac, "id": otro["id"], "se_puede": puede}
                parar(f"La MAC {mac} ya está en el contrato #{otro.get('public_id')}.")
            w._pedir(f"{w.url}/contracts/{otro['id']}", "PUT", {"mac_address": None})
            if self._releer(w, otro["id"]).get("mac_address"):
                parar(f"Wispro no dejó sacar la MAC del contrato #{otro.get('public_id')}: sacala ahí y tocá «Seguir».")
            log.info("MAC %s: pasa del contrato %s al %s", mac, otro.get("public_id"), cid)
        w._pedir(f"{w.url}/contracts/{cid}", "PUT", {"mac_address": mac})

    @staticmethod
    def _aplicar_mikrotik(w, servidor: str, parar):
        def estado():  # (la respuesta trae también el usuario y la clave del router: no sale de acá)
            d = w.get(f"/mikrotiks/{servidor}").get("data")
            return str((d if isinstance(d, dict) else {}).get("apply_changes_state") or "")

        def fallo(e):
            return re.search(r"fail|error", e, re.I)

        def quieto(e):
            return e in ("", "succeed") or fallo(e)

        e = estado()
        if not quieto(e):
            parar(f"Ya se están aplicando cambios en el MikroTik ({e[:40]}). Esperá un minuto y tocá «Seguir».")
        w._pedir(f"{w.url}/mikrotiks/{servidor}/apply_changes", "PUT", {})
        empezo, cambio = time.monotonic(), False
        while True:
            time.sleep(ALTA_CADA)
            e, van = estado(), time.monotonic() - empezo
            cambio = cambio or not quieto(e)
            if quieto(e) and (cambio or van > ALTA_SIN_CAMBIO):
                if fallo(e):
                    parar("El MikroTik no pudo aplicar los cambios. Tocá «Seguir» para probar de nuevo; si se repite, avisá a la oficina.")
                return
            if van > ALTA_ESPERA_APLICAR:
                parar("El MikroTik todavía está aplicando los cambios. Esperá unos minutos y tocá «Seguir».")

    # --- el cliente y el contrato de un interesado
    def _interesado(self, red_id: int, orden: str, fresco: bool):
        """(Wispro, DatosWispro, el prospecto, su interesado, el contrato que ya tenga o None)."""
        w = self.wispro(red_id)
        if w is None:
            raise ApiError(HTTPStatus.CONFLICT, "Esta red no está conectada con Wispro.")
        da = DatosAgenda(w) if fresco else self._guardado(("tecnicos", red_id), VIVE_AGENDA, lambda: DatosAgenda(w))
        o = next((o for o in da.ordenes if o.get("id") == orden), None)
        p = da.prospectos.get((o or {}).get("orderable_id"))
        if o is None or p is None or o.get("kind") != "installation":
            raise ApiError(HTTPStatus.CONFLICT, "Esa orden no es una instalación pendiente de un interesado.")
        dw = self._traer_wispro(w) if fresco else self.datos_wispro(red_id)[0]
        anotado = self._contratos_anotados(red_id).get(p["id"])
        if not fresco and any(cid and cid not in dw.por_id for cid in (p.get("contract_id"), anotado)):
            dw = self.datos_wispro(red_id, True)[0]
        lead = da.interesados.get(p.get("lead_id")) or {}
        return w, dw, p, lead, contrato_de_prospecto(p, lead, dw, anotado, o.get("created_at"))[0]

    @staticmethod
    def _impide_contrato(p: dict):
        """Por qué no se puede cargar desde la app, o None."""
        servicios = [s for s in p.get("services") or [] if isinstance(s, dict)]
        if len(servicios) > 1 or any(s.get("kind") != "plan" or s.get("invoicing_discount_id") for s in servicios):
            return "El interesado tiene descuentos u otros servicios además del plan: el contrato lo tiene que cargar la oficina."
        g = p.get("gps_point") if isinstance(p.get("gps_point"), dict) else {}
        if not ubicacion(g.get("latitude"), g.get("longitude")):
            return "El interesado no tiene la ubicación cargada en Wispro: hay que marcarla ahí."
        return None

    def _planes_contrato(self, w, dw, p: dict) -> list:
        pedido = next((s.get("serviceable_id") for s in p.get("services") or [] if isinstance(s, dict)), None)
        usos = Counter(c.get("plan_id") for c in dw.contratos)
        return sorted(({"id": x["id"], "nombre": texto_corto(x.get("name"), 80) or "Sin nombre"} for x in w.todo("/plans")
                       if x.get("id") and (usos[x["id"]] >= PLAN_EN_USO or x["id"] == pedido)), key=lambda x: x["nombre"])

    @staticmethod
    def _facturacion(dw) -> tuple:
        """({persona: opciones, iva: opciones}, lo que tienen las últimas altas)."""
        opciones, comunes = {}, {}
        ultimas = [dw.clientes.get(c.get("client_id")) or {} for c in sorted(
            (c for c in dw.contratos if isinstance(c.get("public_id"), int)), key=lambda c: -c["public_id"])[:CONTRATO_MUESTRA]]
        for campo, de_wispro, _ in CONTRATO_FACTURA:
            usa = lambda clientes: [v for v, _ in Counter(x[de_wispro] for x in clientes if isinstance(x.get(de_wispro), str) and x[de_wispro]).most_common()]
            opciones[campo] = usa(dw.clientes.values())
            comunes[campo] = next(iter(usa(ultimas)), None)
        return opciones, comunes

    @staticmethod
    def _ciudad(dw) -> str:
        """La de la mayoría de los clientes (las altas nuevas suelen traer el departamento en su lugar)."""
        hay = Counter(x["city"].strip() for x in dw.clientes.values() if isinstance(x.get("city"), str) and x["city"].strip())
        return hay.most_common(1)[0][0] if hay else modelo_contrato(dw.contratos)["address_city"] or ""

    def _alta_nueva(self, red_id: int) -> dict:
        w = self.wispro(red_id)
        if w is None:
            raise ApiError(HTTPStatus.CONFLICT, "Esta red no está conectada con Wispro.")
        dw = self.datos_wispro(red_id)[0]
        opciones, comunes = self._facturacion(dw)
        return {"contrato": None, "impide": None, "planes": self._planes_contrato(w, dw, {}), "opciones": opciones,
                "datos": {**dict.fromkeys(("nombre", "documento", "telefono", "correo", "cuit", "calle", "numero"), ""),
                          "ciudad": self._ciudad(dw), "plan": None, **comunes}}

    def contrato_tecnicos(self, red_id: int, orden, refrescar: bool) -> dict:
        """orden None: un alta desde cero."""
        if refrescar:
            self.olvidar(("tecnicos", red_id))
        if orden is None:
            return self._alta_nueva(red_id)
        w, dw, p, lead, c = self._interesado(red_id, orden, False)
        if c is not None:
            return {"contrato": c.get("public_id"), "impide": None, "datos": None, "planes": []}
        g = p.get("gps_point") if isinstance(p.get("gps_point"), dict) else {}
        planes = self._planes_contrato(w, dw, p)
        pedido = next((s.get("serviceable_id") for s in p.get("services") or [] if isinstance(s, dict)), None)
        opciones, comunes = self._facturacion(dw)
        return {"contrato": None, "impide": self._impide_contrato(p), "planes": planes, "opciones": opciones,
                "datos": {"nombre": texto_corto(lead.get("name"), 120) or "", "documento": solo_digitos(lead.get("national_identification_number")),
                          "telefono": telefono_de(lead) or "", "correo": texto_corto(lead.get("email"), 120) or "", "cuit": "", **comunes, "calle": texto_corto(g.get("street"), 120) or "", "numero": texto_corto(g.get("number"), 20) or "",
                          "ciudad": texto_corto(g.get("city"), 80) or self._ciudad(dw),
                          "plan": pedido if any(x["id"] == pedido for x in planes) else None}}

    @staticmethod
    def _parecidos(dw, documento: str, telefono: str, nombre: str) -> list:
        """Clientes que podrían ser la misma persona, el del mismo documento primero."""
        out = []
        for i, cli in dw.clientes.items():
            suyos = {solo_digitos(cli.get(k))[-6:] for k in ("phone_mobile", "phone") if len(solo_digitos(cli.get(k))) >= 6}
            por = ("documento" if solo_digitos(cli.get("national_identification_number")) == documento
                   else "nombre" if normalizado(cli.get("name") or "") == normalizado(nombre)
                   else "teléfono" if solo_digitos(telefono)[-6:] in suyos else None)
            if por:
                out.append({"id": i, "nombre": texto_corto(cli.get("name"), 120) or "Sin nombre", "por": por,
                            "contratos": sorted(c["public_id"] for c in dw.contratos if c.get("client_id") == i and isinstance(c.get("public_id"), int))})
        return sorted(out, key=lambda x: ("documento", "nombre", "teléfono").index(x["por"]))[:6]

    def cargar_contrato(self, red_id: int, orden, data: dict, usuario: str) -> dict:
        """{contrato, avisos}, o {parecidos} si primero hay que decidir quién es. Se puede repetir: retoma lo que faltó.
        orden None: un alta desde cero, sin interesado; la ubicación viene en los datos."""
        d = {}
        for campo, dice, largo in CONTRATO_PIDE:
            d[campo] = data[campo].strip() if isinstance(data.get(campo), str) else ""
            if not d[campo] or len(d[campo]) > largo:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"Falta {dice}." if not d[campo] else f"Es demasiado largo: {dice}.")
        documento = solo_digitos(data.get("documento"))
        if not 7 <= len(documento) <= 11:
            raise ApiError(HTTPStatus.BAD_REQUEST, "El documento lleva de 7 a 11 números.")
        telefono = data["telefono"].strip() if isinstance(data.get("telefono"), str) else ""
        if not re.fullmatch(r"[\d\s()+.-]{8,30}", telefono) or not 8 <= len(solo_digitos(telefono)) <= 15:
            raise ApiError(HTTPStatus.BAD_REQUEST, "El teléfono va con el código de área.")
        correo = data["correo"].strip() if isinstance(data.get("correo"), str) else ""
        if correo and not re.fullmatch(r"[^\s@]{1,64}@[^\s@]+\.[^\s@]{2,}", correo[:121]):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Revisá el correo.")
        cuit = solo_digitos(data.get("cuit"))
        if cuit and len(cuit) != 11:
            raise ApiError(HTTPStatus.BAD_REQUEST, "El CUIT lleva 11 números.")
        factura = {**({"email": correo} if correo else {}), **({"taxpayer_identification_number": cuit} if cuit else {})}
        for campo, de_wispro, dice in CONTRATO_FACTURA:
            if data.get(campo) in (None, ""):
                continue
            if data[campo] not in self._facturacion(self.datos_wispro(red_id)[0])[0][campo]:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"Elegí {dice}.")
            factura[de_wispro] = data[campo]
        lugar = None
        if orden is None:
            lugar = ubicacion(data.get("latitud"), data.get("longitud"))
            if not lugar:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Falta la ubicación del domicilio.")
            otras = [u for c in self.datos_wispro(red_id)[0].contratos for u in [ubicacion(c.get("latitude"), c.get("longitude"))] if u]
            if otras and min(haversine_m(lugar, u) for u in otras) > CONTRATO_LEJOS:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Esa ubicación queda lejos de la red: marcala de nuevo.")
        with self._candado:
            turno = self._altas_red.setdefault((red_id, "contratos"), threading.Lock())
        with turno:  # de a uno: dos altas a la vez no se llevan la misma IP
            try:
                return self._cargar_contrato(red_id, orden, d, documento, telefono, factura, lugar, data.get("plan"), data.get("cliente"), usuario)
            except OSError:
                raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, "No se pudo anotar el alta en el servidor.") from None
            except IntegracionError as err:
                raise ApiError(HTTPStatus.BAD_GATEWAY, f"Wispro {err}. Se puede repetir: sigue desde donde quedó.") from None
            finally:
                self.olvidar(("wispro", red_id))
                self.olvidar(("tecnicos", red_id))

    def _cargar_contrato(self, red_id, orden, d, documento, telefono, factura, lugar, plan, elegido, usuario) -> dict:
        if orden is None:
            w, p = self.wispro(red_id), {}
            if w is None:
                raise ApiError(HTTPStatus.CONFLICT, "Esta red no está conectada con Wispro.")
            dw = self._traer_wispro(w)
            # Para retomarla si algo falla: por el documento, que no queda escrito.
            clave = "nueva/" + hashlib.sha256(f"{red_id}/{documento}".encode()).hexdigest()[:24]
            hecho = dw.por_id.get((self._registro_altas().get(f"{red_id}/{clave}") or {}).get("contrato"))
            if hecho is not None and not hecho.get("ont_id"):
                return {"contrato": hecho.get("public_id"), "avisos": []}
            if hecho is not None:  # ya se instaló: esto es otra alta de la misma persona
                self._anotar_alta(red_id, clave, cliente=None, contrato=None)
        else:
            w, dw, p, _, c = self._interesado(red_id, orden, True)
            if c is not None:
                return {"contrato": c.get("public_id"), "avisos": []}
            if self._impide_contrato(p):
                raise ApiError(HTTPStatus.CONFLICT, self._impide_contrato(p))
            clave = f"prospecto/{p['id']}"
        if plan not in {x["id"] for x in self._planes_contrato(w, dw, p)}:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Elegí el plan.")
        cliente = (self._registro_altas().get(f"{red_id}/{clave}") or {}).get("cliente")
        if cliente not in dw.clientes:
            parecidos = self._parecidos(dw, documento, telefono, d["nombre"])
            cliente = elegido if elegido in {x["id"] for x in parecidos} else None
            if cliente is None and any(x["por"] == "documento" for x in parecidos) and elegido is not None:
                raise ApiError(HTTPStatus.CONFLICT, "Ya hay un cliente con ese documento: usá ese o corregí el número.")
            if cliente is None and parecidos and elegido != "nuevo":
                return {"parecidos": parecidos}
        # Si la oficina ya le cargó el contrato, es ese: no se hace otro.
        suyo = next((x for x in dw.contratos if cliente and x.get("client_id") == cliente and x.get("state") == "enabled" and not x.get("ont_id")), None)
        if suyo is not None:
            raise ApiError(HTTPStatus.CONFLICT, f"Ese cliente ya tiene el contrato #{suyo.get('public_id')} sin instalar: seguí con ese, en «Altas pendientes».")
        modelo = modelo_contrato(dw.contratos)
        servidor, desde = modelo["server_configuration_id"], modelo["red_ip"]
        if not (servidor and desde and modelo["olt_id"]):
            raise ApiError(HTTPStatus.CONFLICT, "En Wispro no hay altas anteriores de donde tomar la configuración: cargalo desde ahí.")
        _, ips = pedir_json(f"{w.url}/mikrotiks/{servidor}/free_ips?{urlencode({'ip_cont': desde})}", {"Authorization": w.token}, ESPERA_WISPRO, TOTAL_WISPRO)
        ips = ips.get("data") if isinstance(ips, dict) else ips
        usadas = {str(x.get("ip") or "").split("/")[0] for x in dw.contratos}
        libres = [i for i in ips if isinstance(i, str) and i.startswith(desde) and i not in usadas] if isinstance(ips, list) else []
        if not libres:
            raise ApiError(HTTPStatus.CONFLICT, f"Wispro no dio ninguna IP libre en {desde}0/24: avisá a la oficina.")
        g = p.get("gps_point") or {}
        punto = {"latitude": str(lugar[1]), "longitude": str(lugar[0])} if lugar else {"latitude": str(g["latitude"]), "longitude": str(g["longitude"])}
        avisos = []
        if cliente is None:
            nuevo = {"name": d["nombre"], "national_identification_number": documento, "phone_mobile": telefono, **factura, "street": d["calle"], "number": d["numero"],
                     "city": d["ciudad"], **({"state": modelo["address_state"]} if modelo["address_state"] else {}), **punto}
            cliente = w.crear("/clients", "client", nuevo, lambda: next((x for x in w.todo("/clients") if x.get("id") not in dw.clientes
                                                               and normalizado(x.get("name") or "") == normalizado(d["nombre"])), None))["id"]
            self._anotar_alta(red_id, clave, cliente=cliente, usuario=usuario, inicio=int(time.time()))
            avisos += self._completar_cliente(w, cliente, factura)
        campos = {**{k: modelo[k] for k in CONTRATO_COMO_LOS_OTROS if modelo[k] is not None}, "client_id": cliente, "plan_id": plan, "state": "enabled",
                  "address_street": d["calle"], "address_number": d["numero"], "address_city": d["ciudad"],
                  **{k: modelo[k] for k in ("address_state", "address_country") if modelo[k]}, **punto}
        for n, ip in enumerate(libres[:3]):
            try:
                c = w.crear("/contracts", "contract", {**campos, "ip": ip}, lambda: next((x for x in w.todo("/contracts") if x.get("id") not in dw.por_id
                                                                              and x.get("client_id") == cliente), None))
                break
            except IntegracionError as err:  # otro se la llevó en el medio: la siguiente
                if n == len(libres[:3]) - 1 or not re.search(r"\bip\b", str(err), re.I):
                    raise
        cid = c["id"]
        self._anotar_alta(red_id, clave, cliente=cliente, contrato=cid, usuario=usuario, inicio=int(time.time()))
        log.info("contrato %s de la red %s cargado por %s (%s)", c.get("public_id"), red_id, usuario, f"orden {orden}" if orden else "alta desde cero")

        def no_quedo(c):  # (la ubicación vuelve con otra cantidad de decimales)
            return {k: v for k, v in campos.items() if k not in punto and str(c.get(k)) != str(v)}

        try:
            c = self._releer(w, cid)
            if no_quedo(c):
                w._pedir(f"{w.url}/contracts/{cid}", "PUT", no_quedo(c))
                c = self._releer(w, cid)
            if no_quedo(c):
                avisos.append(f"Wispro no guardó algunos datos del contrato ({', '.join(no_quedo(c))}): revisalo ahí.")
        except IntegracionError as err:
            avisos.append(f"El contrato quedó cargado, pero no se pudo comprobar: Wispro {err}.")
        if orden is not None and not self._vincular(w, p, cid):
            avisos.append("El contrato quedó cargado, pero Wispro no lo vinculó con el interesado: en la Mesa de ventas va a seguir pendiente.")
        return {"contrato": c.get("public_id"), "avisos": avisos}

    @staticmethod
    def _completar_cliente(w, cliente: str, factura: dict) -> list:
        """Los datos de facturación que Wispro no haya tomado al crear el cliente. Devuelve los avisos."""
        def no_quedo():
            c = w.get(f"/clients/{cliente}").get("data")
            return {k: v for k, v in factura.items() if not isinstance(c, dict) or c.get(k) != v}

        if not factura:
            return []
        faltan = dict(factura)
        try:
            faltan = no_quedo()
            if faltan:
                w._pedir(f"{w.url}/clients/{cliente}", "PUT", faltan)
                faltan = no_quedo()
        except IntegracionError as err:
            log.warning("la facturación del cliente %s no se pudo completar: Wispro %s", cliente, err)
        nombres = {"email": "el correo", "taxpayer_identification_number": "el CUIT", **{k: dice for _, k, dice in CONTRATO_FACTURA}}
        return [f"El cliente quedó cargado, pero falta revisar en Wispro {' y '.join(nombres[k] for k in faltan)}."] if faltan else []

    # --- el WiFi
    def _ruta_acs(self) -> str:
        return os.path.join(os.path.dirname(os.path.abspath(self.ruta)), "acs.json")

    def acs(self, red_id: int):
        """El ACS de una red, o None. Se conserva mientras no cambie el archivo: guarda el permiso."""
        try:
            with open(self._ruta_acs(), encoding="utf-8") as fh:
                cfg = json.load(fh)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as err:
            log.warning("no se pudo leer %s: %s", self._ruta_acs(), type(err).__name__)
            return None
        if (not isinstance(cfg, dict) or cfg.get("red") != red_id or not all(isinstance(cfg.get(k), str) for k in ("url", "id", "clave"))
                or not cfg["url"].startswith(("http://", "https://"))):
            return None
        with self._candado:
            if self._acs is None or self._acs[0] != cfg:
                self._acs = (cfg, Acs(cfg))
            return self._acs[1]

    def _ont_en_acs(self, red_id: int, numero: int):
        """(estado, Acs, el contrato, el equipo en el ACS)."""
        acs = self.acs(red_id)
        if acs is None:
            return "sin_acs", None, None, None
        _, _, c = self._contrato_alta(red_id, numero)
        if not c.get("ont_id"):
            return "sin_ont", acs, c, None
        try:
            equipo = acs.equipo(c.get("ont_serial_number"))
        except IntegracionError as err:
            raise ApiError(HTTPStatus.BAD_GATEWAY, f"El ACS {err}.") from None
        return "listo" if equipo else "no_esta", acs, c, equipo

    def wifi_tecnicos(self, red_id: int, numero: int) -> dict:
        estado, acs, c, equipo = self._ont_en_acs(red_id, numero)
        with self._candado:
            m = dict(self._wifi.get((red_id, (c or {}).get("id"))) or {})
            e = self._en_espera().get(f"{red_id}/{(c or {}).get('id')}")
        out = {"estado": estado, "pedido": bool((c or {}).get("ont_custom_tr069_profile")), "redes": [], "una_sola": False, "haciendo": m.get("haciendo", False), "falla": m.get("falla"), "confirmado": m.get("confirmado"),
               "espera": {k: e.get(k) for k in ("nombre", "nombre5", "desde")} if e and e.get("clave") else None,
               "solo": {k: e.get(k) for k in ("nombre", "falla", "confirmado", "cuando")} if e and not e.get("clave") else None}
        if estado in ("no_esta", "sin_ont"):
            out["reglas"] = ESPERA_REGLAS
        if out["espera"] and equipo and equipo.get("status") is True:
            self._espera_proxima.pop(f"{red_id}/{c['id']}", None)
            self.despertar_wifi.set()
        if equipo:
            try:
                w = acs.wifi(str(equipo["serialNumber"]))
            except IntegracionError as err:
                raise ApiError(HTTPStatus.BAD_GATEWAY, f"El ACS {err}.") from None
            info = equipo.get("deviceInfo") if isinstance(equipo.get("deviceInfo"), dict) else {}
            suyas = [equipo.get("ip"), info.get("ipv4"), *(info["ips"] if isinstance(info.get("ips"), list) else [])]
            out["ont"] = {"en_linea": equipo.get("status") is True, "visto": texto_corto(equipo.get("lastInform"), 40),
                          "tomo_la_ip": bool(c.get("ip")) and str(c["ip"]).split("/")[0] in suyas}
            out["reglas"] = reglas_en_palabras(next((r["reglas"] for r in w["redes"] if r["principal"]), None))
            # (la clave que tiene ahora no sale de acá)
            out.update(una_sola=w["una_sola"], redes=[{"banda": r["banda"], "nombre": texto_corto(r["ssid"], 40) or "Sin nombre",
                                                       "activa": r["activa"], "principal": r["principal"]} for r in w["redes"]])
        return out

    # Lo que se dejó cargado para cuando la ONT aparezca en el ACS. La clave queda en el servidor hasta ponerla y ahí se borra.
    def _ruta_espera(self) -> str:
        return os.path.join(os.path.dirname(os.path.abspath(self.ruta)), "wifi-espera.json")

    def _en_espera(self) -> dict:
        try:
            with open(self._ruta_espera(), encoding="utf-8") as fh:
                d = json.load(fh)
            return {k: e for k, e in d.items() if isinstance(e, dict)} if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _anotar_espera(self, clave: str, dato, si=None) -> bool:
        """Guarda (o saca, con None) lo de ese contrato. Con `si`, solo si nadie lo cambió. Pide el candado tomado."""
        d = self._en_espera()
        if si is not None and d.get(clave) != si:
            return False
        if dato is None and clave not in d:
            return True
        d.pop(clave, None)
        if dato is not None:
            d[clave] = dato
        guardar_config(self._ruta_espera(), d)
        return True

    def _ocupado_wifi(self, red_id: int, cid: str):
        if (self._wifi.get((red_id, cid)) or {}).get("haciendo"):
            raise ApiError(HTTPStatus.CONFLICT, "El WiFi de esta ONT ya se está cambiando.")

    def cancelar_wifi(self, red_id: int, numero: int, usuario: str):
        _, _, c = self._contrato_alta(red_id, numero)
        with self._candado:
            self._ocupado_wifi(red_id, c["id"])
            self._anotar_espera(f"{red_id}/{c['id']}", None)
        log.info("WiFi en espera del contrato %s de la red %s: lo canceló %s", numero, red_id, usuario)

    def poner_wifi_en_espera(self, ahora: float):
        """Una vuelta: busca en el ACS las ONT que les toca y les pone el WiFi que quedó cargado."""
        for clave, e in self._en_espera().items():
            if not e.get("clave"):
                if ahora - e.get("cuando", 0) > ESPERA_VENCE:
                    with self._candado:
                        self._anotar_espera(clave, None, e)
                continue
            if ahora < self._espera_proxima.get(clave, 0):
                continue
            self._espera_proxima[clave] = ahora + (ESPERA_CADA if ahora - e["desde"] < 3600 else ESPERA_CADA_DESPUES)
            try:
                self._probar_espera(clave, e, ahora)
            except (IntegracionError, ApiError) as err:  # Wispro o el ACS no contestan: queda para la próxima
                log.info("WiFi en espera del contrato %s: %s", e.get("numero"), err)
                if ahora - e["desde"] > ESPERA_VENCE:
                    self._cerrar_espera(clave, e, "No se pudo poner en una semana. Volvé a cargarlo.")
            except Exception:  # noqa: BLE001 - que uno no frene a los demás
                log.exception("WiFi en espera del contrato %s", e.get("numero"))

    def _cerrar_espera(self, clave: str, e: dict, falla):
        with self._candado:
            self._anotar_espera(clave, {**{k: e.get(k) for k in ("numero", "nombre", "nombre5", "desde", "usuario")}, "falla": falla,
                                        "confirmado": falla is None, "cuando": int(time.time())}, e)
        log.info("WiFi en espera del contrato %s, cargado por %s: %s", e.get("numero"), e.get("usuario"), falla or "cambiado")

    def _probar_espera(self, clave: str, e: dict, ahora: float):
        red_id = int(clave.split("/", 1)[0])
        _, acs, c, equipo = self._ont_en_acs(red_id, e["numero"])
        antes = None
        if equipo and equipo.get("status") is True:
            try:
                antes = acs.wifi(str(equipo["serialNumber"]))
            except IntegracionError as err:
                raise ApiError(HTTPStatus.BAD_GATEWAY, f"El ACS {err}.") from None
        if antes is None or not any(r["principal"] for r in antes["redes"]):  # recién aparecida, puede no tener el WiFi leído
            if ahora - e["desde"] > ESPERA_VENCE:
                self._cerrar_espera(clave, e, "La ONT no apareció en el ACS en una semana. Fijate que tenga el WisproBOX asignado y volvé a cargarlo.")
            return
        try:
            self._cumple_ont(antes, e["nombre"], e["nombre5"], e["clave"])
        except ApiError as err:
            return self._cerrar_espera(clave, e, str(err))
        with self._candado:
            if self._en_espera().get(clave) != e or (self._wifi.get((red_id, c["id"])) or {}).get("haciendo"):
                return  # lo cambiaron recién
            marcha = self._wifi[(red_id, c["id"])] = {"haciendo": True, "falla": None, "confirmado": False}
        falla, seguir = "Hubo un error en el servidor.", False
        try:
            falla, seguir = self._hacer_wifi(acs, str(equipo["serialNumber"]), antes, e["nombre"], e["nombre5"], e["clave"])
            if seguir and e.get("intentos", 0) + 1 < ESPERA_INTENTOS:
                with self._candado:
                    self._anotar_espera(clave, {**e, "intentos": e.get("intentos", 0) + 1}, e)
            else:
                self._cerrar_espera(clave, e, falla)
        finally:
            marcha.update(haciendo=False, falla=falla, confirmado=falla is None)

    def hilo_wifi(self, parar: threading.Event):
        while not parar.is_set():
            self.despertar_wifi.wait(10)
            self.despertar_wifi.clear()
            try:
                self.poner_wifi_en_espera(time.time())
            except Exception:  # noqa: BLE001 - la rutina no tiene que voltear la API
                log.exception("no se pudo mirar el WiFi en espera")

    @staticmethod
    def _cumple_ont(antes: dict, nombre: str, nombre5: str, clave: str):
        for t in dict.fromkeys((nombre, nombre5)):
            cumplir_reglas("un nombre", t, antes["reglas_nombre"])
        for r in antes["redes"]:
            if r["principal"]:
                cumplir_reglas("una clave", clave, r["reglas"])

    def cambiar_wifi(self, red_id: int, numero: int, nombre, nombre5, clave, usuario: str) -> dict:
        nombre = nombre_wifi(nombre)
        nombre5 = nombre if nombre5 is None else nombre_wifi(nombre5)
        if not isinstance(clave, str) or not re.fullmatch(r"[ -~]{8,63}", clave):
            raise ApiError(HTTPStatus.BAD_REQUEST, "La clave del WiFi lleva de 8 a 63 letras, números o signos, sin acentos ni eñes.")
        estado, acs, c, equipo = self._ont_en_acs(red_id, numero)
        if estado == "sin_acs":
            raise ApiError(HTTPStatus.CONFLICT, "Esta red no tiene un ACS cargado.")
        if estado != "listo":
            sirve_en_espera((nombre, nombre5), clave)
            with self._candado:
                self._ocupado_wifi(red_id, c["id"])
                self._anotar_espera(f"{red_id}/{c['id']}", {"numero": numero, "nombre": nombre, "nombre5": nombre5, "clave": clave,
                                                            "desde": int(time.time()), "usuario": usuario})
                self._espera_proxima.pop(f"{red_id}/{c['id']}", None)
            log.info("WiFi del contrato %s de la red %s por %s: queda en espera del ACS", numero, red_id, usuario)
            return {"haciendo": False, "espera": True}
        serie = str(equipo["serialNumber"])
        try:
            antes = acs.wifi(serie)
        except IntegracionError as err:
            raise ApiError(HTTPStatus.BAD_GATEWAY, f"El ACS {err}.") from None
        self._cumple_ont(antes, nombre, nombre5, clave)
        with self._candado:
            self._ocupado_wifi(red_id, c["id"])
            self._anotar_espera(f"{red_id}/{c['id']}", None)  # vale lo último que se pidió
            marcha = self._wifi[(red_id, c["id"])] = {"haciendo": True, "falla": None, "confirmado": False}

        def hacer():
            falla = None
            try:
                falla, _ = self._hacer_wifi(acs, serie, antes, nombre, nombre5, clave)
            except IntegracionError as err:
                falla = f"El ACS {err}. Fijate cómo quedó antes de repetirlo."
            except Exception:  # noqa: BLE001 - que no quede «haciendo» para siempre
                log.exception("WiFi del contrato %s de la red %s", numero, red_id)
                falla = "Hubo un error en el servidor."
            log.info("WiFi del contrato %s de la red %s por %s: %s", numero, red_id, usuario, falla or "cambiado")
            marcha.update(haciendo=False, falla=falla, confirmado=falla is None)

        threading.Thread(target=hacer, daemon=True, name=f"wifi-{numero}").start()
        return {"haciendo": True, "espera": False}

    @staticmethod
    def _hacer_wifi(acs, serie: str, antes: dict, nombre: str, nombre5: str, clave: str):
        """Manda el cambio una sola vez y mira si quedó. Devuelve (por qué no se sabe que haya
        quedado, o None; si se puede repetir porque el ACS no tomó nada)."""
        redes = [r for r in antes["redes"] if r["principal"]]
        if antes["una_sola"]:  # las dos bandas son una: se cambia una vez y vale para las dos
            redes = redes[:1]
        if not redes:
            return "El ACS no muestra ninguna red WiFi prendida en esta ONT.", False
        quiere, fallas = {}, []
        for r in redes:
            ssid = nombre if r["banda"] == "2.4" or antes["una_sola"] else nombre5
            try:
                acs.cambiar_wifi(serie, r["id"], ssid, clave)
                quiere[r["id"]] = (ssid, r)
            except IntegracionError as err:
                fallas.append(f"La red de {r['banda']} GHz no se cambió: el ACS {err}.".replace(clave, "(la clave)"))
        fin = time.monotonic() + WIFI_ESPERA
        faltan, dudas = dict(quiere), False
        while faltan:
            time.sleep(WIFI_CADA)
            try:
                ahora = {r["id"]: r for r in acs.wifi(serie)["redes"]}
            except IntegracionError:
                ahora = {}  # la ONT puede estar reiniciando el WiFi: se vuelve a mirar
            for i, (ssid, r) in list(faltan.items()):
                hay = ahora.get(i)
                if hay is None or hay["ssid"] != ssid or (hay["clave"] is not None and hay["clave"] != clave):
                    continue
                dudas = dudas or hay["clave"] is None  # el nombre está, la clave no se puede comparar
                del faltan[i]
            if faltan and time.monotonic() > fin:
                fallas.append("El ACS recibió el cambio, pero la ONT todavía no lo confirmó. Si está prendida, probá conectarte con la clave nueva.")
                break
        if dudas and not faltan:
            fallas.append("El ACS ya muestra el nombre, pero de esta ONT no deja ver la clave: probá conectarte con la nueva.")
        return " ".join(fallas) or None, not quiere

    def clientes_tecnicos(self, red_id: int, texto: str) -> dict:
        out = {"configurada": self.estado(red_id), "errores": [], "clientes": [], "mas": False}
        dw, dp = self._leer(red_id, False, out)
        if dw is not None:
            out.update(buscar_fichas(dw, FichasTecnicos(dw, dp), texto))
        return out

    def clientes_agente(self, red_id: int) -> dict:
        """Cada contrato con sus teléfonos y cómo está su ONT, para que el agente de WhatsApp sepa de quién es un
        chat. Sin nombre, dirección, documento ni serie: no le hacen falta."""
        out = {"configurada": self.estado(red_id), "errores": [], "leido": None, "wispro_leido": None, "clientes": []}
        dw, dp = self._leer(red_id, False, out)
        if dw is None:
            return out
        fichas = FichasTecnicos(dw, dp)
        out["leido"], out["wispro_leido"] = dp.leido if dp is not None else None, dw.cuando
        for c in dw.contratos:
            cli, f = dw.clientes.get(c.get("client_id")) or {}, fichas.contrato(c)
            telefonos = [t for t in (texto_corto(cli.get(k), 60) for k in ("phone_mobile", "phone")) if t]
            ont = f["ont"]
            out["clientes"].append({"contrato": f["contrato"], "estado": f["estado"], "telefonos": telefonos, "nap": f["nap"],
                                    "interfaz": ont["interfaz"] if ont else None, "ont": ont})
        return out

    def _panel_json(self, dp):
        return {"leido": dp.leido, "onts": dp.total, "olts": dp.olts, "umbrales": dp.umbrales}

    def _historias(self, red_id: int, items: list, refrescar: bool, out: dict):
        """La serie y los eventos de cada ONT (para la estabilidad), a la vez y con
        plazo: lo que no llega se ve en la próxima lectura."""
        tareas = {}
        for item in items:
            pid = (item.get("medida") or {}).get("panel_id")
            if pid is not None and pid not in tareas:
                tareas[pid] = _HILOS.submit(self.historia, red_id, pid, refrescar)
        wait(list(tareas.values()), timeout=PLAZO_HISTORIA)
        faltan = 0
        for item in items:
            pid = (item.get("medida") or {}).get("panel_id")
            if pid is None:
                continue
            tarea = tareas[pid]
            item["historia"] = None
            if tarea.done() and tarea.exception() is None:
                item["historia"] = tarea.result()
            else:
                faltan += 1
        if faltan:
            out["errores"].append(f"Panel de la OLT: falta la historia de {faltan} ONT{'s' if faltan > 1 else ''} "
                                  "(tardó o falló); se completa en la próxima lectura.")

    # --- lo que pide el visor
    def nap(self, store, row, refrescar=False, con_candidatas=False) -> dict:
        red_id = row["red_id"]
        out = {"configurada": self.estado(red_id), "errores": []}
        dw, dp = self._leer(red_id, refrescar, out)
        if dp is not None:
            out["panel"] = self._panel_json(dp)
        if dw is None:
            return out
        out["wispro"] = {"leido": dw.cuando}
        nap, por = caja_de_wispro(dw, row)
        if nap is None:
            out["perdida"] = por == "perdida"
            out["candidatas"] = candidatas(dw, row)
            return out
        caja = [row["lon"], row["lat"]]
        u = ubicacion(nap.get("latitude"), nap.get("longitude"))
        out["nap"] = dw.nap(nap, haversine_m(caja, u) if u else None, por)
        if con_candidatas:  # para cambiar el vínculo
            out["candidatas"] = candidatas(dw, row)
        cruce = Cruce(dw, store.clientes_red(red_id))
        items = []
        for c in dw.por_nap.get(nap.get("id"), [])[:MAX_CONTRATOS_NAP]:
            item = dict(cruce.items[c.get("id")])
            item["traza"] = cruce.en_traza(item["id"])
            if item["ubicacion"]:
                d = haversine_m(caja, item["ubicacion"])
                item["lejos_m"] = round(d) if d > LEJOS_CAJA_M else None
            item["medida"] = dp.ont(item["sn"], None if item["sn"] else item["numero"], dw.por_sn)[0] if dp else None
            item["vivo"] = self.en_vivo_guardado(red_id, item["id"])
            items.append(item)
        if dp is not None:
            self._historias(red_id, items, refrescar, out)
        out["contratos"] = items
        return out

    def cliente(self, store, row, refrescar=False) -> dict:
        red_id = row["red_id"]
        out = {"configurada": self.estado(red_id), "errores": []}
        dw, dp = self._leer(red_id, refrescar, out)
        datos = datos_de(row)
        item = None
        if dw is not None:
            out["wispro"] = {"leido": dw.cuando}
            cruce = Cruce(dw, store.clientes_red(red_id))
            hit = cruce.de_cliente.get(row["id"])
            if hit:
                cid, por = hit
                item = dict(cruce.items[cid])
                item["por"] = por
                item["nap_nombre"] = texto_corto((dw.naps_por_id.get(item["nap"]) or {}).get("name"), 80)
                item["vivo"] = self.en_vivo_guardado(red_id, cid)
                otros = [r for r in (cruce.en_traza(cid) or {}).get("repetidos", []) if r["id"] != row["id"]]
                if otros:
                    item["repetidos"] = otros
            dudas = []
            for cid in cruce.dudas_de_cliente.get(row["id"], []):
                d = dict(cruce.items[cid])
                duda = next((x for x in cruce.en_traza(cid)["dudosos"] if x["id"] == row["id"]), {})
                d["por"], d["lejos_m"] = duda.get("por"), duda.get("lejos_m")
                d["nap_nombre"] = texto_corto((dw.naps_por_id.get(d["nap"]) or {}).get("name"), 80)
                dudas.append(d)
            if dudas:
                out["posibles"] = dudas[:10]

            def resumen(cid):
                c = cruce.items[cid]
                return {"id": cid, "numero": c["numero"], "cliente": c["cliente"],
                        "nap_nombre": texto_corto((dw.naps_por_id.get(c["nap"]) or {}).get("name"), 80)}

            # Los contratos que se marcaron «No es» (se pueden volver a considerar)...
            no = lista_uuid(datos.get("wispro_no"))
            original = {str(k).lower(): k for k in cruce.items}
            descartados = [resumen(original[u]) if u in original else {"id": u} for u in no]
            if descartados:
                out["descartados"] = descartados
            # ...y, si no se le asignó ninguno, con cuáles coincide algún dato aunque sean de
            # otro cliente del mapa (puede ser el mismo cliente dibujado dos veces).
            if not hit and not dudas:
                ocupados = []
                for cid, criterio in cruce.coincidencias(row["id"]):
                    asignado = cruce.en_traza(cid) or {}
                    en_mapa = asignado.get("repetidos") or ([asignado] if asignado.get("id") else [])
                    if str(cid).lower() in no or not en_mapa:
                        continue
                    ocupados.append({**resumen(cid), "por": criterio,
                                     "en_mapa": [{"id": r["id"], "nombre": r["nombre"]} for r in en_mapa]})
                if ocupados:
                    out["ocupados"] = ocupados[:10]
        out["contrato"] = item
        sn = (item or {}).get("sn") or next(iter(sns_en_texto(datos.get("ont"))), None)
        if dp is not None:
            out["panel"] = self._panel_json(dp)
            medida = dp.ont(sn, None if sn else (item or {}).get("numero"), dw.por_sn if dw else ())[0]
            out["medida"] = medida
            if medida and medida.get("panel_id") is not None:
                try:
                    out["historia"] = self.historia(red_id, medida["panel_id"], refrescar)
                except IntegracionError as err:
                    out["errores"].append(f"Panel de la OLT: {err}.")
        return out

    def _leer_redes(self, store, red_ids, out: dict, refrescar=False) -> list:
        """Wispro y el panel de varias redes a la vez, con un solo plazo. Devuelve
        [(red, DatosWispro o None, DatosPanel o None)]. Lo que falla o tarda queda
        en out["errores"] (con el nombre de la red si son varias); si hay una
        lectura anterior, se usa."""
        tareas = {}
        for r in red_ids:
            if self.wispro(r) is not None:
                tareas[("wispro", r)] = _HILOS.submit(self.datos_wispro, r, refrescar)
            if self.lee_olt(r):
                tareas[("panel", r)] = _HILOS.submit(self.datos_panel, r, refrescar)
        wait(list(tareas.values()), timeout=PLAZO_DATOS)
        nombres = {n["id"]: n["nombre"] for n in store.networks()} if len(red_ids) > 1 else {}
        res = []
        for r in red_ids:
            prefijo = f"{nombres[r]}: " if r in nombres else ""
            leidos = {}
            for clave, etiqueta in (("wispro", "Wispro"), ("panel", "Panel de la OLT")):
                tarea = tareas.get((clave, r))
                leidos[clave] = None
                if tarea is None:
                    continue
                if not tarea.done():
                    leidos[clave] = self._ultimo((clave, r))
                    if leidos[clave] is None:
                        out["errores"].append(f"{prefijo}{etiqueta}: está tardando en responder.")
                    continue
                try:
                    valor, falla = tarea.result()
                except IntegracionError as err:
                    out["errores"].append(f"{prefijo}{etiqueta}: {err}.")
                    continue
                if falla:
                    out["errores"].append(f"{prefijo}{etiqueta}: {falla}; se usa lo leído {hace_texto(valor.cuando)}.")
                out["errores"].extend(f"{prefijo}{a}" for a in getattr(valor, "avisos", ()))
                leidos[clave] = valor
            res.append((r, leidos["wispro"], leidos["panel"]))
        return res

    def estados(self, store, red_ids) -> dict:
        """El estado de la ONT de cada cliente del mapa, para la vista de señal: en
        línea o no, cuánto recibe, en qué puerto PON está y cuándo lo leyó el panel.
        Cada cliente se cruza con su contrato de Wispro igual que en la ficha (y, si
        no, por la ONT anotada). Varias redes (todas juntas) se leen a la vez; cuentan
        las que tienen el panel conectado. leido: la lectura del panel más vieja de
        las que se usaron. motivo (solo si está caída): fibra, energia u otra, como
        tipo_causa; nap: el nombre de su NAP en Wispro. olts: las placas PON de las OLT de esas redes con lo que
        se lee de cada puerto (ver placas_pon), para las placas de las cartas de los
        nodos que están vinculadas con ellas."""
        out = {"clientes": {}, "olts": [], "errores": [], "leido": None, "conectadas": 0}
        ids = [r for r in red_ids if self.lee_olt(r)]
        out["conectadas"] = len(ids)
        for r, dw, dp in self._leer_redes(store, ids, out):
            if dp is None:
                continue
            if dp.leido and (out["leido"] is None or dp.leido < out["leido"]):
                out["leido"] = dp.leido
            out["olts"].extend(self.placas_pon(r, dp))
            rows = store.clientes_red(r)
            cruce = Cruce(dw, rows) if dw is not None else None
            for row in rows:
                sn, numero, nap = None, None, None
                hit = cruce.de_cliente.get(row["id"]) if cruce else None
                if hit:
                    item = cruce.items[hit[0]]
                    sn, numero = item["sn"], item["numero"]
                    if item["nap"]:
                        nap = texto_corto((dw.naps_por_id.get(item["nap"]) or {}).get("name"), 80)
                if not sn:
                    sn = next(iter(sns_en_texto(datos_de(row).get("ont"))), None)
                if not sn and numero is None:
                    continue
                medida = dp.ont(sn, None if sn else numero, dw.por_sn if dw is not None else ())[0]
                if medida:
                    out["clientes"][str(row["id"])] = {"estado": medida["estado"], "rx": medida["rx"],
                                                       "cuando": medida["cuando"], "causa": medida["causa"],
                                                       "interfaz": medida["interfaz"],
                                                       "motivo": tipo_causa(medida["causa"]) if medida["estado"] == "offline" else None,
                                                       "nap": nap}
        return out

    def placas_pon(self, red_id: int, dp) -> list:
        """Las placas PON de las OLT de una red y lo que se lee de cada uno de sus
        puertos: si está en servicio, cuánto emite, el tráfico, sus ONT, cuántas en
        línea, por qué cayeron las otras y cuánto reciben. Es lo que una placa de OLT
        cargada en la carta de un nodo toma de la placa real con que está vinculada
        (datos.olt y datos.placa; su puerto N es el de interfaz placa/N).
          [{red, id, nombre, modelo, leido, error, placas: [{placa: "0/13", slot, nombre, estado, desde,
            puertos: [{n, interfaz, estado, tx, entra, sale, onts, en_linea, fibra, energia, cortadas, otras, criticas,
                       rx_prom, rx_min, ultima_caida, nivel: caido | parcial | atencion | bien}]}]}]"""
        u = umbrales_de(dp.umbrales)
        grupos = {(g["olt"], g["interfaz"]): g for g in resumen_pon([
            {"olt": m["olt"], "interfaz": m["interfaz"], "rx": m["rx"], "ultima_caida": m["ultima_caida"],
             "nivel": nivel_ont(m, u), "motivo": tipo_causa(m["causa"])} for m in dp.onts])}
        out = []
        for e in self.equipos_json(red_id, dp, False):
            placas = []
            for pl in e["placas"]:
                por_placa = {}  # (una placa de verdad da una sola; se agrupa por lo que dicen sus puertos)
                for x in pl["puertos"]:
                    interfaz = x.get("interfaz")
                    if x["tipo"] != "pon" or not isinstance(interfaz, str) or not PLACA_OLT.fullmatch(interfaz) or "/" not in interfaz:
                        continue
                    puerto = {"n": x["puerto"], "interfaz": interfaz, "estado": x.get("estado")}
                    for campo in ("tx", "entra", "sale"):
                        if x.get(campo) is not None:
                            puerto[campo] = x[campo]
                    g = grupos.get((e["nombre"], interfaz))
                    if g is not None:
                        puerto.update({k: g[k] for k in ("onts", "en_linea", "fibra", "energia", "cortadas", "otras", "criticas",
                                                         "rx_prom", "rx_min", "ultima_caida")})
                        puerto["nivel"] = g["estado"]
                    por_placa.setdefault(interfaz.rsplit("/", 1)[0], []).append(puerto)
                for placa, puertos in por_placa.items():
                    puertos.sort(key=lambda x: x["n"])
                    placas.append({"placa": placa, "slot": pl["slot"], "nombre": pl.get("nombre"), "estado": pl.get("estado"),
                                   "desde": 0 if puertos[0]["n"] == 0 else 1, "puertos": puertos})
            error = e.get("error") or (None if e.get("leido") else "se está leyendo por primera vez")
            out.append({"red": red_id, "id": e["id"], "nombre": e["nombre"], "modelo": e.get("chasis_nombre") or e.get("modelo"),
                        "leido": e.get("leido"), "error": error, "placas": placas})
        return out

    def cajas(self, store, red_ids) -> dict:
        """Cada NAP del mapa con su NAP de Wispro (bocas y contratos) y lo que el
        panel leyó de la ONT de cada contrato, para ver todas las cajas juntas:
        potencia promedio, peor cliente y bocas libres. Cuentan las redes conectadas
        con Wispro; sin el panel, quedan las bocas."""
        out = {"cajas": {}, "errores": [], "leido": None, "conectadas": 0}
        ids = [r for r in red_ids if self.wispro(r) is not None]
        out["conectadas"] = len(ids)
        for r, dw, dp in self._leer_redes(store, ids, out):
            if dw is None:
                continue
            if dp is not None and dp.leido and (out["leido"] is None or dp.leido < out["leido"]):
                out["leido"] = dp.leido
            for row in store.naps_red(r):
                nap, por = caja_de_wispro(dw, row)
                if nap is None:
                    continue
                lecturas, sin_lectura, contratos = [], 0, []
                for c in dw.por_nap.get(nap.get("id"), []):
                    sn = sn_canonico(c.get("ont_serial_number"))
                    numero = c.get("public_id") if isinstance(c.get("public_id"), int) else None
                    m = dp.ont(sn, None if sn else numero, dw.por_sn)[0] if dp is not None else None
                    if m is None:
                        sin_lectura += 1
                    else:
                        lecturas.append({"rx": m["rx"], "estado": m["estado"], "interfaz": m["interfaz"]})
                    # Cada contrato con su cliente (para el resumen de la caja al pasar el mouse).
                    info = dw.contrato(c)
                    contratos.append({"id": info["id"], "numero": info["numero"], "cliente": info["cliente"],
                                      "estado": info["estado"], "puerto": info["puerto"],
                                      "rx": m["rx"] if m else None, "ont": m["estado"] if m else None,
                                      "interfaz": (m["interfaz"] if m else None) or info["interfaz"]})
                out["cajas"][str(row["id"])] = {"nap": dw.nap(nap, None, por), "lecturas": lecturas,
                                                "sin_lectura": sin_lectura, "contratos": contratos}
        return out

    @staticmethod
    def conexion_json(eq: dict) -> dict:
        """Cómo se llega a una OLT, para quien administra: sin la comunidad ni la clave (solo si están cargadas)."""
        return {"host": eq["host"], "modelo": eq["modelo"], "snmp_puerto": eq["snmp"]["puerto"],
                "tiene_comunidad": bool(eq["snmp"]["community"]), "consola": eq["consola"]["protocolo"],
                "consola_puerto": eq["consola"]["puerto"], "usuario": eq["consola"]["usuario"],
                "tiene_clave": bool(eq["consola"]["clave"]), "utc": eq["utc"], "leer": eq["leer"], "panel": eq["panel"]}

    def equipos_json(self, red_id: int, dp, admin: bool) -> list:
        """Las OLT de una red para el visor: las del panel y las cargadas en traza,
        cada una con sus placas y sus puertos (el chasis) y, para quien administra,
        cómo se llega a ella."""
        registrados = self.equipos(red_id)
        con_panel = self.panel(red_id) is not None
        campos = ("nombre", "origen", "modelo", "firmware", "leido", "error", "placas", "encendida_s", "descripcion")
        out, usados = [], set()
        for f in dp.fuentes if dp is not None else []:
            item = {k: f.get(k) for k in campos}
            if f["origen"] == "panel":
                item.update({"id": f"p{f['panel']}", "panel": f["panel"], "registrado": False})
                eq = next((e for e in registrados if con_panel and e["panel"] == f["panel"]), None)
                if eq is not None:
                    # (una copia: lo leído del panel queda guardado y no se toca)
                    item.update({"id": eq["id"], "registrado": True, "modelo": item["modelo"] or eq["modelo"] or None,
                                 "placas": [dict(pl, puertos=[dict(x) for x in pl["puertos"]]) for pl in f["placas"]]})
                    self._sumar_directo(item, red_id, eq)
                if admin and f.get("host"):
                    item["host_panel"] = f["host"]
            else:
                eq = next((e for e in registrados if e["id"] == f["id"]), None)
                item.update({"id": f["id"], "panel": None, "registrado": True})
            if eq is not None:
                usados.add(eq["id"])
                if admin:
                    item["conexion"] = self.conexion_json(eq)
            item["chasis"] = chasis_de(item["modelo"], item["placas"])
            item["chasis_nombre"] = nombre_chasis(item["modelo"], item["chasis"])
            # Un modelo elegido que no es el que dicen las placas: se dibuja el elegido, con el aviso.
            suyo = chasis_de(None, item["placas"]) if item["modelo"] else None
            if suyo and item["chasis"] and suyo != item["chasis"]:
                aviso = (f"Por dónde tiene las placas de control y de energía parece {CHASIS[suyo]}, y el modelo "
                         f"indicado es {item['chasis_nombre']}: el dibujo puede no ser el suyo.")
                item["nota"] = f"{item['nota']} {aviso}" if item.get("nota") else aviso
                item["chasis_dudoso"] = True
            out.append(item)
        for eq in registrados:  # las cargadas de las que no hay nada leído
            if eq["id"] in usados:
                continue
            e = self.lectura_de(red_id, eq["id"])
            if not eq["leer"]:
                error = "no se lee: está en pausa"
            elif not eq["snmp"]["community"]:
                error = "falta la comunidad de lectura"
            elif con_panel and eq["panel"] is not None:
                error = "el panel no entregó esa OLT"
            else:
                error = e["error"] or "se está leyendo por primera vez"
            item = {"id": eq["id"], "registrado": True, "nombre": eq["nombre"], "origen": "directa", "panel": eq["panel"],
                    "modelo": eq["modelo"] or None, "firmware": None, "leido": None, "error": error, "placas": [],
                    "chasis": chasis_de(eq["modelo"], [])}
            item["chasis_nombre"] = nombre_chasis(item["modelo"], item["chasis"])
            if admin:
                item["conexion"] = self.conexion_json(eq)
            out.append(item)
        return out

    def _sumar_directo(self, item: dict, red_id: int, eq: dict):
        """A una OLT del panel, lo que traza le leyó directo: lo que emite cada puerto PON (el panel no lo da)."""
        if not self.se_lee(eq):
            return
        e = self.lectura_de(red_id, eq["id"])
        if e["lectura"] is None:
            if e["error"]:
                item["nota"] = f"No se pudo leer directo de la OLT: {e['error']}."
            return
        directas = {p["slot"]: p for p in placas_de_lectura(e["lectura"])}
        if not item["placas"]:
            item["placas"] = list(directas.values())
            return
        for placa in item["placas"]:
            suya = directas.get(placa["slot"])
            if suya is None:
                continue
            placa["nombre"] = placa["nombre"] or suya["nombre"]
            de = {(x["tipo"], x["puerto"]): x for x in suya["puertos"]}
            for puerto in placa["puertos"]:
                otro = de.get((puerto["tipo"], puerto["puerto"]), {})
                for campo in ("tx", "temperatura", "tension", "corriente"):
                    if campo in otro:
                        puerto[campo] = otro[campo]

    def olt(self, store, red_id: int, historia=None, refrescar=False, admin: bool = False) -> dict:
        """El tablero de la OLT de una red, con lo que se leyó de ella (el panel o
        traza, directo): cada ONT (estado, potencia, última caída, su contrato de
        Wispro y su cliente y su caja del mapa), los puertos PON, las cuentas, las
        novedades y los equipos con sus placas. Con el historial propio, también lo
        que cayó y volvió en los últimos dos días."""
        out = {"configurada": self.estado(red_id), "errores": [], "administra": admin}
        dw = dp = None
        if self.lee_olt(red_id):
            _, dw, dp = self._leer_redes(store, [red_id], out, refrescar)[0]
        out["equipos"] = self.equipos_json(red_id, dp, admin)
        if dp is None:
            return out
        u = umbrales_de(dp.umbrales)
        filas = store.clientes_red(red_id)
        cruce = Cruce(dw, filas) if dw is not None else None
        por_ont = {}  # sin contrato de Wispro: el cliente del mapa que tiene anotada esa ONT
        for row in filas:
            for sn in set(sns_en_texto(datos_de(row).get("ont"))):
                por_ont.setdefault(sn, []).append(row["id"])
        cajas, nombres_caja = {}, {}
        for row in store.naps_red(red_id) if dw is not None else []:
            nap, _por = caja_de_wispro(dw, row)
            if nap is not None:
                cajas[nap.get("id")] = row["id"]
                nombres_caja[row["id"]] = row["nombre"]
        onts = []
        for m in dp.onts:
            o = {k: m[k] for k in ("panel_id", "olt", "sn", "interfaz", "ont_id", "descripcion", "estado", "rx", "tx",
                                   "cuando", "ultima_caida", "causa", "distancia")}
            o["nivel"] = nivel_ont(m, u)
            if o["nivel"] == "caida":
                o["motivo"] = tipo_causa(m["causa"])
            c = contrato_de_ont(dw, m) if dw is not None else None
            if c is not None:
                item = cruce.items.get(c.get("id")) or {}
                o["contrato"] = item.get("numero")
                o["titular"] = item.get("cliente") or None
                o["direccion"] = item.get("direccion") or None
                o["nap"] = texto_corto((dw.naps_por_id.get(c.get("nap_id")) or {}).get("name"), 80)
                if c.get("nap_id") in cajas:
                    o["caja"] = cajas[c.get("nap_id")]
                en_mapa = cruce.en_traza(c.get("id")) or {}
                if en_mapa.get("id") is not None:
                    o["cliente"] = en_mapa["id"]
            if "cliente" not in o and m["sn"] and len(por_ont.get(m["sn"], [])) == 1:
                o["cliente"] = por_ont[m["sn"]][0]
            onts.append(o)
        onts.sort(key=lambda o: (str(o["olt"]), orden_interfaz(o["interfaz"]), o["ont_id"] if o["ont_id"] is not None else 10 ** 9))
        out.update({"olts": dp.olts, "leido": dp.leido, "umbrales": u, "onts": onts, "pon": resumen_pon(onts)})
        # A cada puerto PON, lo que se sabe de él como puerto: el tráfico y lo que emite su módulo.
        puertos = {(e["nombre"], x.get("interfaz")): x for e in out["equipos"] for placa in e["placas"]
                   for x in placa["puertos"] if x["tipo"] == "pon"}
        for g in out["pon"]:
            x = puertos.get((g["olt"], g["interfaz"]), {})
            g.update({"entra": x.get("entra"), "sale": x.get("sale"), "tx": x.get("tx")})
        out["resumen"] = resumen_onts(onts)
        out["novedades"] = novedades_olt(onts, out["pon"], nombres_caja, dp.leido, u, historia, red_id)
        if historia is not None:
            out["recientes"] = historia.incidentes(red_id, 48)
            out["historia"] = historia.desde(red_id)
        return out

    def olt_ont(self, red_id: int, panel_id, horas: int, refrescar=False, sn=None, historia=None) -> dict:
        """La potencia de una ONT en el tiempo y sus eventos: del panel (por su
        número ahí) o, si su OLT se lee directo, del historial propio (por su número
        de serie). Solo de una ONT de una OLT de esta red."""
        if not self.lee_olt(red_id):
            raise ApiError(HTTPStatus.NOT_FOUND, "Esta red no está conectada a una OLT.")
        dp = self.datos_panel(red_id)[0]
        if sn is not None:
            m = dp.por_sn.get(sn)
            if m is None or m["fuente"] != "olt":
                raise ApiError(HTTPStatus.NOT_FOUND, "Esa ONT no está en la OLT de esta red.")
            if historia is None:
                raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "El historial de la OLT no está disponible en este servidor.")
            return historia.serie_ont(red_id, sn, horas)
        p = self.panel(red_id)
        if p is None or panel_id not in dp.por_id:
            raise ApiError(HTTPStatus.NOT_FOUND, "Esa ONT no está en la OLT de esta red.")
        return self._guardado(("serie", red_id, panel_id, horas), VIVE_HISTORIA, lambda: p.serie(panel_id, horas), refrescar)

    # --- cargar, cambiar, quitar y probar una OLT (quien administra, desde el visor)
    def _cambiar_equipos(self, red_id: int, cambio):
        """Aplica cambio(lista) a las OLT de una red en integraciones.json, de a un cambio por vez."""
        with self._escritura:
            try:
                data = leer_config(self.ruta)
            except SystemExit:
                raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR,
                               "No se pudo leer la configuración de las integraciones en el servidor.") from None
            cfg = data["redes"].get(str(red_id))
            if not isinstance(cfg, dict):
                cfg = data["redes"][str(red_id)] = {}
            lista = [e for e in cfg["olts"] if isinstance(e, dict)] if isinstance(cfg.get("olts"), list) else []
            resultado = cambio(lista)
            if lista:
                cfg["olts"] = lista
            else:
                cfg.pop("olts", None)
            if not cfg:
                data["redes"].pop(str(red_id), None)
            try:
                guardar_config(self.ruta, data)
            except OSError as err:
                raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR,
                               f"No se pudo guardar en el servidor: {err.strerror or err}.") from None
        self.despertar.set()
        return resultado

    def _olts_del_panel(self, red_id: int) -> dict:
        """{número en el panel: nombre} de las OLT que el panel da para esta red (lo último leído)."""
        if self.panel(red_id) is None:
            return {}
        try:
            dp = self.datos_panel(red_id)[0]
        except IntegracionError:
            dp = self._ultimo(("panel", red_id))
        return {f["panel"]: f["nombre"] for f in dp.fuentes if f["origen"] == "panel"} if dp is not None else {}

    def guardar_equipo(self, red_id: int, data: dict, eq_id=None, usuario: str = "") -> dict:
        actuales = self.equipos(red_id)
        previo = next((e for e in actuales if e["id"] == eq_id), None)
        if eq_id is not None and previo is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Esa OLT ya no está cargada: la quitó otro usuario.")
        nuevo = equipo_field(data, previo)
        otros = [e for e in actuales if e["id"] != nuevo["id"]]
        if previo is None and len(otros) >= MAX_OLTS_RED:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Una red puede tener hasta {MAX_OLTS_RED} OLT.")
        del_panel = self._olts_del_panel(red_id)
        if nuevo["panel"] is not None:
            if self.panel(red_id) is None:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Esta red no está conectada a un panel de OLT.")
            if del_panel and nuevo["panel"] not in del_panel:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Esa OLT del panel no es de esta red.")
            if any(e["panel"] == nuevo["panel"] for e in otros):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Esa OLT del panel ya tiene cargada su conexión.")
            nuevo["nombre"] = del_panel.get(nuevo["panel"]) or nuevo["nombre"] or "OLT"
        else:
            if not nuevo["nombre"]:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Ponele un nombre a la OLT.")
            usados = {normalizado(e["nombre"]) for e in otros if e["panel"] is None} | {normalizado(n) for n in del_panel.values()}
            if normalizado(nuevo["nombre"]) in usados:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Ya hay una OLT con ese nombre en esta red.")

        def cambio(lista):
            for i, e in enumerate(lista):
                if e.get("id") == nuevo["id"]:
                    lista[i] = nuevo
                    return
            lista.append(nuevo)

        self._cambiar_equipos(red_id, cambio)
        log.info("OLT «%s» (%s) de la red %s: %s por %s", nuevo["nombre"], nuevo["host"], red_id,
                 "cambiada" if previo else "cargada", usuario)
        return {"id": nuevo["id"]}

    def quitar_equipo(self, red_id: int, eq_id: str, usuario: str = "") -> dict:
        def cambio(lista):
            quedan = [e for e in lista if e.get("id") != eq_id]
            if len(quedan) == len(lista):
                raise ApiError(HTTPStatus.NOT_FOUND, "Esa OLT ya no está cargada.")
            lista[:] = quedan

        self._cambiar_equipos(red_id, cambio)
        log.info("OLT %s de la red %s: quitada por %s", eq_id, red_id, usuario)
        return {"ok": True}

    def probar(self, red_id: int, data: dict) -> dict:
        """Prueba la conexión con los datos del formulario (y, de una OLT ya
        cargada, con la comunidad y la clave guardadas si no se escribieron otras)."""
        eq_id = data.get("id")
        previo = next((e for e in self.equipos(red_id) if e["id"] == eq_id), None) if isinstance(eq_id, str) else None
        eq = equipo_field(data, previo)
        if not self._probando.acquire(timeout=2):
            raise ApiError(HTTPStatus.TOO_MANY_REQUESTS, "Ya hay una prueba de conexión en curso: esperá a que termine.")
        try:
            return probar_equipo(eq)
        finally:
            self._probando.release()

    def _wispro_o_error(self, red_id: int):
        """Wispro para una acción (medir, agregar, vincular): la última lectura si es de
        hace menos de VIVE_ACCION (es lo que el usuario está viendo); si no, se lee con
        plazo, y si tarda o falla se usa la anterior que haya."""
        w = self.wispro(red_id)
        if w is None:
            raise ApiError(HTTPStatus.CONFLICT, "Esta red no está conectada con Wispro.")
        anterior = self._ultimo_con_edad(("wispro", red_id))
        if anterior and anterior[1] < VIVE_ACCION:
            return w, anterior[0]
        tarea = _HILOS.submit(self.datos_wispro, red_id)
        try:
            dw, _ = tarea.result(timeout=PLAZO_DATOS)
        except FuturesTimeout:
            if anterior:
                return w, anterior[0]
            raise ApiError(HTTPStatus.GATEWAY_TIMEOUT, "Wispro está tardando en responder: probá de nuevo en un momento.")
        except IntegracionError as err:
            if anterior and err.codigo != 401:
                return w, anterior[0]
            raise ApiError(HTTPStatus.BAD_GATEWAY, f"No se pudo leer Wispro: {err}.")
        return w, dw

    def _medir(self, red_id: int, w: Wispro, ids: list, plazo: float = PLAZO_MEDIR) -> dict:
        tareas = {cid: _HILOS.submit(self.en_vivo, red_id, cid, w) for cid in ids}
        wait(list(tareas.values()), timeout=max(5, plazo))
        medidas = {}
        for cid, tarea in tareas.items():
            if not tarea.done():
                medidas[cid] = {"error": "Wispro no respondió a tiempo"}
            elif isinstance(tarea.exception(), IntegracionError):
                err = tarea.exception()
                if err.codigo == 401:
                    raise ApiError(HTTPStatus.BAD_GATEWAY, "Wispro no aceptó el token: hay que revisarlo en el servidor.")
                medidas[cid] = {"error": str(err)}
            else:
                medidas[cid] = tarea.result()
        return {"medidas": medidas}

    def medir_nap(self, row) -> dict:
        red_id = row["red_id"]
        inicio = time.monotonic()
        w, dw = self._wispro_o_error(red_id)
        nap, _ = caja_de_wispro(dw, row)
        if nap is None:
            raise ApiError(HTTPStatus.CONFLICT, "Primero vinculá esta caja con su NAP de Wispro.")
        ids = [c.get("id") for c in dw.por_nap.get(nap.get("id"), []) if c.get("ont_serial_number")][:MAX_EN_VIVO]
        return self._medir(red_id, w, ids, PLAZO_MEDIR - (time.monotonic() - inicio))

    def medir_cliente(self, store, row) -> dict:
        red_id = row["red_id"]
        inicio = time.monotonic()
        w, dw = self._wispro_o_error(red_id)
        hit = Cruce(dw, store.clientes_red(red_id)).de_cliente.get(row["id"])
        if hit is None:
            raise ApiError(HTTPStatus.CONFLICT, "No se encontró el contrato de este cliente en Wispro.")
        return self._medir(red_id, w, [hit[0]], PLAZO_MEDIR - (time.monotonic() - inicio))

    def importar(self, store, row, ids: list, usuario: str) -> dict:
        """Agrega al mapa los clientes de una caja que están en Wispro y no en traza.
        El cruce se hace dentro de la misma transacción que los agrega: dos pedidos
        a la vez no duplican nada."""
        red_id = row["red_id"]
        _, dw = self._wispro_o_error(red_id)
        nap, _ = caja_de_wispro(dw, row)
        if nap is None:
            raise ApiError(HTTPStatus.CONFLICT, "Primero vinculá esta caja con su NAP de Wispro.")
        de_la_caja = {c.get("id"): c for c in dw.por_nap.get(nap.get("id"), [])}
        caja = [row["lon"], row["lat"]]

        def preparar(rows):
            cruce = Cruce(dw, rows)
            nuevos, omitidos = [], []
            for cid in ids:
                if cid not in de_la_caja:
                    omitidos.append({"contrato": cid, "motivo": "no es de esta caja en Wispro"})
                    continue
                item = cruce.items[cid]
                en_traza = cruce.en_traza(cid)
                # Un número que coincide lejos (a más de 2 km) no frena: es poco probable que sea el mismo.
                if en_traza and any(not d.get("lejos_m") for d in en_traza.get("dudosos", [])):
                    omitidos.append({"contrato": cid, "motivo": "hay un cliente en el mapa que podría ser este: confirmalo desde la caja"})
                    continue
                if en_traza and en_traza.get("dudosos"):
                    en_traza = None
                if en_traza:
                    omitidos.append({"contrato": cid, "motivo": "ya está en el mapa"})
                    continue
                if not item["ubicacion"]:
                    omitidos.append({"contrato": cid, "motivo": "no tiene ubicación en Wispro"})
                    continue
                d = haversine_m(caja, item["ubicacion"])
                if d > LEJOS_CAJA_M:
                    omitidos.append({"contrato": cid, "motivo": f"su ubicación en Wispro está a {d / 1000:.1f} km de la caja".replace(".", ",")})
                    continue
                nuevos.append(cliente_de_contrato(item, nap.get("name")))
            return nuevos, omitidos

        return store.importar_clientes(red_id, preparar, usuario, origen="wispro")

    def vincular(self, store, row, contrato_id: str, usuario: str) -> dict:
        """Confirma que un cliente de traza es el de un contrato de Wispro."""
        _, dw = self._wispro_o_error(row["red_id"])
        c = dw.por_id.get(contrato_id)
        if c is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Ese contrato ya no está en Wispro.")
        return store.vincular_cliente(row["id"], dw.contrato(c), usuario, {str(k).lower() for k in dw.por_id})

    def desvincular(self, store, row, contrato_id: str, usuario: str, deshacer: bool = False) -> dict:
        """El cliente no es el de ese contrato (o, con deshacer, sí puede serlo). Anda
        aunque Wispro no responda (entonces no se sabe qué datos había completado el
        vínculo, y quedan)."""
        if deshacer:
            return store.desvincular_cliente(row["id"], contrato_id, None, usuario, deshacer=True)
        try:
            _, dw = self._wispro_o_error(row["red_id"])
        except ApiError:
            dw = None
        c = dw.por_id.get(contrato_id) if dw is not None else None
        return store.desvincular_cliente(row["id"], contrato_id, dw.contrato(c) if c else None, usuario)

    # --- traer toda la red de Wispro (cajas y clientes)
    def _wispro_reciente(self, red_id: int):
        """Wispro leído recién (para mostrar qué se va a agregar), con plazo; si tarda o
        falla, la lectura anterior y una nota. Devuelve (DatosWispro, nota)."""
        if self.wispro(red_id) is None:
            raise ApiError(HTTPStatus.CONFLICT, "Esta red no está conectada con Wispro.")
        tarea = _HILOS.submit(self.datos_wispro, red_id, True)
        try:
            dw, falla = tarea.result(timeout=PLAZO_DATOS)
        except FuturesTimeout:
            anterior = self._ultimo(("wispro", red_id))
            if anterior is None:
                raise ApiError(HTTPStatus.GATEWAY_TIMEOUT, "Wispro está tardando en responder: probá de nuevo en un momento.")
            return anterior, f"Wispro está tardando en responder: se usa lo leído {hace_texto(anterior.cuando)}."
        except IntegracionError as err:
            raise ApiError(HTTPStatus.BAD_GATEWAY, f"No se pudo leer Wispro: {err}.")
        return dw, (f"Wispro: {falla}; se usa lo leído {hace_texto(dw.cuando)}." if falla else None)

    def misma_cuenta(self, red_id: int) -> list:
        """Las otras redes conectadas con la misma cuenta de Wispro (el mismo token)."""
        w = self.wispro(red_id)
        redes = self.config().get("redes")
        if w is None or not isinstance(redes, dict):
            return []
        out = []
        for clave in redes:
            if not clave.isdigit() or int(clave) == red_id:
                continue
            otra = self.wispro(int(clave))
            if otra is not None and otra.token == w.token and otra.url == w.url:
                out.append(int(clave))
        return out

    def previa_importacion(self, store, red_id: int, olts=None, fresco: bool = True) -> dict:
        """Qué cajas y clientes de Wispro se agregarían al mapa, sin cambiar nada. Con
        fresco=False (al elegir otras OLTs) alcanza con la última lectura de Wispro."""
        if fresco:
            dw, nota = self._wispro_reciente(red_id)
        else:
            (_, dw), nota = self._wispro_o_error(red_id), None
        plan = plan_importacion(dw, store.naps_red(red_id), store.clientes_red(red_id), olts=olts)
        out = {k: v for k, v in plan.items() if not k.startswith("_")}
        out["wispro"] = {"leido": dw.cuando}
        out["errores"] = [nota] if nota else []
        out["ultima"] = store.ultima_importacion(red_id)
        otras = [store.network_info(r) for r in self.misma_cuenta(red_id)]
        out["misma_cuenta"] = [r["nombre"] for r in otras if r]
        return out

    def importar_red(self, store, red_id: int, cajas: bool, clientes: bool, igual, olts, usuario: str) -> dict:
        """Agrega al mapa las cajas y los clientes de Wispro que faltan, de una vez (una
        versión: se deshace con deshacer_importacion), de las OLTs de `olts` (None: las
        que se eligen solas). Las cajas que podrían estar ya en el mapa (dudosas) van
        solo si están en `igual`."""
        _, dw = self._wispro_o_error(red_id)

        def preparar():
            plan = plan_importacion(dw, store.naps_red(red_id), store.clientes_red(red_id), igual, olts)
            nuevas = (plan["_cajas"] if cajas else []) + plan["_igual"]
            nuevos = nuevas + (plan["_clientes"] if clientes else [])
            if len(nuevos) > MAX_IMPORTACION:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"Son demasiados elementos para agregar de una vez ({len(nuevos)}).")
            return nuevos, {"agregados": {"cajas": len(nuevas), "clientes": len(nuevos) - len(nuevas)}}

        return store.importar_elementos(red_id, preparar, usuario, origen="wispro", lote=True)

    def quitar_olts(self, store, red_id: int, olts, usuario: str) -> dict:
        """Quita del mapa las cajas y los clientes de estas OLTs de Wispro (por la NAP de cada
        caja y la de cada contrato) que agregó una importación y siguen como quedaron."""
        _, dw = self._wispro_o_error(red_id)
        olts = set(olts)
        naps = {i for i, n in dw.naps_por_id.items() if isinstance(i, str) and i and clave_olt(n) in olts}
        ids = [r["id"] for r in store.naps_red(red_id) if (caja_de_wispro(dw, r)[0] or {}).get("id") in naps]
        cruce = Cruce(dw, store.clientes_red(red_id))
        ids += [cliente_id for cliente_id, (cid, _) in cruce.de_cliente.items()
                if cid in cruce.items and cruce.items[cid]["nap"] in naps]
        return store.quitar_importados(red_id, ids, usuario, "quitar lo de otra OLT")


    # --- sincronización con Wispro (0.18.0)
    def sincronizacion(self, red_id: int):
        """La configuración de la rutina de la red ({activo, cada_s, naps}), o None si no corre."""
        c = self.de_red(red_id).get("wispro")
        s = c.get("sincronizar") if isinstance(c, dict) else None
        if self.wispro(red_id) is None or not isinstance(s, dict) or s.get("activo") is not True:
            return None
        cada = s.get("cada_s")
        cada = cada if isinstance(cada, int) and not isinstance(cada, bool) else SINC_S
        return {"activo": True, "cada_s": max(SINC_MINIMO_S, cada), "naps": s.get("naps") is True}

    @contextlib.contextmanager
    def _candado_red(self, red_id: int):
        """Una sincronización (o creación de NAPs) por red a la vez, también entre la API
        y el comando integraciones, que son procesos distintos: un candado de archivo
        junto a integraciones.json, además del de los hilos."""
        with self._candado:
            hilo = self._sinc_candados.setdefault(red_id, threading.Lock())
        with hilo:
            ruta = os.path.join(os.path.dirname(os.path.abspath(self.ruta)), f".sincronizacion-{int(red_id)}.lock")
            with open(ruta, "a") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(fh, fcntl.LOCK_UN)

    def ultima_sincronizacion(self, red_id: int):
        return self._sinc_ultima.get(red_id)

    def sincronizar(self, store, red_id: int, naps=None) -> dict:
        """Una vuelta de la sincronización de una red. naps=None: lo que diga su
        configuración. Nunca lanza: una falla al leer Wispro queda en "error" y no toca
        nada; una falla al crear NAPs queda en "error_naps" (los clientes ya quedaron)."""
        inicio = time.monotonic()
        res = {"cuando": now_iso(), "altas": 0, "vinculados": 0, "cambios": 0, "movidos": 0, "bajas": 0,
               "naps_creadas": 0, "omitidos": [], "error": None, "error_naps": None}
        with self._candado_red(red_id):
            try:
                w, dw = self.wispro_fresco(red_id)
                incompleto = incompleto_wispro(dw)
                if incompleto:
                    raise IntegracionError(incompleto)
                solo = None
                if self.misma_cuenta(red_id):
                    solo = {n.get("id") for r in store.naps_red(red_id) for n in [caja_de_wispro(dw, r)[0]] if n}

                def preparar():
                    plan = plan_sincronizacion(dw, store.naps_red(red_id), store.clientes_red(red_id), solo,
                                               store.contratos_borrados(red_id))
                    return plan["_nuevos"], plan["_cambios"], {k: v for k, v in plan.items() if not k.startswith("_")}

                res.update(store.aplicar_sincronizacion(red_id, preparar, USUARIO_SINC))
                cfg = self.sincronizacion(red_id) or {}
                if naps if naps is not None else cfg.get("naps"):
                    try:
                        hechas = self._naps_a_wispro(store, red_id, w, dw, True, SINC_NAPS_POR_VUELTA, SINC_PAUSA_NAP_S)
                    except IntegracionError as err:  # los clientes ya quedaron; las NAPs, en la vuelta siguiente
                        hechas = {"creadas": getattr(err, "creadas", []), "dudosas": [], "rechazadas": [],
                                  "bloqueo": None}
                        res["error_naps"] = f"Wispro {err}"
                    res["naps_creadas"] = len(hechas["creadas"])
                    if hechas.get("bloqueo"):
                        res["error_naps"] = hechas["bloqueo"]
                    if hechas.get("rechazadas"):
                        res["omitidos"].append({"motivo": "cajas que Wispro no aceptó crear", "cantidad": len(hechas["rechazadas"]),
                                                "ejemplos": [f"{d['nombre']} ({d['motivo']})" for d in hechas["rechazadas"][:20]]})
                    if hechas["dudosas"]:
                        res["omitidos"].append({"motivo": "cajas con una NAP de Wispro de otro nombre a menos de 150 m: "
                                                "vincularlas a mano desde su ficha", "cantidad": len(hechas["dudosas"]),
                                                "ejemplos": [d["nombre"] for d in hechas["dudosas"][:20]]})
            except IntegracionError as err:
                res["error"] = f"Wispro {err}"
            except Exception as err:  # la rutina sigue con las otras redes
                log.exception("sincronización de la red %s", red_id)
                res["error"] = f"falla inesperada: {err}"
        res["duracion_s"] = round(time.monotonic() - inicio, 1)
        self._sinc_ultima[red_id] = res
        if res["error"]:
            log.warning("sincronización de la red %s: %s", red_id, res["error"])
        elif res["altas"] or res["cambios"] or res["bajas"] or res["naps_creadas"]:
            log.info("sincronización de la red %s: %d altas, %d cambios, %d bajas, %d NAPs creadas en Wispro",
                     red_id, res["altas"], res["cambios"], res["bajas"], res["naps_creadas"])
        return res

    def naps_a_wispro(self, store, red_id: int, aplicar: bool = False, limite=None, pausa: float = SINC_PAUSA_NAP_S) -> dict:
        """Las cajas de traza que faltan en Wispro; con aplicar, las crea (hasta `limite`)
        y anota en cada caja su NAP. Una falla de Wispro se lanza (IntegracionError)
        después de anotar lo que ya se creó."""
        with self._candado_red(red_id):
            w, dw = self.wispro_fresco(red_id)
            return self._naps_a_wispro(store, red_id, w, dw, aplicar, limite, pausa)

    def _naps_a_wispro(self, store, red_id, w, dw, aplicar, limite, pausa) -> dict:
        plan = plan_naps_a_wispro(dw, store.naps_red(red_id))
        plan["creadas"], plan["rechazadas"] = [], []
        if not aplicar:
            return plan
        for c in plan["por_nombre"]:
            store.anotar_nap_wispro(c["id"], c["nap_id"], USUARIO_SINC)
        try:
            for i, c in enumerate(plan["crear"][:limite] if limite is not None else plan["crear"]):
                if i and pausa:
                    time.sleep(pausa)
                try:
                    nap = w.crear_nap(campos_nap(c))
                except IntegracionError as err:
                    if err.codigo in (400, 404, 409, 412, 422):  # esa caja no (se sigue con las otras)
                        plan["rechazadas"].append({"id": c["id"], "nombre": c["nombre"], "motivo": str(err)[:200]})
                        continue
                    err.creadas = plan["creadas"]
                    raise
                store.anotar_nap_wispro(c["id"], nap["id"], USUARIO_SINC)
                plan["creadas"].append({"id": c["id"], "nombre": c["nombre"], "nap_id": nap["id"]})
        finally:
            if plan["creadas"]:
                self.olvidar(("wispro", red_id))  # la próxima lectura ya las trae
        return plan


def cliente_de_contrato(item: dict, nap_nombre) -> dict:
    """Un cliente de traza con lo que dice su contrato de Wispro."""
    nombre = check_text(item["cliente"] or (f"Contrato #{item['numero']}" if item["numero"] is not None else "Cliente"),
                        "nombre")[:MAX_NOMBRE].strip()
    datos = {
        "contrato": str(item["numero"]) if item["numero"] is not None else None,
        "abonado": str(item["cliente_numero"]) if item["cliente_numero"] is not None else None,
        "direccion": item["direccion"],
        "ont": item["sn"],
        "nap_puerto": texto_corto(nap_nombre, 80),
    }
    datos["wispro_llenados"] = ",".join(k for k, v in datos.items() if v not in (None, ""))
    datos["wispro_contrato"] = item["id"]
    datos = datos_field({"datos": datos})
    lon, lat = coord_pair(*item["ubicacion"])
    return {"tipo": "cliente", "nombre": nombre, "estado": ESTADOS_WISPRO.get(item["estado"], "instalado"),
            "lon": lon, "lat": lat, "datos": datos, "notas": ""}


def caja_de_nap(n: dict, nombre: str, u) -> dict:
    """Una caja NAP de traza con lo que dice su NAP de Wispro (queda vinculada)."""
    datos = {"wispro_nap": n.get("id"), "wispro_nap_nombre": nombre}
    capacidad = numero(n.get("capacity"))  # 16 (o "16")
    if capacidad is not None and capacidad.is_integer() and 0 < capacidad <= 1024:
        datos["puertos"] = str(int(capacidad))
        datos["wispro_llenados"] = "puertos"
    lon, lat = coord_pair(*u)
    return {"tipo": "nap", "nombre": check_text(nombre, "nombre")[:MAX_NOMBRE].strip() or "NAP", "estado": "instalado",
            "lon": lon, "lat": lat, "datos": datos_field({"datos": datos}), "notas": ""}


SIN_OLT = "sin-olt"  # las NAPs de Wispro que no tienen OLT, como si fueran una


def clave_olt(n: dict) -> str:
    olt = n.get("olt_id")
    return olt if isinstance(olt, str) and olt else SIN_OLT


def grupos_olt(dw: DatosWispro, naps: list, en_mapa_por_nap: Counter) -> list:
    """Las NAPs de Wispro por OLT: cuántas son, cuántas tienen contratos, cuántas están en el
    mismo lugar que una NAP de otra OLT (gemelas) y cuántas cajas del mapa son de esa OLT."""
    grupos, lugares = {}, {}
    for n in naps:
        k = clave_olt(n)
        g = grupos.setdefault(k, {"id": k, "nombre": texto_corto((dw.olts.get(k) or {}).get("name"), 80)
                                   or ("Sin OLT" if k == SIN_OLT else "OLT sin nombre"),
                                   "cajas": 0, "con_contratos": 0, "contratos": 0, "gemelas": 0, "en_mapa": 0})
        g["cajas"] += 1
        contratos = len(dw.por_nap.get(n["id"], []))
        g["con_contratos"] += 1 if contratos else 0
        g["contratos"] += contratos
        g["en_mapa"] += en_mapa_por_nap.get(n["id"], 0)
        u = ubicacion(n.get("latitude"), n.get("longitude"))
        if u:
            lugares.setdefault((round(u[0], 5), round(u[1], 5)), []).append(k)  # el mismo lugar: a menos de 1 m
    for ks in lugares.values():
        for k in ks:
            if any(o != k for o in ks):
                grupos[k]["gemelas"] += 1
    activa = lambda g: g["con_contratos"] > 0.05 * g["cajas"]
    for g in grupos.values():
        # Reemplazada: casi sin contratos y con la mayoría de sus NAPs en el mismo lugar que las de
        # otra OLT que sí se usa (por ejemplo, las cajas de una OLT vieja cargadas de nuevo en la nueva).
        g["reemplazada"] = (len(grupos) >= 2 and not activa(g) and g["gemelas"] * 2 >= g["cajas"]
                            and any(o is not g and activa(o) for o in grupos.values()))
    return sorted(grupos.values(), key=lambda g: (-g["contratos"], -g["cajas"], g["nombre"]))


def plan_importacion(dw: DatosWispro, naps_rows, clientes_rows, igual=(), olts=None) -> dict:
    """Qué cajas y qué clientes de Wispro faltan en el mapa, listos para agregar
    (_cajas, _clientes), y por qué no se agrega el resto. Usa el mismo cruce que la
    ficha de la caja: no se agrega lo que ya está ni lo que podría estar. Se traen
    las NAPs (y los contratos de las NAPs) de las OLTs de `olts`; sin elegir, de todas
    salvo las que parecen reemplazadas por otra. Una caja del mapa sin vincular puede
    ser una (y solo una) de las NAPs que faltan: la más cercana, a menos de
    DUDA_CAJA_M, queda como dudosa y se agrega solo si su id está en `igual` (_igual)."""
    en_mapa, sueltas, en_mapa_por_nap = set(), [], Counter()
    for r in naps_rows:
        nap, _ = caja_de_wispro(dw, r)
        if nap is not None:
            en_mapa.add(nap.get("id"))
            en_mapa_por_nap[nap.get("id")] += 1
        else:
            sueltas.append(r)  # cajas del mapa sin NAP de Wispro: podrían ser una de las que faltan
    igual = set(igual)
    naps = [n for i, n in dw.naps_por_id.items() if isinstance(i, str) and i]  # una vez cada una
    grupos = grupos_olt(dw, naps, en_mapa_por_nap)
    elegidas = {g["id"] for g in grupos if not g["reemplazada"]} if olts is None else set(olts)
    nombre_olt = {g["id"]: g["nombre"] for g in grupos}
    faltan, cajas_omitidas, cajas_ya = [], [], 0
    for n in naps:
        if clave_olt(n) not in elegidas:
            continue
        nombre = texto_corto(n.get("name"), MAX_NOMBRE) or "NAP"
        if n["id"] in en_mapa:
            cajas_ya += 1
            continue
        u = ubicacion(n.get("latitude"), n.get("longitude"))
        if not u:
            cajas_omitidas.append({"nombre": nombre, "motivo": "no tiene ubicación en Wispro"})
            continue
        faltan.append((n, nombre, u))
    # Cada caja suelta con la NAP más cercana, de a pares (una caja, una NAP), empezando
    # por los pares más cercanos: aunque Wispro tenga muchas NAPs amontonadas cerca, una
    # caja del mapa aparta una sola.
    pares = sorted((haversine_m(u, [r["lon"], r["lat"]]), nombre, n["id"], r["id"], r)
                   for r in sueltas for n, nombre, u in faltan)
    duda_de, con_caja = {}, set()
    for distancia, _, nap_id, caja_id, r in pares:
        if distancia > DUDA_CAJA_M:
            break
        if nap_id in duda_de or caja_id in con_caja:
            continue
        duda_de[nap_id] = (distancia, r)
        con_caja.add(caja_id)
    cajas, con_igual, dudosas = [], [], []
    for n, nombre, u in faltan:
        duda = duda_de.get(n["id"])
        if duda is None:
            cajas.append(caja_de_nap(n, nombre, u))
        elif n["id"] in igual:
            con_igual.append(caja_de_nap(n, nombre, u))
        else:
            distancia, r = duda
            dudosas.append({"id": n["id"], "nombre": nombre, "distancia_m": round(distancia),
                            "caja": {"id": r["id"], "nombre": r["nombre"] or "Caja sin nombre"}})

    cruce = Cruce(dw, clientes_rows)
    clientes, motivos, clientes_ya = [], {}, 0
    clientes_por_olt = Counter()  # clientes del mapa de cada OLT (por la NAP de su contrato)
    for cliente_id, (cid, _) in cruce.de_cliente.items():
        n = dw.naps_por_id.get(cruce.items[cid]["nap"]) if cid in cruce.items else None
        if n is not None:
            clientes_por_olt[clave_olt(n)] += 1

    def omitir(motivo, item):
        numero = f" #{item['numero']}" if item["numero"] is not None else ""
        motivos.setdefault(motivo, []).append(f"{item['cliente'] or 'Sin nombre'}{numero}")

    for cid, item in cruce.items.items():
        n = dw.naps_por_id.get(item["nap"])
        en_traza = cruce.en_traza(cid)
        if n is None:
            omitir("no tiene caja en Wispro", item)
        elif en_traza and not en_traza.get("dudosos"):
            clientes_ya += 1
        elif clave_olt(n) not in elegidas:
            omitir(f"es de una caja de {nombre_olt.get(clave_olt(n), 'otra OLT')}, que no se trae", item)
        elif en_traza and any(not d.get("lejos_m") for d in en_traza.get("dudosos", [])):
            omitir("podría ser un cliente que ya está en el mapa: se confirma desde su caja", item)
        elif not item["ubicacion"]:
            omitir("no tiene ubicación en Wispro", item)
        else:
            u = ubicacion(n.get("latitude"), n.get("longitude"))
            if u and haversine_m(u, item["ubicacion"]) > LEJOS_CAJA_M:
                omitir("su ubicación en Wispro está a más de 2 km de su caja", item)
            else:
                clientes.append(cliente_de_contrato(item, n.get("name")))
    for g in grupos:
        g["elegida"] = g["id"] in elegidas
        g["clientes_en_mapa"] = clientes_por_olt.get(g["id"], 0)
    return {
        "olts": grupos,
        "cajas": {"total": len(naps), "nuevas": len(cajas), "ya": cajas_ya, "omitidas": cajas_omitidas,
                  "dudosas": dudosas},
        "clientes": {"total": len(cruce.items), "nuevos": len(clientes), "ya": clientes_ya,
                     "omitidos": [{"motivo": m, "cantidad": len(e), "ejemplos": e[:20]} for m, e in motivos.items()]},
        "_cajas": cajas,
        "_igual": con_igual,
        "_clientes": clientes,
    }


# ------------------------------------------- sincronización con Wispro (0.18.0)
#
# Una rutina (hilo "sincronizador") trae al mapa los clientes de Wispro y los mantiene
# al día, red por red, si en integraciones.json la red tiene
#   "wispro": {"token": "…", "sincronizar": {"activo": true, "cada_s": 120, "naps": true}}
# Solo le pide a Wispro (4 GET a su nube por vuelta): a la OLT no le suma nada. La
# potencia y el estado de la ONT de cada cliente siguen saliendo de la lectura de la
# OLT de siempre, por el número de serie que trae el contrato.
# Con "naps", las cajas de traza que Wispro no tiene se crean en Wispro (POST /naps).



def incompleto_wispro(dw: "DatosWispro"):
    """Si una lectura de Wispro parece incompleta (contratos sin sus clientes, o con
    cajas sin la lista de cajas), por qué; si no, None. Con eso no se toca nada:
    se borrarían datos que la vuelta siguiente vuelve a poner."""
    if dw.contratos and not dw.clientes:
        return "devolvió los contratos sin la lista de clientes"
    if not dw.naps and any(c.get("nap_id") for c in dw.contratos):
        return "devolvió contratos con caja sin la lista de cajas"
    if not dw.contratos and not dw.clientes and not dw.naps:
        return "no devolvió nada"
    return None


def lugar_texto(lonlat) -> str:
    return f"{lonlat[0]:.7f},{lonlat[1]:.7f}"


def al_lado(u, clave: str):
    """Un punto a unos metros de `u` ([lon, lat]), siempre el mismo para la misma clave:
    los clientes sin ubicación de una caja quedan alrededor de ella, sin taparla."""
    h = int(hashlib.sha256(clave.encode()).hexdigest()[:8], 16)
    ang = (h % 360) * math.pi / 180
    r = AL_LADO_M[(h // 360) % len(AL_LADO_M)]
    dlat = r * math.cos(ang) / 111320
    dlon = r * math.sin(ang) / (111320 * max(0.1, math.cos(math.radians(u[1]))))
    return [round(u[0] + dlon, 7), round(u[1] + dlat, 7)]


def lugar_de_contrato(item: dict, nap):
    """Dónde va el cliente de un contrato: ([lon, lat], aproximada) o (None, None).
    Su ubicación en Wispro; si no tiene (o está a más de 2 km de su caja, mal
    cargada), al lado de su caja."""
    u_nap = ubicacion(nap.get("latitude"), nap.get("longitude")) if nap else None
    u = item["ubicacion"]
    if u and not (u_nap and haversine_m(u, u_nap) > LEJOS_CAJA_M):
        return u, False
    if u_nap:
        return al_lado(u_nap, str(item["id"])), True
    return None, None


def plan_sincronizacion(dw: "DatosWispro", naps_rows, clientes_rows, solo_naps=None, borrados=()) -> dict:
    """Lo que cambia en el mapa en una vuelta: clientes nuevos (_nuevos), cambios en los
    que ya están (_cambios) y lo que no se pudo hacer (omitidos). Usa el mismo cruce que
    la ficha de la caja y "Traer de Wispro". A diferencia de "Traer de Wispro", agrega
    también los contratos sin caja (si tienen ubicación) y los sin ubicación que tienen
    caja (al lado de ella). Con solo_naps (otra red usa la misma cuenta de Wispro), solo
    los contratos de esas NAPs.
    Un cliente vinculado (o encontrado por su ONT o su número de contrato) recibe de
    Wispro lo que Wispro le había puesto (wispro_llenados) y lo que tiene vacío; su
    posición, solo si sigue donde la dejó la sincronización (wispro_lugar)."""
    cruce = Cruce(dw, clientes_rows)
    filas = {r["id"]: r for r in clientes_rows}
    nuevos, cambios, motivos = [], [], {}
    cuenta = Counter()

    def omitir(motivo, item):
        numero = f" #{item['numero']}" if item["numero"] is not None else ""
        motivos.setdefault(motivo, []).append(f"{item['cliente'] or 'Sin nombre'}{numero}")

    # Altas
    for cid, item in cruce.items.items():
        nap = dw.naps_por_id.get(item["nap"]) if item["nap"] else None
        en_traza = cruce.en_traza(cid)
        if en_traza and not en_traza.get("dudosos"):
            continue
        if str(cid).lower() in borrados:
            omitir("su cliente se borró del mapa a mano: no se vuelve a agregar", item)
            continue
        if solo_naps is not None and (nap is None or nap.get("id") not in solo_naps):
            omitir("su caja no es de esta red (la cuenta de Wispro es de varias redes)", item)
            continue
        if en_traza and any(not d.get("lejos_m") for d in en_traza["dudosos"]):
            omitir("podría ser un cliente que ya está en el mapa: se confirma desde su caja", item)
            continue
        lugar, aprox = lugar_de_contrato(item, nap)
        if lugar is None:
            omitir("no tiene ubicación ni caja en Wispro" if nap is None else
                   "no tiene ubicación en Wispro y su caja tampoco", item)
            continue
        f = cliente_de_contrato(dict(item, ubicacion=lugar), nap.get("name") if nap else None)
        datos = dict(f["datos"])
        datos["wispro_estado"] = ESTADO_WISPRO_TEXTO.get(item["estado"], item["estado"] or "")
        datos["wispro_lugar"] = lugar_texto(lugar)
        if aprox:
            datos["ubicacion_aprox"] = "caja"
        datos["wispro_llenados"] = ",".join([k for k in str(datos.get("wispro_llenados") or "").split(",") if k]
                                            + ["nombre", "estado"])
        f["datos"] = datos_field({"datos": datos})
        nuevos.append(f)

    # Vínculos y cambios
    for cliente_id, (cid, por) in cruce.de_cliente.items():
        asignado = cruce.de_contrato.get(cid) or {}
        if "id" not in asignado or por not in Cruce.FUERTES or cliente_id not in filas:
            continue  # repetidos o encontrados por algo flojo (nombre, abonado): no se tocan
        row, item = filas[cliente_id], cruce.items[cid]
        nap = dw.naps_por_id.get(item["nap"]) if item["nap"] else None
        datos = datos_de(row)
        antes = dict(datos)
        llenados = [k for k in str(datos.get("wispro_llenados") or "").split(",") if k]
        if str(datos.get("wispro_contrato") or "").lower() != str(cid).lower():
            datos["wispro_contrato"] = item["id"]
            cuenta["vinculados"] += 1
        valores = {"contrato": str(item["numero"]) if item["numero"] is not None else None,
                   "abonado": str(item["cliente_numero"]) if item["cliente_numero"] is not None else None,
                   "ont": item["sn"], "direccion": item["direccion"],
                   "nap_puerto": texto_corto(nap.get("name"), 80) if nap else None}
        for k, valor in valores.items():
            if k in llenados:
                if valor in (None, ""):
                    datos.pop(k, None)
                else:
                    datos[k] = valor
            elif valor not in (None, "") and datos.get(k) in (None, ""):
                datos[k] = valor
                llenados.append(k)
        datos["wispro_llenados"] = ",".join(dict.fromkeys(llenados))
        datos["wispro_estado"] = ESTADO_WISPRO_TEXTO.get(item["estado"], item["estado"] or "")
        cambio = {"id": cliente_id}
        if "nombre" in llenados and item["cliente"]:
            nombre = check_text(item["cliente"], "nombre")[:MAX_NOMBRE].strip()
            if nombre and nombre != row["nombre"]:
                cambio["nombre"] = nombre
        if "estado" in llenados:
            estado = ESTADOS_WISPRO.get(item["estado"], "instalado")
            if estado != row["estado"]:
                cambio["estado"] = estado
        ult = datos.get("wispro_lugar")
        if ult and lugar_texto([row["lon"], row["lat"]]) != ult:
            datos.pop("ubicacion_aprox", None)  # lo ubicó alguien a mano
        if ult:
            lugar, aprox = lugar_de_contrato(item, nap)
            if lugar is not None and lugar_texto(lugar) != ult and lugar_texto([row["lon"], row["lat"]]) == ult:
                cambio["lonlat"] = lugar
                datos["wispro_lugar"] = lugar_texto(lugar)
                if aprox:
                    datos["ubicacion_aprox"] = "caja"
                else:
                    datos.pop("ubicacion_aprox", None)
                cuenta["movidos"] += 1
        datos = datos_field({"datos": datos})
        if datos != datos_field({"datos": antes}) or len(cambio) > 1:
            cambio["datos"] = datos
            cambios.append(cambio)

    # Bajas: clientes vinculados con un contrato que Wispro ya no tiene (no se borran)
    bajas = []
    for r in clientes_rows:
        d = datos_de(r)
        u = d.get("wispro_contrato")
        if isinstance(u, str) and UUID.fullmatch(u) and u not in dw.por_id and u.lower() not in dw.por_id \
                and d.get("wispro_estado") != "baja" and r["id"] not in cruce.de_cliente:
            bajas.append(r)
    vinculados = sum(1 for r in clientes_rows if datos_de(r).get("wispro_contrato"))
    bajas_omitidas = 0
    if bajas and (not dw.contratos or (len(bajas) > 5 and len(bajas) > SINC_BAJAS_MAX * vinculados)):
        bajas_omitidas, bajas = len(bajas), []  # ¿Wispro devolvió una lista incompleta? Mejor no tocar.
    ya = {c["id"]: c for c in cambios}
    for r in bajas:
        d = datos_de(r)
        d["wispro_estado"] = "baja"
        if r["id"] in ya:
            ya[r["id"]]["datos"] = datos_field({"datos": d})
        else:
            cambios.append({"id": r["id"], "datos": datos_field({"datos": d})})

    omitidos = [{"motivo": m, "cantidad": len(e), "ejemplos": e[:20]} for m, e in motivos.items()]
    if bajas_omitidas:
        omitidos.append({"motivo": "contratos que Wispro dejó de mostrar de golpe: no se marcaron como baja",
                         "cantidad": bajas_omitidas, "ejemplos": []})
    return {"_nuevos": nuevos, "_cambios": cambios, "altas": len(nuevos), "vinculados": cuenta["vinculados"],
            "cambios": sum(1 for c in cambios if c["id"] not in {r["id"] for r in bajas}),
            "movidos": cuenta["movidos"], "bajas": len(bajas), "omitidos": omitidos}


def plan_naps_a_wispro(dw: "DatosWispro", naps_rows) -> dict:
    """Qué cajas de traza faltan en Wispro: las que se crean (crear), las que ya están con
    el mismo nombre y solo hay que anotar (por_nombre) y las que tienen cerca (a menos de
    DUDA_CAJA_M) una NAP de Wispro que no es de ninguna caja: podría ser la misma con
    otro nombre, y se vinculan a mano desde su ficha (dudosas)."""
    usadas, sueltas, por_nombre, vinculadas, perdidas, repetidas = set(), [], [], 0, [], []
    por_nap = Counter(caja_de_wispro(dw, r)[0].get("id") for r in naps_rows if caja_de_wispro(dw, r)[0] is not None)
    for r in naps_rows:
        if r["estado"] in ("proyectado", "baja"):
            continue  # una caja que todavía no está (o ya no está) no va a Wispro
        nap, por = caja_de_wispro(dw, r)
        if nap is None:
            if por == "perdida":
                perdidas.append({"id": r["id"], "nombre": r["nombre"]})
            sueltas.append(r)
            continue
        usadas.add(nap.get("id"))
        if por == "vinculada":
            vinculadas += 1
        elif por_nap[nap.get("id")] > 1:
            repetidas.append({"id": r["id"], "nombre": r["nombre"], "nap": nap.get("name")})
        else:
            por_nombre.append({"id": r["id"], "nombre": r["nombre"], "nap_id": nap.get("id"), "nap": nap.get("name")})
    libres = [(n, ubicacion(n.get("latitude"), n.get("longitude"))) for i, n in dw.naps_por_id.items()
              if isinstance(i, str) and i and i not in usadas]
    libres = [(n, u) for n, u in libres if u]
    crear, dudosas = [], []
    for r in sueltas:
        aca = [r["lon"], r["lat"]]
        cerca = min(((haversine_m(aca, u), n) for n, u in libres), key=lambda x: x[0], default=None)
        if cerca and cerca[0] <= DUDA_CAJA_M:
            dudosas.append({"id": r["id"], "nombre": r["nombre"], "nap": cerca[1].get("name"),
                            "distancia_m": round(cerca[0])})
            continue
        crear.append({"id": r["id"], "nombre": r["nombre"] or f"NAP {r['id']}", "lon": r["lon"], "lat": r["lat"],
                      "puertos": datos_de(r).get("puertos")})
    # Cajas vinculadas con NAPs que Wispro no lista: más probable una lista incompleta que
    # NAPs borradas. Así no se crea nada (se crearían otra vez las que ya están).
    bloqueo = None
    if perdidas:
        bloqueo = (f"Wispro no lista {len(perdidas)} NAP{'s' if len(perdidas) != 1 else ''} vinculada"
                   f"{'s' if len(perdidas) != 1 else ''} a cajas del mapa ({', '.join(str(p['nombre']) for p in perdidas[:5])})")
        bloqueo += ": no se crea ninguna hasta aclararlo (si se borraron en Wispro, volvé a vincular esas cajas desde su ficha)"
        crear = []
    return {"crear": crear, "por_nombre": por_nombre, "dudosas": dudosas, "vinculadas": vinculadas,
            "repetidas": repetidas, "bloqueo": bloqueo}


def campos_nap(c: dict) -> dict:
    """Lo que se le manda a Wispro para crear una caja de traza."""
    campos = {"name": str(c["nombre"])[:80], "details": f"Creada desde traza (elemento {c['id']})",
              "latitude": f"{c['lat']:.7f}", "longitude": f"{c['lon']:.7f}"}
    p = numero(c.get("puertos"))
    # Wispro exige capacity > 0: sin bocas cargadas en traza, CAPACIDAD_NAP (se corrige en Wispro o en traza).
    campos["capacity"] = int(p) if p is not None and p.is_integer() and 0 < p <= 1024 else CAPACIDAD_NAP
    return campos


def olts_field(data: dict, opcional: bool = False):
    """Las OLTs de Wispro elegidas: una lista de ids (None si es opcional y no vino)."""
    value = data.get("olts")
    if value is None and opcional:
        return None
    if not isinstance(value, list) or len(value) > 50 or not all(isinstance(o, str) and 0 < len(o) <= 100 for o in value):
        raise ApiError(HTTPStatus.BAD_REQUEST, "olts tiene que ser una lista de OLTs de Wispro.")
    return value


def contratos_field(data: dict) -> list:
    value = data.get("contratos")
    if not isinstance(value, list) or not value or len(value) > MAX_CONTRATOS_NAP:
        raise ApiError(HTTPStatus.BAD_REQUEST, "contratos tiene que ser una lista de contratos de Wispro.")
    out = []
    for item in value:
        if not isinstance(item, str) or not UUID.fullmatch(item):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Contrato de Wispro inválido.")
        if item not in out:
            out.append(item)
    return out


def contrato_field(data: dict) -> str:
    value = data.get("contrato")
    if not isinstance(value, str) or not UUID.fullmatch(value):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Contrato de Wispro inválido.")
    return value


# ----------------------------------------------------------------------- HTTP

# ------------------------------------------------------ historial de la OLT
#
# Cada pocos minutos traza anota cómo está la OLT de cada red conectada al panel:
# por puerto PON (y de toda la red), cuántas ONT hay y cuántas en línea, y la
# potencia que reciben; y qué ONT cayó o volvió desde la anotación anterior. Va en
# olt.db, junto a la base de la red. No guarda nombres: solo números de serie.

MUESTREO_S = 300  # cada cuánto se anota
GUARDA_FINA_DIAS = 8  # las anotaciones de cada pocos minutos; después queda una por hora
GUARDA_DIAS = 400  # y nada más viejo que esto
HORAS_HISTORIA = (24, 168, 720)  # lo que se puede pedir: un día, una semana, un mes
VUELTA_ENCENDIDA_S = 2 ** 32 // 100  # sysUpTime (centésimas, 32 bits) vuelve a 0 a los ~497 días
TOLERANCIA_RELOJ_S = 120  # cuánto se le perdona al reloj de la OLT respecto del del servidor
REINCIDE_24H, REINCIDE_7D = 3, 6  # cortes para ser reincidente
LARGA_DIAS = 3  # una caída de más de 3 días ya no es «de ahora» (bajas sin desautorizar, apagadas)


class HistoriaOlt:
    def __init__(self, ruta: str):
        self.ruta = ruta
        self.local = threading.local()
        self._candado = threading.Lock()  # una anotación por vez
        c = self.conn()
        for sentencia in (
            """CREATE TABLE IF NOT EXISTS muestras (
                 red INTEGER NOT NULL, olt TEXT NOT NULL, pon TEXT NOT NULL, t INTEGER NOT NULL,
                 onts INTEGER NOT NULL, en_linea INTEGER NOT NULL, rx_prom REAL, rx_min REAL,
                 PRIMARY KEY (red, olt, pon, t)) WITHOUT ROWID""",
            """CREATE TABLE IF NOT EXISTS estados (
                 red INTEGER NOT NULL, sn TEXT NOT NULL, en_linea INTEGER NOT NULL, olt TEXT, pon TEXT,
                 desde INTEGER NOT NULL, PRIMARY KEY (red, sn)) WITHOUT ROWID""",
            """CREATE TABLE IF NOT EXISTS eventos (
                 id INTEGER PRIMARY KEY, red INTEGER NOT NULL, t INTEGER NOT NULL, sn TEXT NOT NULL, olt TEXT,
                 pon TEXT, tipo TEXT NOT NULL, causa TEXT)""",
            "CREATE INDEX IF NOT EXISTS eventos_red_t ON eventos(red, t)",
            # La potencia de cada ONT de una OLT que se lee directo (las del panel, las guarda el panel).
            """CREATE TABLE IF NOT EXISTS lecturas (
                 red INTEGER NOT NULL, sn TEXT NOT NULL, t INTEGER NOT NULL, rx REAL NOT NULL,
                 PRIMARY KEY (red, sn, t)) WITHOUT ROWID""",
            # Lo que pasa por cada puerto (bits por segundo): los PON ('pon:0/18/3') y los de subida ('eth:0/9/0').
            """CREATE TABLE IF NOT EXISTS trafico (
                 red INTEGER NOT NULL, olt TEXT NOT NULL, puerto TEXT NOT NULL, t INTEGER NOT NULL,
                 entra REAL, sale REAL, PRIMARY KEY (red, olt, puerto, t)) WITHOUT ROWID""",
            "CREATE INDEX IF NOT EXISTS eventos_red_sn ON eventos(red, sn, t)",
            # Las caídas, corte por corte (0.17.0): la última foto de cada ONT de una OLT que se lee directo,
            # cada corte con su inicio, su fin y su motivo, y la lista de lo que abrió y cerró (lo que lee el bot).
            """CREATE TABLE IF NOT EXISTS cortes_foto (
                 red INTEGER NOT NULL, sn TEXT NOT NULL, olt TEXT NOT NULL, eq TEXT NOT NULL, pon TEXT, ont_id INTEGER,
                 en_linea INTEGER NOT NULL, caida_t INTEGER, t INTEGER NOT NULL, PRIMARY KEY (red, sn)) WITHOUT ROWID""",
            """CREATE TABLE IF NOT EXISTS cortes (
                 id INTEGER PRIMARY KEY, red INTEGER NOT NULL, olt TEXT NOT NULL, sn TEXT NOT NULL, pon TEXT,
                 ont_id INTEGER, inicio INTEGER NOT NULL, fin INTEGER, causa TEXT, motivo TEXT NOT NULL,
                 breve INTEGER NOT NULL DEFAULT 0, origen TEXT NOT NULL, aviso INTEGER NOT NULL, cierre TEXT)""",
            "CREATE INDEX IF NOT EXISTS cortes_red_inicio ON cortes(red, inicio)",
            "CREATE INDEX IF NOT EXISTS cortes_abiertos ON cortes(red, olt, sn) WHERE fin IS NULL",
            """CREATE TABLE IF NOT EXISTS cortes_log (
                 id INTEGER PRIMARY KEY AUTOINCREMENT, red INTEGER NOT NULL, corte_id INTEGER NOT NULL,
                 tipo TEXT NOT NULL, t INTEGER NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS cortes_log_red ON cortes_log(red, id)",
            """CREATE TABLE IF NOT EXISTS cortes_olt (
                 red INTEGER NOT NULL, olt TEXT NOT NULL, encendida_s INTEGER, t INTEGER NOT NULL,
                 PRIMARY KEY (red, olt)) WITHOUT ROWID""",
        ):
            c.execute(sentencia)
        self.close()

    def conn(self) -> sqlite3.Connection:
        c = getattr(self.local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.ruta, timeout=10, isolation_level=None)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA busy_timeout=10000")
            self.local.conn = c
        return c

    def close(self):
        c = getattr(self.local, "conn", None)
        if c is not None:
            self.local.conn = None
            c.close()

    def anotar(self, red_id: int, dp) -> dict:
        """Anota una lectura del panel. Lleva la hora en que el panel leyó la OLT,
        así la misma lectura no se anota dos veces (ni una vieja, si el panel dejó
        de leer). La primera vez que se ve una ONT se anota su estado, sin evento."""
        t = int(momento(dp.leido) or time.time())
        t -= t % 60
        with self._candado:
            c = self.conn()
            if c.execute("SELECT 1 FROM muestras WHERE red = ? AND olt = '' AND pon = '' AND t >= ?", (red_id, t)).fetchone():
                return {"muestras": 0, "eventos": 0}
            grupos = {}
            for m in dp.onts:
                for clave in ((m["olt"] or "", m["interfaz"] or "?"), ("", "")):
                    g = grupos.setdefault(clave, [0, 0, []])
                    g[0] += 1
                    if m["estado"] == "online":
                        g[1] += 1
                        if m["rx"] is not None:
                            g[2].append(m["rx"])
            c.execute("BEGIN IMMEDIATE")
            try:
                c.executemany("INSERT OR IGNORE INTO muestras (red, olt, pon, t, onts, en_linea, rx_prom, rx_min) "
                              "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                              [(red_id, olt, pon, t, n, en, round(sum(rx) / len(rx), 2) if rx else None, min(rx) if rx else None)
                               for (olt, pon), (n, en, rx) in grupos.items()])
                antes = {r["sn"]: r for r in c.execute("SELECT sn, en_linea, desde FROM estados WHERE red = ?", (red_id,))}
                eventos = []
                for m in dp.onts:
                    if not m["sn"]:
                        continue
                    en = 1 if m["estado"] == "online" else 0
                    previo = antes.get(m["sn"])
                    if previo is not None and previo["en_linea"] == en:
                        continue
                    cuando = t
                    if not en:
                        # La hora de la caída según la OLT, si es posterior a lo último que se anotó de esa ONT.
                        cayo = momento(m["ultima_caida"])
                        if cayo is not None and cayo <= t + 600 and (previo is None or cayo > previo["desde"]):
                            cuando = int(cayo)
                    if previo is not None:
                        eventos.append((red_id, cuando, m["sn"], m["olt"], m["interfaz"], "vuelve" if en else "cae",
                                        None if en else texto_corto(m["causa"], 60)))
                    c.execute("INSERT INTO estados (red, sn, en_linea, olt, pon, desde) VALUES (?, ?, ?, ?, ?, ?) "
                              "ON CONFLICT (red, sn) DO UPDATE SET en_linea = excluded.en_linea, olt = excluded.olt, "
                              "pon = excluded.pon, desde = excluded.desde",
                              (red_id, m["sn"], en, m["olt"], m["interfaz"], cuando))
                c.executemany("INSERT INTO eventos (red, t, sn, olt, pon, tipo, causa) VALUES (?, ?, ?, ?, ?, ?, ?)", eventos)
                c.executemany("INSERT OR IGNORE INTO lecturas (red, sn, t, rx) VALUES (?, ?, ?, ?)",
                              [(red_id, m["sn"], t - t % LECTURAS_S, m["rx"]) for m in dp.onts
                               if m["fuente"] == "olt" and m["sn"] and m["rx"] is not None and m["estado"] == "online"])
                c.executemany("INSERT OR IGNORE INTO trafico (red, olt, puerto, t, entra, sale) VALUES (?, ?, ?, ?, ?, ?)",
                              [(red_id, f["nombre"], x["clave"], t, x.get("entra"), x.get("sale"))
                               for f in getattr(dp, "fuentes", ()) for placa in f["placas"] for x in placa["puertos"]
                               if x.get("entra") is not None or x.get("sale") is not None])
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return {"muestras": len(grupos), "eventos": len(eventos)}

    # --- las caídas, corte por corte (0.17.0)
    def registrar_cortes(self, red_id: int, olt: str, onts: list, t: int, encendida_s=None, olt_id: str = None) -> dict:
        """Compara una lectura de las ONT de una OLT (como las da medidas_directas) con
        la anterior y anota los cortes: cuándo empezó cada uno (la hora de caída de la
        OLT si es creíble; si no, la de la lectura), cuándo terminó y por qué. Ve también
        los cortes breves que empiezan y terminan entre dos lecturas (la OLT anotó una
        caída nueva y la ONT sigue en línea). Si la OLT se reinició (su tiempo encendida
        bajó), lo que cae en esa pasada va con origen 'olt' y sin aviso. Una lectura sin
        ONT no toca nada. Cada OLT se distingue por su id de equipo (olt_id; sin él, por
        el nombre): dos con el mismo nombre no se pisan. Devuelve cuántos cortes abrió y cerró."""
        onts = [m for m in onts if m.get("sn")]
        if not onts:
            return {"abiertos": 0, "cerrados": 0}
        t = int(t)
        tol = TOLERANCIA_RELOJ_S
        eq = str(olt_id) if olt_id else olt
        abiertos_n = cerrados_n = 0
        with self._candado:
            c = self.conn()
            c.execute("BEGIN IMMEDIATE")
            try:
                previa = c.execute("SELECT encendida_s FROM cortes_olt WHERE red = ? AND olt = ?", (red_id, eq)).fetchone()
                antes = previa["encendida_s"] if previa is not None else None
                # (sysUpTime es de 32 bits en centésimas: a los ~497 días vuelve a 0 sin que la OLT se reinicie)
                vuelta = antes is not None and antes > VUELTA_ENCENDIDA_S - 2 * 3600
                reinicio = antes is not None and isinstance(encendida_s, int) and encendida_s < antes and not vuelta
                c.execute("INSERT INTO cortes_olt (red, olt, encendida_s, t) VALUES (?, ?, ?, ?) ON CONFLICT (red, olt) "
                          "DO UPDATE SET encendida_s = excluded.encendida_s, t = excluded.t",
                          (red_id, eq, encendida_s if isinstance(encendida_s, int) else None, t))
                # Las fotos y los cortes abiertos de toda la red: una ONT que pasa a otra OLT sigue siendo la misma.
                fotos = {r["sn"]: r for r in c.execute("SELECT * FROM cortes_foto WHERE red = ?", (red_id,))}
                abiertos = {r["sn"]: r["id"] for r in c.execute("SELECT id, sn FROM cortes WHERE red = ? AND fin IS NULL", (red_id,))}
                origen, aviso = ("olt", 0) if reinicio else ("lectura", 1)

                def abrir(m, inicio, causa, de=origen, av=aviso, breve=0, fin=None):
                    nonlocal abiertos_n, cerrados_n
                    cur = c.execute("INSERT INTO cortes (red, olt, sn, pon, ont_id, inicio, fin, causa, motivo, breve, origen, "
                                    "aviso, cierre) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                    (red_id, olt, m["sn"], m.get("interfaz"), m.get("ont_id"), inicio, fin, causa,
                                     tipo_causa(causa), breve, de, av, "volvio" if fin is not None else None))
                    c.execute("INSERT INTO cortes_log (red, corte_id, tipo, t) VALUES (?, ?, 'abre', ?)", (red_id, cur.lastrowid, t))
                    abiertos_n += 1
                    if fin is not None:
                        c.execute("INSERT INTO cortes_log (red, corte_id, tipo, t) VALUES (?, ?, 'cierra', ?)", (red_id, cur.lastrowid, t))
                        cerrados_n += 1
                    else:
                        abiertos[m["sn"]] = cur.lastrowid

                def cerrar(sn, fin, cierre="volvio"):
                    nonlocal cerrados_n
                    corte_id = abiertos.pop(sn, None)
                    if corte_id is None:
                        return
                    c.execute("UPDATE cortes SET fin = MAX(inicio, ?), cierre = ? WHERE id = ?", (fin, cierre, corte_id))
                    c.execute("INSERT INTO cortes_log (red, corte_id, tipo, t) VALUES (?, ?, 'cierra', ?)", (red_id, corte_id, t))
                    cerrados_n += 1

                for m in onts:
                    sn = m["sn"]
                    en = m.get("estado") == "online"
                    caida = momento(m.get("ultima_caida"))
                    caida = int(caida) if caida is not None and caida <= t + tol else None  # (una hora del futuro no se cree)
                    causa = texto_corto(m.get("causa"), 60)
                    p = fotos.pop(sn, None)
                    # Una caída que la OLT anotó después de la lectura anterior (y que no es la misma de antes).
                    nueva = caida is not None and (p is None or (caida != p["caida_t"] and caida > p["t"] - tol))
                    if p is None:
                        if not en:  # ya estaba caída cuando se la empezó a mirar
                            abrir(m, caida if caida is not None else t, causa, de="inicial", av=0)
                    elif p["en_linea"] and not en:
                        abrir(m, caida if nueva else t, causa)
                    elif not p["en_linea"] and en:
                        cerrar(sn, t)
                    elif en:
                        if nueva:  # cayó y volvió entre las dos lecturas
                            abrir(m, caida, causa, breve=1, fin=t)
                    elif nueva or sn not in abiertos:  # sigue caída, pero volvió y cayó de nuevo entremedio
                        inicio = caida if nueva else t
                        cerrar(sn, inicio)
                        abrir(m, inicio, causa)
                    elif tipo_causa(causa) == "corte":  # sigue caída y ahora se ve que la desactivaron en la OLT
                        c.execute("UPDATE cortes SET causa = ?, motivo = 'corte' WHERE id = ? AND motivo != 'corte'",
                                  (causa, abiertos[sn]))
                    c.execute("INSERT INTO cortes_foto (red, sn, olt, eq, pon, ont_id, en_linea, caida_t, t) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                              "ON CONFLICT (red, sn) DO UPDATE SET olt = excluded.olt, eq = excluded.eq, pon = excluded.pon, "
                              "ont_id = excluded.ont_id, en_linea = excluded.en_linea, caida_t = excluded.caida_t, t = excluded.t",
                              (red_id, sn, olt, eq, m.get("interfaz"), m.get("ont_id"), 1 if en else 0, caida, t))
                # Las que ya no están en esta OLT (desautorizadas): su corte se cierra y su foto se borra.
                for sn in [sn for sn, f in fotos.items() if f["eq"] == eq]:
                    cerrar(sn, t, "quitada")
                    c.execute("DELETE FROM cortes_foto WHERE red = ? AND sn = ?", (red_id, sn))
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return {"abiertos": abiertos_n, "cerrados": cerrados_n}

    @staticmethod
    def corte_json(r) -> dict:
        fin = r["fin"]
        return {"id": r["id"], "sn": r["sn"], "olt": r["olt"], "interfaz": r["pon"], "ont_id": r["ont_id"],
                "inicio": iso_de(r["inicio"]), "fin": iso_de(fin) if fin is not None else None,
                "duracion_s": fin - r["inicio"] if fin is not None else None, "motivo": r["motivo"], "causa": r["causa"],
                "breve": r["breve"], "origen": r["origen"], "aviso": r["aviso"], "cierre": r["cierre"]}

    def cambios(self, red_id: int, desde=None, limite: int = 500) -> dict:
        """Lo que abrió y cerró después del cursor `desde` (para el bot de técnicos).
        Sin cursor: solo el cursor de ahora (no repasa la historia)."""
        c = self.conn()
        ultimo = c.execute("SELECT MAX(id) AS n FROM cortes_log").fetchone()["n"] or 0
        if desde is None:
            return {"cursor": ultimo, "cambios": []}
        if int(desde) > ultimo:  # la base se rehízo: el cursor del bot ya no vale
            return {"cursor": ultimo, "cambios": [], "reiniciar": True}
        filas = c.execute("SELECT l.id AS cambio, l.tipo, l.t, k.* FROM cortes_log l JOIN cortes k ON k.id = l.corte_id "
                          "WHERE l.red = ? AND l.id > ? ORDER BY l.id LIMIT ?", (red_id, int(desde), limite)).fetchall()
        cursor = filas[-1]["cambio"] if filas else int(desde)
        return {"cursor": cursor, "cambios": [{"cambio": f["cambio"], "tipo": f["tipo"], "t": iso_de(f["t"]), **self.corte_json(f)}
                                              for f in filas]}

    def abiertos(self, red_id: int) -> list:
        return [self.corte_json(r) for r in self.conn().execute(
            "SELECT * FROM cortes WHERE red = ? AND fin IS NULL ORDER BY inicio DESC, id DESC", (red_id,))]

    def bitacora(self, red_id: int, horas: int, sn: str = None) -> list:
        """Los cortes que empezaron en las últimas horas o siguen abiertos, lo último primero."""
        desde = int(time.time()) - horas * 3600
        filtro, args = ("AND sn = ?", (sn,)) if sn else ("", ())
        return [self.corte_json(r) for r in self.conn().execute(
            f"SELECT * FROM cortes WHERE red = ? AND (inicio >= ? OR fin IS NULL OR fin >= ?) {filtro} "
            "ORDER BY inicio DESC, id DESC LIMIT 5000", (red_id, desde, desde) + args)]

    def reincidentes(self, red_id: int, ahora: float = None) -> list:
        """Las ONT que se cortaron 3 o más veces en 24 h, o 6 o más en 7 días (sin contar los reinicios de la OLT)."""
        ahora = int(time.time() if ahora is None else ahora)
        filas = self.conn().execute(
            "SELECT sn, olt, pon, ont_id, SUM(inicio >= :d) AS c24, COUNT(*) AS c7, SUM(motivo = 'energia') AS energia, "
            "SUM(motivo = 'fibra') AS fibra, SUM(motivo = 'corte') AS corte, SUM(motivo = 'otra') AS otra, MAX(inicio) AS ultimo, "
            "SUM(fin IS NULL) AS abierto FROM cortes WHERE red = :r AND inicio >= :s AND origen != 'olt' "
            "GROUP BY sn HAVING c24 >= :n24 OR c7 >= :n7 ORDER BY c24 DESC, c7 DESC, ultimo DESC",
            {"r": red_id, "d": ahora - 86400, "s": ahora - 7 * 86400, "n24": REINCIDE_24H, "n7": REINCIDE_7D}).fetchall()
        return [{"sn": f["sn"], "olt": f["olt"], "interfaz": f["pon"], "ont_id": f["ont_id"], "cortes_24h": f["c24"],
                 "cortes_7d": f["c7"], "energia": f["energia"], "fibra": f["fibra"], "corte": f["corte"], "otra": f["otra"],
                 "ultimo": iso_de(f["ultimo"]), "en_linea": not f["abierto"]} for f in filas]

    def serie(self, red_id: int, horas: int, olt: str = "", pon: str = "") -> dict:
        """Las anotaciones de un puerto PON (o de toda la red, sin olt ni pon) de las
        últimas horas, juntadas en hasta 240 tramos: ONT que había, en línea
        (promedio y mínimo del tramo), potencia promedio y la peor."""
        desde = int(time.time()) - horas * 3600
        tramo = max(MUESTREO_S, horas * 3600 // 240 // MUESTREO_S * MUESTREO_S)
        rows = self.conn().execute(
            "SELECT t / :c * :c AS tc, MAX(onts) AS onts, ROUND(AVG(en_linea), 1) AS en_linea, MIN(en_linea) AS minimo, "
            "ROUND(AVG(rx_prom), 2) AS rx_prom, MIN(rx_min) AS rx_min FROM muestras "
            "WHERE red = :r AND olt = :o AND pon = :p AND t >= :d GROUP BY tc ORDER BY tc",
            {"c": tramo, "r": red_id, "o": olt, "p": pon, "d": desde}).fetchall()
        return {"horas": horas, "tramo": tramo, "puntos": [
            {"t": iso_de(r["tc"]), "onts": r["onts"], "en_linea": r["en_linea"], "minimo": r["minimo"],
             "rx_prom": r["rx_prom"], "rx_min": r["rx_min"]} for r in rows]}

    def serie_trafico(self, red_id: int, olt: str, puerto: str, horas: int) -> dict:
        """Lo que pasó por un puerto en las últimas horas (bits por segundo, promedio
        y pico de cada tramo). entra y sale, como los cuenta la OLT: por un puerto
        PON sale la bajada de los clientes; por uno de subida, entra."""
        desde = int(time.time()) - horas * 3600
        tramo = max(MUESTREO_S, horas * 3600 // 240 // MUESTREO_S * MUESTREO_S)
        rows = self.conn().execute(
            "SELECT t / :c * :c AS tc, AVG(entra) AS entra, MAX(entra) AS entra_max, AVG(sale) AS sale, MAX(sale) AS sale_max "
            "FROM trafico WHERE red = :r AND olt = :o AND puerto = :p AND t >= :d GROUP BY tc ORDER BY tc",
            {"c": tramo, "r": red_id, "o": olt, "p": puerto, "d": desde}).fetchall()
        redondo = lambda v: None if v is None else round(v)  # noqa: E731
        return {"horas": horas, "tramo": tramo, "puntos": [
            {"t": iso_de(r["tc"]), "entra": redondo(r["entra"]), "entra_max": redondo(r["entra_max"]),
             "sale": redondo(r["sale"]), "sale_max": redondo(r["sale_max"])} for r in rows]}

    def serie_ont(self, red_id: int, sn: str, horas: int) -> dict:
        """La potencia que recibió una ONT (de una OLT que se lee directo) en las
        últimas horas, su tendencia y lo que le pasó, como lo entrega el panel de las suyas."""
        ahora = int(time.time())
        desde = ahora - horas * 3600
        tramo = max(LECTURAS_S, horas * 3600 // 96 // LECTURAS_S * LECTURAS_S)
        c = self.conn()
        rows = c.execute("SELECT t / :c * :c AS tc, AVG(rx) AS rx, MIN(rx) AS bajo, MAX(rx) AS alto, COUNT(*) AS n FROM lecturas "
                         "WHERE red = :r AND sn = :s AND t >= :d GROUP BY tc ORDER BY tc",
                         {"c": tramo, "r": red_id, "s": sn, "d": desde}).fetchall()
        puntos = [{"t": iso_de(r["tc"]), "rx": round(r["rx"], 2), "min": r["bajo"], "max": r["alto"]} for r in rows]
        tendencia = None
        if rows:
            tendencia = {"muestras": sum(r["n"] for r in rows), "rx_min": min(r["bajo"] for r in rows),
                         "rx_max": max(r["alto"] for r in rows), "rx_prom": round(sum(r["rx"] for r in rows) / len(rows), 2),
                         "db_semana": None, "desde": puntos[0]["t"], "hasta": puntos[-1]["t"]}
            xs = [r["tc"] / 604800 for r in rows]
            if len(rows) >= 8 and xs[-1] - xs[0] >= 1.5 / 7:  # con un día y medio de lecturas, cuánto cambia por semana
                mx, my = sum(xs) / len(xs), sum(r["rx"] for r in rows) / len(rows)
                den = sum((x - mx) ** 2 for x in xs)
                if den > 0:
                    tendencia["db_semana"] = round(sum((x - mx) * (r["rx"] - my) for x, r in zip(xs, rows)) / den, 2)
        eventos = [{"cuando": iso_de(r["t"]), "tipo": "offline" if r["tipo"] == "cae" else "online", "causa": r["causa"]}
                   for r in c.execute("SELECT t, tipo, causa FROM eventos WHERE red = ? AND sn = ? ORDER BY t DESC, id DESC LIMIT 50",
                                      (red_id, sn))]
        return {"horas": horas, "puntos": puntos, "tendencia": tendencia, "eventos": eventos}

    def antes(self, red_id: int, olt, pon, horas_min: float, horas_max: float):
        """(potencia promedio, ONT en línea) que tenía un PON entre horas_max y
        horas_min atrás (las medianas de lo anotado), o None si no hay con qué comparar."""
        ahora = time.time()
        rows = self.conn().execute(
            "SELECT rx_prom, en_linea FROM muestras WHERE red = ? AND olt = ? AND pon = ? AND t BETWEEN ? AND ? "
            "AND rx_prom IS NOT NULL", (red_id, olt or "", pon or "?", int(ahora - horas_max * 3600),
                                        int(ahora - horas_min * 3600))).fetchall()
        if len(rows) < 3:
            return None
        medio = len(rows) // 2
        return sorted(r["rx_prom"] for r in rows)[medio], sorted(r["en_linea"] for r in rows)[medio]

    def incidentes(self, red_id: int, horas: int = 48, limite: int = 60) -> list:
        """Lo que cayó y lo que volvió en las últimas horas, de lo más nuevo a lo más
        viejo: las ONT de un mismo PON que cambiaron juntas van en un solo renglón."""
        rows = self.conn().execute("SELECT t, sn, olt, pon, tipo, causa FROM eventos WHERE red = ? AND t >= ? ORDER BY t, id",
                                   (red_id, int(time.time()) - horas * 3600)).fetchall()
        grupos, abiertos = [], {}
        for r in rows:
            clave = (r["olt"], r["pon"], r["tipo"])
            g = abiertos.get(clave)
            if g is None or r["t"] - g["_hasta"] > JUNTAS_S:
                g = {"t": iso_de(r["t"]), "olt": r["olt"], "interfaz": r["pon"], "tipo": r["tipo"], "cantidad": 0,
                     "sns": [], "_hasta": r["t"], "_motivos": Counter()}
                abiertos[clave] = g
                grupos.append(g)
            g["_hasta"] = r["t"]
            g["cantidad"] += 1
            if len(g["sns"]) < 40:
                g["sns"].append(r["sn"])
            if r["tipo"] == "cae":
                g["_motivos"][tipo_causa(r["causa"])] += 1
        out = []
        for g in reversed(grupos[-limite:]):
            motivos = g.pop("_motivos")
            g.pop("_hasta")
            motivo, n = motivos.most_common(1)[0] if motivos else (None, 0)
            g["motivo"] = motivo if motivo in ("fibra", "energia") and n * 2 > g["cantidad"] else None
            out.append(g)
        return out

    def desde(self, red_id: int) -> dict:
        """Desde cuándo hay anotaciones de una red y cuántas."""
        r = self.conn().execute("SELECT MIN(t) AS t, COUNT(*) AS n FROM muestras WHERE red = ? AND olt = '' AND pon = ''",
                                (red_id,)).fetchone()
        return {"desde": iso_de(r["t"]) if r["t"] is not None else None, "muestras": r["n"], "cada_s": MUESTREO_S}

    def podar(self, ahora: float = None, todo: bool = False) -> int:
        """Lo de más de GUARDA_FINA_DIAS queda con una anotación por hora; lo de más
        de GUARDA_DIAS se borra. Se corre un par de veces por día: alcanza con mirar
        lo que pasó ese límite en la última semana (todo=True revisa todo)."""
        ahora = time.time() if ahora is None else ahora
        fino, viejo = int(ahora - GUARDA_FINA_DIAS * 86400), int(ahora - GUARDA_DIAS * 86400)
        desde = 0 if todo else fino - 7 * 86400
        with self._candado:
            c = self.conn()
            c.execute("BEGIN IMMEDIATE")
            try:
                n = c.execute("DELETE FROM muestras WHERE t < ?", (viejo,)).rowcount
                n += c.execute(
                    "DELETE FROM muestras WHERE t < :f AND t >= :d AND t > (SELECT MIN(m.t) FROM muestras m "
                    "WHERE m.red = muestras.red AND m.olt = muestras.olt AND m.pon = muestras.pon "
                    "AND m.t >= muestras.t / 3600 * 3600 AND m.t < muestras.t / 3600 * 3600 + 3600)",
                    {"f": fino, "d": desde}).rowcount
                n += c.execute("DELETE FROM eventos WHERE t < ?", (viejo,)).rowcount
                n += c.execute("DELETE FROM cortes WHERE fin IS NOT NULL AND fin < ?", (viejo,)).rowcount
                n += c.execute("DELETE FROM cortes_log WHERE t < ?", (viejo,)).rowcount
                # El tráfico, igual que las muestras: una anotación por hora. La potencia de cada ONT, una cada seis.
                n += c.execute("DELETE FROM trafico WHERE t < ?", (viejo,)).rowcount
                n += c.execute(
                    "DELETE FROM trafico WHERE t < :f AND t >= :d AND t > (SELECT MIN(m.t) FROM trafico m "
                    "WHERE m.red = trafico.red AND m.olt = trafico.olt AND m.puerto = trafico.puerto "
                    "AND m.t >= trafico.t / 3600 * 3600 AND m.t < trafico.t / 3600 * 3600 + 3600)",
                    {"f": fino, "d": desde}).rowcount
                n += c.execute("DELETE FROM lecturas WHERE t < ?", (viejo,)).rowcount
                n += c.execute("DELETE FROM lecturas WHERE t < ? AND t >= ? AND t % 21600 != 0", (fino, desde)).rowcount
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return n


def registrador_de_cortes(historia):
    """Lo que se engancha en Integraciones.tras_lectura: cada lectura directa con sus
    ONT pasa por el detector de cortes de la historia."""
    def registrar(eq, lectura):
        if not lectura.get("con_onts") or not lectura.get("onts"):
            return
        historia.registrar_cortes(eq["red"], eq["nombre"], medidas_directas(lectura, eq["nombre"]), int(time.time()),
                                  (lectura.get("sistema") or {}).get("encendida_s"), olt_id=eq["id"])
    return registrar


def datos_de_cliente(o: dict) -> dict:
    """De una ONT del tablero (/api/olt), lo que va con cada corte: a quién llamar y dónde."""
    if not o:
        return {"nombre": None, "contrato": None, "titular": None, "direccion": None, "nap": None, "caja": None,
                "cliente": None, "descripcion": None}
    return {"nombre": o.get("titular") or o.get("descripcion") or o.get("sn"), "contrato": o.get("contrato"),
            "titular": o.get("titular"), "direccion": o.get("direccion"), "nap": o.get("nap"), "caja": o.get("caja"),
            "cliente": o.get("cliente"), "descripcion": o.get("descripcion")}


def caidas_json(tablero: dict, historia, red_id: int, horas: int) -> dict:
    """Las caídas de una red (/api/olt/caidas): las de ahora con su cliente, juntadas
    por puerto PON cuando caen varias, la bitácora de las últimas horas y los reincidentes."""
    por_sn = {o["sn"]: o for o in tablero.get("onts") or [] if o.get("sn")}
    ahora_t = time.time()
    bitacora = historia.bitacora(red_id, horas)
    en_24h = Counter(c["sn"] for c in historia.bitacora(red_id, 24) if c["origen"] != "olt")
    ahora = []
    for c in historia.abiertos(red_id):
        o = por_sn.get(c["sn"]) or {}
        cliente = datos_de_cliente(o)
        cliente["nombre"] = cliente["nombre"] or c["sn"]
        ahora.append({**c, **cliente, "larga": (ahora_t - momento(c["inicio"])) > LARGA_DIAS * 86400,
                      "rx": o.get("rx"), "distancia": o.get("distancia"), "cortes_24h": en_24h[c["sn"]]})
    cortas = [c for c in ahora if not c["larga"]]
    motivos = Counter(c["motivo"] for c in cortas)
    grupos = []
    por_pon = {}
    for c in cortas:
        por_pon.setdefault((c["olt"], c["interfaz"]), []).append(c)
    for (olt, interfaz), lista in por_pon.items():
        if len(lista) >= 2:
            grupos.append({"tipo": "pon", "olt": olt, "interfaz": interfaz, "cantidad": len(lista),
                           "motivo": Counter(c["motivo"] for c in lista).most_common(1)[0][0],
                           "desde": min(c["inicio"] for c in lista), "sns": [c["sn"] for c in lista]})
    grupos.sort(key=lambda g: (-g["cantidad"], g["desde"]))
    for c in bitacora:
        c.update(datos_de_cliente(por_sn.get(c["sn"])))
        c["nombre"] = c["nombre"] or c["sn"]
    reincidentes = historia.reincidentes(red_id)
    for r in reincidentes:
        r.update(datos_de_cliente(por_sn.get(r["sn"])))
        r["nombre"] = r["nombre"] or r["sn"]
    return {"leido": tablero.get("leido"), "errores": tablero.get("errores", []),
            "cuentas": {"ahora": len(cortas), "energia": motivos["energia"], "fibra": motivos["fibra"],
                        "corte": motivos["corte"], "otra": motivos["otra"], "largas": len(ahora) - len(cortas), "reincidentes": len(reincidentes)},
            "ahora": ahora, "grupos": grupos, "bitacora": {"horas": horas, "cortes": bitacora}, "reincidentes": reincidentes}


COLUMNAS_CSV = ("inicio", "fin", "duracion_min", "motivo", "causa", "breve", "origen", "olt", "puerto", "ont", "serie",
                "nombre", "contrato", "direccion", "nap")


def caidas_csv(cortes: list) -> bytes:
    """La bitácora para Excel: UTF-8 con BOM, separada por punto y coma, con la hora de Argentina."""
    def hora(iso):
        t = momento(iso)
        return "" if t is None else (datetime.fromtimestamp(t, timezone.utc) + timedelta(minutes=UTC_OLT)).strftime("%Y-%m-%d %H:%M:%S")

    def celda(v):
        v = "" if v is None else str(v)
        if v[:1] in ("=", "+", "-", "@", "\t", "\r"):
            v = "'" + v  # que Excel no lo tome como fórmula
        return '"' + v.replace('"', '""') + '"' if any(ch in v for ch in ';"\n\r') else v

    filas = [";".join(COLUMNAS_CSV)]
    for c in cortes:
        dur = "" if c["duracion_s"] is None else str(round(c["duracion_s"] / 60, 1)).replace(".", ",")
        filas.append(";".join(celda(v) for v in (hora(c["inicio"]), hora(c["fin"]), dur, c["motivo"], c["causa"],
                                                  "sí" if c["breve"] else "", c["origen"], c["olt"], c["interfaz"], c["ont_id"],
                                                  c["sn"], c["nombre"], c["contrato"], c["direccion"], c["nap"])))
    return ("\ufeff" + "\r\n".join(filas) + "\r\n").encode("utf-8")


class Archivo:
    """Una respuesta que no es JSON: un archivo para bajar o, sin nombre, algo para ver (una imagen)."""

    def __init__(self, contenido: bytes, tipo: str, nombre: str = None):
        self.contenido, self.tipo, self.nombre = contenido, tipo, nombre


def anotar_olts(integ, store, historia) -> int:
    """Una pasada: anota la OLT de cada red conectada al panel. Devuelve cuántas redes anotó."""
    hechas = 0
    for red in store.networks():
        if not integ.lee_olt(red["id"]):
            continue
        try:
            dp, falla = integ.datos_panel(red["id"])
        except IntegracionError as err:
            log.debug("historial de la OLT, red %s: %s", red["id"], err)
            continue
        if falla is None and historia.anotar(red["id"], dp)["muestras"]:
            hechas += 1
    return hechas


class Sincronizador:
    """La rutina que sincroniza con Wispro las redes que lo tienen activo: a cada una
    le toca cada `cada_s` segundos; tras una falla espera el doble cada vez (hasta
    SINC_ESPERA_MAX_S), así no insiste contra un Wispro caído."""

    def __init__(self, integ, store):
        self.integ, self.store = integ, store
        self.proxima, self.fallas = {}, {}

    def correr(self, red_id: int) -> dict:
        return self.integ.sincronizar(self.store, red_id)

    def espera(self, red_id: int) -> float:
        cfg = self.integ.sincronizacion(red_id) or {}
        base = cfg.get("cada_s", SINC_S)
        return min(SINC_ESPERA_MAX_S, base * 2 ** self.fallas.get(red_id, 0)) if self.fallas.get(red_id) else base

    def vuelta(self, ahora: float, red_ids):
        for red_id in red_ids:
            if self.integ.sincronizacion(red_id) is None or ahora < self.proxima.get(red_id, 0):
                continue
            res = self.correr(red_id)
            self.fallas[red_id] = self.fallas.get(red_id, 0) + 1 if res.get("error") else 0
            self.proxima[red_id] = ahora + self.espera(red_id)

    def hilo(self, parar: threading.Event):
        while not parar.wait(5):
            try:
                self.vuelta(time.monotonic(), [r["id"] for r in self.store.networks()])
            except Exception:  # noqa: BLE001 - la rutina no tiene que voltear la API
                log.exception("no se pudo sincronizar con Wispro")
            finally:
                self.store.close()


def lector_olts(integ, store, parar: threading.Event):
    """El hilo que lee por SNMP las OLT cargadas en traza: mira cada pocos segundos
    a cuáles les toca (o enseguida, si se cargó o se cambió una)."""
    minimo = LECTURA_S - 3
    while not parar.is_set():
        try:
            integ.leer_directas([r["id"] for r in store.networks()], minimo)
        except Exception:  # noqa: BLE001 - el lector no tiene que voltear la API
            log.exception("no se pudieron leer las OLT")
        finally:
            store.close()
        # Si alguien pidió «Actualizar» (o cargó una OLT), se lee ya, sin esperar el minuto.
        minimo = REFRESCO_MINIMO if integ.despertar.wait(10) else LECTURA_S - 3
        integ.despertar.clear()


def muestreo(integ, store, historia, parar: threading.Event):
    """El hilo que anota cada MUESTREO_S (la primera vez, a poco de arrancar)."""
    ultima_poda = None
    espera = 20
    while not parar.wait(espera):
        espera = MUESTREO_S
        try:
            anotar_olts(integ, store, historia)
            if ultima_poda is None or time.time() - ultima_poda > 12 * 3600:
                historia.podar(todo=ultima_poda is None)  # al arrancar, todo (pudo estar apagado unos días)
                ultima_poda = time.time()
        except Exception:  # noqa: BLE001 - el historial no tiene que voltear la API
            log.exception("no se pudo anotar el historial de la OLT")
        finally:
            store.close()
            historia.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "ftth-api/1"
    store: Store = None
    integraciones: Integraciones = None
    historia: HistoriaOlt = None  # el historial propio de la OLT (olt.db)
    secreto: str = ""  # vacío: no se exige (pruebas, desarrollo)

    def log_message(self, fmt, *args):
        log.debug(fmt, *args)

    # --- utilidades
    def user(self) -> str:
        user = (self.headers.get("X-Usuario") or "").strip()
        if not user:
            raise ApiError(HTTPStatus.UNAUTHORIZED, "Sin sesión.")
        return user[:64]

    def same_origin(self) -> bool:
        """El pedido viene de esta misma página (defensa contra formularios de otros sitios)."""
        origin = self.headers.get("Origin") or self.headers.get("Referer")
        if not origin:
            return True
        host = urlsplit(origin).hostname or ""
        expected = (self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "").split(":")[0]
        return host.lower() == expected.lower()

    def redes_permitidas(self):
        """Qué redes puede ver el usuario (X-Redes, de ftth-auth vía nginx): None = todas."""
        raw = (self.headers.get("X-Redes") or "").strip()
        if raw in ("", "*"):
            return None  # administra (o nginx todavía no manda la cabecera: como antes de 0.8.0)
        return {int(x) for x in raw.split(",") if x.strip().isdigit()}

    def administra(self) -> bool:
        return self.redes_permitidas() is None

    def permitir(self, red_id: int):
        permitidas = self.redes_permitidas()
        if permitidas is not None and red_id not in permitidas:
            raise ApiError(HTTPStatus.FORBIDDEN, "No tenés acceso a esa red.")

    def objeto_permitido(self, tabla: str, registro_id: int) -> int:
        """Comprueba que el elemento, cable, equipo o unión sea de una red que el usuario
        puede ver (lo que no existe pasa: la operación va a responder 404 por su cuenta)."""
        red_id = self.store.red_de(tabla, registro_id)
        if red_id is not None:
            self.permitir(red_id)
        return registro_id

    def read_json(self) -> dict:
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Se esperaba JSON (Content-Type: application/json).")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Content-Length inválido.")
        if length <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Falta el cuerpo del pedido.")
        if length > MAX_BODY:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Pedido demasiado grande.")
        try:
            # NaN e Infinity no son JSON: se rechazan como cualquier otro cuerpo inválido.
            data = json.loads(self.rfile.read(length).decode("utf-8"), parse_constant=constante_invalida)
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise ApiError(HTTPStatus.BAD_REQUEST, "El cuerpo no es JSON válido.")
        if not isinstance(data, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Se esperaba un objeto JSON.")
        return data

    def read_foto(self) -> bytes:
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "image/jpeg":
            raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Se esperaba una imagen JPEG.")
        largo = self.headers.get("Content-Length") or ""
        if not (largo.isascii() and largo.isdigit()):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Content-Length inválido.")
        if int(largo) > MAX_FOTO:
            self.rfile.read(min(int(largo), 4 * MAX_FOTO))  # para que quien la manda llegue a leer la respuesta
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "La imagen es demasiado grande.")
        return self.rfile.read(int(largo))

    def route_altas(self, method: str, path: str, q, user: str):
        """La app de los técnicos: dar un alta (ONT, MAC y servidores) y cambiar el WiFi."""
        integ = self.integraciones
        if integ is None:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Las integraciones no están disponibles en este servidor.")
        data = self.read_json() if method == "POST" else {}
        red_id = self.red_param(data.get("red") if method == "POST" else q("red"))
        habilitado = self.administra() or not ALTAS_SOLO_ADMINISTRA
        if path == "/api/tecnicos/altas" and method == "GET":
            if not habilitado:
                return HTTPStatus.OK, {"habilitado": False, "altas": [], "errores": []}
            return HTTPStatus.OK, integ.altas_tecnicos(red_id, q("refrescar") == "1")
        if not habilitado:
            raise ApiError(HTTPStatus.FORBIDDEN, "Las altas desde la app están en prueba: por ahora las hace quien administra.")
        if path == "/api/tecnicos/contrato":
            orden = data.get("orden") if method == "POST" else q("orden")
            if data.get("nueva") is True or (method == "GET" and q("nueva") == "1"):
                orden = None
            elif not isinstance(orden, str) or not UUID.fullmatch(orden):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Orden inválida.")
            if method == "GET":
                return HTTPStatus.OK, integ.contrato_tecnicos(red_id, orden, q("refrescar") == "1")
            hecho = integ.cargar_contrato(red_id, orden, data, user)
            return HTTPStatus.CREATED if "contrato" in hecho else HTTPStatus.OK, hecho
        numero = int_value(data.get("contrato") if method == "POST" else q("contrato"), "contrato")
        if path == "/api/tecnicos/alta" and method == "GET":
            return HTTPStatus.OK, integ.alta_tecnicos(red_id, numero)
        if path == "/api/tecnicos/alta/onts" and method == "GET":
            return HTTPStatus.OK, integ.onts_alta(red_id, numero)
        if path == "/api/tecnicos/wifi" and method == "GET":
            return HTTPStatus.OK, integ.wifi_tecnicos(red_id, numero)
        if path == "/api/tecnicos/wifi" and method == "POST":
            if data.get("cancelar") is True:
                integ.cancelar_wifi(red_id, numero, user)
                return HTTPStatus.OK, {"ok": True}
            return HTTPStatus.ACCEPTED, integ.cambiar_wifi(red_id, numero, data.get("nombre"), data.get("nombre5"), data.get("clave"), user)
        if path == "/api/tecnicos/alta/nap" and method == "POST":
            integ.nap_alta(red_id, numero, data.get("nap"), user)
            return HTTPStatus.OK, {"ok": True}
        if path == "/api/tecnicos/alta" and method == "POST":
            return HTTPStatus.ACCEPTED, integ.seguir_alta(red_id, numero, data.get("serie"), data.get("interfaz"), data.get("mac"), data.get("sacar_de"), user)
        raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa ruta.")

    def route_ordenes(self, method: str, path: str, q, user: str):
        """La app de los técnicos: completar una orden con notas e imágenes, y cerrarla."""
        if self.integraciones is None:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Las integraciones no están disponibles en este servidor.")
        integ = self.integraciones
        fotos = Fotos(os.path.join(os.path.dirname(os.path.abspath(self.store.path)), "fotos"))
        if path in ("/api/tecnicos/orden", "/api/tecnicos/foto"):
            red_id, orden = self.red_param(q("red")), q("orden")
            hay = fotos.lista(red_id, orden)  # (comprueba la orden)
            if path == "/api/tecnicos/orden" and method == "GET":
                return HTTPStatus.OK, integ.orden_tecnicos(red_id, orden, fotos)
            if path == "/api/tecnicos/foto" and method == "GET":
                return HTTPStatus.OK, Archivo(fotos.leer(red_id, orden, q("foto")), "image/jpeg")
            if path == "/api/tecnicos/foto" and method == "POST":
                contenido = self.read_foto()
                integ._abierto(red_id, orden, False)
                return HTTPStatus.CREATED, {"foto": fotos.guardar(red_id, orden, contenido, user)}
            if path == "/api/tecnicos/foto" and method == "DELETE":
                integ._abierto(red_id, orden, False)
                fotos.borrar(red_id, orden, q("foto"))
                return HTTPStatus.OK, {"ok": True}
        elif method == "POST":
            data = self.read_json()
            es_reclamo = data.get("reclamo") is not None
            red_id, orden, texto = self.red_param(data.get("red")), data.get("reclamo" if es_reclamo else "orden"), data.get("texto")
            if not isinstance(orden, str) or not UUID.fullmatch(orden):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Orden o reclamo inválido.")
            if not isinstance(texto, str) or len(texto) > MAX_NOTA:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"El texto tiene que tener hasta {MAX_NOTA} letras.")
            hay, texto, resultado = fotos.lista(red_id, orden), texto.strip(), None
            if path == "/api/tecnicos/terminar":
                resultado = "closed" if es_reclamo else data.get("resultado")
                if not es_reclamo and resultado not in ("success", "failure"):
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Falta decir si se resolvió o no.")
            if not texto and (resultado or not hay):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Escribí qué se hizo.")
            host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or ""
            enlace = f"https://{host}/app/#{'reclamos' if es_reclamo else 'ordenes'}/{orden}/{red_id}" if hay and host else ""
            avisos = integ.escribir_tecnicos(red_id, orden, texto, data.get("tecnico"), user, enlace, resultado)
            return HTTPStatus.OK, {"ok": True, "avisos": avisos}
        raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa ruta.")

    def send_json(self, status: int, payload):
        if isinstance(payload, Archivo):
            body, tipo = payload.contenido, payload.tipo
        else:
            body, tipo = json.dumps(payload, ensure_ascii=False).encode("utf-8", "replace"), "application/json; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        if isinstance(payload, Archivo):
            self.send_header("Content-Disposition", f'attachment; filename="{payload.nombre}"' if payload.nombre else "inline")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def red_param(self, value, todas: bool = False):
        """El número de red del pedido, comprobado y permitido. Con todas=True (solo las
        lecturas) acepta red=todas para quien administra y devuelve None: todas juntas."""
        if todas and str(value or "").strip().lower() == TODAS:
            if not self.administra():
                raise ApiError(HTTPStatus.FORBIDDEN, "Solo quien administra ve todas las redes juntas.")
            return None
        try:
            red_id = int_value(value, "red")
        except ApiError:
            if str(value or "").strip().lower() == TODAS:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Para cargar elementos elegí una red: en «todas las redes» solo se mira.")
            raise ApiError(HTTPStatus.BAD_REQUEST, "Falta indicar la red.")
        if self.store.network_info(red_id) is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa red.")
        self.permitir(red_id)
        return red_id

    @staticmethod
    def element_param(value) -> int:
        try:
            element_id = int_value(value, "elemento")
        except ApiError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Falta indicar el elemento.")
        if element_id <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Falta indicar el elemento.")
        return element_id

    def element_of_type(self, value, tipo: str):
        row = self.store.get_element(self.element_param(value))
        if row is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Ese elemento ya no existe: lo borró otro usuario.")
        self.permitir(row["red_id"])
        if row["tipo"] != tipo:
            raise ApiError(HTTPStatus.BAD_REQUEST,
                           "Ese elemento no es una NAP." if tipo == "nap" else "Ese elemento no es un cliente.")
        return row

    @staticmethod
    def route_id(path: str, prefix: str):
        """'/api/elementos/12' -> 12 para prefix '/api/elementos/'; None si no corresponde."""
        if not path.startswith(prefix):
            return None
        rest = path[len(prefix):]
        return int(rest) if rest.isascii() and rest.isdigit() and len(rest) < 12 else None

    def dispatch(self, method: str):
        url = urlsplit(self.path)
        path = url.path
        query = parse_qs(url.query)
        try:
            con_clave = not self.secreto or hmac.compare_digest(
                (self.headers.get("X-Ftth-Secreto") or "").encode(), self.secreto.encode())
            if path == "/api/salud" and method == "GET":
                salud = {"ok": True, "esquema": ESQUEMA}
                if con_clave:
                    salud["codigo"] = CODIGO  # el instalador comprueba que atiende la versión instalada
                self.send_json(HTTPStatus.OK, salud)
                return
            if not con_clave:
                raise ApiError(HTTPStatus.FORBIDDEN, "Pedido no autorizado: la API solo atiende a través de nginx.")
            user = self.user()
            if method != "GET" and not self.same_origin():
                raise ApiError(HTTPStatus.FORBIDDEN, "Origen no permitido.")
            status, payload = self.route(method, path, query, user)
            self.send_json(status, payload)
        except ApiError as err:
            self.send_json(err.status, {"error": err.message, **err.extra})
        except IntegracionError as err:
            self.send_json(HTTPStatus.BAD_GATEWAY, {"error": f"No se pudo leer el otro sistema: {err}."})
        except sqlite3.OperationalError as err:
            log.exception("base ocupada o con problemas atendiendo %s %s", method, path)
            busy = "locked" in str(err) or "busy" in str(err)
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE if busy else HTTPStatus.INTERNAL_SERVER_ERROR,
                           {"error": "El servidor está ocupado. Probá de nuevo en un momento." if busy
                            else "Error interno del servidor."})
        except Exception:  # noqa: BLE001 - se informa y se sigue atendiendo
            log.exception("error atendiendo %s %s", method, path)
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Error interno del servidor."})
        finally:
            self.store.close()
            if self.historia is not None:
                self.historia.close()

    def route(self, method, path, query, user):
        store = self.store
        q = lambda key, default="": query.get(key, [default])[0]  # noqa: E731

        if path == "/api/yo" and method == "GET":
            permitidas = self.redes_permitidas()
            return HTTPStatus.OK, {"usuario": user, "administra": permitidas is None,
                                   "redes": None if permitidas is None else sorted(permitidas)}

        if path == "/api/redes":
            if method == "GET":
                permitidas = self.redes_permitidas()
                redes = store.networks()
                if permitidas is not None:
                    redes = [r for r in redes if r["id"] in permitidas]
                return HTTPStatus.OK, {"redes": redes}
            if method == "POST":
                if not self.administra():
                    raise ApiError(HTTPStatus.FORBIDDEN, "Solo quien administra puede crear redes.")
                nombre = text_field(self.read_json(), "nombre", MAX_NOMBRE, required=True)
                if not nombre:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "La red necesita un nombre.")
                return HTTPStatus.CREATED, {"red": store.add_network(nombre, user)}
        red_id = self.route_id(path, "/api/redes/")
        if red_id is not None and method == "PUT":
            if not self.administra():
                raise ApiError(HTTPStatus.FORBIDDEN, "Solo quien administra puede cambiar el nombre de una red.")
            nombre = text_field(self.read_json(), "nombre", MAX_NOMBRE, required=True)
            if not nombre:
                raise ApiError(HTTPStatus.BAD_REQUEST, "La red necesita un nombre.")
            return HTTPStatus.OK, {"red": store.rename_network(red_id, nombre, user)}

        if path == "/api/red" and method == "GET":
            red_id = self.red_param(q("red"), todas=True)
            payload = store.network(red_id)
            payload["red"] = store.network_info(red_id) if red_id is not None else {
                "id": TODAS, "nombre": "Todas las redes", "todas": True, "redes": store.networks()}
            return HTTPStatus.OK, payload

        if path == "/api/cambios" and method == "GET":
            red_id = self.red_param(q("red"), todas=True)
            since = int_value(q("desde", "0") or "0", "desde")
            return HTTPStatus.OK, store.changes(red_id, since)

        if path == "/api/historial" and method == "GET":
            red_id = self.red_param(q("red"))
            try:
                limit = max(1, min(500, int(q("limite", "100"))))
            except ValueError:
                limit = 100
            return HTTPStatus.OK, {"historial": store.history(red_id, limit)}

        if path == "/api/elementos" and method == "POST":
            data = self.read_json()
            red_id = self.red_param(data.get("red"))
            return HTTPStatus.CREATED, store.add_element(red_id, element_fields(data, creating=True), user)
        element_id = self.route_id(path, "/api/elementos/")
        if element_id is not None:
            self.objeto_permitido("elementos", element_id)
            if method == "PUT":
                data = self.read_json()
                return HTTPStatus.OK, store.update_element(
                    element_id, element_fields(data, creating=False), version_field(data.get("version")), user)
            if method == "DELETE":
                return HTTPStatus.OK, store.delete_element(element_id, version_field(q("version")), user)

        if path == "/api/cables" and method == "POST":
            data = self.read_json()
            red_id = self.red_param(data.get("red"))
            return HTTPStatus.CREATED, store.add_cable(red_id, cable_fields(data, creating=True), user)
        if path == "/api/cables/unir" and method == "POST":
            data = self.read_json()
            a_id = self.objeto_permitido("cables", int_value(data.get("a"), "a"))
            b_id = self.objeto_permitido("cables", int_value(data.get("b"), "b"))
            return HTTPStatus.OK, store.unir_cables(a_id, b_id, version_field(data.get("version_a")),
                                                    version_field(data.get("version_b")), user)
        if path.startswith("/api/cables/") and path.endswith("/cortar") and method == "POST":
            cable_id = self.route_id(path[:-len("/cortar")], "/api/cables/")
            if cable_id is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "No existe.")
            self.objeto_permitido("cables", cable_id)
            data = self.read_json()
            return HTTPStatus.OK, store.cortar_cable(cable_id, corte_fields(data), version_field(data.get("version")), user)
        cable_id = self.route_id(path, "/api/cables/")
        if cable_id is not None:
            self.objeto_permitido("cables", cable_id)
            if method == "PUT":
                data = self.read_json()
                return HTTPStatus.OK, store.update_cable(
                    cable_id, cable_fields(data, creating=False), version_field(data.get("version")), user)
            if method == "DELETE":
                return HTTPStatus.OK, store.delete_cable(cable_id, version_field(q("version")), user)

        if path == "/api/equipos" and method == "POST":
            data = self.read_json()
            return HTTPStatus.CREATED, store.add_equipo(
                self.objeto_permitido("elementos", self.element_param(data.get("elemento"))),
                equipo_fields(data, creating=True), user)
        equipo_id = self.route_id(path, "/api/equipos/")
        if equipo_id is not None:
            self.objeto_permitido("equipos", equipo_id)
            if method == "PUT":
                data = self.read_json()
                return HTTPStatus.OK, store.update_equipo(
                    equipo_id, equipo_fields(data, creating=False), version_field(data.get("version")), user)
            if method == "DELETE":
                return HTTPStatus.OK, store.delete_equipo(equipo_id, version_field(q("version")), user)

        if path == "/api/fusiones" and method == "POST":
            data = self.read_json()
            tipo = choice_field(data, "tipo", TIPOS_UNION)
            return HTTPStatus.CREATED, store.add_fusiones(
                self.objeto_permitido("elementos", self.element_param(data.get("elemento"))),
                pares_field(data), tipo, user)
        if path == "/api/fusiones/borrar" and method == "POST":
            ids = ids_field(self.read_json())
            for fusion_id in ids:
                self.objeto_permitido("fusiones", fusion_id)
            return HTTPStatus.OK, store.delete_fusiones(ids, None, user)
        fusion_id = self.route_id(path, "/api/fusiones/")
        if fusion_id is not None:
            self.objeto_permitido("fusiones", fusion_id)
        if fusion_id is not None and method == "PUT":
            data = self.read_json()
            cambios = {}
            for key in ("a", "b"):
                if key in data:
                    parse_extremo(data[key])
                    cambios[key] = data[key]
            if not cambios:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Falta la punta nueva (a o b).")
            return HTTPStatus.OK, store.update_fusion(fusion_id, cambios, version_field(data.get("version")), user)
        if fusion_id is not None and method == "DELETE":
            return HTTPStatus.OK, store.delete_fusiones([fusion_id], version_field(q("version")), user)

        if path.startswith("/api/integracion"):
            return self.route_integracion(method, path, q, user)
        if path in ("/api/olt", "/api/olt/ont", "/api/olt/historia", "/api/olt/trafico", "/api/olt/caidas",
                    "/api/olt/caidas.csv", "/api/olt/cambios") and method == "GET":
            return self.route_olt(path, q)
        if path in ("/api/tecnicos/orden", "/api/tecnicos/foto", "/api/tecnicos/nota", "/api/tecnicos/terminar"):
            return self.route_ordenes(method, path, q, user)
        if path in ("/api/tecnicos/altas", "/api/tecnicos/alta", "/api/tecnicos/alta/onts", "/api/tecnicos/alta/nap", "/api/tecnicos/wifi",
                    "/api/tecnicos/contrato"):
            return self.route_altas(method, path, q, user)
        if path in ("/api/tecnicos/agenda", "/api/tecnicos/clientes") and method == "GET":
            if self.integraciones is None:
                raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Las integraciones no están disponibles en este servidor.")
            red_id = self.red_param(q("red"))
            if path == "/api/tecnicos/agenda":
                return HTTPStatus.OK, self.integraciones.agenda_tecnicos(red_id, q("refrescar") == "1")
            texto = q("q").strip()[:80]
            if len(re.sub(r"[^a-z0-9]", "", normalizado(texto))) < 2 and not re.fullmatch(r"#\d", texto):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Escribí al menos dos letras o números.")
            return HTTPStatus.OK, self.integraciones.clientes_tecnicos(red_id, texto)
        if path == "/api/agente/clientes" and method == "GET":
            if self.integraciones is None:
                raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Las integraciones no están disponibles en este servidor.")
            return HTTPStatus.OK, self.integraciones.clientes_agente(self.red_param(q("red")))
        if path.startswith("/api/olt/equipos"):
            return self.route_equipos(method, path, q, user)

        raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa ruta.")

    def route_olt(self, path, q):
        """El tablero de la OLT de una red (solo lectura)."""
        integ = self.integraciones
        if integ is None:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Las integraciones no están disponibles en este servidor.")
        red_id = self.red_param(q("red"))
        if path == "/api/olt":
            return HTTPStatus.OK, integ.olt(self.store, red_id, self.historia, q("refrescar") == "1", self.administra())
        horas = q("horas", "168")
        horas = int(horas) if horas.isascii() and horas.isdigit() and int(horas) in HORAS_HISTORIA else 168
        if path == "/api/olt/ont":
            if q("sn"):  # una ONT de una OLT que se lee directo: por su número de serie
                sn = sn_canonico(q("sn")[:40])
                if sn is None:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Número de serie inválido.")
                return HTTPStatus.OK, integ.olt_ont(red_id, None, horas, sn=sn, historia=self.historia)
            ont = int_value(q("ont"), "ont")
            if ont <= 0:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Falta indicar la ONT.")
            return HTTPStatus.OK, integ.olt_ont(red_id, ont, horas, q("refrescar") == "1")
        if self.historia is None:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "El historial de la OLT no está disponible en este servidor.")
        if path in ("/api/olt/caidas", "/api/olt/caidas.csv", "/api/olt/cambios"):
            return self.route_caidas(path, q, red_id, horas)
        if path == "/api/olt/trafico":
            puerto = q("puerto")[:24]
            if not re.fullmatch(r"(pon|eth):\d{1,2}/\d{1,2}/\d{1,3}", puerto):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Puerto inválido.")
            return HTTPStatus.OK, self.historia.serie_trafico(red_id, q("olt")[:80], puerto, horas)
        olt, pon = q("olt")[:80], q("pon")[:20]
        if pon and not re.fullmatch(r"[0-9?]{1,4}(/[0-9]{1,4}){0,3}", pon):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Puerto PON inválido.")
        return HTTPStatus.OK, self.historia.serie(red_id, horas, olt if pon else "", pon)

    def route_caidas(self, path, q, red_id: int, horas: int):
        """Las caídas de una red: el tablero, el CSV de la bitácora y lo que lee el bot."""
        integ = self.integraciones
        if path == "/api/olt/cambios":
            desde = q("desde", None)
            if desde is not None and not (desde.isascii() and desde.isdigit() and len(desde) < 16):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Cursor inválido.")
            r = self.historia.cambios(red_id, int(desde) if desde is not None else None)
            if r["cambios"]:
                tablero = integ.olt(self.store, red_id, None, False, False)
                por_sn = {o["sn"]: o for o in tablero.get("onts") or [] if o.get("sn")}
                for c in r["cambios"]:
                    c.update(datos_de_cliente(por_sn.get(c["sn"])))
                    c["nombre"] = c["nombre"] or c["sn"]
            return HTTPStatus.OK, r
        horas = horas if q("horas", None) is not None else 24
        datos = caidas_json(integ.olt(self.store, red_id, None, False, False), self.historia, red_id, horas)
        if path == "/api/olt/caidas.csv":
            return HTTPStatus.OK, Archivo(caidas_csv(datos["bitacora"]["cortes"]), "text/csv; charset=utf-8",
                                          f"caidas-red{red_id}-{horas}h.csv")
        return HTTPStatus.OK, datos

    def route_equipos(self, method, path, q, user):
        """Las OLT cargadas en una red: agregar, cambiar, quitar y probar la
        conexión. Solo quien administra: acá entran la comunidad y la clave."""
        integ = self.integraciones
        if integ is None:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Las integraciones no están disponibles en este servidor.")
        if not self.administra():
            raise ApiError(HTTPStatus.FORBIDDEN, "Solo quien administra puede cargar o cambiar una OLT.")
        resto = path[len("/api/olt/equipos"):].strip("/")
        if method == "DELETE" and re.fullmatch(r"[0-9a-f]{6,16}", resto):
            return HTTPStatus.OK, integ.quitar_equipo(self.red_param(q("red")), resto, user)
        if method not in ("POST", "PUT"):
            raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa ruta.")
        data = self.read_json()
        red_id = self.red_param(data.get("red"))
        if method == "POST" and resto == "":
            return HTTPStatus.CREATED, integ.guardar_equipo(red_id, data, None, user)
        if method == "POST" and resto == "probar":
            return HTTPStatus.OK, integ.probar(red_id, data)
        if method == "PUT" and re.fullmatch(r"[0-9a-f]{6,16}", resto):
            return HTTPStatus.OK, integ.guardar_equipo(red_id, data, resto, user)
        raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa ruta.")

    def route_integracion(self, method, path, q, user):
        """Wispro y el panel de la OLT (solo lectura, salvo agregar clientes al mapa)."""
        integ = self.integraciones
        if integ is None:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Las integraciones no están disponibles en este servidor.")
        if path == "/api/integracion" and method == "GET":
            return HTTPStatus.OK, integ.estado(self.red_param(q("red")))
        if path == "/api/integracion/sincronizacion" and method == "GET":
            red_id = self.red_param(q("red"))
            cfg = integ.sincronizacion(red_id)
            return HTTPStatus.OK, {"activa": cfg is not None, "cada_s": (cfg or {}).get("cada_s"),
                                   "naps": bool((cfg or {}).get("naps")), "ultima": integ.ultima_sincronizacion(red_id)}
        if path == "/api/integracion/importacion" and method == "GET":
            olts = q("olts", None)  # sin olts: las que se eligen solas
            olts = None if olts is None else [o for o in olts.split(",") if o]
            if olts is not None and (len(olts) > 50 or not all(len(o) <= 100 for o in olts)):
                raise ApiError(HTTPStatus.BAD_REQUEST, "olts inválidas.")
            return HTTPStatus.OK, integ.previa_importacion(self.store, self.red_param(q("red")), olts, q("leer") != "0")
        if path == "/api/integracion/importacion" and method == "POST":
            data = self.read_json()
            red_id = self.red_param(data.get("red"))
            cajas, clientes, igual = data.get("cajas", True), data.get("clientes", True), data.get("igual", [])
            if not isinstance(cajas, bool) or not isinstance(clientes, bool):
                raise ApiError(HTTPStatus.BAD_REQUEST, "cajas y clientes tienen que ser true o false.")
            if (not isinstance(igual, list) or len(igual) > MAX_IMPORTACION
                    or not all(isinstance(i, str) and 0 < len(i) <= 100 for i in igual)):
                raise ApiError(HTTPStatus.BAD_REQUEST, "igual tiene que ser una lista de NAPs de Wispro.")
            if not cajas and not clientes and not igual:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Elegí cajas, clientes o las dos cosas.")
            return HTTPStatus.OK, integ.importar_red(self.store, red_id, cajas, clientes, igual,
                                                     olts_field(data, opcional=True), user)
        if path == "/api/integracion/importacion/quitar" and method == "POST":
            data = self.read_json()
            red_id = self.red_param(data.get("red"))
            return HTTPStatus.OK, integ.quitar_olts(self.store, red_id, olts_field(data), user)
        if path == "/api/integracion/importacion/deshacer" and method == "POST":
            data = self.read_json()
            red_id = self.red_param(data.get("red"))
            lote = int_value(data.get("version"), "version")
            if lote <= 0:
                raise ApiError(HTTPStatus.BAD_REQUEST, "version inválida.")
            return HTTPStatus.OK, self.store.deshacer_importacion(red_id, lote, user)
        if path == "/api/integracion/nap" and method == "GET":
            return HTTPStatus.OK, integ.nap(self.store, self.element_of_type(q("elemento"), "nap"), q("refrescar") == "1",
                                           q("candidatas") == "1")
        if path == "/api/integracion/cliente" and method == "GET":
            return HTTPStatus.OK, integ.cliente(self.store, self.element_of_type(q("elemento"), "cliente"),
                                               q("refrescar") == "1")
        if path in ("/api/integracion/estados", "/api/integracion/cajas") and method == "GET":
            red_id = self.red_param(q("red"), todas=True)
            ids = [r["id"] for r in self.store.networks()] if red_id is None else [red_id]
            leer = integ.estados if path.endswith("/estados") else integ.cajas
            return HTTPStatus.OK, leer(self.store, ids)
        if method == "POST" and path in ("/api/integracion/nap/medir", "/api/integracion/cliente/medir",
                                         "/api/integracion/nap/importar", "/api/integracion/vincular",
                                         "/api/integracion/desvincular"):
            data = self.read_json()
            if path == "/api/integracion/nap/medir":
                return HTTPStatus.OK, integ.medir_nap(self.element_of_type(data.get("elemento"), "nap"))
            if path == "/api/integracion/cliente/medir":
                return HTTPStatus.OK, integ.medir_cliente(self.store, self.element_of_type(data.get("elemento"), "cliente"))
            if path == "/api/integracion/vincular":
                row = self.element_of_type(data.get("cliente"), "cliente")
                return HTTPStatus.OK, integ.vincular(self.store, row, contrato_field(data), user)
            if path == "/api/integracion/desvincular":
                row = self.element_of_type(data.get("cliente"), "cliente")
                deshacer = data.get("deshacer", False)
                if not isinstance(deshacer, bool):
                    raise ApiError(HTTPStatus.BAD_REQUEST, "deshacer tiene que ser true o false.")
                return HTTPStatus.OK, integ.desvincular(self.store, row, contrato_field(data), user, deshacer)
            row = self.element_of_type(data.get("elemento"), "nap")
            return HTTPStatus.OK, integ.importar(self.store, row, contratos_field(data), user)
        raise ApiError(HTTPStatus.NOT_FOUND, "No existe esa ruta.")

    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def do_PUT(self):
        self.dispatch("PUT")

    def do_DELETE(self):
        self.dispatch("DELETE")


def read_secret(path: str) -> str:
    try:
        with open(path, encoding="ascii") as f:
            value = f.read().strip()
    except (OSError, UnicodeDecodeError) as err:
        raise SystemExit(f"No se pudo leer la clave compartida con nginx ({path}): {err}")
    if len(value) < 32:
        raise SystemExit(f"La clave compartida con nginx ({path}) es demasiado corta.")
    return value


def ruta_integraciones(db_path: str, archivo: str = "") -> str:
    """integraciones.json va junto a la base de la red."""
    return archivo or os.path.join(os.path.dirname(os.path.abspath(db_path)), "integraciones.json")


def serve(db_path: str, host: str, port: int, secret_path: str = "", integraciones: str = ""):
    Handler.secreto = read_secret(secret_path) if secret_path else ""
    Handler.store = Store(db_path)
    Handler.integraciones = Integraciones(ruta_integraciones(db_path, integraciones))
    try:
        Handler.historia = HistoriaOlt(os.path.join(os.path.dirname(os.path.abspath(db_path)), "olt.db"))
    except (sqlite3.Error, OSError) as err:  # sin historial se sigue atendiendo
        log.warning("sin historial de la OLT (olt.db): %s", err)
    if Handler.historia is not None:
        Handler.integraciones.tras_lectura = registrador_de_cortes(Handler.historia)
    parar = threading.Event()
    threading.Thread(target=lector_olts, args=(Handler.integraciones, Handler.store, parar),
                     name="lector-olt", daemon=True).start()
    if Handler.historia is not None:
        threading.Thread(target=muestreo, args=(Handler.integraciones, Handler.store, Handler.historia, parar),
                         name="historial-olt", daemon=True).start()
    threading.Thread(target=Sincronizador(Handler.integraciones, Handler.store).hilo, args=(parar,),
                     name="sincronizador", daemon=True).start()
    threading.Thread(target=Handler.integraciones.hilo_wifi, args=(parar,), name="wifi-en-espera", daemon=True).start()
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    log.info("escuchando en http://%s:%d, base %s", host, port, db_path)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        parar.set()


# --------------------------------------------------- comando "integraciones"
#
# Se usa desde el servidor (el instalador deja /srv/ftth/bin/integraciones, que lo
# corre como el usuario del servicio). Así el token se escribe en la terminal del
# servidor y nunca pasa por el visor ni por un chat.

def leer_config(ruta: str) -> dict:
    try:
        with open(ruta, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as err:
        raise SystemExit(f"No se pudo leer {ruta}: {err}")
    if not isinstance(data, dict):
        data = {}
    if not isinstance(data.get("redes"), dict):
        data["redes"] = {}
    return data


def guardar_config(ruta: str, data: dict):
    """Escribe el archivo de una vez (a un temporario que después lo reemplaza),
    legible solo por su dueño: tiene el token."""
    fd, tmp = tempfile.mkstemp(prefix=".integraciones-", suffix=".tmp", dir=os.path.dirname(os.path.abspath(ruta)))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, ruta)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def elegir_red(store: Store, texto) -> dict:
    redes = store.networks()
    texto = (texto or "").strip()
    if not texto:
        raise SystemExit("Indicá la red (su nombre o su número). Redes: "
                         + (", ".join(f"{r['nombre']} ({r['id']})" for r in redes) or "ninguna todavía") + ".")
    red = next((r for r in redes if (texto.isdigit() and r["id"] == int(texto)) or r["nombre"].lower() == texto.lower()), None)
    if red is None:
        raise SystemExit(f"No hay una red «{texto}». Redes: "
                         + (", ".join(f"{r['nombre']} ({r['id']})" for r in redes) or "ninguna todavía") + ".")
    return red


def fecha_local(iso) -> str:
    """Fecha y hora en la zona del servidor, diciendo cuál ("(UTC)", "(UTC−3)"): el
    visor muestra las mismas lecturas en la hora del teléfono o la computadora."""
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return str(iso)
    local = d.astimezone()
    horas = (local.utcoffset() or timedelta(0)).total_seconds() / 3600
    zona = f"UTC{'+' if horas > 0 else '−'}{abs(horas):g}" if horas else "UTC"
    return f"{local:%d/%m/%Y %H:%M} ({zona})"


def horas_desde(iso):
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - d).total_seconds() / 3600


def cli_ver(store: Store, ruta: str) -> int:
    data = leer_config(ruta)
    print(f"Archivo: {ruta}")
    for red in store.networks():
        cfg = data["redes"].get(str(red["id"])) or {}
        w, p = cfg.get("wispro") or {}, cfg.get("panel") or {}
        equipos = [e for e in (equipo_de(x) for x in cfg.get("olts") or [] if isinstance(cfg.get("olts"), list)) if e]
        if not w and not p and not equipos:
            print(f"  {red['nombre']} (red {red['id']}): sin integraciones")
            continue
        print(f"  {red['nombre']} (red {red['id']})")
        if w:
            token = str(w.get("token") or "")
            print(f"    Wispro: conectada (token que termina en …{token[-4:]})")
        if p:
            # Igual que la API: sin OLT indicada, solo sirve si el panel tiene una sola.
            ids = Panel(str(p.get("url") or ""), p.get("olts")).olts_red
            olts = f"OLT {', '.join(str(x) for x in ids)}" if ids else "sin OLT elegida: sirve solo si el panel tiene una"
            print(f"    Panel de la OLT: {p.get('url')} ({olts})")
        for e in equipos:  # las que se cargan desde el visor (nunca se muestra la comunidad ni la clave)
            lee = (f"SNMP en el puerto {e['snmp']['puerto']}" if e["snmp"]["community"] else "sin comunidad de lectura")
            consola = f"; consola por {e['consola']['protocolo']} en el {e['consola']['puerto']}" if e["consola"]["protocolo"] else ""
            del_panel = f"; es la OLT {e['panel']} del panel" if e["panel"] is not None else ""
            print(f"    OLT «{e['nombre']}»: {e['host']} ({lee}{consola}{del_panel}{'' if e['leer'] else '; en pausa'})")
    return 0


def cli_wispro(store: Store, ruta: str, args) -> int:
    red = elegir_red(store, args.red)
    if args.token_stdin:
        token = sys.stdin.readline().strip()
    else:
        token = getpass.getpass("Token de la API de Wispro (no se ve al escribir; está en Wispro, "
                                "Configuración avanzada → ISP): ").strip()
    if not token or len(token) > 512 or any(c.isspace() for c in token):
        raise SystemExit("Ese token no parece válido. No se guardó nada.")
    w = Wispro(token, args.wispro_url)
    print("Probando el token…")
    try:
        naps, contratos = w.total("/naps"), w.total("/contracts")
    except IntegracionError as err:
        raise SystemExit(f"No se pudo usar Wispro: {err}. No se guardó nada.")
    try:
        olts = [str(o.get("name")) for o in w.todo("/olts")]
    except IntegracionError:
        olts = []  # la API de la red se arregla sin la lista de OLTs
    print(f"Wispro respondió: {naps} NAPs, {contratos} contratos" + (f", OLT: {', '.join(olts)}" if olts else "") + ".")
    data = leer_config(ruta)
    cfg = {"token": token}
    if args.wispro_url.rstrip("/") != WISPRO_URL:
        cfg["url"] = args.wispro_url.rstrip("/")
    data["redes"].setdefault(str(red["id"]), {})["wispro"] = cfg
    guardar_config(ruta, data)
    print(f"Listo: {red['nombre']} quedó conectada con Wispro. En el visor, abrí una NAP para ver sus clientes.")
    return 0


def cli_panel(store: Store, ruta: str, args) -> int:
    red = elegir_red(store, args.red)
    url = (args.extra or "").strip().rstrip("/")
    if not re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]+(/[^\s]*)?", url):
        raise SystemExit("Indicá la dirección del panel, por ejemplo: http://10.10.0.230:8080")
    try:
        olts = Panel(url).olts()
    except IntegracionError as err:
        raise SystemExit(f"El panel de la OLT {err}. No se guardó nada.")
    if not olts:
        raise SystemExit("El panel no tiene OLTs. No se guardó nada.")
    print("OLTs del panel:")
    for o in olts:
        print(f"  {o.get('id'):>6}  {o.get('name')}  ({o.get('ont_count', '?')} ONTs)")
    hay = [o.get("id") for o in olts]
    ids = args.olt
    if not ids:
        if len(olts) == 1:
            ids = hay
        else:
            # Sin respuesta por defecto: el panel puede tener OLTs de otras empresas.
            if not sys.stdin.isatty():
                raise SystemExit("El panel tiene varias OLTs: indicá cuáles son de esta red con --olt (se puede repetir).")
            resp = input(f"¿Qué OLTs son de {red['nombre']}? Escribí sus números, separados por coma: ").strip()
            ids = [int(x) for x in re.findall(r"\d+", resp)]
            if not ids:
                raise SystemExit("No se indicó ninguna OLT. No se guardó nada.")
    faltan = [i for i in ids if i not in hay]
    if faltan:
        raise SystemExit(f"El panel no tiene la OLT {', '.join(str(i) for i in faltan)}. No se guardó nada.")
    data = leer_config(ruta)
    data["redes"].setdefault(str(red["id"]), {})["panel"] = {"url": url, "olts": sorted(set(ids))}
    guardar_config(ruta, data)
    nombres = [str(o.get("name")) for o in olts if o.get("id") in ids]
    print(f"Listo: {red['nombre']} toma las potencias de {', '.join(nombres)}.")
    return 0


def cli_quitar(store: Store, ruta: str, args) -> int:
    red = elegir_red(store, args.red)
    que = (args.extra or "").strip().lower()
    if que not in ("", "wispro", "panel"):
        raise SystemExit("Qué quitar: wispro, panel o nada (las dos).")
    data = leer_config(ruta)
    cfg = data["redes"].get(str(red["id"])) or {}
    for k in ([que] if que else ["wispro", "panel"]):
        cfg.pop(k, None)
    if cfg:
        data["redes"][str(red["id"])] = cfg
    else:
        data["redes"].pop(str(red["id"]), None)
    guardar_config(ruta, data)
    print(f"Listo: {red['nombre']} ya no usa {que or 'Wispro ni el panel de la OLT'}.")
    return 0


def cli_probar(store: Store, ruta: str, args) -> int:
    red = elegir_red(store, args.red)
    integ = Integraciones(ruta)
    estado = integ.estado(red["id"])
    if not any(estado.values()):
        print(f"{red['nombre']} no está conectada con Wispro ni con el panel de la OLT.")
        return 1
    falla = 0
    dw = dp = None
    if estado["wispro"]:
        t = time.monotonic()
        try:
            dw, _ = integ.datos_wispro(red["id"])
            print(f"Wispro: {len(dw.naps)} NAPs, {len(dw.contratos)} contratos y {len(dw.clientes)} clientes "
                  f"({time.monotonic() - t:.1f} s).")
        except IntegracionError as err:
            print(f"Wispro: {err}.")
            falla = 1
    if estado["panel"]:
        t = time.monotonic()
        try:
            integ.leer_directas([red["id"]])  # las OLT cargadas en traza se leen acá mismo
            dp, _ = integ.datos_panel(red["id"])
            for aviso in dp.avisos:
                print(f"Ojo: {aviso}")
            linea = f"{'Panel de la OLT' if integ.panel(red['id']) else 'OLT'}: {dp.total} ONTs de {', '.join(dp.olts) or 'ninguna OLT'} ({time.monotonic() - t:.1f} s)"
            if dp.leido:
                horas = horas_desde(dp.leido)
                linea += f"; última lectura {fecha_local(dp.leido)}"
                if horas is not None and horas > 0.5:
                    cuanto = f"{round(horas)} hora{'s' if round(horas) != 1 else ''}" if horas < 48 else f"{round(horas / 24)} días"
                    linea += f". Ojo: hace {cuanto} que el panel no lee la OLT"
            print(linea + ".")
        except IntegracionError as err:
            print(f"Panel de la OLT: {err}.")
            falla = 1
    naps = store.conn().execute(
        "SELECT id, nombre, lon, lat, datos FROM elementos WHERE red_id = ? AND tipo = 'nap' AND borrado IS NULL ORDER BY nombre",
        (red["id"],)).fetchall()
    if dw is not None:
        sin = [r["nombre"] or f"#{r['id']}" for r in naps if caja_de_wispro(dw, r)[0] is None]
        faltan = f"; sin encontrar (vinculalas desde su ficha): {', '.join(sin[:12])}{'…' if len(sin) > 12 else ''}"
        print(f"Cajas NAP en traza: {len(naps)}; encontradas en Wispro: {len(naps) - len(sin)}{faltan if sin else ''}.")
        cruce = Cruce(dw, store.clientes_red(red["id"]))
        items = list(cruce.items.values())
        ubicados = [x for x in cruce.de_contrato.values() if x.get("id") or x.get("repetidos")]
        repetidos = sum(1 for x in cruce.de_contrato.values() if x.get("repetidos"))
        dudosos = sum(1 for x in cruce.de_contrato.values() if x.get("dudosos"))
        print(f"Clientes en traza: {len(cruce.traza.todos)}; contratos de Wispro que ya están en el mapa: "
              f"{len(ubicados)} de {len(items)}"
              + (f"; repetidos en el mapa: {repetidos}" if repetidos else "")
              + (f"; para confirmar desde la caja: {dudosos}" if dudosos else "") + ".")
    if dw is not None and dp is not None:
        items = [dw.contrato(c) for c in dw.contratos]
        con_sn = [i for i in items if i["sn"]]
        en_panel = sum(1 for i in con_sn if dp.ont(i["sn"])[0])
        sin_sn = [i for i in items if not i["sn"] and i["numero"] is not None]
        por_numero = sum(1 for i in sin_sn if dp.ont(None, i["numero"], dw.por_sn)[0])
        print(f"Contratos con ONT en Wispro: {len(con_sn)}; con su ONT en el panel: {en_panel}. "
              f"Sin número de serie en Wispro: {len(sin_sn)}; encontrados en el panel por el número de contrato: {por_numero}.")
    return falla


def cli_sincronizar(store: Store, ruta: str, args) -> int:
    """sincronizar RED [on|off|ahora] [--cada S] [--naps|--sin-naps]; sin nada, cómo está."""
    red = elegir_red(store, args.red)
    data = leer_config(ruta)
    cfg = data["redes"].get(str(red["id"])) or {}
    w = cfg.get("wispro")
    if not isinstance(w, dict) or not w.get("token"):
        raise SystemExit(f"{red['nombre']} no está conectada con Wispro: primero «integraciones wispro {red['nombre']}».")
    que = (args.extra or "").strip().lower()
    if que not in ("", "on", "off", "ahora"):
        raise SystemExit("Qué hacer: on (prender la rutina), off (apagarla) o ahora (una vuelta ya).")
    s = w.get("sincronizar") if isinstance(w.get("sincronizar"), dict) else {}
    if args.naps and args.sin_naps:
        raise SystemExit("--naps o --sin-naps, no los dos.")
    if args.cada is not None and args.cada < SINC_MINIMO_S:
        raise SystemExit(f"--cada tiene que ser de {SINC_MINIMO_S} segundos o más.")
    guardado = s.get("cada_s")
    guardado = guardado if isinstance(guardado, int) and not isinstance(guardado, bool) else SINC_S
    naps = True if args.naps else False if args.sin_naps else s.get("naps") is True
    if que in ("on", "off"):
        cada = args.cada if args.cada is not None else max(SINC_MINIMO_S, guardado)
        w["sincronizar"] = {"activo": que == "on", "cada_s": cada, "naps": naps}
        guardar_config(ruta, data)
        if que == "on":
            print(f"Listo: {red['nombre']} se sincroniza con Wispro cada {cada} s"
                  + (" y pasa a Wispro las cajas que le falten" if naps else "") + ". La API lo toma sola, sin reiniciar.")
        else:
            print(f"Listo: {red['nombre']} ya no se sincroniza con Wispro.")
        return 0
    if que == "ahora":
        integ = Integraciones(ruta)
        res = integ.sincronizar(store, red["id"], naps=naps)
        if res["error"]:
            print(f"No se pudo: {res['error']}. No se cambió nada.")
            return 1
        print(f"Clientes agregados: {res['altas']}; vinculados por su ONT o su número: {res['vinculados']}; "
              f"actualizados: {res['cambios']} (movidos: {res['movidos']}); bajas: {res['bajas']}; "
              f"NAPs creadas en Wispro: {res['naps_creadas']} ({res['duracion_s']} s).")
        for o in res["omitidos"]:
            ej = f": {', '.join(o['ejemplos'][:8])}{'…' if o['cantidad'] > 8 else ''}" if o["ejemplos"] else ""
            print(f"  No se hizo ({o['cantidad']}): {o['motivo']}{ej}")
        if res.get("error_naps"):
            print(f"Cajas a Wispro: {res['error_naps']}.")
            return 1
        return 0
    if s.get("activo") is True:
        print(f"{red['nombre']}: se sincroniza con Wispro cada {max(SINC_MINIMO_S, guardado)} s"
              + ("; pasa a Wispro las cajas que le falten" if s.get("naps") else "") + ".")
    else:
        print(f"{red['nombre']}: la sincronización con Wispro está apagada.")
    return 0


def cli_naps_a_wispro(store: Store, ruta: str, args) -> int:
    red = elegir_red(store, args.red)
    if args.limite is not None and args.limite < 1:
        raise SystemExit("--limite tiene que ser 1 o más.")
    integ = Integraciones(ruta)
    if integ.wispro(red["id"]) is None:
        raise SystemExit(f"{red['nombre']} no está conectada con Wispro.")
    try:
        plan = integ.naps_a_wispro(store, red["id"], aplicar=args.aplicar, limite=args.limite)
    except IntegracionError as err:
        raise SystemExit(f"Wispro {err}. Lo que se alcanzó a crear quedó anotado en cada caja.")
    print(f"Cajas de {red['nombre']} ya vinculadas con su NAP de Wispro: {plan['vinculadas']}.")
    print(f"Con el mismo nombre en Wispro{' (quedaron vinculadas)' if args.aplicar else ''}: {len(plan['por_nombre'])}.")
    if plan.get("repetidas"):
        print(f"Varias cajas del mapa con el nombre de una misma NAP de Wispro ({len(plan['repetidas'])}): no se vinculan "
              "solas; vinculá la que corresponda desde su ficha: "
              + ", ".join(f"{d['nombre']} → «{d['nap']}»" for d in plan["repetidas"][:20]))
    if plan.get("bloqueo"):
        print(f"Ojo: {plan['bloqueo']}.")
    if plan["dudosas"]:
        print(f"No se crean porque tienen cerca una NAP de Wispro de otro nombre ({len(plan['dudosas'])}); "
              "vinculalas desde su ficha si son la misma:")
        for d in plan["dudosas"][:30]:
            print(f"  {d['nombre']} → «{d['nap']}» a {d['distancia_m']} m")
    if args.aplicar:
        print(f"Creadas en Wispro: {len(plan['creadas'])}"
              + (f" de {len(plan['crear'])} (límite {args.limite})" if args.limite is not None else "") + ".")
        for d in plan["rechazadas"]:
            print(f"  Wispro no aceptó {d['nombre']}: {d['motivo']}")
        if plan["rechazadas"] or plan.get("bloqueo"):
            return 1
    else:
        nombres = ", ".join(c["nombre"] for c in plan["crear"][:20])
        print(f"Se crearían en Wispro: {len(plan['crear'])}" + (f" ({nombres}{'…' if len(plan['crear']) > 20 else ''})"
                                                                 if plan["crear"] else "") + ".")
        if plan["crear"]:
            print("Para crearlas: el mismo comando con --aplicar (conviene primero --aplicar --limite 1 y mirarla en Wispro).")
    return 0


def cli_integraciones(args) -> int:
    if not os.path.exists(args.db):
        raise SystemExit(f"No existe la base {args.db}.")
    if hasattr(os, "geteuid") and os.stat(args.db).st_uid != os.geteuid():
        raise SystemExit("Corré esto con: sudo /srv/ftth/bin/integraciones … (lo ejecuta como el usuario del servicio).")
    ruta = ruta_integraciones(args.db, args.archivo)
    if not ruta.endswith(".json") or os.path.abspath(ruta) == os.path.abspath(args.db):
        raise SystemExit("El archivo de integraciones tiene que ser un .json aparte.")
    store = Store(args.db)
    try:
        acciones = {"ver": lambda: cli_ver(store, ruta), "wispro": lambda: cli_wispro(store, ruta, args),
                    "panel": lambda: cli_panel(store, ruta, args), "quitar": lambda: cli_quitar(store, ruta, args),
                    "probar": lambda: cli_probar(store, ruta, args),
                    "sincronizar": lambda: cli_sincronizar(store, ruta, args),
                    "naps-a-wispro": lambda: cli_naps_a_wispro(store, ruta, args)}
        return acciones[args.accion]()
    finally:
        store.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="API de la red FTTH")
    parser.add_argument("--db", default=os.environ.get("FTTH_API_DB", "/srv/ftth/data/red.db"))
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="atender pedidos (detrás de nginx)")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=int(os.environ.get("FTTH_API_PORT", "8901")))
    s.add_argument("--secreto", default="", help="archivo con la clave que nginx manda en X-Ftth-Secreto")
    s.add_argument("--integraciones", default="", help="archivo de integraciones (por defecto, junto a la base)")
    i = sub.add_parser("integraciones", help="conectar una red con Wispro y con el panel de la OLT",
                       description="ver | wispro RED | panel RED URL [--olt N] | quitar RED [wispro|panel] | probar RED"
                                   " | sincronizar RED [on|off|ahora] [--cada S] [--naps|--sin-naps]"
                                   " | naps-a-wispro RED [--aplicar] [--limite N]")
    i.add_argument("accion", choices=("ver", "wispro", "panel", "quitar", "probar", "sincronizar", "naps-a-wispro"))
    i.add_argument("red", nargs="?", help="nombre o número de la red")
    i.add_argument("extra", nargs="?", help="panel: su dirección (http://10.10.0.230:8080); quitar: wispro o panel")
    i.add_argument("--olt", type=int, action="append", help="panel: una OLT de esta red (se puede repetir)")
    i.add_argument("--cada", type=int, help="sincronizar: segundos entre vueltas (60 o más; 120 si no se dice)")
    i.add_argument("--naps", action="store_true", help="sincronizar: pasar a Wispro las cajas que le falten")
    i.add_argument("--sin-naps", action="store_true", help="sincronizar: no pasar cajas a Wispro")
    i.add_argument("--aplicar", action="store_true", help="naps-a-wispro: crearlas (sin esto solo muestra qué haría)")
    i.add_argument("--limite", type=int, help="naps-a-wispro: crear como mucho estas")
    i.add_argument("--token-stdin", action="store_true", help=argparse.SUPPRESS)
    i.add_argument("--wispro-url", default=WISPRO_URL, help=argparse.SUPPRESS)
    i.add_argument("--archivo", default="", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.cmd == "integraciones":
        logging.basicConfig(level=logging.WARNING, format="%(message)s", stream=sys.stderr)
        return cli_integraciones(args)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)
    serve(args.db, args.host, args.port, args.secreto, args.integraciones)
    return 0


if __name__ == "__main__":
    sys.exit(main())
