# Analisis Pola Kehadiran dan Nilai Siswa

Aplikasi dashboard untuk menganalisis hubungan kehadiran dengan nilai siswa SDN 007 Loa Janan. Aplikasi membandingkan tiga model (MLR, MLR-FNN, dan Random Forest) untuk memperkirakan nilai ASTS, ASAS, dan Rapor dari persentase kehadiran.

## Menu aplikasi

- Ringkasan
- Pola Kehadiran
- Nilai
- Hubungan
- Unduh Laporan (Excel)

## Data

Folder `data/` berisi data kehadiran dan nilai dua angkatan (2024/2025 dan 2025/2026).

## Cara menjalankan

1. Pasang Python 3.10 atau lebih baru.
2. Pasang library:

   pip install streamlit plotly pandas numpy scipy scikit-learn openpyxl

3. Dari folder proyek, jalankan:

   streamlit run app.py

4. Buka alamat yang tampil di terminal (biasanya http://localhost:8501), lalu tekan tombol **Jalankan analisis**.

## Struktur berkas

- `app.py`: tampilan aplikasi
- `inti.py`: fungsi pengolahan data dan model
- `data/`: data kehadiran dan nilai (sudah dianonimkan)
- `static/`: font Atkinson Hyperlegible (lisensi OFL)
- `.streamlit/config.toml`: tema dan pengaturan aplikasi
- `DESIGN.md`: catatan desain
