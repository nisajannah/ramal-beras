"""Inti perhitungan dekomposisi klasik (tanpa Streamlit, bisa diuji sendiri)."""
import numpy as np
import pandas as pd

BLN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
       "Agustus", "September", "Oktober", "November", "Desember"]


def period(start_y, start_m, i):
    """Periode ke-i (0 = data pertama) -> (nama_bulan, tahun, indeks_bulan 0-11)."""
    k = start_m - 1 + i
    return BLN[k % 12], start_y + k // 12, k % 12


def decompose(y, start_m, mult=True, trend="linear"):
    """Dekomposisi klasik.

    y        : deret bulanan (array 1D, > 0)
    start_m  : bulan (1-12) dari data pertama
    mult     : True = multiplikatif (Y = T x S), False = aditif (Y = T + S)
    trend    : 'linear' (regresi terhadap t) atau 'konstan' (rata-rata, tanpa tren)
    """
    y = np.asarray(y, dtype=float)
    n = len(y)
    mo = (start_m - 1 + np.arange(n)) % 12
    s = pd.Series(y)
    ma = s.rolling(12).mean().shift(-6)           # rata-rata jendela t-5 ... t+6 (12 bulan)
    cma = (ma + ma.shift(1)) / 2                  # CMA 2x12 -> tren-siklus
    rasio = (s / cma) if mult else (s - cma)      # rasio atau selisih terhadap CMA
    raw = rasio.groupby(mo).mean().reindex(range(12)).fillna(1.0 if mult else 0.0).to_numpy()
    S = raw * 12 / raw.sum() if mult else raw - raw.mean()   # normalisasi indeks
    des = y / S[mo] if mult else y - S[mo]        # data tanpa musiman
    t = np.arange(1, n + 1)
    if trend == "linear":
        b, a = np.polyfit(t, des, 1)
    else:
        b, a = 0.0, float(des.mean())
    fit = (a + b * t) * S[mo] if mult else a + b * t + S[mo]
    e = y - fit
    r2 = float(np.corrcoef(t, des)[0, 1] ** 2) if trend == "linear" else 0.0
    return dict(y=y, n=n, start_m=start_m, mult=mult, trend=trend, mo=mo, ma=ma.to_numpy(), cma=cma.to_numpy(),
                rasio=rasio.to_numpy(), raw=raw, S=S, des=des, a=float(a), b=float(b), fit=fit, err=e,
                mad=float(np.mean(np.abs(e))), mse=float(np.mean(e ** 2)), rmse=float(np.sqrt(np.mean(e ** 2))),
                mape=float(np.mean(np.abs(e) / y)), r2=r2)


def forecast(m, h):
    t = np.arange(m["n"] + 1, m["n"] + h + 1)
    mo = (m["start_m"] - 1 + m["n"] + np.arange(h)) % 12
    T = m["a"] + m["b"] * t
    return (T * m["S"][mo] if m["mult"] else T + m["S"][mo]), T, t, mo


def backtest(y, start_m, mult, h, trend="linear"):
    """Latih tanpa h bulan terakhir, ramal h bulan itu, bandingkan dengan aktual."""
    if len(y) - h < 24:
        return None
    m = decompose(np.asarray(y)[:-h], start_m, mult, trend)
    f = forecast(m, h)[0]
    act = np.asarray(y[-h:], dtype=float)
    return dict(f=f, act=act, mape=float(np.mean(np.abs(f - act) / act)),
                rmse=float(np.sqrt(np.mean((f - act) ** 2))))


def validate_table(df):
    """df berkolom Tahun, Bulan, Produksi (Ton). Kembalikan (df_bersih, pesan_error)."""
    d = df.dropna(how="all").copy()
    d = d.dropna(subset=["Tahun", "Bulan", "Produksi (Ton)"])
    if d.empty:
        return None, "Tabel kosong."
    bad = ~d["Bulan"].isin(BLN)
    if bad.any():
        return None, f"Nama bulan tidak dikenal: {', '.join(map(str, d.loc[bad, 'Bulan'].unique()))}."
    d["Tahun"] = d["Tahun"].astype(int)
    d["Produksi (Ton)"] = d["Produksi (Ton)"].astype(float)
    if (d["Produksi (Ton)"] <= 0).any():
        return None, "Semua nilai produksi harus lebih dari nol."
    d["_k"] = d["Tahun"] * 12 + d["Bulan"].map(BLN.index)
    if d["_k"].duplicated().any():
        dup = d.loc[d["_k"].duplicated(keep=False), ["Tahun", "Bulan"]].drop_duplicates()
        return None, "Ada bulan yang terisi dua kali: " + ", ".join(f"{r.Bulan} {r.Tahun}" for r in dup.itertuples()) + "."
    d = d.sort_values("_k").reset_index(drop=True)
    gaps = d["_k"].diff().dropna()
    if (gaps != 1).any():
        i = int(np.where(gaps != 1)[0][0]) + 1
        prev = d.iloc[i - 1]
        return None, f"Data harus berurutan tanpa bulan yang hilang. Ada lompatan setelah {prev['Bulan']} {prev['Tahun']}."
    if len(d) < 24:
        return None, f"Butuh minimal 24 bulan data, sekarang {len(d)}."
    return d.drop(columns="_k"), None
