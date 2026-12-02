"""
Fungsi bersama dashboard: baca data, susun dataset, model (MLR-FNN, Random Forest), dan unggah file.
SDN 007 Loa Janan  |  Capstone Project (SM)  |  April Line Viona (246151046)
"""
import calendar
import datetime as dt
import io
import re
import warnings
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy import stats
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold, train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

# ----------------------------------------------------------------------------
# Konfigurasi
# ----------------------------------------------------------------------------


BULAN = {"januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5, "juni": 6, "juli": 7,
         "agustus": 8, "september": 9, "oktober": 10, "november": 11, "desember": 12}
NAMA_BULAN = {v: k.capitalize() for k, v in BULAN.items()}

# Tanggal ASTS/ASAS per angkatan (dari jadwal sekolah). Semua bisa diubah di sidebar.
# Format: (awal semester, ASTS mulai, ASTS selesai, ASAS mulai).
# ASTS genap 2024/2025 tercatat "akhir Februari" dan 2025/2026 "pekan pertama Maret": tanggal pastinya
# disesuaikan dengan hari ujian pada data absensi (hari ujian tercatat hadir semua).
DEFAULT_PERIODE = {
    "2024/2025": {
        "S1": (dt.date(2024, 7, 1), dt.date(2024, 9, 23), dt.date(2024, 9, 28), dt.date(2024, 12, 2)),
        "S2": (dt.date(2025, 1, 1), dt.date(2025, 2, 24), dt.date(2025, 2, 28), dt.date(2025, 5, 5)),
    },
    "2025/2026": {
        "S1": (dt.date(2025, 7, 1), dt.date(2025, 9, 15), dt.date(2025, 9, 20), dt.date(2025, 12, 1)),
        "S2": (dt.date(2026, 1, 1), dt.date(2026, 3, 2), dt.date(2026, 3, 6), dt.date(2026, 5, 4)),
    },
}


def geser_tahun(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:  # 29 Februari
        return d.replace(year=d.year + n, day=28)


def default_periode(angkatan):
    if angkatan in DEFAULT_PERIODE:
        return DEFAULT_PERIODE[angkatan]
    n = int(angkatan[:4]) - 2025   # angkatan lain: geser dari 2025/2026
    return {sm: tuple(geser_tahun(d, n) for d in v) for sm, v in DEFAULT_PERIODE["2025/2026"].items()}


# Label dan warna (warna mengikuti entitas, bukan urutan)
LBL = {
    "X1": "Kehadiran menjelang Tengah Semester (%)",
    "X2": "Kehadiran menjelang Akhir Semester (%)",
    "Y_MID": "Nilai Tengah Semester (rata-rata ASTS)",
    "Y_Akhir": "Nilai Akhir Semester (rata-rata ASAS)",
    "Y_Rapor": "Nilai Rapor (dari kolom Rapor sekolah)",
}
TARGETS = ["Y_MID", "Y_Akhir", "Y_Rapor"]
C_MLRFNN, C_RF = "#2a78d6", "#eb6834"          # dua model utama
C_BASE, C_MLR = "#8a8a85", "#52514e"           # pembanding (abu-abu)
C_P1, C_P2 = "#6250d6", "#1baf7a"              # periode: menjelang Tengah / Akhir
C_S1, C_S2 = "#e87ba4", "#008300"              # semester 1 / 2
MODEL_COLOR = {"MLR-FNN": C_MLRFNN, "Random Forest": C_RF, "MLR saja": C_MLR, "Baseline rata-rata": C_BASE}
MODEL_UTAMA = ["MLR-FNN", "Random Forest"]
SEM_COLOR = {"S1": C_S1, "S2": C_S2}


def style(fig, height=380, legend=True):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=10, r=10, t=40, b=10),
                      legend=dict(orientation="h", y=1.12, x=0), showlegend=legend,
                      font=dict(size=13))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#ececea")
    return fig


# ----------------------------------------------------------------------------
# Membaca data
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def baca_absen(data):
    """Absensi harian -> tabel panjang (id, nama, tgl, kode, asli). Satu sheet = satu bulan ('Juli 24').
    Kolom 'asli' menyimpan isi sel apa adanya, supaya setiap perubahan bisa ditelusuri. (DIUBAH: tambah kolom asli)"""
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    out, log, sheets = [], [], []
    for ws in wb.worksheets:
        bagian = ws.title.strip().split()
        if len(bagian) != 2 or bagian[0].lower() not in BULAN or not bagian[1].isdigit():
            log.append(f"Sheet '{ws.title}' dilewati (nama sheet harus 'Bulan YY', contoh 'Juli 24').")
            continue
        bln, thn = BULAN[bagian[0].lower()], 2000 + int(bagian[1])
        hari_di_bulan = calendar.monthrange(thn, bln)[1]
        rows = list(ws.iter_rows(values_only=True))
        hdr = None
        for i, r in enumerate(rows[:5]):
            low = [str(c).strip().lower() if c is not None else "" for c in r]
            if "no" in low and "nama anak" in low:
                hdr = i
                break
        if hdr is None:
            log.append(f"Sheet '{ws.title}' dilewati (kolom 'No' dan 'Nama Anak' tidak ditemukan).")
            continue
        h = rows[hdr]
        low = [str(c).strip().lower() if c is not None else "" for c in h]
        j_no, j_nama = low.index("no"), low.index("nama anak")
        kol_hari = [(j, int(c)) for j, c in enumerate(h) if isinstance(c, (int, float)) and 1 <= int(c) <= 31]
        n_siswa = 0
        for r in rows[hdr + 1:]:
            if r[j_no] in (None, "") or r[j_nama] in (None, ""):
                continue
            n_siswa += 1
            for j, d in kol_hari:
                if d > hari_di_bulan:
                    continue
                v = r[j] if j < len(r) else None
                k = "" if v is None else str(v).strip()
                up = k.upper()
                if up in ("H", "S", "I", "A", "M"):
                    k = up
                elif up == "LIBUR":
                    k = "Libur"
                elif k != "":
                    k = "Lain"
                asli = "" if v is None else str(v).strip()
                out.append((str(r[j_no]).strip(), str(r[j_nama]).strip(), dt.date(thn, bln, d), k, asli))
        sheets.append((ws.title, n_siswa, len(kol_hari)))
    df = pd.DataFrame(out, columns=["id", "nama", "tgl", "kode", "asli"])
    return df, log, sheets


# ---- Aturan sel absensi yang rusak (BARU) ----
ATURAN_ABSEN = {
    "Kosong → hadir": "Sel kosong pada hari sekolah (siswa lain tercatat) dianggap hadir (H), sesuai kebiasaan guru.",
    "Hari kosong semua siswa": "Tanggal yang kosong untuk semua siswa dianggap bukan hari sekolah, tidak dihitung.",
    "Huruf kecil": "Huruf kecil (h, s, i, a) dibaca sama dengan huruf besar.",
    "M di hari sekolah": "Kode M (Minggu) muncul pada hari sekolah biasa; tidak dihitung dan perlu dicek.",
    "Kode tidak dikenal": "Kode selain H, S, I, A, M, Libur (misalnya r, x, -, ?); tidak dihitung dan perlu dicek.",
}


def terapkan_aturan_absen(ab):
    """Menerapkan aturan sel rusak. Mengembalikan absensi yang sudah dirapikan (kolom 'aturan' = aturan yang dipakai).
    Hari sekolah = tanggal yang punya minimal satu catatan H/S/I/A untuk siswa mana pun."""
    ab = ab.copy()
    ab["aturan"] = ""
    hari_sekolah = set(ab.loc[ab["kode"].isin(["H", "S", "I", "A"]), "tgl"])
    di_sekolah = ab["tgl"].isin(hari_sekolah)
    bukan_minggu = ab["tgl"].map(lambda d: d.weekday() != 6)
    kosong = ab["kode"] == ""
    ab.loc[kosong & di_sekolah, "aturan"] = "Kosong → hadir"
    ab.loc[kosong & di_sekolah, "kode"] = "H"
    ada_isi = set(ab.loc[ab["kode"] != "", "tgl"])        # tanggal yang punya isi apa pun (termasuk M / Libur)
    ab.loc[kosong & ~ab["tgl"].isin(ada_isi) & bukan_minggu, "aturan"] = "Hari kosong semua siswa"
    kecil = ab["kode"].isin(["H", "S", "I", "A"]) & (ab["asli"] != ab["kode"]) & (ab["aturan"] == "")
    ab.loc[kecil, "aturan"] = "Huruf kecil"
    ab.loc[(ab["kode"] == "M") & di_sekolah & bukan_minggu, "aturan"] = "M di hari sekolah"
    ab.loc[ab["kode"] == "Lain", "aturan"] = "Kode tidak dikenal"
    return ab


def ringkas_aturan_absen(ab):
    """Tabel ringkas: berapa sel yang terkena tiap aturan (ab = hasil terapkan_aturan_absen)."""
    baris = []
    for k, arti in ATURAN_ABSEN.items():
        d = ab[ab["aturan"] == k]
        n = d["tgl"].nunique() if k == "Hari kosong semua siswa" else len(d)
        satuan = "tanggal" if k == "Hari kosong semua siswa" else "sel"
        contoh = ", ".join(sorted({f"'{x}'" for x in d["asli"]})[:6]) if k in ("Kode tidak dikenal", "Huruf kecil") else ""
        baris.append({"Aturan": k, "Jumlah": f"{n} {satuan}", "Contoh isi sel": contoh or "–", "Cara menangani": arti, "_n": n})
    return pd.DataFrame(baris)


@st.cache_data(show_spinner=False)
def baca_nilai(data):
    """Nilai per mapel -> tabel panjang (id, nama, mapel, asts, asas, rapor). Satu sheet = satu mapel."""
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    out, log, sheets = [], [], []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = None
        for i, r in enumerate(rows[:5]):
            low = [str(c).strip().lower() if c is not None else "" for c in r]
            if "asts" in low and "asas" in low:
                hdr = i
                break
        if hdr is None:
            log.append(f"Sheet '{ws.title}' dilewati (kolom ASTS/ASAS tidak ditemukan).")
            continue
        low = [str(c).strip().lower() if c is not None else "" for c in rows[hdr]]
        if "no" not in low:
            log.append(f"Sheet '{ws.title}' dilewati (kolom 'NO' berisi ID siswa tidak ditemukan).")
            continue
        j_a, j_b, j_no = low.index("asts"), low.index("asas"), low.index("no")
        if "rapor" not in low:
            log.append(f"Sheet '{ws.title}' dilewati (kolom 'Rapor' tidak ditemukan).")
            continue
        j_r = low.index("rapor")
        n, sudah = 0, set()
        for r in rows[hdr + 1:]:
            if r[0] in (None, "") or r[j_no] in (None, ""):
                continue
            kunci = (str(r[j_no]).strip(), ws.title)
            if kunci in sudah:
                log.append(f"Sheet '{ws.title}': baris {r[0]} ganda, baris kedua dilewati.")
                continue
            sudah.add(kunci)
            # (DIUBAH) tiap sel dicek sendiri: sel rusak tidak dipakai, sel lain di baris yang sama tetap dipakai
            nilai = []
            for j, kol in ((j_a, "ASTS"), (j_b, "ASAS"), (j_r, "Rapor")):
                v, masalah = cek_nilai(r[j] if j < len(r) else None)
                if masalah:
                    log.append(f"Sheet '{ws.title}': {kol} {r[0]} {masalah}.")
                nilai.append(v)
            if all(np.isnan(v) for v in nilai):
                continue
            out.append((str(r[j_no]).strip(), str(r[0]).strip(), ws.title, *nilai))
            n += 1
        # (BARU) nilai yang jauh di bawah siswa lain di mapel yang sama ditandai (mungkin salah ketik), tetapi tetap dipakai
        if n >= 8:
            for k, kol in ((3, "ASTS"), (4, "ASAS"), (5, "Rapor")):
                v = np.array([o[k] for o in out[-n:]], float)
                q1, q3 = np.nanpercentile(v, 25), np.nanpercentile(v, 75)
                batas = min(q1 - JAUH * (q3 - q1), np.nanmedian(v) - SELISIH_MIN)   # dua syarat: jauh dari sebaran DAN selisihnya besar
                for o in out[-n:]:
                    if o[k] < batas:
                        log.append(f"Sheet '{ws.title}': {kol} {o[1]} jauh di bawah siswa lain ({o[k]:g}; "
                                   f"nilai tengah kelas {np.nanmedian(v):g}) -> tetap dipakai, perlu dicek.")
        sheets.append((ws.title, n))
    return pd.DataFrame(out, columns=["id", "nama", "mapel", "asts", "asas", "rapor"]), log, sheets


SERAGAM_PORSI = 0.8  # (BARU) satu kolom nilai disebut "tidak bervariasi" kalau >= 80% siswa nilainya sama persis ...
SERAGAM_SD = 1.0     # ... atau simpangan bakunya kurang dari 1 poin


def cek_seragam(nl):
    """(BARU) Cari kolom nilai (per mapel: ASTS, ASAS, Rapor) yang hampir tidak bervariasi antarsiswa.
    Nilai seperti ini tetap dipakai, tetapi ditandai "perlu diperhatikan" karena bisa jadi disalin/disamakan, bukan hasil ujian."""
    baris = []
    for mapel, g in nl.groupby("mapel", sort=False):
        for k, kol in (("asts", "ASTS"), ("asas", "ASAS"), ("rapor", "Rapor")):
            v = g[k].dropna()
            if len(v) < 5:
                continue
            porsi = v.value_counts().iloc[0] / len(v)
            if porsi >= SERAGAM_PORSI or v.std() < SERAGAM_SD:
                baris.append({"Mapel": mapel, "Kolom": kol, "Nilai terbanyak": v.mode().iloc[0],
                              "Siswa dengan nilai itu (%)": round(100 * porsi), "Simpangan baku": round(float(v.std()), 2)})
    return pd.DataFrame(baris, columns=["Mapel", "Kolom", "Nilai terbanyak", "Siswa dengan nilai itu (%)", "Simpangan baku"])


JAUH = 3            # nilai di bawah Q1 − 3 × IQR mapel itu ...
SELISIH_MIN = 20    # ... dan minimal 20 poin di bawah nilai tengah kelas, ditandai "perlu dicek" (bisa salah ketik); tetap dipakai


def cek_nilai(v):
    """(BARU) Mengubah isi sel nilai menjadi angka. Mengembalikan (angka atau NaN, keterangan masalah atau None)."""
    if v is None or str(v).strip() == "":
        return np.nan, "kosong -> tidak dipakai"
    if isinstance(v, bool):
        return np.nan, f"bukan angka ('{v}') -> tidak dipakai"
    try:
        x = float(str(v).strip().replace(",", ".")) if not isinstance(v, (int, float)) else float(v)
    except ValueError:
        return np.nan, f"bukan angka ('{v}') -> tidak dipakai"
    if not 0 <= x <= 100:
        return np.nan, f"di luar 0–100 ({x:g}) -> tidak dipakai"
    return x, None


# ----------------------------------------------------------------------------
# Menyusun dataset (Data Preparation)
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def susun_dataset(angkatan, b_abs, b_s1, b_s2, periode):
    """Gabungkan absensi dan nilai: 1 baris = 1 siswa per semester per angkatan.
    periode = ((sem, awal, asts_mulai, asts_selesai, asas_mulai), ...) berupa teks ISO."""
    ab, _, _ = baca_absen(b_abs)
    hasil, log = [], []
    ganda = int(ab.duplicated(["id", "tgl"]).sum())
    if ganda:
        log.append(f"Absensi: {ganda} catatan hari ganda (ID dan tanggal sama) -> hanya catatan pertama yang dipakai.")
        ab = ab.drop_duplicates(["id", "tgl"])
    ab = terapkan_aturan_absen(ab)                                # (BARU) aturan sel kosong dan kode aneh
    for _, r in ringkas_aturan_absen(ab).iterrows():
        if r["_n"]:
            log.append(f"Absensi: {r['Jumlah']} '{r['Aturan']}' -> {r['Cara menangani']}")
    efektif = ab[ab["kode"].isin(["H", "S", "I", "A"])].copy()   # hari efektif = hari sekolah tercatat
    efektif["hadir"] = (efektif["kode"] == "H").astype(int)
    nama = ab.groupby("id")["nama"].agg(lambda s: s.value_counts().index[0])

    nilai = {"S1": baca_nilai(b_s1)[0], "S2": baca_nilai(b_s2)[0]}
    for sem, awal, a_mulai, a_selesai, s_mulai in periode:
        awal, a_mulai, a_selesai, s_mulai = [dt.date.fromisoformat(x) for x in (awal, a_mulai, a_selesai, s_mulai)]
        jendela = {1: (awal, a_mulai - dt.timedelta(days=1)),
                   2: (a_selesai + dt.timedelta(days=1), s_mulai - dt.timedelta(days=1))}
        tabel = pd.DataFrame({"id": nama.index})
        for p, (d1, d2) in jendela.items():
            sub = efektif[(efektif["tgl"] >= d1) & (efektif["tgl"] <= d2)]
            g = sub.groupby("id").agg(ef=("hadir", "size"), hd=("hadir", "sum")).reset_index()
            g.columns = ["id", f"efektif_p{p}", f"hadir_p{p}"]
            tabel = tabel.merge(g, on="id", how="left")
            tabel[f"X{p}"] = 100.0 * tabel[f"hadir_p{p}"] / tabel[f"efektif_p{p}"]
        nl = nilai[sem].copy()
        for kol, nm in (("asts", "ASTS"), ("asas", "ASAS"), ("rapor", "Rapor")):
            tanpa = int(nl[kol].isna().sum())
            if tanpa:
                log.append(f"{sem}: {tanpa} nilai {nm} tidak bisa dipakai -> rata-rata {nm} siswa itu dihitung dari mapel yang ada.")
        # rata-rata hanya dari mapel yang nilainya bisa dipakai; jumlah mapel dicatat supaya bisa ditelusuri
        y = nl.groupby("id").agg(Y_MID=("asts", "mean"), Y_Akhir=("asas", "mean"), Y_Rapor=("rapor", "mean"),
                                 n_mapel=("mapel", "nunique"), mapel_asts=("asts", "count"),
                                 mapel_asas=("asas", "count"), mapel_rapor=("rapor", "count")).reset_index()
        gab = tabel.merge(y, on="id", how="outer", indicator=True)
        ada_abs, ada_nil = set(tabel["id"]), set(y["id"])
        for i in sorted(ada_abs - ada_nil):
            log.append(f"{sem}: ID {i} ({nama.get(i, '?')}) ada di absensi tetapi tidak ada di nilai -> dikeluarkan.")
        for i in sorted(ada_nil - ada_abs):
            log.append(f"{sem}: ID {i} ada di nilai tetapi tidak ada di absensi -> dikeluarkan.")
        gab = gab[gab["_merge"] == "both"].drop(columns="_merge")
        kosong = gab[["X1", "X2", "Y_MID", "Y_Akhir", "Y_Rapor"]].isna().any(axis=1)
        for i in gab.loc[kosong, "id"]:
            log.append(f"{sem}: ID {i} ({nama.get(i, '?')}) memiliki data tidak lengkap -> dikeluarkan.")
        gab = gab[~kosong].copy()
        gab.insert(0, "semester", sem)
        gab.insert(0, "angkatan", angkatan)
        gab["nama"] = gab["id"].map(nama)
        hasil.append(gab)
    ds = pd.concat(hasil, ignore_index=True)
    ds["siswa"] = ds["angkatan"] + " | " + ds["id"]
    return ds, log


# ----------------------------------------------------------------------------
# Model
# ----------------------------------------------------------------------------
def metrik(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    sst = ((y - y.mean()) ** 2).sum()
    r2 = 1 - ((y - p) ** 2).sum() / sst if sst > 0 else np.nan
    return r2, float(np.sqrt(((y - p) ** 2).mean())), float(np.mean(np.abs((y - p) / y)) * 100)


def buat_mlrfnn(Xtr, ytr, hidden, alpha, seed):
    """MLR dulu, lalu FFNN dilatih pada residual MLR. Prediksi akhir = MLR + koreksi FFNN."""
    mlr = LinearRegression().fit(Xtr, ytr)
    resid = ytr - mlr.predict(Xtr)
    sc = StandardScaler().fit(Xtr)
    nn = MLPRegressor(hidden_layer_sizes=(hidden,), activation="tanh", solver="lbfgs",
                      alpha=alpha, max_iter=2000, random_state=seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        nn.fit(sc.transform(Xtr), resid)
    return mlr, sc, nn


def prediksi_mlrfnn(m, X):
    mlr, sc, nn = m
    dasar = mlr.predict(X)
    koreksi = nn.predict(sc.transform(X))
    return dasar, koreksi


def latih_semua(Xtr, ytr, Xte, p):
    mode, test_size, seed, hidden, alpha, trees, leaf = p
    m = buat_mlrfnn(Xtr, ytr, hidden, alpha, seed)
    dasar, koreksi = prediksi_mlrfnn(m, Xte)
    rf = RandomForestRegressor(n_estimators=trees, min_samples_leaf=leaf, random_state=seed, n_jobs=1).fit(Xtr, ytr)
    return {"Baseline rata-rata": np.full(len(Xte), ytr.mean()), "MLR saja": dasar,
            "MLR-FNN": dasar + koreksi, "Random Forest": rf.predict(Xte)}


# ---- MLR-FNN dengan pengaturan dipilih dari data latih (BARU) ----
GRID_NEURON = (2, 4, 8)                     # jumlah neuron lapisan tersembunyi yang dicoba
GRID_REM = (0.1, 1.0, 10.0, 100.0)          # kekuatan "rem" (alpha) agar FNN tidak menghafal
GRID_BOBOT = (0.0, 0.25, 0.5, 0.75, 1.0)    # seberapa besar koreksi FNN ditambahkan ke MLR


def pilih_pengaturan_fnn(Xtr, ytr, seed):
    """Pilih neuron, rem, dan bobot koreksi FNN HANYA dari data latih:
    data latih dibagi 5 bagian, tiap bagian bergantian jadi data validasi (validasi silang 5-lipatan). Data uji 20% tidak dipakai."""
    kf = KFold(5, shuffle=True, random_state=seed)
    baris = []
    for h in GRID_NEURON:
        for a in GRID_REM:
            tebak = {w: np.zeros(len(ytr)) for w in GRID_BOBOT}
            for tr, va in kf.split(Xtr):
                m = buat_mlrfnn(Xtr[tr], ytr[tr], h, a, seed)
                d, k = prediksi_mlrfnn(m, Xtr[va])
                for w in GRID_BOBOT:
                    tebak[w][va] = d + w * k
            for w in GRID_BOBOT:
                baris.append({"Neuron": h, "Rem (alpha)": a, "Bobot koreksi residual": w,
                              "RMSE validasi silang": float(np.sqrt(((ytr - tebak[w]) ** 2).mean()))})
    tb = pd.DataFrame(baris)
    return tb, tb.loc[tb["RMSE validasi silang"].idxmin()]


@st.cache_data(show_spinner="Melatih model...")
def latih_model(ds, fitur, target, seed, trees, leaf, test_size=0.2):
    """Bagi data 80:20, latih MLR, MLR-FNN, dan Random Forest pada data latih, lalu uji pada data uji."""
    X, y = ds[list(fitur)].to_numpy(float), ds[target].to_numpy(float)
    tr, te = train_test_split(np.arange(len(y)), test_size=test_size, random_state=seed)
    grid, best = pilih_pengaturan_fnn(X[tr], y[tr], seed)
    h, a, w = int(best["Neuron"]), float(best["Rem (alpha)"]), float(best["Bobot koreksi residual"])
    m = buat_mlrfnn(X[tr], y[tr], h, a, seed)
    d_tr, k_tr = prediksi_mlrfnn(m, X[tr])
    d_te, k_te = prediksi_mlrfnn(m, X[te])
    rf = RandomForestRegressor(n_estimators=trees, min_samples_leaf=leaf, random_state=seed, n_jobs=1).fit(X[tr], y[tr])
    p_tr = {"MLR saja": d_tr, "MLR-FNN": d_tr + w * k_tr, "Random Forest": rf.predict(X[tr]),
            "Baseline rata-rata": np.full(len(tr), y[tr].mean())}
    p_te = {"MLR saja": d_te, "MLR-FNN": d_te + w * k_te, "Random Forest": rf.predict(X[te]),
            "Baseline rata-rata": np.full(len(te), y[tr].mean())}
    met = []
    for k in p_tr:
        r2l, rml, mpl = metrik(y[tr], p_tr[k])
        r2u, rmu, mpu = metrik(y[te], p_te[k])
        met.append({"Model": k, "R² latih": r2l, "RMSE latih": rml, "MAPE latih (%)": mpl,
                    "R² uji": r2u, "RMSE uji": rmu, "MAPE uji (%)": mpu})
    return dict(tr=tr, te=te, y=y, model=m, rf=rf, h=h, a=a, w=w, grid=grid, p_tr=p_tr, p_te=p_te,
                k_tr=k_tr, k_te=k_te, met=pd.DataFrame(met).set_index("Model"))


@st.cache_data(show_spinner="Menghitung kurva belajar (butuh beberapa detik)...")
def kurva_belajar(ds, fitur, target, seed, trees, leaf, h, a, w, ukuran, ulang=8, test_size=0.2):
    """BARU. Kurva belajar: data UJI dibuat tetap. Data latih diperkecil secara acak ke beberapa ukuran,
    ketiga model dilatih ulang (pengaturan FNN dikunci sama seperti hasil 1.5), lalu dicatat RMSE pada data uji yang sama.
    Tiap ukuran diulang beberapa kali dengan pengambilan acak berbeda agar tidak bergantung pada satu undian."""
    X, y = ds[list(fitur)].to_numpy(float), ds[target].to_numpy(float)
    tr, te = train_test_split(np.arange(len(y)), test_size=test_size, random_state=seed)
    rng = np.random.default_rng(seed)
    baris = []
    for n in ukuran:
        for u in range(ulang):
            sub = tr if n >= len(tr) else rng.choice(tr, size=n, replace=False)
            d = LinearRegression().fit(X[sub], y[sub]).predict(X[te])
            m = buat_mlrfnn(X[sub], y[sub], h, a, seed + u)
            d2, k2 = prediksi_mlrfnn(m, X[te])
            rf = RandomForestRegressor(n_estimators=trees, min_samples_leaf=leaf, random_state=seed + u, n_jobs=1).fit(X[sub], y[sub])
            for nama, p in (("MLR saja", d), ("MLR-FNN", d2 + w * k2), ("Random Forest", rf.predict(X[te]))):
                baris.append({"Data latih (baris)": int(n), "Ulangan": u, "Model": nama,
                              "RMSE uji": float(np.sqrt(((y[te] - p) ** 2).mean()))})
    return pd.DataFrame(baris)


@st.cache_data(show_spinner="Melatih dan mengevaluasi model...")
def evaluasi(ds, fitur, target, p):
    """Prediksi di luar data latih: LOOCV (satu siswa diuji bergantian) atau pembagian latih/uji."""
    X, y = ds[list(fitur)].to_numpy(float), ds[target].to_numpy(float)
    mode, test_size, seed = p[0], p[1], p[2]
    if mode == "LOOCV":
        pred = {k: np.zeros(len(y)) for k in ("Baseline rata-rata", "MLR saja", "MLR-FNN", "Random Forest")}
        for i in range(len(y)):
            tr = np.arange(len(y)) != i
            o = latih_semua(X[tr], y[tr], X[[i]], p)
            for k in pred:
                pred[k][i] = o[k][0]
        idx = np.arange(len(y))
    else:
        idx_tr, idx = train_test_split(np.arange(len(y)), test_size=test_size, random_state=seed)
        pred = latih_semua(X[idx_tr], y[idx_tr], X[idx], p)
    hasil = ds.iloc[idx][["siswa", "nama", "semester"]].copy()
    hasil["Aktual"] = y[idx]
    baris = []
    for k, v in pred.items():
        hasil[k] = np.asarray(v)[: len(idx)] if mode != "LOOCV" else v
        r2, rm, mp = metrik(y[idx], hasil[k])
        baris.append({"Model": k, "R²": r2, "RMSE": rm, "MAPE (%)": mp})
    return hasil, pd.DataFrame(baris)


def ringkasan_mlr(X, y, fitur):
    """Koefisien MLR dengan galat baku, t, dan p-value (OLS)."""
    n = len(y)
    A = np.column_stack([np.ones(n), X])
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    res = y - A @ b
    dof = n - A.shape[1]
    s2 = (res ** 2).sum() / dof
    se = np.sqrt(np.diag(s2 * np.linalg.inv(A.T @ A)))
    t = b / se
    pv = 2 * (1 - stats.t.cdf(np.abs(t), dof))
    r2 = 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()
    tbl = pd.DataFrame({"Suku": ["Intersep (b0)"] + [f"b{i + 1}: {f}" for i, f in enumerate(fitur)],
                        "Koefisien": b, "Galat baku": se, "t": t, "p-value": pv})
    return tbl, r2


@st.cache_data(show_spinner=False)
def importance_rf(ds, fitur, target, p):
    X, y = ds[list(fitur)].to_numpy(float), ds[target].to_numpy(float)
    rf = RandomForestRegressor(n_estimators=p[5], min_samples_leaf=p[6], random_state=p[2], n_jobs=1).fit(X, y)
    return rf.feature_importances_


def uji_beda(ds):
    """Apakah persentase kehadiran periode menjelang Akhir berbeda dari menjelang Tengah Semester? (data berpasangan)."""
    baris = []
    kel = [("Semua", ds)] + [(f"Semester {s[1]}", ds[ds["semester"] == s]) for s in ("S1", "S2")]
    for nm, d in kel:
        if len(d) < 3:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            pt = stats.ttest_rel(d["X2"], d["X1"]).pvalue
            try:
                pw = stats.wilcoxon(d["X2"], d["X1"]).pvalue
            except ValueError:
                pw = np.nan
        baris.append({"Kelompok": nm, "n": len(d), "Rata-rata X1 (%)": d["X1"].mean(), "Rata-rata X2 (%)": d["X2"].mean(),
                      "Selisih (X2 - X1)": d["X2"].mean() - d["X1"].mean(), "p uji t berpasangan": pt,
                      "p Wilcoxon": pw, "Kesimpulan": "berbeda signifikan" if (pw < 0.05) else "belum berbeda signifikan"})
    return pd.DataFrame(baris)


def interpretasi(met, nama_target):
    m = met.set_index("Model")
    a, b = MODEL_UTAMA
    unggul = a if m.loc[a, "RMSE"] <= m.loc[b, "RMSE"] else b
    teks = (f"Untuk {nama_target}, model dengan RMSE lebih rendah adalah {unggul} "
            f"(RMSE {m.loc[unggul, 'RMSE']:.2f} berbanding {m.loc[b if unggul == a else a, 'RMSE']:.2f}). ")
    r2u = m.loc[unggul, "R²"]
    if r2u <= 0:
        teks += (f"Namun R² {unggul} = {r2u:.2f} (nol atau negatif), artinya prediksinya belum lebih baik "
                 f"daripada sekadar menebak rata-rata nilai (baseline R² {m.loc['Baseline rata-rata', 'R²']:.2f}). "
                 "Dengan data ini, persentase kehadiran belum cukup menjelaskan variasi nilai.")
    elif r2u < 0.3:
        teks += f"R² = {r2u:.2f} tergolong rendah: kehadiran hanya menjelaskan sebagian kecil variasi nilai."
    else:
        teks += f"R² = {r2u:.2f}: kehadiran menjelaskan sebagian variasi nilai."
    return teks


# ----------------------------------------------------------------------------
# Unggah data
# ----------------------------------------------------------------------------
JENIS = {"abs": "Absensi", "s1": "Nilai semester 1", "s2": "Nilai semester 2"}


def kenali(nama):
    """Kenali file dari namanya. Contoh: data_absen_24_25.xlsx, Nilai_2025_2026_S1.xlsx."""
    n = nama.lower()
    if "absen" in n:
        m = re.search(r"(\d{2})\D{0,3}(\d{2})(?!\d)", n.split("absen", 1)[1])
        if m and int(m.group(2)) == int(m.group(1)) + 1:
            return f"20{m.group(1)}/20{m.group(2)}", "abs"
    if "nilai" in n:
        m = re.search(r"20(\d{2})\D{0,3}20(\d{2}).*?s\s*([12])", n)
        if m and int(m.group(2)) == int(m.group(1)) + 1:
            return f"20{m.group(1)}/20{m.group(2)}", "s" + m.group(3)
    return None


FOLDER_DATA = Path(__file__).resolve().parent / "data"


def muat_folder_data():
    """BARU. Bila belum ada file yang diunggah, baca otomatis semua file .xlsx di folder data/ (di samping app.py),
    supaya dashboard langsung siap saat dibuka dari tombol di SIMONA."""
    if not st.session_state.get("berkas") and FOLDER_DATA.is_dir():
        b = {f.name: f.read_bytes() for f in sorted(FOLDER_DATA.glob("*.xlsx")) if not f.name.startswith("~$")}
        if b:
            st.session_state["berkas"] = b
            st.session_state["dari_folder"] = True


def panel_unggah():
    """Satu kotak unggah untuk semua file. File disimpan di session supaya tetap ada saat pindah menu."""
    up = st.file_uploader("Unggah file absensi dan nilai (.xlsx), boleh sekaligus", type=["xlsx"],
                          accept_multiple_files=True, key="unggahan")
    if up:
        st.session_state["berkas"] = {f.name: f.getvalue() for f in up}
        st.session_state["dari_folder"] = False
    muat_folder_data()
    if st.session_state.get("dari_folder"):
        st.caption("Data dibaca otomatis dari folder data/. Unggah file di atas untuk memakai data lain.")
    berkas = st.session_state.get("berkas", {})
    if not berkas:
        return
    baris, asing = {}, []
    for nama in berkas:
        k = kenali(nama)
        if k is None:
            asing.append(nama)
        else:
            baris.setdefault(k[0], {})[k[1]] = nama
    tb = pd.DataFrame([{"Angkatan": a, **{JENIS[j]: ("✓ " + d[j]) if j in d else "belum ada" for j in JENIS}}
                       for a, d in sorted(baris.items())])
    if len(tb):
        st.dataframe(tb, hide_index=True, width="stretch")
    if asing:
        st.warning("Nama file tidak dikenali: " + ", ".join(asing))


def data_lengkap():
    """{angkatan: {"abs": bytes, "s1": bytes, "s2": bytes}} untuk angkatan yang ketiga filenya lengkap."""
    muat_folder_data()
    out = {}
    for nama, isi in st.session_state.get("berkas", {}).items():
        k = kenali(nama)
        if k:
            out.setdefault(k[0], {})[k[1]] = isi
    return {a: d for a, d in sorted(out.items()) if all(j in d for j in JENIS)}


def bangun(lengkap):
    """Dataset (1 baris = 1 siswa x 1 semester) dan absensi harian semua angkatan."""
    parts, logs, absen = [], [], []
    for ang, d in lengkap.items():
        per = default_periode(ang)
        pt = tuple((s,) + tuple(x.isoformat() for x in per[s]) for s in ("S1", "S2"))
        ds, lg = susun_dataset(ang, d["abs"], d["s1"], d["s2"], pt)
        a, _, _ = baca_absen(d["abs"])
        a = terapkan_aturan_absen(a.drop_duplicates(["id", "tgl"]))   # (DIUBAH) aturan sama dengan susun_dataset
        a["angkatan"] = ang
        parts.append(ds)
        absen.append(a)
        logs += [f"{ang} · {x}" for x in lg]
    return pd.concat(parts, ignore_index=True), pd.concat(absen, ignore_index=True), logs


GAYA = """<style>
#MainMenu, footer {visibility: hidden;}
.block-container {padding-top: 2rem; max-width: 1200px;}
div[data-testid="stMetric"] {background: #f6f6f4; border-radius: 10px; padding: 14px 16px;}
div[data-testid="stMetricLabel"] p {font-size: 0.85rem; color: #6b6b66;}
</style>"""
