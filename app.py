"""Ramal beras Bogor - aplikasi Streamlit peramalan dengan dekomposisi klasik.

Jalankan:  streamlit run app.py      (atau tekan F5 di VS Code)
"""
import io
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import BLN, backtest, decompose, forecast, period, validate_table

st.set_page_config(page_title="Ramal Beras Bogor", page_icon="🌾", layout="wide")

DATA_CSV = os.path.join(os.path.dirname(__file__), "data", "produksi_beras_bogor.csv")
COLS = ["Tahun", "Bulan", "Produksi (Ton)"]
GREEN, GOLD, INK, GREY = "#17705a", "#b27614", "#13241d", "#8a9a92"


def fmt(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v, d=1):
    return f"{v * 100:.{d}f}%".replace(".", ",")


def load_default():
    return pd.read_csv(DATA_CSV)[COLS]


def parse_upload(file):
    df = pd.read_csv(file) if file.name.lower().endswith(".csv") else pd.read_excel(file)
    low = {str(c).strip().lower(): c for c in df.columns}
    if "tahun" not in low or "bulan" not in low:
        raise ValueError("File harus punya kolom 'Tahun' dan 'Bulan' (nama bulan Indonesia) plus satu kolom angka produksi.")
    num = [c for c in df.columns if c not in (low["tahun"], low["bulan"]) and pd.api.types.is_numeric_dtype(df[c])]
    if not num:
        raise ValueError("Tidak ditemukan kolom angka produksi.")
    out = pd.DataFrame({"Tahun": df[low["tahun"]], "Bulan": df[low["bulan"]].astype(str).str.strip().str.capitalize(),
                        "Produksi (Ton)": df[num[0]]})
    return out


# ------------------------------------------------------------------ state
ss = st.session_state
if "df" not in ss:
    ss.df, ss.ver, ss.up_id = load_default(), 0, None

st.title("🌾 Ramal produksi beras Bogor")
alert = st.container()
tabs = st.tabs(["Ramalan", "Data & input", "Proses perhitungan", "Keandalan", "Perbandingan model"])
t_fc, t_data, t_proc, t_rel, t_cmp = tabs

# ------------------------------------------------------------------ tab Data & input
with t_data:
    st.markdown("**Isi atau ubah data.** Klik sel untuk mengedit, tambah baris dengan baris kosong di bawah tabel, "
                "atau hapus baris dengan memilihnya lalu menekan Delete.")
    edited = st.data_editor(
        ss.df, key=f"editor{ss.ver}", num_rows="dynamic", hide_index=True, width="stretch", height=360,
        column_config={
            "Tahun": st.column_config.NumberColumn("Tahun", min_value=1990, max_value=2100, step=1, format="%d"),
            "Bulan": st.column_config.SelectboxColumn("Bulan", options=BLN),
            "Produksi (Ton)": st.column_config.NumberColumn("Produksi (Ton)", min_value=0.0, format="%.2f"),
        })
    clean, err = validate_table(edited)

    c1, c2 = st.columns(2)
    with c1:
        up = st.file_uploader("Atau unggah file (.xlsx / .csv)", type=["xlsx", "csv"],
                              help="Kolom: Tahun, Bulan (nama Indonesia), dan satu kolom angka produksi.")
        if up is not None and ss.up_id != (up.name, up.size):
            try:
                ss.df, ss.up_id = parse_upload(up), (up.name, up.size)
                ss.ver += 1
                st.rerun()
            except Exception as ex:
                st.error(str(ex))
    with c2:
        if clean is not None:
            nm, ny, _ = period(int(clean.Tahun.iloc[0]), BLN.index(clean.Bulan.iloc[0]) + 1, len(clean))
            st.markdown(f"**Tambah bulan berikutnya: {nm} {ny}**")
            nv = st.number_input("Produksi (Ton)", min_value=0.0, value=0.0, step=100.0, format="%.2f", key=f"nv{ss.ver}")
            if st.button("Tambahkan ke data", disabled=nv <= 0):
                ss.df = pd.concat([clean, pd.DataFrame([{"Tahun": ny, "Bulan": nm, "Produksi (Ton)": nv}])], ignore_index=True)
                ss.ver += 1
                st.rerun()
        if st.button("Kembalikan data bawaan (BPS 2021-2025)"):
            ss.df, ss.up_id = load_default(), None
            ss.ver += 1
            st.rerun()

if err:
    alert.error(f"{err} Perbaiki di tab **Data & input**.")
    st.stop()

Y = clean["Produksi (Ton)"].to_numpy()
N = len(Y)
SY, SM = int(clean.Tahun.iloc[0]), BLN.index(clean.Bulan.iloc[0]) + 1

# ------------------------------------------------------------------ sidebar: parameter
with st.sidebar:
    st.header("Parameter")
    st.caption(f"Data: {N} bulan, {BLN[SM-1]} {SY} sampai {' '.join(map(str, period(SY, SM, N-1)[:2]))}.")

    st.subheader("Ramal berapa bulan?")
    PRESET = {"1 bulan": 1, "2 bulan": 2, "3 bulan": 3, "5 bulan": 5, "6 bulan": 6, "1 tahun": 12, "2 tahun": 24}
    preset = st.radio("Cepat", [*PRESET, "Kustom"], index=3, horizontal=True, label_visibility="collapsed")
    H = PRESET.get(preset) or st.slider("Jumlah bulan", 1, 36, 5)

    st.subheader("Metode")
    method = st.radio("Metode", ["Otomatis", "Multiplikatif", "Aditif"], horizontal=True, label_visibility="collapsed",
                      help="Otomatis memilih model dengan MAPE terkecil pada data latih.")
    trend = "linear" if st.radio("Tren", ["Linear", "Konstan (tanpa tren)"], horizontal=True,
                                 help="Linear: tren naik/turun dari regresi. Konstan: hanya rata-rata, tanpa tren.") == "Linear" else "konstan"

    st.subheader("Data latih")
    if N > 24:
        NT = st.slider("Pakai N bulan terakhir", 24, N, N, help="Mengabaikan data lama jika polanya sudah berubah.")
    else:
        NT = N
    band_k = st.slider("Lebar kisaran (k × RMSE)", 0.0, 3.0, 1.0, 0.5, help="0 = sembunyikan kisaran.")
    show_proc = st.toggle("Tampilkan proses perhitungan", value=False, help="Isi tab 'Proses perhitungan' langkah demi langkah.")
    st.caption("Periode musiman tetap 12 bulan.")

# ------------------------------------------------------------------ hitung
off = N - NT
y = Y[off:]
n = len(y)
sy, sm = period(SY, SM, off)[1], period(SY, SM, off)[2] + 1     # awal data latih
mm, ma = decompose(y, sm, True, trend), decompose(y, sm, False, trend)
pick_mult = (mm["mape"] <= ma["mape"]) if method == "Otomatis" else method == "Multiplikatif"
m = mm if pick_mult else ma
nm_model = "multiplikatif" if pick_mult else "aditif"
f, T_f, t_f, mo_f = forecast(m, H)
bt = backtest(y, sm, pick_mult, H, trend)
lo, hi = np.maximum(0, f - band_k * m["rmse"]), f + band_k * m["rmse"]
tot = float(f.sum())
lab = lambda i: period(sy, sm, i)
short = lambda i: f"{lab(i)[0][:3]} {str(lab(i)[1])[2:]}"
full = lambda i: f"{lab(i)[0]} {lab(i)[1]}"
rng = full(n) if H == 1 else f"{full(n)} - {full(n + H - 1)}"

# ------------------------------------------------------------------ tab Ramalan
with t_fc:
    st.caption(f"Metode {nm_model}" + (" (dipilih otomatis, galat terendah)" if method == "Otomatis" else "")
               + f" · tren {'linear' if trend == 'linear' else 'konstan'} · data latih {n} bulan · periode ramalan **{rng}**")
    c = st.columns(4)
    c[0].metric(f"Total ramalan {H} bulan", f"{fmt(tot)} Ton")
    c[1].metric("Rata-rata per bulan", f"{fmt(tot / H)} Ton")
    if H <= 12 and n >= 12:
        prev = y[n - 12: n - 12 + H].sum()
        c[2].metric("Dibanding periode sama tahun lalu", f"{(tot / prev - 1) * 100:+.1f}%".replace(".", ","))
    else:
        c[2].metric("Bulan tertinggi", BLN[mo_f[int(np.argmax(f))]])
    c[3].metric("Galat model (MAPE)", pct(m["mape"]), help="Rata-rata persentase galat pada data latih.")

    show = min(24, n)
    x_act = [short(n - show + i) for i in range(show)]
    x_fc = [short(n + k) for k in range(H)]
    fig = go.Figure()
    if band_k > 0:
        fig.add_trace(go.Scatter(x=x_fc, y=hi, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=x_fc, y=lo, mode="lines", line=dict(width=0), fill="tonexty",
                                 fillcolor="rgba(178,118,20,0.18)", name=f"Kisaran ±{band_k:g}×RMSE", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x_act, y=y[n - show:], mode="lines+markers", name="Aktual", line=dict(color=INK, width=2), marker=dict(size=5)))
    fig.add_trace(go.Scatter(x=x_act, y=m["fit"][n - show:], mode="lines", name="Fitted model", line=dict(color=GREEN, width=1.6)))
    fig.add_trace(go.Scatter(x=[x_act[-1]] + x_fc, y=[y[-1], *f], mode="lines+markers", name="Ramalan",
                             line=dict(color=GOLD, width=2.6, dash="dash"), marker=dict(size=6)))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified", yaxis_title="Ton",
                      legend=dict(orientation="h", y=1.1), xaxis=dict(type="category", categoryorder="array", categoryarray=x_act + x_fc, nticks=12))
    fig.update_yaxes(rangemode="tozero")
    st.plotly_chart(fig, width="stretch")

    rows, cum = [], 0.0
    for k in range(H):
        cum += f[k]
        r = {"Bulan": full(n + k), "Ramalan (Ton)": round(float(f[k]), 2)}
        if band_k > 0:
            r["Batas bawah"], r["Batas atas"] = round(float(lo[k]), 2), round(float(hi[k]), 2)
        if n + k - 12 < n:
            r["vs tahun lalu (%)"] = round((f[k] / y[n + k - 12] - 1) * 100, 1)
        r["Kumulatif (Ton)"] = round(cum, 2)
        rows.append(r)
    df_f = pd.DataFrame(rows)
    st.dataframe(df_f, width="stretch", hide_index=True)
    d1, d2, _ = st.columns([1, 1, 3])
    d1.download_button("Unduh CSV", df_f.to_csv(index=False).encode(), "ramalan_beras_bogor.csv", "text/csv")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df_f.to_excel(w, sheet_name="Ramalan", index=False)
        pd.DataFrame({"Parameter": ["Metode", "Tren", "Horizon (bulan)", "Data latih (bulan)", "Intersep a", "Slope b", "MAPE", "RMSE"],
                      "Nilai": [nm_model, trend, H, n, m["a"], m["b"], m["mape"], m["rmse"]]}).to_excel(w, sheet_name="Parameter", index=False)
    d2.download_button("Unduh Excel", buf.getvalue(), "ramalan_beras_bogor.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ------------------------------------------------------------------ tab Proses perhitungan
with t_proc:
    if not show_proc:
        st.info("Nyalakan **Tampilkan proses perhitungan** di sidebar untuk melihat langkah demi langkah.")
    else:
        mult = pick_mult
        per = [full(i) for i in range(n)]
        st.markdown(f"Model **{nm_model}**, data latih {n} bulan ({per[0]} sampai {per[-1]}).")

        with st.expander("Langkah 1. Rata-rata bergerak terpusat (CMA 2×12)", expanded=True):
            st.latex(r"MA_{12}(t)=\frac{1}{12}\sum_{i=t-5}^{t+6}Y_i \qquad CMA(t)=\frac{MA_{12}(t-1)+MA_{12}(t)}{2}")
            st.caption("6 bulan pertama dan 6 bulan terakhir tidak punya CMA karena jendelanya tidak lengkap.")
            st.dataframe(pd.DataFrame({"Periode": per, "t": np.arange(1, n + 1), "Y": y, "MA 12": m["ma"], "CMA 2x12": m["cma"]}).round(2),
                         width="stretch", hide_index=True, height=300)

        with st.expander("Langkah 2. Indeks musiman", expanded=True):
            st.latex(r"R_t=\frac{Y_t}{CMA_t}" if mult else r"R_t=Y_t-CMA_t")
            years = [lab(i)[1] for i in range(n)]
            piv = (pd.DataFrame({"m": m["mo"], "y": years, "r": m["rasio"]}).pivot_table(index="m", columns="y", values="r")
                   .reindex(range(12)))
            piv.index = BLN
            piv.columns = [str(c) for c in piv.columns]
            piv["Rata-rata"] = m["raw"]
            piv["Indeks musiman (S)"] = m["S"]
            dig = 4 if mult else 1
            st.dataframe(piv.style.format(f"{{:,.{dig}f}}", na_rep=""), width="stretch")
            if mult:
                st.latex(r"S_j=\bar R_j\times\frac{12}{\sum_j \bar R_j}")
                st.caption(f"Normalisasi agar jumlah indeks = 12. Jumlah rata-rata mentah = {m['raw'].sum():.4f}; jumlah S = {m['S'].sum():.4f}.")
            else:
                st.latex(r"S_j=\bar R_j-\frac{1}{12}\sum_j \bar R_j")
                st.caption(f"Normalisasi agar jumlah indeks = 0. Jumlah S = {m['S'].sum():.6f}.")

        with st.expander("Langkah 3. Data tanpa musiman dan tren", expanded=True):
            st.latex(r"Y^{des}_t=\frac{Y_t}{S_t}" if mult else r"Y^{des}_t=Y_t-S_t")
            if trend == "linear":
                st.latex(r"T_t=a+b\,t")
                st.markdown(f"Regresi linear terhadap t = 1…{n}: **a = {fmt(m['a'], 4)}**, **b = {fmt(m['b'], 4)}**, R² = {m['r2']:.4f}.")
            else:
                st.markdown(f"Tren konstan: T = rata-rata data tanpa musiman = **{fmt(m['a'], 4)}**.")
            fit_formula = r"\hat Y_t=T_t\times S_t" if mult else r"\hat Y_t=T_t+S_t"
            st.latex(fit_formula)
            st.dataframe(pd.DataFrame({"Periode": per, "S": m["S"][m["mo"]], "Y tanpa musiman": m["des"],
                                       "Tren T": m["a"] + m["b"] * np.arange(1, n + 1), "Fitted": m["fit"], "Error": m["err"],
                                       "APE (%)": np.abs(m["err"]) / y * 100}).round(4), width="stretch", hide_index=True, height=300)

        with st.expander("Langkah 4. Peramalan", expanded=True):
            st.latex(r"\hat Y_{n+h}=T_{n+h}\times S_j" if mult else r"\hat Y_{n+h}=T_{n+h}+S_j")
            rows = []
            for k in range(H):
                s = m["S"][mo_f[k]]
                expr = (f"({fmt(m['a'], 2)} + {fmt(m['b'], 2)}×{t_f[k]}) × {s:.4f}" if mult
                        else f"({fmt(m['a'], 2)} + {fmt(m['b'], 2)}×{t_f[k]}) + ({fmt(s, 2)})")
                rows.append({"Bulan": full(n + k), "t": int(t_f[k]), "Tren T": round(float(T_f[k]), 2), "S": round(float(s), 4),
                             "Perhitungan": expr, "Ramalan (Ton)": round(float(f[k]), 2)})
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

        with st.expander("Langkah 5. Ukuran galat"):
            st.latex(r"MAD=\frac1n\sum|e_t|\quad MSE=\frac1n\sum e_t^2\quad RMSE=\sqrt{MSE}\quad MAPE=\frac1n\sum\frac{|e_t|}{Y_t}")
            st.markdown(f"MAD = **{fmt(m['mad'], 2)}** · MSE = **{fmt(m['mse'], 0)}** · RMSE = **{fmt(m['rmse'], 2)}** · MAPE = **{pct(m['mape'], 2)}**")

# ------------------------------------------------------------------ tab Keandalan
with t_rel:
    r = st.columns(4)
    r[0].metric("MAPE (data latih)", pct(m["mape"]))
    r[1].metric("RMSE", f"{fmt(m['rmse'])} Ton")
    r[2].metric("MAD", f"{fmt(m['mad'])} Ton")
    r[3].metric(f"Uji mundur {H} bulan", "n/a" if bt is None else pct(bt["mape"]))
    msg = "Ramalan mengulang pola musiman rata-rata dan memperpanjang tren, jadi cocok sebagai gambaran kasar. "
    if m["mape"] > 0.2:
        msg += (f"Galat bulanan sekitar {m['mape'] * 100:.0f}%: satu bulan bisa meleset jauh karena waktu panen bergeser antar tahun. "
                "Total beberapa bulan biasanya lebih stabil. ")
    if H > 12:
        msg += "Di atas 12 bulan ketidakpastian makin besar. "
    st.info(msg)
    if bt is not None:
        st.markdown(f"**Uji mundur:** model dilatih tanpa {H} bulan terakhir, lalu meramal {H} bulan itu.")
        st.dataframe(pd.DataFrame({"Bulan": [full(n - H + i) for i in range(H)], "Aktual": bt["act"], "Prediksi": bt["f"].round(2),
                                   "Selisih (%)": ((bt["f"] / bt["act"] - 1) * 100).round(1)}), width="stretch", hide_index=True)
    else:
        st.warning("Uji mundur tidak tersedia: sisa data latih kurang dari 24 bulan. Perkecil horizon atau tambah data.")

# ------------------------------------------------------------------ tab Perbandingan
with t_cmp:
    cmp = pd.DataFrame({"Ukuran": ["MAD (Ton)", "RMSE (Ton)", "MAPE (%)", "R² tren", "Slope tren (Ton/bulan)"],
                        "Multiplikatif": [mm["mad"], mm["rmse"], mm["mape"] * 100, mm["r2"], mm["b"]],
                        "Aditif": [ma["mad"], ma["rmse"], ma["mape"] * 100, ma["r2"], ma["b"]]}).round(3)
    st.dataframe(cmp, width="stretch", hide_index=True)
    fa, fb = forecast(mm, H)[0], forecast(ma, H)[0]
    xl = [full(n + k) for k in range(H)]
    figC = go.Figure([go.Bar(x=xl, y=fa, name="Multiplikatif", marker_color=GREEN), go.Bar(x=xl, y=fb, name="Aditif", marker_color=GOLD)])
    figC.update_layout(barmode="group", height=340, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Ton", legend=dict(orientation="h", y=1.1))
    st.plotly_chart(figC, width="stretch")
    st.caption(f"Total {H} bulan: multiplikatif {fmt(fa.sum())} Ton, aditif {fmt(fb.sum())} Ton.")
    sx = [b[:3] for b in BLN]
    figS = go.Figure(go.Bar(x=sx, y=(m["S"] - 1) * 100 if pick_mult else m["S"],
                            marker_color=[GREEN if v >= (1 if pick_mult else 0) else GREY for v in m["S"]]))
    figS.update_layout(height=280, margin=dict(l=10, r=10, t=30, b=10), title=f"Indeks musiman model {nm_model}",
                       yaxis_title="Selisih dari rata-rata (%)" if pick_mult else "Selisih dari tren (Ton)")
    st.plotly_chart(figS, width="stretch")
