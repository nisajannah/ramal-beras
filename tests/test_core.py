"""Uji cepat: jalankan  python tests/test_core.py  (atau pytest)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
from core import decompose, forecast, backtest, validate_table

df = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "data", "produksi_beras_bogor.csv"))
Y = df["Produksi (Ton)"].to_numpy()


def test_multiplikatif():
    m = decompose(Y, 1, True)
    assert abs(m["a"] - 13695.1092) < 1e-3 and abs(m["b"] - 31.8807) < 1e-3
    assert abs(m["mape"] - 0.30909) < 1e-4 and abs(m["S"].sum() - 12) < 1e-9
    assert abs(forecast(m, 12)[0].sum() - 189584.24) < 0.1


def test_aditif():
    m = decompose(Y, 1, False)
    assert abs(m["mape"] - 0.31965) < 1e-4 and abs(m["S"].sum()) < 1e-6
    assert abs(forecast(m, 12)[0].sum() - 195615.45) < 0.1


def test_backtest_dan_validasi():
    assert abs(backtest(Y, 1, True, 12)["mape"] - 0.23324) < 1e-4
    ok, err = validate_table(df); assert err is None and len(ok) == 60
    _, err = validate_table(df.drop(index=10)); assert "lompatan" in err


if __name__ == "__main__":
    test_multiplikatif(); test_aditif(); test_backtest_dan_validasi(); print("Semua uji lolos.")
