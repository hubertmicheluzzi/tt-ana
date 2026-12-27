#!/usr/bin/env python3
"""TT-Ana Steuerseite (seiten/index.html), v0.01.

Teil A: Mannschaften der Saison je Verband + Statusbereich (Ampel).
Teil B: Buttons je Mannschaft (Status, Analyse, Archiv) + nächste Termine (nur Meisterschaft und Cup).

Die Seite enthält nur feste Daten (Spieltermine, Datenstand, Prüfergebnis). Was vom heutigen Tag abhängt
(Ampel, kommende Termine), rechnet der Browser beim Öffnen aus. So ändert sich die Datei nur bei neuen Daten.
Öffentlich steht nur die Ampel mit kurzen Worten; technische Details bleiben privat (Nextcloud).
Wird von gen_live.py aufgerufen.
"""
import html, json

from xttv_status import ROT_STUNDEN

LAUF_TAGE = 2      # so lange nach dem Spieltag darf ein Ergebnis fehlen, bevor die Ampel gelb wird
ROT_TAGE = 7       # ab so vielen Tagen ohne Ergebnis wird sie rot


def e(t):
    return html.escape(str(t if t is not None else '–'), quote=True)


def termine(daten, konf):
    """Alle noch nicht gespielten Spiele der Fokus-Mannschaft (ohne abgesagte)."""
    F = daten['fokus']
    aus = []
    for s in daten['spiele']:
        if F not in (s['heim'], s['gast']) or s['status'] in ('gespielt', 'abgesagt'):
            continue
        heim = s['heim'] == F
        aus.append({'b': konf['id'], 'd': s['datum'][:10], 'z': s.get('zeit') or '', 'g': s['gast'] if heim else s['heim'],
                    'ha': 'H' if heim else 'A', 'ca': not s.get('datumGenau', True),
                    'v': s['status'] == 'verschoben'})
    return aus


ANALYSE_URL = 'https://github.com/hubertmicheluzzi/tt-ana/actions/workflows/analyse.yml'


def bauen(infos, k_saison, bewerbe, alle_daten, pruefungen, farben, geraet=None, analysen=(), xttv=None):
    """infos/alle_daten/pruefungen/farben: dict je Bewerb-id. pruefungen = (fehler, warnungen)."""
    ids = list(infos)
    # ---------- Teil A: Konfiguration je Verband
    teil_a = ''
    for vid, v in k_saison['verbaende'].items():
        zeilen = ''
        for bid in ids:
            k = bewerbe[bid]
            if k['verband'] != vid:
                continue
            f = farben[bid][0]
            zeilen += (f'<tr><td><span class="pill" style="--f:{f}">{e(k["label"])}</span></td>'
                       f'<td>{e(k["liga"])}{" (Cup)" if k["typ"] == "cup" else ""}</td><td>{e(k["fokus"])}</td>'
                       f'<td class="c" id="amp-{bid}"><span class="amp grau"></span></td></tr>\n')
        if zeilen:
            p = v['punkte']
            teil_a += (f'<h3>{e(v["name"])} <small>Punkte S/U/N {p["sieg"]}/{p["unentschieden"]}/{p["niederlage"]}</small></h3>\n'
                       f'<table><thead><tr><th>Team</th><th>Liga</th><th>Mannschaft</th><th class="c">Ampel</th></tr></thead>'
                       f'<tbody>\n{zeilen}</tbody></table>\n')

    # ---------- Teil B: Buttons je Mannschaft
    karten = ''
    for bid in ids:
        k, i = bewerbe[bid], infos[bid]
        f, fh = farben[bid]
        rang = f' · Rang {i["rang"]} von {i["mannschaften"]}' if i['rang'] else ''
        karten += (f'<div class="karte" style="--f:{f};--fh:{fh}">\n'
                   f'  <div class="kopf"><span class="pill voll">{e(k["label"])}</span><span class="amp grau" id="amp2-{bid}"></span></div>\n'
                   f'  <div class="info">{i["gespielt"]} Spiele · {i["punkte"]} Punkte{rang}</div>\n'
                   f'  <div class="info dim">Zuletzt: {e(i["letzte"])}</div>\n'
                   f'  <div class="knoepfe"><a class="knopf" href="{bid}.html">Status</a>' +
                   (f'<a class="knopf" href="{bid}_baum.html">Baum</a>' if k.get('auslosung') else '') +
                   (f'<a class="knopf" href="analyse_{bid}.html" title="letzte Claude-Analyse, Stand {analysen[bid]}">Analyse <small>{analysen[bid]}</small></a>' if bid in analysen else
                    f'<a class="knopf aus" href="{ANALYSE_URL}" title="noch keine Analyse: auf GitHub erstellen">Analyse</a>') +
                   f'<a class="knopf" href="archiv.html#{bid}">Archiv</a></div>\n</div>\n')

    # ---------- Daten für das Skript im Browser
    js = {'bewerbe': {}, 'termine': [], 'lauf': LAUF_TAGE, 'rot': ROT_TAGE,
          # nur Ampelfarben und Uhrzeit, keine Details (die bleiben privat in Nextcloud)
          'geraet': {'zeit': geraet.get('zeit'), 'bereiche': {k: v for k, v in geraet.get('bereiche', {}).items()
                                                               if v in ('gruen', 'gelb', 'rot')}} if geraet else None,
          # XTTV-API: letzter gelungener Abruf und Beginn eines Ausfalls (xttv_status.py)
          'xttv': {'erfolg': xttv.get('letzterErfolg'), 'seit': xttv.get('ausfallSeit'), 'rot': ROT_STUNDEN} if xttv else None}
    for bid in ids:
        k, d = bewerbe[bid], alle_daten[bid]
        fehler, _ = pruefungen[bid]
        js['bewerbe'][bid] = {'label': k['label'], 'farbe': farben[bid][0], 'stand': d.get('stand', '')[:10],
                              'fehler': len(fehler)}
        js['termine'] += termine(d, k)
    js['termine'].sort(key=lambda t: (t['d'], t['z'], t['b']))
    daten_js = json.dumps(js, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

    return SEITE.replace('__SAISON__', e(k_saison['saison'])).replace('__TEIL_A__', teil_a) \
        .replace('__KARTEN__', karten).replace('__DATEN__', daten_js)


SEITE = '''<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>TT-Ana Steuerseite</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--text:#c9d1d9;--hell:#e6edf3;--dim:#6e7681;--gruen:#3fb950;--gelb:#d29922;--rot:#f85149;--grau:#484f58}
*{box-sizing:border-box} body{font-family:'Segoe UI',Arial,sans-serif;background:var(--bg);color:var(--text);font-size:14px;margin:0;padding:16px}
main{max-width:980px;margin:0 auto} h1{font-size:20px;color:var(--hell);margin:0 0 2px} .unter{font-size:12px;color:var(--dim);margin:0 0 16px}
h2{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#8b949e;border-bottom:1px solid var(--line);padding-bottom:6px;margin:24px 0 12px}
h3{font-size:14px;color:var(--hell);margin:14px 0 6px} h3 small{font-weight:normal;font-size:11px;color:var(--dim);margin-left:6px}
table{width:100%;border-collapse:collapse} th{font-size:11px;color:var(--dim);text-align:left;border-bottom:1px solid var(--line);padding:4px 6px;font-weight:600}
td{padding:6px;border-bottom:1px solid #1f2937;vertical-align:middle} .c{text-align:center}
.pill{display:inline-block;white-space:nowrap;border:1px solid var(--f);color:var(--f);border-radius:4px;padding:1px 7px;font-size:12px;font-weight:600}
.pill.voll{background:var(--f);color:#fff;font-size:14px;padding:2px 10px}
.amp{display:inline-block;width:14px;height:14px;border-radius:50%;vertical-align:middle;background:var(--grau)}
.amp.gruen{background:var(--gruen)} .amp.gelb{background:var(--gelb)} .amp.rot{background:var(--rot)}
.gesamt{display:flex;gap:12px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px}
.gesamt .amp{width:22px;height:22px;flex:none} .gesamt b{color:var(--hell)} #meldungen{margin:8px 0 0;padding-left:18px;font-size:13px}
#meldungen li{margin:3px 0} .zeile{display:flex;gap:10px;align-items:center;font-size:13px;padding:6px 2px;color:var(--dim)}
.karten{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}
.karte{background:var(--card);border:1px solid var(--line);border-top:3px solid var(--f);border-radius:8px;padding:12px}
.kopf{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px} .info{font-size:13px} .dim{color:var(--dim);font-size:12px;margin-top:2px}
.knoepfe{display:flex;gap:8px;margin-top:10px} .knopf{flex:1;text-align:center;border:1px solid var(--f);color:var(--fh);border-radius:6px;padding:8px 0;text-decoration:none;font-size:13px;font-weight:600} .knopf small{font-weight:400;opacity:.75}
a.breit{display:block;text-align:center;margin-top:12px;border:1px solid var(--line);border-radius:6px;padding:10px 0;color:var(--hell);text-decoration:none;font-size:14px;font-weight:600} a.breit:hover{border-color:var(--hell)}
a.knopf:hover{background:var(--f);color:#fff} .knopf.aus{border-color:var(--line);color:var(--grau);cursor:default}
.termin .tag{white-space:nowrap} .termin .ca{color:var(--dim);font-size:11px} .leer{color:var(--dim);font-size:13px}
.mini{display:inline-flex;align-items:center;gap:4px;margin-right:8px;white-space:nowrap;color:var(--text)} .mini .amp{width:10px;height:10px}
.dim2{color:var(--dim)} #geraet{align-items:flex-start} #geraet #amp-geraet{margin-top:3px;flex:none} #geraet-text{flex:1;line-height:1.7}
.fuss{font-size:11px;color:var(--dim);margin-top:24px}
@media (max-width:520px){body{padding:12px} .weg{display:none}}
</style></head>
<body><main>
<h1>TT-Ana</h1>
<p class="unter">Saison __SAISON__ · Steuerseite · <a href="uebersicht.html" style="color:inherit">Übersicht</a> · <a href="spieler.html" style="color:inherit">Spieler</a> · <a href="verlauf.html" style="color:inherit">Verlauf</a> · <a href="archiv.html" style="color:inherit">Archiv aller Saisonen</a> · <a href="regeln.html" style="color:inherit">Regeln</a> · <a href="konfiguration.html" style="color:inherit">Konfiguration</a></p>

<h2>A · Status</h2>
<div class="gesamt"><span class="amp grau" id="amp-gesamt"></span><div><b id="gesamt-text">Status wird geprüft …</b>
<ul id="meldungen"></ul></div></div>
<div class="zeile" id="geraet"><span class="amp grau" id="amp-geraet"></span><span id="geraet-text">Mac mini: noch kein Statusbericht.</span></div>
<div class="zeile"><span class="amp grau" id="amp-xttv"></span><span id="xttv-text">XTTV: noch keine Meldung.</span></div>

<h2>A · Mannschaften dieser Saison</h2>
__TEIL_A__
<h2>B · Mannschaften</h2>
<div class="karten">
__KARTEN__</div>
<a class="breit" href="verlauf.html">Verlauf aller Mannschaften</a>

<h2>B · Nächste Termine</h2>
<p class="leer" style="margin:-4px 0 8px">Meisterschaft und Cup, die nächsten 10 Spiele.</p>
<table><thead><tr><th>Datum</th><th>Team</th><th class="c">H/A</th><th>Gegner</th></tr></thead><tbody id="termine"></tbody></table>

<p class="fuss">Mac mini: gelb, wenn er sich seit mehr als 18 Stunden nicht gemeldet hat, rot nach 36 Stunden. XTTV: gelb, wenn die Schnittstelle beim letzten Abruf nicht erreichbar war, rot nach mehr als 24 Stunden. Ampel: grün = alles aktuell · gelb = ein Ergebnis fehlt seit mehr als 2 Tagen · rot = seit mehr als 7 Tagen oder die Daten sind fehlerhaft.</p>
</main>
<script>
const D=__DATEN__;
const WT=['So.','Mo.','Di.','Mi.','Do.','Fr.','Sa.'];
const heute=new Date();heute.setHours(0,0,0,0);
const tage=iso=>Math.round((heute-new Date(iso+'T00:00:00'))/864e5);
const dm=iso=>{const t=new Date(iso+'T00:00:00');return WT[t.getDay()]+' '+iso.slice(8,10)+'.'+iso.slice(5,7)+'.';};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
const RANG={grau:0,gruen:1,gelb:2,rot:3};
let gesamt='gruen';const meld=[];
for(const [bid,b] of Object.entries(D.bewerbe)){
  let st='gruen';
  if(b.fehler>0){st='rot';meld.push(b.label+': Die Daten sind fehlerhaft und werden geprüft.');}
  const offen=D.termine.filter(t=>t.b===bid&&!t.ca&&tage(t.d)>D.lauf);
  for(const t of offen){const n=tage(t.d);
    if(n>D.rot)st='rot';else if(RANG[st]<2)st='gelb';
    meld.push(b.label+': Ergebnis gegen '+t.g+' vom '+dm(t.d)+' fehlt seit '+n+' Tagen.');}
  document.querySelectorAll('#amp-'+bid+' .amp, #amp2-'+bid).forEach(el=>el.className='amp '+st);
  if(RANG[st]>RANG[gesamt])gesamt=st;
}
const NAMEN={hardware:'Hardware',internet:'Internet',nextcloud:'Nextcloud',backup:'Backup',abgleich:'Datenabgleich'};
if(D.geraet&&D.geraet.zeit){
  const std=Math.round((Date.now()-new Date(D.geraet.zeit))/36e5);
  let st='gruen';for(const v of Object.values(D.geraet.bereiche))if(RANG[v]>RANG[st])st=v;
  const probl=Object.entries(D.geraet.bereiche).filter(([k,v])=>v!=='gruen').map(([k])=>NAMEN[k]||k);
  if(probl.length)meld.push('Mac mini: '+probl.join(', ')+' prüfen (Details in Nextcloud).');
  if(std>36){st='rot';meld.push('Mac mini meldet sich seit '+std+' Stunden nicht.');}
  else if(std>18){if(RANG[st]<2)st='gelb';meld.push('Mac mini meldet sich seit '+std+' Stunden nicht.');}
  document.getElementById('amp-geraet').className='amp '+st;
  document.getElementById('geraet-text').innerHTML='Mac mini · '+Object.entries(D.geraet.bereiche).map(([k,v])=>
    '<span class="mini"><span class="amp '+v+'"></span>'+esc(NAMEN[k]||k)+'</span>').join(' ')+
    ' <span class="dim2">· Meldung vor '+(std<1?'weniger als 1':std)+' Std.</span>';
  if(RANG[st]>RANG[gesamt])gesamt=st;
}
if(D.xttv){
  const zeit=iso=>{if(!iso)return 'unbekannt';const t=new Date(iso),z=n=>String(n).padStart(2,'0');
    return WT[t.getDay()]+' '+z(t.getDate())+'.'+z(t.getMonth()+1)+'., '+z(t.getHours())+':'+z(t.getMinutes())+' Uhr';};
  let st='gruen',text='XTTV · letzter Abruf '+zeit(D.xttv.erfolg);
  if(D.xttv.seit){
    st=(Date.now()-new Date(D.xttv.seit))/36e5>D.xttv.rot?'rot':'gelb';
    text='XTTV nicht erreichbar, letzter Stand von '+zeit(D.xttv.erfolg);meld.push(text+'.');
  }
  document.getElementById('amp-xttv').className='amp '+st;
  document.getElementById('xttv-text').textContent=text;
  if(RANG[st]>RANG[gesamt])gesamt=st;
}
document.getElementById('amp-gesamt').className='amp '+gesamt;
document.getElementById('gesamt-text').textContent={gruen:'Alles aktuell.',gelb:'Fast alles aktuell, siehe unten.',rot:'Es gibt ein Problem, siehe unten.'}[gesamt];
document.getElementById('meldungen').innerHTML=meld.map(m=>'<li>'+esc(m)+'</li>').join('');
const kommend=D.termine.filter(t=>tage(t.d)<=0).slice(0,10);
document.getElementById('termine').innerHTML=kommend.length?kommend.map(t=>{const b=D.bewerbe[t.b];
  return '<tr class="termin"><td class="tag">'+dm(t.d)+(t.z&&!t.ca?' '+esc(t.z):'')+(t.ca?' <span class="ca">(ca.)</span>':'')+(t.v?' <span class="ca">(verschoben)</span>':'')+
  '</td><td><span class="pill" style="--f:'+b.farbe+'">'+esc(b.label)+'</span></td><td class="c">'+t.ha+'</td><td>'+esc(t.g)+'</td></tr>';}).join('')
  :'<tr><td colspan="4" class="leer">Keine Termine bis Saisonende.</td></tr>';
</script>
</body></html>
'''
