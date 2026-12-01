#!/usr/bin/env python3
"""Wordlands : construit le site GitHub Pages (https://julienhagege.github.io/wordlands/) à partir du corps publié sur claude.ai.

    python3 tools/build_pages.py <export_db> <dossier_du_depot>

<export_db> : dossier écrit par ArtifactData (out_dir) avec lists/*.json et words/*.json (docs nus ou {"id","data"}).
<dossier_du_depot> : clone local de JulienHagege/wordlands (index.html, a/, voice/ y sont réécrits).

Hors de claude.ai il n'y a ni store d'assets, ni base partagée, ni Claude :
- les images et sons (/_blob/<id>) sont copiés depuis assets/ sous a/<id>.<ext>, et BLOB() pointe dessus ;
- les voix des mots viennent de assets/voice/<doc_id>.mp4 (régénérées en local avec mots-des-cieux-audio.py,
  même voix que l'artifact) et sont copiées en voice/<doc_id>.m4a, avec leur carte de segments ;
- les listes et les mots sont figés dans la page (SEED) ; la progression reste dans le localStorage de chaque appareil ;
- le prénom par défaut devient « Explorer » (site public).
"""
import json, os, re, shutil, sys, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'assets')


def docs(d):
    out = {}
    for f in sorted(glob.glob(os.path.join(d, '*.json'))):
        raw = json.load(open(f))
        doc = raw.get('data', raw) if isinstance(raw.get('data'), dict) else raw
        doc = dict(doc); doc['id'] = raw.get('id', doc.get('id')) or os.path.basename(f)[:-5]
        out[doc['id']] = doc
    return out


def main():
    exp, repo = sys.argv[1], sys.argv[2]
    ids = json.load(open(os.path.join(A, 'ids.json')))
    items = json.load(open(os.path.join(A, 'items.json')))
    for sub in ('a', 'voice'):
        shutil.rmtree(os.path.join(repo, sub), ignore_errors=True); os.makedirs(os.path.join(repo, sub))
    bmap = {}

    def put(aid, src, ext, sub='a'):
        if not os.path.exists(src): raise SystemExit('manquant : ' + src)
        rel = '%s/%s.%s' % (sub, aid, ext); shutil.copy(src, os.path.join(repo, rel)); bmap[aid] = rel

    for name, aid in ids['scene'].items(): put(aid, os.path.join(A, 'raw', name + '.png'), 'png')
    for k, v in ids['sfx'].items():
        if isinstance(v, str): put(v, os.path.join(A, 'web', 'sfx_%s.mp3' % k), 'mp3')
        else:
            for kk, aid in v.items(): put(aid, os.path.join(A, 'web', 'sfx_%s_%s.mp3' % (k, kk)), 'mp3')
    for aid, f in zip(ids['music'], ['music_a_1', 'music_a_2', 'music_b_1', 'music_b_2']): put(aid, os.path.join(A, 'web', f + '.mp3'), 'mp3')
    # Objets du camp, niveau 1 : le candidat PixelLab choisi (vérifié par empreinte le 2026-12-01).
    BASE = {'balloon': 0, 'beehive': 1, 'cabin': 0, 'canoe': 0, 'dog': 0, 'flag': 13, 'garden': 0, 'kite': 0, 'maptable': 0, 'pony': 1, 'signpost': 0, 'well': 2}
    for k, aid in items.items():
        if k in BASE: put(aid, os.path.join(A, 'raw', 'it_%s_%d.png' % (k, BASE[k])), 'png')
    for k, aid in items['lvl'].items(): put(aid, os.path.join(A, 'web', 'items', 'it_%s.png' % k), 'png')

    lists = docs(os.path.join(exp, 'lists'))
    words = docs(os.path.join(exp, 'words'))
    mute = []
    for wid, w in words.items():
        mp4, amap = os.path.join(A, 'voice', wid + '.mp4'), os.path.join(A, 'voice', wid + '.audio.json')
        if os.path.exists(mp4) and os.path.exists(amap):
            au = json.load(open(amap))['audio']; au['id'] = 'v-' + wid; w['audio'] = au
            put('v-' + wid, mp4, 'm4a', 'voice')
        else:
            w.pop('audio', None); mute.append(w.get('word'))

    s = open(os.path.join(ROOT, 'src', 'wordlands.body.html'), encoding='utf-8').read()

    def rep(old, new, count=1):
        nonlocal s
        if s.count(old) < 1: raise SystemExit('motif introuvable : ' + old[:60])
        s = s.replace(old, new) if count == 0 else s.replace(old, new, count)

    seed = json.dumps({'lists': lists, 'words': words}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    rep("const BLOB=id=>'/_blob/'+id, NAME0='Hugo', PUBLIC=false;",
        "const BLOBMAP=%s;\nconst BLOB=id=>BLOBMAP[id]||('a/'+id), NAME0='Explorer', PUBLIC=true;\n/* Lists and words frozen at build time (tools/build_pages.py); progress stays on this device. */\nconst SEED=%s;"
        % (json.dumps(bmap, separators=(',', ':')), seed))
    rep("const LKEY='mots-des-cieux-v1';", "const LKEY='wordlands-v1';")
    rep("Object.assign(S.settings,j.settings||{})}}catch(e){}},", "Object.assign(S.settings,j.settings||{})}}catch(e){}Object.assign(S.lists,SEED.lists);Object.assign(S.words,SEED.words)},")
    rep("'Hello Hugo! ", "'Hello explorer! ")
    rep("✍️ Hugo wrote:", "✍️ Written:")
    rep("Hugo says or writes the word. Level 0 to 5 comes from his games.", "the player says or writes the word. Level 0 to 5 comes from the games.")
    m = re.search(r'<title>.*?</title>\n', s); title = m.group(0)
    body = s.replace(title, '', 1).replace('<meta name="claude:viewport-fit-sides" content="cover">\n', '', 1)
    out = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
           + title.strip()
           + '<meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Wordlands">'
           + '<link rel="icon" href="a/%s.png">' % items['lvl']['balloon_3']
           + '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui}img{max-width:100%}[hidden]{display:none!important}</style>'
           # Statistiques de visite (GoatCounter, sans cookies), comme La Légende des Temps. Tableau de bord : https://hyp.goatcounter.com
           + '<script data-goatcounter="https://hyp.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script></head><body>\n'
           + body + '\n</body></html>\n')
    open(os.path.join(repo, 'index.html'), 'w', encoding='utf-8').write(out)
    print('index.html : %d octets, %d listes, %d mots, %d fichiers' % (len(out), len(lists), len(words), len(bmap)))
    if mute: print('sans voix enregistrée (voix du navigateur) :', ', '.join(mute))


if __name__ == '__main__': main()
