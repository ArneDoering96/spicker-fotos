"""Baut aus den Rohfotos Pakete je Thema und das Verzeichnis pakete.json. Läuft auch mit einem Zwischenstand."""
import glob, hashlib, json, os, re, subprocess, sys, zipfile

ziel = sys.argv[1]
STUECK = 100  # Fotos je Paket, leichte Karten zuerst (Reihenfolge aus themen.json)


def gh(*a, pruefen=True):
    return subprocess.run(["gh", *a], check=pruefen)


os.makedirs("roh", exist_ok=True)
os.makedirs("aus", exist_ok=True)
gh("release", "download", "roh", "-p", "teil-*.zip", "-D", "roh", "--clobber")
wo = {}
for p in sorted(glob.glob("roh/*.zip")):
    z = zipfile.ZipFile(p)
    wo.update({n: z for n in z.namelist() if re.fullmatch("[0-9a-f]{10}", n)})
liste = {}
for thema, ids in json.load(open("themen.json")).items():
    da = [f for f in ids if f in wo]
    if not da:
        continue
    liste[thema] = []
    for n in range(0, len(da), STUECK):
        teil = da[n:n + STUECK]
        datei = f"{thema}-{n // STUECK + 1:02}.zip"
        with zipfile.ZipFile("aus/" + datei, "w", zipfile.ZIP_STORED) as z:
            for f in teil:
                z.writestr(zipfile.ZipInfo(f), wo[f].read(f))
        d = open("aus/" + datei, "rb").read()
        liste[thema].append({"datei": datei, "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest(), "fotos": teil})
    print(thema, len(da), "von", len(ids), len(liste[thema]), "Pakete", round(sum(s["bytes"] for s in liste[thema]) / 1e6, 1), "MB")
json.dump({"version": 1, "pakete": liste}, open("aus/pakete.json", "w"), ensure_ascii=False)
if gh("release", "view", ziel, pruefen=False).returncode:
    gh("release", "create", ziel, "--title", "Fotopakete", "--notes", "Ein Paket je Thema. Urheber und Lizenzen stehen in fotos.json.")
gh("release", "upload", ziel, *sorted(glob.glob("aus/*.zip")), "fotos.json", "--clobber")
gh("release", "upload", ziel, "aus/pakete.json", "--clobber")
