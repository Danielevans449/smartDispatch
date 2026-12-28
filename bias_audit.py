import sys
import pandas as pd
from ultralytics import YOLO

GAP_MAX = 0.10
model = YOLO("detection/ml/pipe_hollow.pt")
df = pd.read_csv("audit_set.csv")   # kolom: file,kelompok,kelas,jumlah_asli

def hitung(path, kelas):
    r = model(path, conf=0.5, verbose=False)[0]
    return sum(model.names[int(c)].lower() == kelas.lower() for c in r.boxes.cls)

df["jumlah_ai"] = [hitung(f, k) for f, k in zip(df.file, df.kelas)]
df["abs_err"] = (df.jumlah_ai - df.jumlah_asli).abs()
df["rel_err"] = df.abs_err / df.jumlah_asli.clip(lower=1)
df["pas"] = df.abs_err == 0

gagal = False
for kolom in ["kelompok", "kelas"]:
    rep = df.groupby(kolom).agg(
        n=("file", "count"), MAE=("abs_err", "mean"),
        rel_err=("rel_err", "mean"), akurat_persis=("pas", "mean")).round(3)
    gap = rep.rel_err.max() - rep.rel_err.min()
    status = "LULUS" if gap <= GAP_MAX else "GAGAL"
    print(f"\n=== Audit per {kolom} ===\n{rep}")
    print(f"Gap error relatif: {gap:.3f} (batas {GAP_MAX}) -> {status}")
    gagal |= gap > GAP_MAX

df.to_csv("hasil_audit_bias.csv", index=False)
sys.exit(1 if gagal else 0)