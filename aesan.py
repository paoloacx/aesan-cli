#!/usr/bin/env python3
"""Consulta pública AESAN. Python 3.9+, sin dependencias.

Ejemplos:
  python3 aesan.py --producto noodles --json
  python3 aesan.py --marca Hakubaku --alergeno mostaza --json
  python3 aesan.py --lote 12345 --paginas 2 --json
  python3 aesan.py --nuevas --json

Busca texto (sin distinguir acentos/mayúsculas) dentro de las alertas oficiales.
Los filtros se combinan con AND; no son una clasificación médica ni identifican
campos estructurados. Revisa siempre texto y enlace originales. No encontrar una
alerta NO garantiza que un alimento sea seguro. Por defecto revisa la primera
página (20 alertas), no todo el archivo. --paginas amplía la ventana.
--nuevas guarda SOLO las coincidencias emitidas en ~/.aesan-cli/vistas.json;
una alerta cuyo contenido cambia se muestra otra vez. Sin --nuevas no escribe.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

BASE = 'https://www.aesan.gob.es'
SEARCH = BASE + '/alertas/buscador-alertas'


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.casefold())
                   if unicodedata.category(c) != 'Mn')


def fetch(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme != 'https' or p.hostname != 'www.aesan.gob.es':
        raise ValueError('URL fuera de AESAN')
    req = urllib.request.Request(url, headers={'User-Agent': 'aesan-cli/1.0 (public alerts reader)'})
    with urllib.request.urlopen(req, timeout=30) as r:
        if urllib.parse.urlsplit(r.url).hostname != 'www.aesan.gob.es':
            raise ValueError('Redirección fuera de AESAN')
        return r.read().decode('utf-8')


class Listing(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'a' and 'seeMoreCard' in a.get('class', '').split():
            url = urllib.parse.urljoin(BASE, a.get('href', ''))
            if url.startswith(BASE + '/alertas/') and url not in self.links:
                self.links.append(url)


class Detail(HTMLParser):
    def __init__(self):
        super().__init__(); self.depth = 0; self.active = []
        self.parts = {'titulo': [], 'fecha': [], 'texto': []}
    def handle_starttag(self, tag, attrs):
        if tag in ('br', 'img', 'hr', 'input', 'meta', 'link', 'source', 'wbr', 'area', 'base', 'embed', 'param', 'track', 'col'):
            if tag == 'br': self.handle_data('\n')
            return
        self.depth += 1
        a = dict(attrs); classes = a.get('class', '').split()
        key = ('titulo' if tag == 'h1' else 'fecha' if 'pageInfo__date' in classes
               else 'texto' if 'post-container' in classes else None)
        if key: self.active.append((self.depth, key))
        if tag in ('p', 'li', 'div'): self.handle_data('\n')
    def handle_endtag(self, tag):
        if tag in ('br', 'img', 'hr', 'input', 'meta', 'link'): return
        if tag in ('p', 'li'): self.handle_data('\n')
        self.active = [(d,k) for d,k in self.active if d != self.depth]
        self.depth -= 1
    def handle_data(self, data):
        for _, key in self.active: self.parts[key].append(data)


def detail(url, html):
    p = Detail(); p.feed(html)
    title = ' '.join(''.join(p.parts['titulo']).split())
    text = '\n'.join(' '.join(line.split()) for line in ''.join(p.parts['texto']).splitlines() if line.strip())
    text = text.split('Puede ampliar información')[0].strip()
    date = re.search(r'\b\d{2}/\d{2}/\d{4}\b', ''.join(p.parts['fecha']))
    if not title or not text or not date:
        raise ValueError('No se pudo interpretar la alerta: ' + url)
    return {'titulo': title, 'fecha': date.group(), 'url': url, 'texto': text}


def matches(row, filters):
    haystack = norm(row['titulo'] + '\n' + row['texto'])
    return all(norm(value) in haystack for value in filters if value)


def signature(row):
    return hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.vistas-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f: json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('producto', 'marca', 'alergeno', 'lote'):
        ap.add_argument('--' + name, help='Texto a buscar en el contenido completo de la alerta')
    ap.add_argument('--paginas', type=int, default=1, help='Páginas recientes a revisar (20 alertas/página; defecto 1)')
    ap.add_argument('--limite', type=int, default=None, help='Máximo de alertas a leer, no de coincidencias (defecto: 20 por página)')
    ap.add_argument('--json', action='store_true', help='Salida JSON')
    ap.add_argument('--nuevas', action='store_true', help='Solo coincidencias no vistas o modificadas; guarda estado local')
    ap.add_argument('--estado', type=Path, default=Path.home()/'.aesan-cli'/'vistas.json')
    a = ap.parse_args()
    if a.limite is None: a.limite = 20 * a.paginas
    if a.paginas < 1 or a.limite < 1: ap.error('--paginas y --limite deben ser positivos')
    try:
        state = json.loads(a.estado.read_text(encoding='utf-8')) if a.nuevas and a.estado.exists() else {}
        if not isinstance(state, dict): raise ValueError('Estado local inválido')
        urls = []
        for page in range(1, a.paginas + 1):
            p = Listing(); p.feed(fetch(SEARCH + ('/' + str(page) if page > 1 else '')))
            if not p.links: raise ValueError('Buscador sin enlaces reconocibles; puede haber cambiado la web')
            urls.extend(u for u in p.links if u not in urls)
            if len(urls) >= a.limite: break
            time.sleep(0.25)
        rows = []
        for url in urls[:a.limite]:
            time.sleep(0.25)
            row = detail(url, fetch(url))
            if matches(row, [a.producto, a.marca, a.alergeno, a.lote]):
                if not a.nuevas or state.get(url) != signature(row): rows.append(row)
        output = {'fuente': SEARCH, 'revisadas': min(len(urls), a.limite),
                  'aviso': 'Ventana limitada; ausencia de coincidencias no garantiza seguridad. Filtros de texto, no campos estructurados.',
                  'alertas': rows}
        if a.json: print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            print(output['aviso'])
            print('Alertas revisadas:', output['revisadas'])
            for row in rows:
                print('\n' + row['fecha'] + ' ' + row['titulo'] + '\n' + row['url'] + '\n' + row['texto'])
            if not rows: print('Sin coincidencias nuevas.' if a.nuevas else 'Sin coincidencias en la ventana revisada.')
        sys.stdout.flush()
        if a.nuevas:
            for row in rows: state[row['url']] = signature(row)
            save_state(a.estado, state)
        return 0
    except (Exception, KeyboardInterrupt) as e:
        print('Error: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
