# Ramal beras Bogor

Aplikasi web (Streamlit) untuk meramal produksi beras bulanan Kabupaten Bogor dengan **dekomposisi klasik** (multiplikatif dan aditif).

## Fitur
- **Input nilai**: edit tabel data langsung, tambah bulan berikutnya, unggah .xlsx/.csv, atau kembalikan data bawaan BPS 2021-2025.
- **Ubah parameter** (sidebar): horizon ramalan (1, 2, 3, 5, 6 bulan, 1-2 tahun, atau sampai 36 bulan), metode (Otomatis / Multiplikatif / Aditif), jenis tren (linear / konstan), jumlah bulan data latih, lebar kisaran (k × RMSE).
- **Metrik**: total ramalan, rata-rata, perbandingan dengan tahun lalu, MAPE, RMSE, MAD, dan uji mundur.
- **Proses perhitungan (opsional)**: nyalakan toggle di sidebar untuk melihat CMA, tabel indeks musiman, regresi tren, dan rumus ramalan langkah demi langkah.
- Unduh hasil ramalan sebagai CSV atau Excel.

## Menjalankan di VS Code
1. Pasang Python 3.10+ (python.org) dan VS Code. Pasang ekstensi **Python** bila diminta.
2. `File > Open Folder...` lalu pilih folder `ramal-beras` ini.
3. Buka terminal (`Ctrl+` `` ` ``) lalu:
   ```
   python -m venv .venv
   ```
   (klik **Yes** jika VS Code menawarkan memakai environment baru), aktifkan:
   - Windows PowerShell: `.venv\Scripts\Activate.ps1` (atau CMD: `.venv\Scripts\activate.bat`)
   - Mac/Linux: `source .venv/bin/activate`
4. Pasang pustaka: `pip install -r requirements.txt`
5. Jalankan dengan salah satu cara:
   - tekan **F5** (pilih "Jalankan Ramal Beras (Streamlit)"), atau
   - tekan **Ctrl+Shift+B** (task "Jalankan aplikasi"), atau
   - ketik `streamlit run app.py` di terminal.
6. Browser terbuka di http://localhost:8501. Hentikan dengan `Ctrl+C`.

**Cara cepat tanpa VS Code**: klik dua kali `run.bat` (Windows) atau jalankan `bash run.sh` (Mac/Linux).

## Struktur
```
app.py                  tampilan Streamlit
core.py                 perhitungan dekomposisi (tanpa Streamlit)
data/                   data bawaan (CSV)
tests/test_core.py      uji angka: python tests/test_core.py
.vscode/                konfigurasi F5, task, ekstensi
```

## Format file unggahan
Kolom `Tahun`, `Bulan` (nama bulan Indonesia: Januari ... Desember), dan satu kolom angka produksi. Data harus berurutan tanpa bulan yang hilang, minimal 24 bulan (disarankan 36 atau lebih).

## Catatan metode
CMA 2×12 -> rasio (atau selisih) terhadap CMA -> indeks musiman (dinormalkan: jumlah 12 untuk multiplikatif, 0 untuk aditif) -> regresi tren pada data tanpa musiman -> ramalan = tren × musiman (atau tren + musiman). Komponen siklis dan irregular tidak diramalkan. Kisaran ramalan hanyalah ± k × RMSE, bukan interval kepercayaan statistik.
