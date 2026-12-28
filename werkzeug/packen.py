"""Baut aus den Rohfotos ein Paket je Thema und das Verzeichnis pakete.json. Läuft auch mit einem Zwischenstand."""
import glob, hashlib, json, os, re, subprocess, sys, zipfile

ziel = sys.argv[1]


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
    name = f"aus/{thema}.zip"
    with zipfile.ZipFile(name, "w", zipfile.ZIP_STORED) as z:
        for f in da:
            z.writestr(zipfile.ZipInfo(f), wo[f].read(f))
    d = open(name, "rb").read()
    liste[thema] = {"datei": f"{thema}.zip", "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest(), "fotos": da}
    print(thema, len(da), "von", len(ids), round(len(d) / 1e6, 1), "MB")
json.dump({"version": 1, "pakete": liste}, open("aus/pakete.json", "w"), ensure_ascii=False)
if gh("release", "view", ziel, pruefen=False).returncode:
    gh("release", "create", ziel, "--title", "Fotopakete", "--notes", "Ein Paket je Thema. Urheber und Lizenzen stehen in fotos.json.")
gh("release", "upload", ziel, *sorted(glob.glob("aus/*.zip")), "fotos.json", "--clobber")
gh("release", "upload", ziel, "aus/pakete.json", "--clobber")
