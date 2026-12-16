"""yt_api.py sin red: reglas de vídeos dudosos y puntuación de alternativas, con la API simulada."""
import csv
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'catalog'))
import yt_api as Y

def item(vid, title, channel, dur='PT3M30S', live=False, emb=True, blocked=None):
    it = {'id': vid, 'snippet': {'title': title, 'channelTitle': channel, 'channelId': 'c', 'liveBroadcastContent': 'none', 'categoryId': '10'},
          'contentDetails': {'duration': dur}, 'status': {'embeddable': emb}}
    if live: it['liveStreamingDetails'] = {'actualStartTime': 'x'}
    if blocked: it['contentDetails']['regionRestriction'] = {'blocked': blocked}
    return it

VIDS = {
    'good0000001': item('good0000001', 'Take On Me', 'a-ha - Topic'),
    'live0000002': item('live0000002', 'Queen - Bohemian Rhapsody (Live Aid 1985)', 'Queen Official'),
    'oasis000003': item('oasis000003', 'Oasis - Live Forever (Official HD Remastered Video)', 'Oasis'),
    'rand0000004': item('rand0000004', 'abba dancing queen lyrics', 'musicfan99'),
    'blkd0000005': item('blkd0000005', 'Shakira - Hips Don\'t Lie', 'shakiraVEVO', blocked=['ES']),
    # candidatos
    'cq00000000a': item('cq00000000a', 'Bohemian Rhapsody (Remastered 2011)', 'Queen - Topic'),
    'cq00000000b': item('cq00000000b', 'Queen – Bohemian Rhapsody (Official Video Remastered)', 'Queen Official', dur='PT6M'),
    'cq00000000c': item('cq00000000c', 'Bohemian Rhapsody karaoke', 'karaokeking'),
    'ca00000000a': item('ca00000000a', 'Dancing Queen', 'ABBA - Topic'),
}
calls = []
def fake_api(path, params, key, retries=3):
    calls.append((path, params.get('q')))
    if path == 'videos':
        return 200, {'items': [VIDS[i] for i in params['id'].split(',') if i in VIDS]}
    q = params['q']
    res = {'Queen bohemian rhapsody': ['live0000002', 'cq00000000c', 'cq00000000b', 'cq00000000a'], 'ABBA dancing queen': ['ca00000000a', 'rand0000004']}.get(q, [])
    return 200, {'items': [{'id': {'videoId': v}} for v in res]}
Y.api = fake_api

tmp = tempfile.mkdtemp()
Y.HERE = tmp
songs = [{'id': 'good0000001', 'a': 'a-ha', 't': 'Take On Me', 'y': 1985}, {'id': 'live0000002', 'a': 'Queen', 't': 'Bohemian Rhapsody', 'y': 1975},
         {'id': 'oasis000003', 'a': 'Oasis', 't': 'Live Forever', 'y': 1994}, {'id': 'rand0000004', 'a': 'ABBA', 't': 'Dancing Queen', 'y': 1976},
         {'id': 'blkd0000005', 'a': 'Shakira', 't': "Hips Don't Lie", 'y': 2006}, {'id': 'gone0000006', 'a': 'X', 't': 'Y', 'y': 2000}]
sp = os.path.join(tmp, 'songs.json'); json.dump({'songs': songs}, open(sp, 'w'))
os.environ['YOUTUBE_API_KEY'] = 'k'
sys.argv = ['yt_api.py', sp, os.path.join(tmp, 'out'), '3']
Y.main()
assert sum(1 for c in calls if c[0] == 'search') == 3          # tope de búsquedas
n = len(calls); Y.main()   # sigue donde lo dejó: solo falta ABBA
assert [c[1] for c in calls[n:] if c[0] == 'search'] == ['ABBA dancing queen'], calls[n:]
dudas = {r['yt_id']: r['motivo'] for r in csv.DictReader(open(os.path.join(tmp, 'out', 'yt_dudas.csv'), encoding='utf-8'))}
print(dudas)
assert 'good0000001' not in dudas and 'oasis000003' not in dudas, dudas
assert 'directo' in dudas['live0000002'] and 'bloqueado en España' in dudas['blkd0000005'] and dudas['gone0000006'] == 'no existe'
assert 'no oficial' in dudas['rand0000004'] and 'canal no oficial' in dudas['rand0000004']
cands = list(csv.DictReader(open(os.path.join(tmp, 'out', 'yt_candidatos.csv'), encoding='utf-8')))
print(cands)
best = {}
for r in cands: best.setdefault(r['yt_id'], r['cand_id'])
assert best.get('live0000002') == 'cq00000000a' and best.get('rand0000004') == 'ca00000000a', best
assert 'cq00000000c' not in [r['cand_id'] for r in cands]
print(open(os.path.join(tmp, 'out', 'yt_informe.md'), encoding='utf-8').read())
print('YT API OK')
