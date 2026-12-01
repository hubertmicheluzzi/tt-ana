#!/usr/bin/env python3
"""TT-Ana Konfigurationsseite (seiten/konfiguration.html), v0.01.

Blöcke je Mannschaft mit +, am Ende "Bestätigen": öffnet auf GitHub ein vorausgefülltes Issue.
Die Action "Konfiguration anlegen" prüft es und legt die Saison an (tools/konfig_anlegen.py).
Die Seite selbst schreibt nichts. Wird von gen_live.py aufgerufen.
"""
import json

REPO = 'hubertmicheluzzi/tt-ana'
BEREICH = {('wttv', 'meisterschaft'): 'wttv', ('wttv', 'cup'): 'cup', ('voeb', 'meisterschaft'): 'voeb', ('oettv', 'meisterschaft'): 'oettv', ('wttv', 'nachwuchs'): 'nachwuchs'}
URL = {'voeb': 'https://voeb.xttv.at/ed/index.php', 'andere': 'https://oettv.xttv.at/ed/index.php'}


def bauen(bewerbe, k_saison):
    jetzt = [{'name': k['label'], 'bereich': BEREICH.get((k['verband'], k['typ']), 'wttv'), 'liga': k['liga'],
              'verein': k.get('verein', ''), 'kuerzel': k['fokus'],
              'links': (f'{URL["voeb" if k["verband"] == "voeb" else "andere"]}?lid={k["leagueId"]}  '
                        f'{URL["voeb" if k["verband"] == "voeb" else "andere"]}?tid={k["teamId"]}&do=mdaten') if k.get('leagueId') else '',
              'einzel': (k.get('grenzen') or {}).get('einzel'), 'summe3': (k.get('grenzen') or {}).get('summe3'),
              'datenweg': k.get('datenweg', 'auto')} for k in bewerbe.values()]
    j = int(k_saison['saison'][:4])
    jahre = [f'{x}/{str(x + 1)[2:]}' for x in (j + 1, j, j + 2)]
    daten = json.dumps({'jetzt': jetzt, 'saison': k_saison['saison'], 'jahre': jahre, 'repo': REPO}, ensure_ascii=False)
    return SEITE.replace('__DATEN__', daten.replace('</', '<\\/'))


SEITE = r'''<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>TT-Ana Konfiguration</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--text:#c9d1d9;--hell:#e6edf3;--dim:#6e7681;--blau:#1f6feb;--gruen:#238636;--rot:#f85149;--gelb:#e3b341}
*{box-sizing:border-box} body{font-family:'Segoe UI',Arial,sans-serif;background:var(--bg);color:var(--text);font-size:14px;margin:0;padding:16px}
main{max-width:900px;margin:0 auto} h1{font-size:20px;color:var(--hell);margin:0 0 2px} .unter{font-size:12px;color:var(--dim);margin:0 0 14px} .unter a{color:inherit}
.kopf{display:flex;flex-wrap:wrap;gap:10px;align-items:end;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin-bottom:12px}
label{display:flex;flex-direction:column;gap:3px;font-size:11px;color:var(--dim);letter-spacing:.03em}
input,select,textarea{font:inherit;font-size:14px;background:#0d1117;color:var(--hell);border:1px solid var(--line);border-radius:6px;padding:7px 8px;width:100%}
textarea{min-height:54px;resize:vertical;font-size:12px}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--blau)}
.block{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--f,#30363d);border-radius:8px;padding:12px 14px;margin:10px 0}
.bkopf{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px} .bkopf b{color:var(--hell);font-size:15px}
.raster{display:grid;grid-template-columns:repeat(4,1fr);gap:10px} .breit2{grid-column:span 2} .breit4{grid-column:span 4}
.info{font-size:12px;color:var(--dim);margin-top:2px} .ok{color:#3fb950} .warn{color:var(--gelb)}
.knopf{font:inherit;font-size:14px;font-weight:600;border-radius:6px;padding:9px 14px;border:1px solid var(--line);background:#21262d;color:var(--hell);cursor:pointer}
.knopf:hover{border-color:var(--hell)} .gruen{background:var(--gruen);border-color:var(--gruen)} .klein{padding:4px 10px;font-size:12px;font-weight:normal}
.leiste{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}
.meld{font-size:13px;margin:8px 0;padding:8px 10px;border-radius:6px;background:#1c2128;border-left:3px solid var(--line)} .meld.f{border-color:var(--rot)} .meld.h{border-color:var(--gelb)} .meld.g{border-color:#3fb950}
.check{flex-direction:row;align-items:center;gap:6px;font-size:12px;color:var(--text)} .check input{width:auto}
details{font-size:13px;color:var(--dim);margin-top:16px} pre{white-space:pre-wrap;font-size:11px;background:#0d1117;border:1px solid var(--line);padding:8px;border-radius:6px}
@media (max-width:640px){.raster{grid-template-columns:1fr 1fr}.breit4{grid-column:span 2}}
</style></head>
<body><main>
<h1>TT-Ana · Konfiguration</h1>
<p class="unter">Mannschaften für ein TT-Jahr festlegen · <a href="index.html">zur Steuerseite</a> · <a href="regeln.html#staerke">Spielstärke-Grenzen</a></p>

<div class="kopf">
 <label style="width:140px">TT-JAHR<select id="jahr"></select></label>
 <button class="knopf klein" id="vorlage" type="button">Mannschaften der laufenden Saison übernehmen</button>
 <span class="info" id="zahl"></span>
</div>

<div id="bloecke"></div>
<div class="leiste">
 <button class="knopf" id="plus" type="button">+ Mannschaft</button>
 <button class="knopf gruen" id="ok" type="button">Bestätigen</button>
</div>
<div id="meldungen"></div>

<details><summary>So funktioniert „Bestätigen“</summary>
<p>Die Seite prüft die Eingaben und öffnet dann GitHub mit einem fertig ausgefüllten Eintrag („Issue“). Dort angemeldet auf „Create“ klicken. Die Action „Konfiguration anlegen“ prüft alles noch einmal (auch gegen XTTV), legt die Saison an und schreibt das Ergebnis als Kommentar dazu. Eine laufende Saison wird nie überschrieben: neue Mannschaften werden ergänzt, Änderungen an bestehenden gibt es nur als Probelauf.</p>
<p>Liga- und Mannschafts-Nr.: die Adresse der Tabellenseite (enthält <code>lid=</code>) und/oder der Mannschaftsseite (<code>tid=</code>) aus XTTV einfügen. Gibt es noch keine Auslosung, das Feld leer lassen und später nachtragen.</p>
<pre id="vorschau"></pre></details>
</main>
<script>
const D=__DATEN__;
const BEREICHE={wttv:'WTTV-Meisterschaft',nachwuchs:'WTTV-Nachwuchs',cup:'WTTV-Cup',voeb:'VÖB',oettv:'ÖTTV-Bundesliga'};
const WERT={wttv:'RC',nachwuchs:'',cup:'RC',voeb:'CRS',oettv:''};
const FARBE={wttv:'#1976d2',nachwuchs:'#43a047',cup:'#8e24aa',voeb:'#f57c00',oettv:'#00897b'};
const KLASSEN={
 wttv:[['1. Landesliga',2150],['2. Landesliga',2000],['1. Klasse',1850],['2. Klasse',1750],['3. Klasse',1650],['4. Klasse',1550],
  ['Gruppe I',1450],['Gruppe II',1350],['Gruppe III',1250],['Gruppe IV',1200],['Gruppe V',1150],['Gruppe VI',1100],['Gruppe VII',1000],['Gruppe VIII',950],['Gruppe IX',900],['Gruppe X',800]],
 voeb:[['Liga',null,null],['1. Klasse A',16500,45500],['1. Klasse B',16500,45500],['2. Klasse',15000,40000],['3. Klasse',13500,35000],['4. Klasse',11000,30000],['5. Klasse',9500,26000]],
 cup:[['WTTV-Cup, Bewerb Offen',null],['WTTV-Cup, Bewerb A',1800],['WTTV-Cup, Bewerb B',1500],['WTTV-Cup, Bewerb C',1300],['WTTV-Cup, Bewerb D',1100],['WTTV-Cup, Bewerb E',900],['WTTV-Cup, Senioren-B',1200]],
 nachwuchs:[['Nachwuchsliga'],['U19'],['U17'],['U15'],['U13'],['U11']],
 oettv:[['2. Herren-Bundesliga'],['1. Herren-Bundesliga']]};
const $=s=>document.querySelector(s), esc=t=>String(t??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let bloecke=[];

function klasse(bereich,liga){            // "3. Klasse B" -> "3. Klasse", "Gruppe VIb" -> "Gruppe VI"
  const l=(liga||'').trim(), liste=KLASSEN[bereich]||[];
  return liste.find(k=>k[0]===l)||liste.find(k=>l.replace(/\s+[A-Z]$/,'').replace(/^(Gruppe [IVX]+)[a-z]$/,'$1')===k[0]);
}
function nummern(t){const l=/[?&]lid=(\d+)/.exec(t||''), m=/[?&]tid=(\d+)/.exec(t||''); return [l&&l[1], m&&m[1]];}

function neu(w){bloecke.push(Object.assign({name:'',bereich:'',liga:'',verein:'Union Döbling',kuerzel:'',links:'',einzel:'',summe3:'',erste:false,datenweg:'auto'},w||{})); zeichnen();}

function zeichnen(){
  $('#bloecke').innerHTML=bloecke.map((b,i)=>{
    const [lid,tid]=nummern(b.links), w=WERT[b.bereich]||'', ligen=(KLASSEN[b.bereich]||[]).map(k=>`<option value="${esc(k[0])}">`).join('');
    return `<div class="block" style="--f:${FARBE[b.bereich]||'#30363d'}" data-i="${i}">
    <div class="bkopf"><b>${esc(b.name)||'Mannschaft '+(i+1)}</b><button class="knopf klein" data-weg="${i}" type="button">entfernen</button></div>
    <div class="raster">
     <label>MANNSCHAFTS-NAME<input data-f="name" value="${esc(b.name)}" placeholder="z. B. V1"></label>
     <label>BEREICH<select data-f="bereich"><option value="">bitte wählen</option>${Object.entries(BEREICHE).map(([k,v])=>`<option value="${k}"${b.bereich===k?' selected':''}>${v}</option>`).join('')}</select></label>
     <label class="breit2">LIGA / KLASSE<input data-f="liga" list="l${i}" value="${esc(b.liga)}" placeholder="z. B. 1. Klasse B"><datalist id="l${i}">${ligen}</datalist></label>
     <label class="breit2">VEREIN<input data-f="verein" value="${esc(b.verein)}"></label>
     <label class="breit2">KÜRZEL IN XTTV<input data-f="kuerzel" value="${esc(b.kuerzel)}" placeholder="z. B. DOEB3 oder DÖB 1"></label>
     <label class="breit4">XTTV-LINK(S): TABELLE (lid=) UND/ODER MANNSCHAFT (tid=)<textarea data-f="links" placeholder="Adresse aus XTTV einfügen, leer lassen wenn noch keine Auslosung">${esc(b.links)}</textarea>
      <span class="info">${lid||tid?`<span class="ok">Liga-Nr. ${lid||'–'} · Mannschafts-Nr. ${tid||'(wird über XTTV ergänzt)'}</span>`:'<span class="warn">noch keine Nummern: wartet auf Auslosung</span>'}</span></label>
     ${w?`<label>JE SPIELER (${w})<input data-f="einzel" type="number" value="${esc(b.einzel)}" placeholder="keine"></label>`:''}
     ${b.bereich==='voeb'?`<label>SUMME DER 3 (CRS)<input data-f="summe3" type="number" value="${esc(b.summe3)}" placeholder="keine"></label>`:''}
     ${w&&b.bereich!=='cup'?`<label class="check breit2"><input data-f="erste" type="checkbox"${b.erste?' checked':''}> 1. Mannschaft des Vereins (keine Grenze je Spieler)</label>`:''}
     <label>DATEN ÜBER<select data-f="datenweg"><option value="auto">automatisch</option><option value="action"${b.datenweg==='action'?' selected':''}>GitHub (XTTV)</option><option value="macmini"${b.datenweg==='macmini'?' selected':''}>Mac mini</option></select></label>
    </div></div>`;}).join('');
  const n=bloecke.length;
  $('#zahl').textContent=`${n} von höchstens 15 Mannschaften`+(n<6?' · geplant sind mindestens 6':'');
  $('#plus').disabled=n>=15;
  vorschau();
}

function grenzenVorschlag(b){                 // Grenze aus der Klasse, wenn noch nichts eingetragen
  const k=klasse(b.bereich,b.liga); if(!k)return;
  if(b.einzel===''||b.einzel==null) b.einzel=b.erste?'':(k[1]??'');
  if(b.bereich==='voeb'&&(b.summe3===''||b.summe3==null)) b.summe3=k[2]??'';
}

document.addEventListener('change',ev=>{
  const el=ev.target, blk=el.closest('.block'); if(!blk||!el.dataset.f)return;
  const b=bloecke[+blk.dataset.i], f=el.dataset.f;
  b[f]=el.type==='checkbox'?el.checked:el.value;
  if(f==='bereich'||f==='liga'){ if(f==='bereich'){b.einzel='';b.summe3='';} grenzenVorschlag(b); }
  if(f==='erste'&&b.erste) b.einzel='';
  if(f==='erste'&&!b.erste) grenzenVorschlag(b);
  zeichnen();
});
document.addEventListener('input',ev=>{const el=ev.target,blk=el.closest('.block'); if(blk&&el.dataset.f&&el.type!=='checkbox'){bloecke[+blk.dataset.i][el.dataset.f]=el.value; vorschau();}});
document.addEventListener('click',ev=>{const w=ev.target.dataset.weg; if(w!==undefined){bloecke.splice(+w,1); zeichnen();}});

function ergebnis(){
  return {format:'tt-ana-setup/1', saison:$('#jahr').value, mannschaften:bloecke.map(b=>{
    const [lid,tid]=nummern(b.links), z=v=>v===''||v==null?null:+v;
    return {name:b.name.trim(),bereich:b.bereich,liga:b.liga.trim(),verein:b.verein.trim(),kuerzel:b.kuerzel.trim(),
            leagueId:lid?+lid:null,teamId:tid?+tid:null,einzel:b.erste?null:z(b.einzel),summe3:z(b.summe3),datenweg:b.datenweg};})};
}
function vorschau(){$('#vorschau').textContent=JSON.stringify(ergebnis(),null,1);}

function pruefen(e){
  const f=[],h=[],namen=new Set();
  if(!e.mannschaften.length) f.push('Noch keine Mannschaft eingetragen.');
  if(e.mannschaften.length>15) f.push('Höchstens 15 Mannschaften.');
  if(e.mannschaften.length&&e.mannschaften.length<6) h.push(`Erst ${e.mannschaften.length} Mannschaften, geplant sind mindestens 6.`);
  e.mannschaften.forEach((m,i)=>{const wo=`Block ${i+1}${m.name?' ('+m.name+')':''}`;
    if(!m.name) f.push(wo+': Name fehlt.'); else if(namen.has(m.name)) f.push(wo+': Name doppelt.'); namen.add(m.name);
    if(!m.bereich) f.push(wo+': Bereich fehlt.');
    if(!m.liga) f.push(wo+': Liga fehlt.');
    if(!m.kuerzel) f.push(wo+': Kürzel in XTTV fehlt.');
    if(!m.leagueId) h.push(wo+': noch ohne Liga-Link (wartet auf Auslosung).');});
  return [f,h];
}

$('#ok').onclick=()=>{
  const e=ergebnis(), [f,h]=pruefen(e);
  let html=f.map(t=>`<div class="meld f">${esc(t)}</div>`).join('')+h.map(t=>`<div class="meld h">${esc(t)}</div>`).join('');
  if(f.length){$('#meldungen').innerHTML=html;return;}
  const lauf=e.saison===D.saison;
  const body='Bitte nicht ändern, einfach auf „Create“ klicken.\n\n```json\n'+JSON.stringify(e)+'\n```\n';
  const titel=`TT-Ana Konfiguration ${e.saison}${lauf?' (laufende Saison)':''}`;
  const url=`https://github.com/${D.repo}/issues/new?title=${encodeURIComponent(titel)}&body=${encodeURIComponent(body)}`;
  html+=`<div class="meld g">Alles ausgefüllt.${lauf?' Das ist die laufende Saison: neue Mannschaften werden ergänzt, bestehende bleiben unverändert (sonst nur Probelauf).':''} GitHub öffnet sich, dort auf „Create“ klicken. Das Ergebnis kommt nach etwa einer Minute als Kommentar.</div>`;
  $('#meldungen').innerHTML=html;
  if(url.length<7500) window.open(url,'_blank');
  else { navigator.clipboard&&navigator.clipboard.writeText(body);
    window.open(`https://github.com/${D.repo}/issues/new?title=${encodeURIComponent(titel)}`,'_blank');
    $('#meldungen').innerHTML+='<div class="meld h">Die Daten sind zu lang für die Adresse: sie sind in der Zwischenablage, bitte im GitHub-Feld einfügen.</div>'; }
};
$('#plus').onclick=()=>neu();
$('#vorlage').onclick=()=>{bloecke=D.jetzt.map(m=>Object.assign({},m,{einzel:m.einzel??'',summe3:m.summe3??'',erste:m.bereich!=='cup'&&!!WERT[m.bereich]&&m.einzel==null})); zeichnen();};
$('#jahr').innerHTML=D.jahre.map(j=>`<option>${j}</option>`).join('');
$('#jahr').onchange=vorschau;
neu();
</script>
</body></html>
'''
