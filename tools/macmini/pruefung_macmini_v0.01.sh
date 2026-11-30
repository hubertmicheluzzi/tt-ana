#!/usr/bin/env bash
# TT-Ana · Prüfung Mac mini · v0.01 (30.11.2026)
# GERÄT: Mac mini (hubert@macmini), als Benutzer hubert, OHNE sudo.
# Dieses Skript LIEST NUR. Es ändert, startet oder löscht nichts.
# Aufruf:  bash pruefung_macmini_v0.01.sh > ~/pruefung_v0.01.txt 2>&1
# Danach den Inhalt von ~/pruefung_v0.01.txt in den Chat kopieren.
# Enthält keine Passwörter; ~/.tt-sync-env wird NICHT gelesen.

z() { echo; echo "===== $1 ====="; }
t() { "$@" 2>&1 || echo "(nicht verfügbar: $*)"; }

z "1 System"
t lsb_release -d
t uptime
t df -h

z "2 Python"
t python3 --version
t ~/tt-sync-venv/bin/python --version
~/tt-sync-venv/bin/pip list 2>/dev/null | grep -Ei '^(requests|caldav|icalendar|beautifulsoup4) ' || echo "(pip-Liste nicht verfügbar)"

z "3 Web, Datenbank, Nextcloud"
t /usr/sbin/apache2 -v
t mariadb --version
echo "Nextcloud-Status (öffentliche Statusseite):"
t curl -s --max-time 15 https://next.micheluzzi.mobi/status.php
echo

z "4 Zertifikat"
echo | openssl s_client -servername next.micheluzzi.mobi -connect next.micheluzzi.mobi:443 2>/dev/null | openssl x509 -noout -enddate 2>&1 || echo "(Zertifikat nicht lesbar)"
t systemctl list-timers certbot.timer --no-pager

z "5 Cron (Zeiten in UTC)"
t crontab -l

z "6 Backup"
echo "Backup-Ziel laut Skript:"
grep -nEi 'ziel|dest|backup_dir|/media|/mnt|/Volumes' ~/tt_nextcloud_backup.sh 2>/dev/null || echo "(Skript nicht gefunden oder kein Ziel erkennbar)"
echo "Jüngste Logdateien:"
ls -lt ~/*.log 2>/dev/null | head -n 15 || echo "(keine Logs im Home-Ordner)"

z "7 USV"
t upsc -l

z "Ende"
echo "Fertig. Es wurde nichts verändert."
