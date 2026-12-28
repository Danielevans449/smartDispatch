import csv
from pathlib import Path

rows = []
for f in sorted(Path("audit_data").iterdir()):
    if f.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        continue
    kelompok, kelas, jumlah, *_ = f.stem.split("_")
    rows.append([f.as_posix(), kelompok, kelas, int(jumlah)])

with open("audit_set.csv", "w", newline="") as out:
    w = csv.writer(out)
    w.writerow(["file", "kelompok", "kelas", "jumlah_asli"])
    w.writerows(rows)
print(f"{len(rows)} foto masuk ke audit_set.csv")