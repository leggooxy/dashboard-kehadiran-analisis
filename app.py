"""
Aplikasi deployment untuk mitra (VERSI 2, desain mengikuti nuansa SIMONA):
Analisis Kehadiran dan Nilai Siswa, SDN 007 Loa Janan.
Capstone Project (SM), April Line Viona (246151046).

Yang berubah dari versi 1 hanya TAMPILAN: warna SIMONA (biru tua + hijau mint), menu
Ringkasan, Pola Kehadiran, Nilai, Hubungan, Unduh Laporan, dan bahasa yang mudah dipahami guru.
Fungsi analisis (jalankan_analisis, prediksi, per_bulan, dan semua di inti.py) SAMA PERSIS
dengan versi 1 dan dashboard v4-revisi, jadi angkanya sama.
Nama siswa tidak dimunculkan di mana pun (tampilan maupun Excel); siswa ditulis dengan ID,
contoh 2526-S13 = angkatan 2025/2026, nomor siswa S13.

Jalankan di terminal VS Code:  streamlit run app.py
"""
import io

import streamlit as st

st.set_page_config(page_title="Kehadiran dan Nilai Siswa", layout="wide")

from inti import *  # noqa: E402,F401,F403  fungsi LAMA dari v4-revisi, tidak diubah

# Pengaturan penelitian; sekolah tidak bisa mengubahnya. (LAMA, tidak diubah)
SEED, POHON, DAUN, UJI = 42, 100, 2, 0.2
FITUR = ("X1", "X2")
MODEL3 = ["MLR saja", "MLR-FNN", "Random Forest"]
NAMA_MODEL = {"MLR saja": "MLR", "MLR-FNN": "MLR-FNN", "Random Forest": "Random Forest"}
NAMA_Y = {"Y_MID": "Nilai Tengah Semester", "Y_Akhir": "Nilai Akhir Semester", "Y_Rapor": "Nilai Rapor"}
PENDEK_Y = {"Y_MID": "Nilai Tengah", "Y_Akhir": "Nilai Akhir", "Y_Rapor": "Nilai Rapor"}
NAMA_SEM = {"S1": "Semester 1", "S2": "Semester 2"}
BATAS_PANTAU = 90  # kehadiran satu semester di bawah ini ditandai "perlu diperhatikan"

# Warna (DIUBAH): diambil dari tampilan SIMONA. Kontras sudah dicek:
# teks redup 5,4:1 di latar, batang abu 3,1:1 dan kuning-cokelat 3,7:1 di kartu putih.
NAVY = "#1f3a5f"      # biru tua SIMONA: data utama, tombol
BANNER = "#22426a"    # biru tua banner
MINT = "#5cc8a8"      # hijau mint SIMONA: menu aktif, tombol di banner
HIJAU = "#2f8f74"     # mint versi gelap untuk grafik (cukup kontras di latar putih)
AMBER = "#b47828"     # kuning-cokelat: hal yang perlu diperhatikan (seperti kotak peringatan SIMONA)
ABU = "#8a94a6"       # pembanding / tidak ada kaitan
REDUP = "#5d6470"
FONT = "Atkinson Hyperlegible, sans-serif"
# Warna batang S/I/A (DIUBAH): alpa memakai kuning-cokelat karena paling perlu ditanyakan.
KODE = {"S": ("S (sakit)", ABU), "I": ("I (izin)", NAVY), "A": ("A (alpa)", AMBER)}

st.markdown(f"""<style>
#MainMenu, footer {{visibility: hidden;}}
header[data-testid="stHeader"] {{background: transparent;}}
.block-container {{padding-top: 1.6rem; max-width: 1280px;}}
/* Banner biru tua berisi judul, keterangan, tombol, dan menu */
.st-key-banner {{background: {BANNER}; border-radius: 20px; padding: 24px 28px 14px 28px;}}
.judul {{color: #fff !important; font-size: 1.9rem !important; font-weight: 700; line-height: 1.15; margin: 0;}}
.judul em {{font-style: normal; color: #7cd0b8;}}
.st-key-banner [data-testid="stPageLink"] a {{border-radius: 10px; padding: 4px 12px;}}
.st-key-banner [data-testid="stPageLink"] a p {{color: #d6deea; font-size: 1.02rem; white-space: nowrap;}}
.st-key-banner [data-testid="stPageLink"] a:hover {{background: rgba(255,255,255,.10);}}
.aktif {{display: inline-block; white-space: nowrap; background: {MINT}; color: {NAVY}; font-weight: 700; border-radius: 10px;
         padding: 6px 14px; font-size: 1.02rem;}}
.st-key-banner button {{background: {MINT} !important; border: 0 !important; border-radius: 12px !important;}}
.st-key-banner button p {{color: {NAVY} !important; font-weight: 700;}}
/* Keterangan "Sedang diproses" di banner: teks putih supaya terbaca di latar biru tua */
.st-key-banner [data-testid="stExpander"] details {{background: rgba(255,255,255,.10) !important;
                                                    border: 1px solid rgba(255,255,255,.30) !important;}}
.st-key-banner [data-testid="stExpander"] summary p {{color: #fff !important; font-weight: 700;}}
.st-key-banner [data-testid="stExpander"] summary svg {{color: #fff !important; fill: #fff !important;}}
.st-key-banner [data-testid="stExpanderIconSpinner"] {{border-color: rgba(255,255,255,.35) !important;
                                                       border-top-color: #7cd0b8 !important;}}
/* Kartu putih */
[class*="st-key-kartu"] {{background: #fff; border: 1px solid #e8e6df; border-radius: 16px; padding: 16px 20px;}}
.kartu-judul {{font-size: 1.1rem; font-weight: 700; margin: 0 0 4px 0;}}
.leg {{display: flex; flex-wrap: wrap; gap: 16px; font-size: .9rem; color: {REDUP}; margin: 0 0 2px 0;}}
.leg span::before {{content: ""; display: inline-block; width: 12px; height: 12px; border-radius: 3px;
                    margin-right: 6px; vertical-align: -1px; background: var(--c);}}
/* Kotak angka */
.kpi {{background: #fff; border: 1px solid #e8e6df; border-radius: 16px; padding: 16px 20px; min-height: 150px;}}
.kpi.kuning {{background: #fcf8e8; border-color: #f1e2b5;}}
.kpi .lb {{font-size: .95rem; color: {REDUP};}}
.kpi .v {{font-size: 2rem; font-weight: 700; line-height: 1.1; margin: 8px 0 4px 0;}}
.kpi.kuning .v, .kpi.kuning .s {{color: #8a5a1a;}}
.kpi .dari {{font-size: 1.15rem; font-weight: 400; color: {REDUP};}}
.kpi .s {{font-size: .9rem; color: {REDUP};}}
.meter {{display: inline-flex; gap: 4px; vertical-align: middle; margin-right: 6px;}}
.meter span {{width: 20px; height: 9px; border-radius: 3px; background: #dfe6ee;}}
.meter span.isi {{background: {NAVY};}}
.meter-lb {{color: {NAVY}; font-weight: 700;}}
.besar {{font-size: 2rem; font-weight: 700; line-height: 1.1;}}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- fungsi tampilan (BARU)
def meter(isi, label):
    """(DIUBAH warnanya) Empat kotak, makin banyak terisi makin bisa dipercaya; labelnya ikut ditulis."""
    kotak = "".join(f'<span class="{"isi" if i < isi else ""}"></span>' for i in range(4))
    return f'<span class="meter">{kotak}</span><span class="meter-lb">{label}</span>'


def kpi(label, nilai, sub="", kuning=False):
    """(BARU) Kotak angka: label pendek, angka besar, keterangan satu baris."""
    st.markdown(f'<div class="kpi{" kuning" if kuning else ""}"><div class="lb">{label}</div>'
                f'<div class="v">{nilai}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)


def legenda(item):
    """(BARU) Keterangan warna di atas grafik. item = [(teks, warna), ...]"""
    st.markdown('<div class="leg">' + "".join(f'<span style="--c:{w}">{t}</span>' for t, w in item) + "</div>",
                unsafe_allow_html=True)


def judul_kartu(teks):
    st.markdown(f'<p class="kartu-judul">{teks}</p>', unsafe_allow_html=True)


def grafik(fig, tinggi=300):
    """(DIUBAH) Grafik polos di kartu putih, font sama dengan halaman, tanpa tombol plotly."""
    fig.update_layout(height=tinggi, margin=dict(l=8, r=8, t=26, b=8), showlegend=False,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(size=13, family=FONT, color="#1d3836"), bargap=0.35,
                      separators=",.")  # desimal pakai koma
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True, tickfont=dict(color=REDUP))
    fig.update_yaxes(gridcolor="#ecebe4", zeroline=False, automargin=True, tickfont=dict(color=REDUP))
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


KUNCI = [0]


def kartu():
    """(BARU) Kartu putih bersudut bulat. Tiap kartu butuh key unik supaya bisa diberi gaya."""
    KUNCI[0] += 1
    return st.container(key=f"kartu{KUNCI[0]}")


# ---------------------------------------------------------------- fungsi analisis dan bantu (LAMA, tidak diubah)
def angka(v, d=1):
    """Angka gaya Indonesia: koma sebagai desimal."""
    return f"{v:.{d}f}".replace(".", ",")


def tabel(df, h=None):
    st.dataframe(df, hide_index=True, width="stretch", height=h or int(min(38 + 35 * (len(df) + 1), 460)))



def id_siswa(angkatan, no):
    """ID tampilan, contoh angkatan 2025/2026 nomor S13 -> '2526-S13'."""
    try:
        no = f"{int(float(no)):02d}"
    except ValueError:
        no = str(no)
    return f"{angkatan[2:4]}{angkatan[7:9]}-{no}"


def keandalan(rmse_model, rmse_dasar, r2):
    """Akurasi dalam bahasa sehari-hari. Mengembalikan (label, jumlah kotak terisi dari 4, kalimat)."""
    if rmse_model >= rmse_dasar:
        return "Belum bisa dipakai", 1, "belum lebih tepat daripada menebak semua siswa mendapat nilai rata-rata kelas."
    if r2 < 0.2:
        return "Lemah", 2, "sedikit lebih tepat daripada menebak rata-rata kelas."
    if r2 < 0.5:
        return "Cukup", 3, "lebih tepat daripada menebak rata-rata kelas; bisa dipakai sebagai penyaring awal."
    return "Baik", 4, "tepat untuk memperkirakan nilai dari kehadiran."


def gabung(daftar):
    """['a','b','c'] -> 'a, b dan c'."""
    return daftar[0] if len(daftar) == 1 else ", ".join(daftar[:-1]) + " dan " + daftar[-1]


def tangani_outlier(df, kolom):
    """Sama dengan v4-revisi: data di luar batas IQR diganti (data + batas) / 2."""
    baru, jumlah = df.copy(), 0
    for c in kolom:
        q1, q3 = df[c].quantile(0.25), df[c].quantile(0.75)
        lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        bawah, atas = df[c] < lo, df[c] > hi
        baru.loc[bawah, c] = (df.loc[bawah, c] + lo) / 2
        baru.loc[atas, c] = (df.loc[atas, c] + hi) / 2
        jumlah += int(bawah.sum() + atas.sum())
    return baru, jumlah


def jalankan_analisis(status):
    """Seluruh tahap analisis; 'status' adalah kotak st.status untuk pesan proses."""
    status.write("Membaca data absensi dan nilai...")
    lengkap = data_lengkap()
    if not lengkap:
        raise ValueError("file di folder data/ belum lengkap. Tiap angkatan butuh 1 file absensi, "
                         "1 file nilai semester 1, dan 1 file nilai semester 2.")
    ds_asli, absen, _ = bangun(lengkap)

    status.write("Merapikan data dan memperbaiki data ekstrem...")
    ds, n_outlier = tangani_outlier(ds_asli, ["X1", "X2"] + TARGETS)
    ds["ID"] = [id_siswa(a, i) for a, i in zip(ds["angkatan"], ds["id"])]
    # dari jumlah hari asli (sebelum perbaikan outlier), untuk penanda "perlu diperhatikan"
    hadir = ds_asli["hadir_p1"] + ds_asli["hadir_p2"]
    efektif = ds_asli["efektif_p1"] + ds_asli["efektif_p2"]
    ds["Kehadiran semester (%)"] = 100 * hadir / efektif
    ds["Hari tidak hadir"] = (efektif - hadir).astype(int)
    ds["Hari sekolah"] = efektif.astype(int)

    status.write("Mengukur hubungan kehadiran dengan nilai...")
    hub = {}
    X = ds[list(FITUR)].to_numpy(float)
    for tg in TARGETS:
        _, r2 = ringkasan_mlr(X, ds[tg].to_numpy(float), list(FITUR))
        n, k = len(ds), len(FITUR)
        p = 1 - stats.f.cdf((r2 / k) / ((1 - r2) / (n - k - 1)), k, n - k - 1)
        arah = np.polyfit(ds["Kehadiran semester (%)"], ds[tg], 1)[0]
        hub[tg] = dict(r2=float(r2), p=float(p), arah=float(arah))

    status.write("Melatih dan menguji tiga model untuk tiga nilai...")
    pilihan = {}
    for tg in TARGETS:
        M = latih_model(ds, FITUR, tg, SEED, POHON, DAUN, UJI)
        met = M["met"]
        terbaik = met.loc[MODEL3, "RMSE uji"].idxmin()
        pilihan[tg] = dict(model=terbaik, M=M, met=met, rmse=float(met.loc[terbaik, "RMSE uji"]),
                           r2=float(met.loc[terbaik, "R² uji"]), rmse_dasar=float(met.loc["Baseline rata-rata", "RMSE uji"]))

    status.write("Menyusun perkiraan nilai per siswa...")
    for tg, p in pilihan.items():
        ds[f"Prediksi {PENDEK_Y[tg]}"] = prediksi(p, X)

    absen = absen.drop(columns=["asli"], errors="ignore")
    absen["ID"] = [id_siswa(a, i) for a, i in zip(absen["angkatan"], absen["id"])]
    # nama dibuang di sini, setelah semua perhitungan selesai, supaya tidak ada tampilan yang bisa memunculkannya
    absen = absen.drop(columns=["nama"], errors="ignore")
    return dict(ds=ds.drop(columns=["siswa", "nama"], errors="ignore"), absen=absen, pilihan=pilihan,
                hub=hub, n_outlier=n_outlier)


def prediksi(p, X):
    """Prediksi dengan model terpilih untuk satu nilai. X = array [[X1, X2], ...]."""
    M = p["M"]
    if p["model"] == "Random Forest":
        return M["rf"].predict(X)
    dasar, koreksi = prediksi_mlrfnn(M["model"], X)
    return dasar if p["model"] == "MLR saja" else dasar + M["w"] * koreksi


def efektif_bulanan(absen, ang):
    """Catatan hari sekolah (H/S/I/A) per siswa per hari untuk satu angkatan, dengan label bulan."""
    e = absen[(absen["angkatan"] == ang) & absen["kode"].isin(["H", "S", "I", "A"])].drop_duplicates(["id", "tgl"]).copy()
    e["hadir"] = (e["kode"] == "H").astype(int)
    e["bulan"] = e["tgl"].map(lambda d: d.replace(day=1))
    e["lbl"] = e["bulan"].map(lambda d: f"{NAMA_BULAN[d.month][:3]} {str(d.year)[2:]}")
    return e


def per_bulan(absen, ang):
    """Persentase catatan tidak hadir per bulan (total dan per kode S/I/A), urut waktu."""
    e = efektif_bulanan(absen, ang)
    b = e.groupby(["bulan", "lbl"]).agg(n=("kode", "size"), hadir=("hadir", "sum")).reset_index().sort_values("bulan")
    for k in KODE:
        b[k] = b.merge(e[e["kode"] == k].groupby("bulan").size().rename("j"), on="bulan", how="left")["j"].fillna(0).values
        b[k] = 100 * b[k] / b["n"]
    b["absen"] = 100 - 100 * b["hadir"] / b["n"]
    return e, b


def laporan_excel(H):
    """File Excel untuk sekolah: ringkasan, ketepatan, perkiraan per siswa, pola bulanan."""
    ds = H["ds"]
    kolom = ["ID", "angkatan", "semester", "X1", "X2", "Kehadiran semester (%)", "Hari tidak hadir"] + \
            [c for tg in TARGETS for c in (tg, f"Prediksi {PENDEK_Y[tg]}")]
    pred = ds[kolom].rename(columns={"angkatan": "Angkatan", "semester": "Semester",
                                     "X1": "Kehadiran menjelang ujian tengah (%)", "X2": "Kehadiran menjelang ujian akhir (%)",
                                     **{tg: f"{PENDEK_Y[tg]} (aktual)" for tg in TARGETS},
                                     **{f"Prediksi {PENDEK_Y[tg]}": f"{PENDEK_Y[tg]} (perkiraan)" for tg in TARGETS}}).round(2)
    pred["Perlu diperhatikan"] = np.where(ds["Kehadiran semester (%)"] < BATAS_PANTAU, "Ya", "")
    bulan = []
    for ang in sorted(H["absen"]["angkatan"].unique()):
        _, b = per_bulan(H["absen"], ang)
        bulan += [{"Angkatan": ang, "Bulan": r.lbl, "Tidak hadir (%)": round(r.absen, 1), "Sakit (%)": round(r.S, 1),
                   "Izin (%)": round(r.I, 1), "Alpa (%)": round(r.A, 1)} for r in b.itertuples()]
    tepat = []
    for tg, p in H["pilihan"].items():
        lbl, _, arti = keandalan(p["rmse"], p["rmse_dasar"], p["r2"])
        tepat.append({"Nilai": NAMA_Y[tg], "Model dipakai": NAMA_MODEL[p["model"]], "Rata-rata meleset (poin)": round(p["rmse"], 2),
                      "Meleset jika menebak rata-rata (poin)": round(p["rmse_dasar"], 2), "R² data uji": round(p["r2"], 3),
                      "Keandalan": lbl, "Artinya": arti})
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame({"Keterangan": ["Jumlah baris data (siswa x semester)", "Jumlah siswa", "Data ekstrem yang diperbaiki",
                                     "Pembagian data", "Batas perlu diperhatikan"],
                      "Isi": [len(ds), ds["ID"].nunique(), H["n_outlier"], "80% latih, 20% uji (seed 42)",
                              f"kehadiran satu semester < {BATAS_PANTAU}%"]}).to_excel(w, sheet_name="Ringkasan", index=False)
        pd.DataFrame(tepat).to_excel(w, sheet_name="Ketepatan", index=False)
        pred.to_excel(w, sheet_name="Perkiraan per siswa", index=False)
        pd.DataFrame(bulan).to_excel(w, sheet_name="Kehadiran per bulan", index=False)
    return buf.getvalue(), pred


# ---------------------------------------------------------------- banner dan menu (BARU)
MENU = [("ringkasan", "Ringkasan"), ("pola", "Pola Kehadiran"), ("nilai", "Nilai"),
        ("hubungan", "Hubungan"), ("unduh", "Unduh Laporan")]


def banner(aktif):
    """Banner biru tua di atas setiap halaman: judul, keterangan, tombol analisis, dan menu."""
    H = st.session_state.get("hasil")
    with st.container(key="banner"):
        kiri, kanan = st.columns([3, 1], vertical_alignment="top")
        kiri.markdown('<div class="judul">Analisis <em>Pola Kehadiran dan Nilai</em> Siswa</div>', unsafe_allow_html=True)
        with kanan:
            if st.button("Jalankan analisis" if not H else "Jalankan ulang analisis", width="stretch"):
                with st.status("Sedang diproses", expanded=False) as s:
                    try:
                        st.session_state["hasil"] = jalankan_analisis(s)
                        st.session_state.pop("galat", None)
                        s.update(label="Selesai.", state="complete")
                    except Exception as e:
                        s.update(label="Analisis gagal dijalankan.", state="error")
                        st.session_state["galat"] = str(e)
                st.rerun()
        kolom = st.columns([1.25, 1.6, 0.85, 1.15, 1.55, 3.6], vertical_alignment="center")
        for col, (kunci, nama) in zip(kolom, MENU):
            if kunci == aktif:
                col.markdown(f'<span class="aktif">{nama}</span>', unsafe_allow_html=True)
            else:
                col.page_link(HAL[kunci], label=nama)
    st.write("")


def butuh_hasil(aktif):
    """(DIUBAH) Tampilkan banner; kalau analisis belum dijalankan, tampilkan keadaan kosong lalu berhenti."""
    banner(aktif)
    if st.session_state.get("galat"):
        st.error(f"Analisis gagal: {st.session_state['galat']} Periksa isi folder data, lalu tekan tombol lagi.")
    if not st.session_state.get("hasil"):
        st.info("Hasil belum tersedia. Silakan tekan tombol **Jalankan analisis**.")
        st.stop()
    return st.session_state["hasil"]


# ---------------------------------------------------------------- grafik bersama (BARU)
def grafik_sebelum_ujian(d, tinggi=280):
    """Rata-rata kehadiran sebelum ASTS (X1) dan sebelum ASAS (X2) per semester, titik dihubungkan garis."""
    grup = [(NAMA_SEM[s], g["X1"].mean(), g["X2"].mean()) for s, g in d.groupby("semester")]
    grup.append(("Gabungan", d["X1"].mean(), d["X2"].mean()))
    fig = go.Figure()
    for i, (lab, a, b) in enumerate(grup):
        fig.add_scatter(x=[i - 0.18, i + 0.18], y=[a, b], mode="lines", line=dict(color="#9aa7b8", width=2.5),
                        hoverinfo="skip")
    for j, (warna, nama) in enumerate(((NAVY, "Sebelum ASTS"), (HIJAU, "Sebelum ASAS"))):
        xs = [i + (-0.18 if j == 0 else 0.18) for i in range(len(grup))]
        ys = [g[1 + j] for g in grup]
        fig.add_scatter(x=xs, y=ys, mode="markers+text", marker=dict(color=warna, size=16),
                        text=[angka(v) for v in ys], textposition="top center",
                        hovertemplate=nama + ": %{y:.1f}%<extra></extra>")
    lo = min(min(g[1], g[2]) for g in grup)
    fig.update_layout(xaxis=dict(tickvals=list(range(len(grup))), ticktext=[g[0] for g in grup], range=[-0.6, len(grup) - 0.4]),
                      yaxis=dict(range=[min(90, lo - 1.5), 100.5], ticksuffix="%"))
    legenda([("Sebelum ASTS", NAVY), ("Sebelum ASAS", HIJAU)])
    grafik(fig, tinggi)


def grafik_kaitan(H, tinggi=280):
    """Seberapa besar kehadiran menjelaskan perbedaan tiap nilai (R² dalam persen)."""
    tg = TARGETS
    nilai = [100 * H["hub"][t]["r2"] for t in tg]
    warna = [NAVY if H["hub"][t]["p"] < 0.05 else ABU for t in tg]
    fig = go.Figure(go.Bar(x=[PENDEK_Y[t] for t in tg], y=nilai, marker_color=warna, width=0.45,
                           text=[f"{angka(v)}%" for v in nilai], textposition="outside", hoverinfo="skip"))
    fig.update_layout(yaxis=dict(range=[0, max(10, max(nilai) * 1.35)], ticksuffix="%"))
    legenda([("Ada kaitan", NAVY), ("Tidak ada kaitan", ABU)])
    grafik(fig, tinggi)


def grafik_titik_rapor(ds, tinggi=280):
    """Kehadiran sebelum ASAS dan nilai rapor tiap siswa, per semester, dengan garis arah."""
    fig = go.Figure()
    for s, warna in (("S1", NAVY), ("S2", HIJAU)):
        g = ds[ds["semester"] == s]
        fig.add_scatter(x=g["X2"], y=g["Y_Rapor"], mode="markers", marker=dict(color=warna, size=8, opacity=0.75),
                        customdata=g["ID"], hovertemplate="%{customdata}<br>Kehadiran %{x:.1f}%<br>Nilai %{y:.1f}<extra></extra>")
        a_, b_ = np.polyfit(g["X2"], g["Y_Rapor"], 1)
        gx = np.array([g["X2"].min(), 100])
        fig.add_scatter(x=gx, y=a_ * gx + b_, mode="lines", line=dict(color=warna, width=2.5), hoverinfo="skip")
    fig.update_layout(xaxis=dict(ticksuffix="%", title=dict(text="Kehadiran sebelum ASAS", font=dict(color=REDUP))),
                      yaxis=dict(title=dict(text="Nilai rapor", font=dict(color=REDUP))))
    legenda([("Semester 1", NAVY), ("Semester 2", HIJAU)])
    grafik(fig, tinggi)


def grafik_ketepatan(H, tinggi=280):
    """Rata-rata meleset: tebak rata-rata kelas dibanding perkiraan sistem, untuk tiga nilai."""
    tg = TARGETS
    x = [PENDEK_Y[t] for t in tg]
    dasar = [H["pilihan"][t]["rmse_dasar"] for t in tg]
    sistem = [H["pilihan"][t]["rmse"] for t in tg]
    fig = go.Figure()
    fig.add_bar(x=x, y=dasar, marker_color=ABU, text=[angka(v, 2) for v in dasar], textposition="outside", hoverinfo="skip")
    fig.add_bar(x=x, y=sistem, marker_color=NAVY, text=[angka(v, 2) for v in sistem], textposition="outside", hoverinfo="skip")
    fig.update_layout(barmode="group", bargroupgap=0.08, yaxis=dict(range=[0, max(dasar + sistem) * 1.2]))
    legenda([("Tebak rata-rata kelas", ABU), ("Perkiraan sistem", NAVY)])
    grafik(fig, tinggi)


# ---------------------------------------------------------------- halaman (DIUBAH semua)
def halaman_ringkasan():
    H = butuh_hasil("ringkasan")
    ds = H["ds"]
    pantau = ds[ds["Kehadiran semester (%)"] < BATAS_PANTAU]
    puncak = None
    for ang in sorted(H["absen"]["angkatan"].unique()):
        _, b = per_bulan(H["absen"], ang)
        t = b.sort_values("absen", ascending=False).iloc[0]
        if puncak is None or t.absen > puncak.absen:
            puncak = t
    pr = H["pilihan"]["Y_Rapor"]
    lbl, isi, _ = keandalan(pr["rmse"], pr["rmse_dasar"], pr["r2"])

    k1, k2, k3 = st.columns(3)
    with k1:
        kpi("Siswa perlu perhatian", f'{pantau["ID"].nunique()} <span class="dari">dari {ds["ID"].nunique()}</span>',
            f"pernah hadir di bawah {BATAS_PANTAU}%", kuning=True)
    with k2:
        kpi("Bulan paling sering tidak masuk", puncak.lbl.replace(" ", " 20"), f"{angka(puncak.absen)}% tidak hadir")
    with k3:
        kpi("Perkiraan nilai rapor", f'± {angka(pr["rmse"])} <span class="dari">poin</span>', meter(isi, lbl))
    st.write("")

    c1, c2 = st.columns(2)
    with c1, kartu():
        judul_kartu("Kehadiran sebelum ujian")
        grafik_sebelum_ujian(ds)
    with c2, kartu():
        judul_kartu("Seberapa besar kehadiran berkaitan dengan nilai")
        grafik_kaitan(H)
    c3, c4 = st.columns(2)
    with c3, kartu():
        judul_kartu("Kehadiran dan nilai rapor tiap siswa")
        grafik_titik_rapor(ds)
    with c4, kartu():
        judul_kartu("Seberapa tepat perkiraan nilai (selisih, poin)")
        grafik_ketepatan(H)


def halaman_pola():
    H = butuh_hasil("pola")
    ang_list = sorted(H["absen"]["angkatan"].unique())
    ang = st.segmented_control("Angkatan", ang_list, default=ang_list[-1], label_visibility="collapsed") or ang_list[-1]
    d = H["ds"][H["ds"]["angkatan"] == ang]
    e, bl = per_bulan(H["absen"], ang)
    top = bl.sort_values("absen", ascending=False).head(3)
    pantau = d[d["Kehadiran semester (%)"] < BATAS_PANTAU]
    tot = {k: int((e["kode"] == k).sum()) for k in KODE}

    k1, k2, k3 = st.columns(3)
    with k1:
        kpi("Bulan paling sering tidak masuk", top.iloc[0].lbl, f"{angka(top.iloc[0].absen)}% tidak hadir")
    with k2:
        kpi("Catatan tidak hadir", f"{sum(tot.values())} <span class=\"dari\">kali</span>",
            " · ".join(f"{k} {tot[k]}" for k in KODE))
    with k3:
        kpi("Siswa perlu perhatian", f'{pantau["ID"].nunique()} <span class="dari">siswa</span>',
            f"pernah hadir di bawah {BATAS_PANTAU}%", kuning=True)
    st.write("")

    with kartu():
        judul_kartu("Ketidakhadiran per bulan (%)")
        tiga = set(top["lbl"])
        fig = go.Figure(go.Bar(x=bl["lbl"], y=bl["absen"], text=[angka(v) for v in bl["absen"]], textposition="outside",
                               marker_color=[AMBER if l in tiga else NAVY for l in bl["lbl"]],
                               hovertemplate="%{x}: %{y:.1f}% tidak hadir<extra></extra>"))
        fig.update_layout(yaxis=dict(range=[0, max(5, bl["absen"].max() * 1.3)], ticksuffix="%"))
        legenda([("3 bulan tertinggi", AMBER), ("Bulan lain", NAVY)])
        grafik(fig, 300)

    c1, c2 = st.columns(2)
    with c1, kartu():
        judul_kartu("Alasan tidak hadir per bulan (%)")
        fig = go.Figure()
        for k, (nama, warna) in KODE.items():
            fig.add_bar(x=bl["lbl"], y=bl[k], marker_color=warna, hovertemplate=f"%{{x}}: %{{y:.1f}}% {nama}<extra></extra>")
        fig.update_layout(barmode="group", bargroupgap=0.05, yaxis=dict(ticksuffix="%"))
        legenda([(nama, warna) for nama, warna in KODE.values()])
        grafik(fig, 280)
    with c2, kartu():
        judul_kartu("Kehadiran sebelum ujian")
        grafik_sebelum_ujian(d)

    with kartu():
        judul_kartu(f"Siswa perlu perhatian, angkatan {ang}")
        if len(pantau):
            tabel(pd.DataFrame({"ID": pantau["ID"], "Semester": pantau["semester"].map(NAMA_SEM),
                                "Kehadiran (%)": pantau["Kehadiran semester (%)"].round(1),
                                "Hari tidak hadir": pantau["Hari tidak hadir"],
                                "Dari hari sekolah": pantau["Hari sekolah"]}).sort_values("Kehadiran (%)"))
        else:
            st.markdown(f"Tidak ada siswa angkatan {ang} yang hadir di bawah {BATAS_PANTAU}% dalam satu semester.")
        with st.expander("Kehadiran tiap siswa per bulan"):
            urut = e.drop_duplicates("bulan").sort_values("bulan")["lbl"].tolist()
            e["siswa"] = e["ID"]
            pv = e.groupby(["siswa", "lbl"])["hadir"].mean().mul(100).unstack("lbl")[urut]
            pv = pv.loc[pv.mean(axis=1).sort_values().index]
            fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns, y=pv.index, zmin=50, zmax=100,
                                       colorscale=[[0, AMBER], [0.7, "#ecd9b4"], [1, "#f4f6f9"]],
                                       colorbar=dict(title="Hadir %", thickness=10),
                                       hovertemplate="%{y}<br>%{x}: hadir %{z:.0f}%<extra></extra>"))
            fig.update_layout(yaxis=dict(autorange="reversed", dtick=1), xaxis=dict(side="top"))
            grafik(fig, max(380, 22 * len(pv) + 100))


def halaman_nilai():
    H = butuh_hasil("nilai")
    urutan = ["Y_Rapor", "Y_Akhir", "Y_MID"]
    kolom = st.columns(3)
    for col, tg in zip(kolom, urutan):
        p = H["pilihan"][tg]
        lbl, isi, _ = keandalan(p["rmse"], p["rmse_dasar"], p["r2"])
        with col:
            kpi(f"Perkiraan {PENDEK_Y[tg]}", f'± {angka(p["rmse"])} <span class="dari">poin</span>', meter(isi, lbl),
                kuning=(isi == 1))
    st.write("")

    c1, c2 = st.columns([1, 1])
    with c1, kartu():
        judul_kartu("Coba hitung")
        x1 = st.slider("Kehadiran sebelum ASTS (%)", 50.0, 100.0, 95.0, 0.5)
        x2 = st.slider("Kehadiran sebelum ASAS (%)", 50.0, 100.0, 95.0, 0.5)
        xin = np.array([[x1, x2]], float)
        for tg in urutan:
            p = H["pilihan"][tg]
            lbl, isi, _ = keandalan(p["rmse"], p["rmse_dasar"], p["r2"])
            nilai = float(prediksi(p, xin)[0])
            a1, a2, a3 = st.columns([1.2, 0.9, 1.6], vertical_alignment="center")
            a1.markdown(f"**{PENDEK_Y[tg]}**")
            a2.markdown(f'<span class="besar">{angka(nilai)}</span>', unsafe_allow_html=True)
            a3.markdown(f"{angka(nilai - p['rmse'])} sampai {angka(nilai + p['rmse'])}  \n{meter(isi, lbl)}",
                        unsafe_allow_html=True)
    with c2, kartu():
        judul_kartu("Seberapa tepat perkiraan nilai (selisih, poin)")
        grafik_ketepatan(H, 330)

    with kartu():
        judul_kartu("Daftar siswa")
        ds = H["ds"]
        f1, f2, f3, f4 = st.columns([1, 1, 1.3, 1.6], vertical_alignment="bottom")
        angs = sorted(ds["angkatan"].unique())
        ang = f1.selectbox("Angkatan", angs, index=len(angs) - 1)
        sem = f2.selectbox("Semester", ["S1", "S2"], format_func=lambda s: NAMA_SEM[s])
        cari = f4.text_input("Cari ID", placeholder="Contoh: 2526-S13")
        hanya = f3.toggle(f"Hanya hadir < {BATAS_PANTAU}%")
        d = ds[(ds["angkatan"] == ang) & (ds["semester"] == sem)].copy()
        if hanya:
            d = d[d["Kehadiran semester (%)"] < BATAS_PANTAU]
        if cari.strip():
            d = d[d["ID"].str.contains(cari.strip(), case=False, regex=False)]
        if d.empty:
            st.info("Tidak ada siswa yang cocok. Kosongkan pencarian atau matikan tombol saring.")
        else:
            tampil = pd.DataFrame({"ID": d["ID"], "Kehadiran (%)": d["Kehadiran semester (%)"].round(1)})
            for tg in TARGETS:
                tampil[f"{PENDEK_Y[tg]} aktual"] = d[tg].round(1)
                tampil[f"{PENDEK_Y[tg]} perkiraan"] = d[f"Prediksi {PENDEK_Y[tg]}"].round(1)
            tabel(tampil.sort_values("Kehadiran (%)"), h=420)
        lemah = [PENDEK_Y[tg] for tg, p in H["pilihan"].items() if p["rmse"] >= p["rmse_dasar"]]
        if lemah:
            st.caption(f"Perkiraan {gabung(lemah)} belum bisa dipakai sebagai patokan.")


def halaman_hubungan():
    H = butuh_hasil("hubungan")
    kolom = st.columns(3)
    for col, tg in zip(kolom, ["Y_MID", "Y_Akhir", "Y_Rapor"]):
        h = H["hub"][tg]
        with col:
            if h["p"] < 0.05:
                kpi(PENDEK_Y[tg], "Ada, kecil" if h["r2"] < 0.3 else "Ada", f"{angka(100 * h['r2'])}% perbedaan nilai")
            else:
                kpi(PENDEK_Y[tg], "Tidak ada", f"{angka(100 * h['r2'])}% perbedaan nilai")
    st.write("")

    c1, c2 = st.columns(2)
    with c1, kartu():
        judul_kartu("Seberapa besar kehadiran berkaitan dengan nilai")
        grafik_kaitan(H, 320)
    with c2, kartu():
        judul_kartu("Kehadiran dan nilai rapor tiap siswa")
        grafik_titik_rapor(H["ds"], 320)

    with kartu():
        tg = st.segmented_control("Nilai", TARGETS, default="Y_Rapor", format_func=lambda k: PENDEK_Y[k],
                                  key="hub", label_visibility="collapsed") or "Y_Rapor"
        judul_kartu(f"Kehadiran satu semester dan {PENDEK_Y[tg]}")
        semua = H["ds"]
        xs = semua["Kehadiran semester (%)"]
        a_, b_ = np.polyfit(xs, semua[tg], 1)
        gx = np.array([xs.min(), xs.max()])
        fig = go.Figure()
        fig.add_scatter(x=xs, y=semua[tg], mode="markers", marker=dict(color=NAVY, size=8, opacity=0.75),
                        customdata=semua["ID"],
                        hovertemplate="%{customdata}<br>Kehadiran %{x:.1f}%<br>Nilai %{y:.1f}<extra></extra>")
        fig.add_scatter(x=gx, y=a_ * gx + b_, mode="lines", line=dict(color=AMBER, width=2.5, dash="dash"), hoverinfo="skip")
        fig.update_layout(xaxis=dict(ticksuffix="%", title=dict(text="Kehadiran satu semester", font=dict(color=REDUP))),
                          yaxis=dict(title=dict(text=PENDEK_Y[tg], font=dict(color=REDUP))))
        legenda([("Siswa", NAVY), ("Arah umum", AMBER)])
        grafik(fig, 320)


def halaman_unduh():
    H = butuh_hasil("unduh")
    isi, pred = laporan_excel(H)
    c1, c2 = st.columns([1, 1.6])
    with c1, kartu():
        judul_kartu("Laporan Excel")
        st.download_button("Unduh laporan", isi, "laporan_kehadiran_dan_nilai.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary",
                           width="stretch")
    with c2, kartu():
        judul_kartu("Contoh isi lembar Perkiraan per siswa")
        tabel(pred.head(6))


# ---------------------------------------------------------------- navigasi (DIUBAH)
# Menu bawaan disembunyikan; menu tampil di dalam banner (fungsi banner).
HAL = {
    "ringkasan": st.Page(halaman_ringkasan, title="Ringkasan", url_path="ringkasan", default=True),
    "pola": st.Page(halaman_pola, title="Pola Kehadiran", url_path="pola-kehadiran"),
    "nilai": st.Page(halaman_nilai, title="Nilai", url_path="nilai"),
    "hubungan": st.Page(halaman_hubungan, title="Hubungan", url_path="hubungan"),
    "unduh": st.Page(halaman_unduh, title="Unduh Laporan", url_path="unduh-laporan"),
}
st.navigation(list(HAL.values()), position="hidden").run()
