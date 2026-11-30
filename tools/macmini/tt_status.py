#!/usr/bin/env python3
"""TT-Ana · Statusbericht Mac mini · v0.01 (30.11.2026)

GERÄT: Mac mini, als Benutzer hubert, OHNE sudo, nur Python-Standardbibliothek.
Prüft Hardware, Internet, Nextcloud, Backup und Datenabgleich und gibt je Bereich eine Ampel.

Öffentlich (über das Repo doeb-termine nach TT-Ana): NUR Ampelfarben und Uhrzeit, keine Details.
Privat: der ausführliche Bericht geht nach Nextcloud (Ordner TT-Ana/status_macmini.txt) und nach ~/tt_status.txt.

Testmodus (Standard): zeigt den Bericht nur an, schreibt und pusht nichts.
Scharf:               --ausfuehren
Cron (alle 30 Minuten, zeitversetzt zum Export):
  5,35 * * * * source /home/hubert/.tt-sync-env && /usr/bin/python3 /home/hubert/tt_status.py --ausfuehren > /home/hubert/tt_status.cron.log 2>&1
Gepusht wird nur, wenn sich eine Ampel ändert oder der letzte Push älter als 3 Stunden ist (Lebenszeichen).
"""
import argparse, base64, datetime as dt, glob, json, os, shutil, subprocess, sys, time, urllib.error, urllib.request

HOME = os.path.expanduser('~')
REPO = os.path.expanduser(os.environ.get('DOEB_TERMINE_REPO') or '~/doeb-termine')
ZIEL = os.path.join(REPO, 'status', 'macmini.json')
NC_BASE_URL = os.environ.get('NC_BASE_URL', 'http://192.168.168.29')
NC_USER = os.environ.get('NC_USER', 'hubert')
NC_APP_PASSWORD = os.environ.get('NC_APP_PASSWORD')       # kommt aus ~/.tt-sync-env, wird nie ausgegeben
BACKUP = '/mnt/backup/nextcloud'
LOGS = ['tt_xttv_import.cron.log', 'tt_termine_export.cron.log', 'tt_einzelspiele_import.cron.log']
LEBENSZEICHEN_H = 3
RANG = {'gruen': 0, 'gelb': 1, 'rot': 2}


def jetzt():
    return dt.datetime.now(dt.timezone.utc)


def schlechter(a, b):
    return a if RANG[a] >= RANG[b] else b


def platz(pfad):
    u = shutil.disk_usage(pfad)
    return round(100 * u.used / u.total)


def hardware():
    farbe, d = 'gruen', []
    for pfad, name in (('/', 'System'), ('/mnt/backup', 'Backup-SSD')):
        if not os.path.ismount(pfad) and pfad != '/':
            farbe = 'rot'; d.append(f'{name}: nicht eingehängt'); continue
        p = platz(pfad)
        f = 'gruen' if p < 85 else 'gelb' if p < 95 else 'rot'
        farbe = schlechter(farbe, f); d.append(f'{name}: {p} % belegt')
    with open('/proc/loadavg') as fh:
        last = float(fh.read().split()[1])        # 5-Minuten-Mittel
    kerne = os.cpu_count() or 1
    if last > 2 * kerne:
        farbe = schlechter(farbe, 'gelb')
    d.append(f'Last (5 min): {last:.2f} bei {kerne} Kernen')
    mem = {}
    with open('/proc/meminfo') as fh:
        for z in fh:
            k, v = z.split(':', 1); mem[k] = int(v.split()[0])
    frei = round(100 * mem.get('MemAvailable', 0) / max(mem.get('MemTotal', 1), 1))
    if frei < 10:
        farbe = schlechter(farbe, 'gelb')
    d.append(f'Arbeitsspeicher frei: {frei} %')
    with open('/proc/uptime') as fh:
        d.append(f'Läuft seit: {float(fh.read().split()[0]) / 86400:.1f} Tagen')
    return farbe, d


def url_ok(url, timeout=15):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method='GET'), timeout=timeout) as r:
            return r.status, r.read(2000)
    except Exception as ex:                       # Fehlertext bleibt privat
        return None, str(ex)[:200].encode()


def internet():
    st, _ = url_ok('https://github.com')
    st2, _ = url_ok('https://oettv.xttv.at')
    if st and st2:
        return 'gruen', ['github.com und oettv.xttv.at erreichbar']
    if st or st2:
        return 'gelb', [f'github.com: {"ok" if st else "nicht erreichbar"}', f'oettv.xttv.at: {"ok" if st2 else "nicht erreichbar"}']
    return 'rot', ['weder github.com noch oettv.xttv.at erreichbar']


def nextcloud():
    st, body = url_ok(NC_BASE_URL.rstrip('/') + '/status.php')
    if not st:
        return 'rot', ['status.php nicht erreichbar: ' + body.decode(errors='replace')]
    try:
        s = json.loads(body)
    except ValueError:
        return 'gelb', ['status.php liefert keine gültige Antwort']
    if not s.get('installed') or s.get('maintenance'):
        return 'gelb', [f'Wartungsmodus: {s.get("maintenance")}']
    return 'gruen', [f'Nextcloud {s.get("versionstring", "?")} läuft']


def backup():
    ordner = [p for p in glob.glob(os.path.join(BACKUP, '*')) if os.path.isdir(p)]
    if not ordner:
        return 'rot', ['kein Backup gefunden']
    neu = max(ordner, key=os.path.getmtime)
    std = (time.time() - os.path.getmtime(neu)) / 3600
    farbe = 'gruen' if std < 30 else 'gelb' if std < 54 else 'rot'
    return farbe, [f'letztes Backup: {os.path.basename(neu)}, vor {std:.0f} Stunden', f'{len(ordner)} Sicherungen vorhanden']


def abgleich():
    farbe, d = 'gruen', []
    for name in LOGS:
        p = os.path.join(HOME, name)
        if not os.path.exists(p):
            farbe = schlechter(farbe, 'gelb'); d.append(f'{name}: fehlt'); continue
        std = (time.time() - os.path.getmtime(p)) / 3600
        with open(p, encoding='utf-8', errors='replace') as fh:
            text = fh.read()[-4000:]
        fehler = 'Traceback' in text or 'Fehler' in text or 'FEHLER' in text
        f = 'rot' if std > 6 else 'gelb' if std > 2 or fehler else 'gruen'
        farbe = schlechter(farbe, f)
        d.append(f'{name}: vor {std:.1f} Stunden{", meldet einen Fehler" if fehler else ""}')
    return farbe, d


def nach_nextcloud(text):
    if not NC_APP_PASSWORD:
        return 'kein NC_APP_PASSWORD gesetzt, nur lokal gespeichert'
    basis = f'{NC_BASE_URL.rstrip("/")}/remote.php/dav/files/{NC_USER}/TT-Ana'
    auth = 'Basic ' + base64.b64encode(f'{NC_USER}:{NC_APP_PASSWORD}'.encode()).decode()
    try:
        try:
            urllib.request.urlopen(urllib.request.Request(basis, method='MKCOL', headers={'Authorization': auth}), timeout=20)
        except urllib.error.HTTPError as ex:
            if ex.code != 405:                    # 405 = Ordner gibt es schon
                raise
        req = urllib.request.Request(basis + '/status_macmini.txt', data=text.encode(), method='PUT',
                                     headers={'Authorization': auth, 'Content-Type': 'text/plain; charset=utf-8'})
        urllib.request.urlopen(req, timeout=20)
        return 'nach Nextcloud geschrieben'
    except Exception as ex:
        return f'Nextcloud-Upload fehlgeschlagen ({type(ex).__name__})'


def git(*args):
    r = subprocess.run(['git', '-C', REPO, *args], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(f'git {args[0]}: {(r.stderr or r.stdout).strip()[:200]}')
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ausfuehren', action='store_true')
    a = ap.parse_args()
    t = jetzt()
    bereiche = {}
    bericht = [f'TT-Ana Statusbericht Mac mini · {t.astimezone().strftime("%d.%m.%Y %H:%M")}', '']
    for key, titel, fn in (('hardware', 'Hardware', hardware), ('internet', 'Internet', internet),
                           ('nextcloud', 'Nextcloud', nextcloud), ('backup', 'Backup', backup), ('abgleich', 'Datenabgleich', abgleich)):
        try:
            farbe, details = fn()
        except Exception as ex:
            farbe, details = 'rot', [f'Prüfung abgebrochen: {type(ex).__name__}: {str(ex)[:200]}']
        bereiche[key] = farbe
        bericht.append(f'{titel}: {farbe.upper()}')
        bericht += [f'  - {x}' for x in details]
    text = '\n'.join(bericht) + '\n'
    print(text)
    oeffentlich = {'format': 'tt-ana-status/1', 'geraet': 'macmini', 'zeit': t.strftime('%Y-%m-%dT%H:%M:%SZ'), 'bereiche': bereiche}
    if not a.ausfuehren:
        print('TESTMODUS: nichts geschrieben. Öffentlich würde nur das hier erscheinen:')
        print(json.dumps(oeffentlich, ensure_ascii=False))
        return
    with open(os.path.join(HOME, 'tt_status.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text)
    print(nach_nextcloud(text))
    # öffentlich: nur bei geänderter Ampel oder als Lebenszeichen
    try:
        git('pull', '--quiet', '--rebase')
        alt = {}
        if os.path.exists(ZIEL):
            with open(ZIEL, encoding='utf-8') as fh:
                alt = json.load(fh)
        alt_zeit = dt.datetime.strptime(alt.get('zeit', '2000-01-01T00:00:00Z'), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
        if alt.get('bereiche') == bereiche and (t - alt_zeit).total_seconds() < LEBENSZEICHEN_H * 3600:
            print('Ampel unverändert, Lebenszeichen noch frisch: kein Push.')
            return
        os.makedirs(os.path.dirname(ZIEL), exist_ok=True)
        with open(ZIEL, 'w', encoding='utf-8') as fh:
            json.dump(oeffentlich, fh, ensure_ascii=False, indent=1); fh.write('\n')
        git('add', 'status/macmini.json')
        git('-c', 'user.name=Mac Mini (tt-status)', '-c', 'user.email=16349465+hubertmicheluzzi@users.noreply.github.com',
            'commit', '--quiet', '-m', f'Status Mac mini {t.strftime("%d.%m.%Y %H:%M")} UTC')
        git('push', '--quiet')
        print('Status gepusht.')
    except Exception as ex:
        print(f'Push fehlgeschlagen: {ex}')
        sys.exit(1)


if __name__ == '__main__':
    main()
