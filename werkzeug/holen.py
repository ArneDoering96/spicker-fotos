"""Holt fehlende Fotos nacheinander von Wikimedia Commons: eine Verbindung, 7 Sekunden Abstand, Retry-After gilt immer.
Alle 100 Fotos wandert ein Paket in das Release "roh-sachtexte", damit ein Abbruch nichts kostet."""
import json, os, subprocess, sys, time, urllib.error, urllib.request, zipfile

AGENT = "flashcard-image-fetch/1.0 (non-commercial; slow one-time fetch)"
ABSTAND = 7
ende = time.time() + float(sys.argv[1]) * 60
hoechstens = int(sys.argv[2])


def gh(*a, pruefen=True):
    return subprocess.run(["gh", *a], check=pruefen, capture_output=True, text=True)


if gh("release", "view", "roh-sachtexte", pruefen=False).returncode:
    gh("release", "create", "roh-sachtexte", "--prerelease", "--title", "Rohfotos für Sachtexte", "--notes", "Zwischenstand, nicht für die App.")
gh("release", "download", "roh-sachtexte", "-p", "fertig.txt", "--clobber", pruefen=False)
fertig = open("fertig.txt").read().split() if os.path.exists("fertig.txt") else []
fotos = json.load(open("fotos.json"))["fotos"]
offen = [f for f in fotos if f not in set(fertig)]
print(f"{len(fertig)} fertig, {len(offen)} offen", flush=True)
stapel, bremsen, neu, fehlt = {}, 0, 0, []


def ablegen():
    if not stapel:
        return
    name = f"teil-{int(time.time())}.zip"
    with zipfile.ZipFile(name, "w", zipfile.ZIP_STORED) as z:
        for f, d in stapel.items():
            z.writestr(f, d)
    gh("release", "upload", "roh-sachtexte", name)
    fertig.extend(stapel)
    open("fertig.txt", "w").write("\n".join(fertig))
    gh("release", "upload", "roh-sachtexte", "fertig.txt", "--clobber")
    print(time.strftime("%T"), "abgelegt", len(fertig), "von", len(fotos), flush=True)
    os.remove(name)
    stapel.clear()


for f in offen:
    if neu >= hoechstens or time.time() > ende:
        break
    versuche = 0
    while time.time() < ende:
        warte = ABSTAND
        try:
            r = urllib.request.Request(fotos[f]["adresse"], headers={"User-Agent": AGENT})
            with urllib.request.urlopen(r, timeout=40) as a:
                d = a.read()
            if d[:3] != b"\xff\xd8\xff" and d[:4] != b"\x89PNG":
                fehlt.append(f + " kein Bild")
            else:
                stapel[f] = d
                neu += 1
            time.sleep(warte)
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                bremsen += 1
                w = e.headers.get("Retry-After") or ""
                warte = max(int(w) if w.isdigit() else 60, ABSTAND) + 2
                print(time.strftime("%T"), e.code, "Pause", warte, flush=True)
                if time.time() + warte > ende:
                    ende = 0
                    break
                time.sleep(warte)
                continue
            if e.code == 403:
                print("403: Der Server lehnt ab, Lauf wird beendet.", flush=True)
                ende = 0
                break
            fehlt.append(f"{f} {e.code}")
            time.sleep(warte)
            break
        except OSError as e:
            versuche += 1
            if versuche == 3:
                fehlt.append(f"{f} {e}")
                break
            time.sleep(30)
    if len(stapel) >= 100:
        ablegen()
ablegen()
print(f"Neu: {neu}, Bremsen: {bremsen}, Fehler: {len(fehlt)}", *fehlt[:40], sep="\n")
