"""Marcas de revisar.html -> overrides.csv (import_marks.py) -> songs.json (build_songs.py). Sin red ni dependencias."""
import csv
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = os.path.join(ROOT, 'catalog')
tmp = tempfile.mkdtemp()
out = os.path.join(tmp, 'out'); os.makedirs(out)

def write(path, cols, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)

CC = ['artist', 'title', 'year', 'status', 'genres', 'yt_id', 'channel', 'embed', 'excluir', 'lang']
write(os.path.join(out, 'catalog.csv'), CC, [
    dict(artist=f'A{i}', title=f'T{i}', year=str(1970 + i), status='ok', genres='pop', yt_id=f'vid{i:08d}', channel='c', embed='ok', excluir='', lang='en')
    for i in range(5)])
ov = os.path.join(tmp, 'overrides.csv')
write(ov, ['yt_id', 'accion', 'year', 'genres', 'lang', 'nota'], [dict(yt_id='vid00000004', accion='', year='1999', genres='', lang='', nota='año corregido')])
MC = ['yt_id', 'accion', 'inicio', 'nota', 'artist', 'title', 'year', 'marcado', 'nuevo_id', 'anio']
marks = os.path.join(tmp, 'marcas.csv')
write(marks, MC, [
    dict(yt_id='vid00000000', accion='ok', inicio='12', nota='', marcado='2026-12-15T10:00:00Z'),
    dict(yt_id='vid00000001', accion='cambiar', inicio='', nota='es en directo', marcado='2026-12-15T10:01:00Z'),
    dict(yt_id='vid00000002', accion='excluir', marcado='2026-12-15T10:02:00Z'),
    dict(yt_id='vid00000002', accion='ok', marcado='2026-12-15T09:00:00Z'),      # más antigua: no gana
    dict(yt_id='vid00000004', accion='ok', inicio='7.9', marcado='2026-12-15T10:03:00Z'),
    dict(yt_id='malo', accion='ok'),
    dict(yt_id='vid00000003', accion='ok', nuevo_id='newid000003', anio='1980', marcado='2026-12-15T10:04:00Z')])
run = lambda *a: subprocess.run([sys.executable, '-I', *a], check=True, capture_output=True, text=True).stdout
print(run(os.path.join(CAT, 'import_marks.py'), marks, ov))
rows = {r['yt_id']: r for r in csv.DictReader(open(ov, encoding='utf-8'))}
assert rows['vid00000004']['year'] == '1999' and rows['vid00000004']['inicio'] == '7', rows['vid00000004']
assert rows['vid00000002']['accion'] == 'excluir' and 'malo' not in rows
# Volver a importar una marca nueva sobrescribe la anterior.
write(marks, MC, [dict(yt_id='vid00000002', accion='ok', marcado='2026-12-16T10:00:00Z')])
run(os.path.join(CAT, 'import_marks.py'), marks, ov)
rows = {r['yt_id']: r for r in csv.DictReader(open(ov, encoding='utf-8'))}
assert rows['vid00000002']['accion'] == 'ok' and rows['vid00000001']['accion'] == 'cambiar'
songs_path = os.path.join(tmp, 'songs.json')
print(subprocess.run([sys.executable, os.path.join(CAT, 'build_songs.py'), os.path.join(out, 'catalog.csv'), songs_path, ov],
                     check=True, capture_output=True, text=True, cwd=CAT).stdout)
songs = {s['id']: s for s in json.load(open(songs_path))['songs']}
assert set(songs) == {'vid00000000', 'vid00000002', 'newid000003', 'vid00000004'}, set(songs)
assert songs['newid000003']['y'] == 1980 and songs['newid000003']['t'] == 'T3'
assert songs['vid00000000']['s'] == 12 and songs['vid00000004'] == dict(songs['vid00000004'], s=7, y=1999) and 's' not in songs['newid000003']
camb = list(csv.DictReader(open(os.path.join(out, 'cambiar.csv'), encoding='utf-8')))
assert [r['yt_id'] for r in camb] == ['vid00000001'] and camb[0]['nota'] == 'es en directo', camb
print('MARKS OK')
