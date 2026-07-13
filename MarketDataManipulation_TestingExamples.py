"""
===========================================================
File        : DataAcquisition_TestingExamples.py
Project     : LogSfBM_Model / Cross projects
Authors     : Othmane Zarhali, Jean-François Muzy
Created     : 2023
Description :
    Runnable usage examples for MarketDataManipulation.py, the
    object-oriented refactor of MarketDataManipulation.py and its
    companion standalone helpers (doc 7).

    Unlike DataAcquisition_UnitTesting.py, this file makes NO
    assertions.  It runs each major method against realistic inputs,
    prints the actual output (shapes, statistics, covariance values,
    pair counts, …), and saves any diagnostic figures to
    ./figures_dataacquisition/, so you can read it top to bottom to
    understand what each part of the class does and what it returns.

    All methods that require external resources (Yahoo Finance network
    access, OxfordManInstitute CSV, or S&P 500 Excel files) are
    demonstrated using lightweight ``unittest.mock`` contexts.  Each
    such section includes a comment block showing the equivalent real
    call, so the file doubles as a usage reference for production code.

    Figures are saved to ./figures_dataacquisition/<name>.png using the
    non-interactive ``"Agg"`` matplotlib backend; the directory is
    created automatically if it does not exist.

How to run
----------
    python DataAcquisition_TestingExamples.py

Dependencies
------------
``MarketDataManipulation.py`` must be importable from the same directory.
``matplotlib`` is used for figures.  ``numpy`` and ``pandas`` are
required by the class under test.  No network access is needed:
all Yahoo-Finance-dependent examples use mocks.

Note on the nan_threshold parameter
-------------------------------------
``ComputeLogVolEstimator`` is called with ``nan_threshold=None`` in the
examples that use synthetic OHLC data.  Synthetic prices are generated
from a geometric random walk so some OHLC relationships (e.g. High <
Low due to independent noise) can produce negative log-ratios whose log
is NaN.  Real market OHLC data satisfies High ≥ max(Open, Close) ≥
min(Open, Close) ≥ Low by construction and does not trigger the guard
under normal conditions; the default ``nan_threshold=5`` is appropriate
for production use.

Note on live downloads
----------------------
To run with live Yahoo Finance data, replace any mock context with:
    da = DataAcquisition("Yahoo finance")
    da.IndicesCharging("AAPL", "2020-01-01", "2023-12-31")
and remove the ``nan_threshold=None`` override.

Contents
--------
    1.  Construction and repr
            Yahoo Finance and OxfordManInstitute constructor variants;
            initial attribute values; ``__repr__`` output.

    2.  Static utilities
            ``clean_array`` -- inf/NaN cleaning and interpolation.
            ``remove_zeros`` -- truncation and interpolation of non-positive
            values, including the PascalCase alias.
            ``download_yahoo`` -- mocked yfinance download, showing the
            returned DataFrame shape.
            ``sample_random_pairs`` -- random index-pair sampling.

    3.  NormalizeAssetReturnData
            Applied to a 500×5 synthetic price DataFrame; column means
            (≈ 0) and standard deviations (≈ 1) are printed to confirm
            correct standardization.

    4.  ConstructReturnsFromAssets
            Demonstrated for ``data_return_type="Close"`` (returns a
            single DataFrame) and ``"All"`` (returns a dict with three
            keys).  Output shapes and dict keys are printed.

    5.  ComputeLogVolEstimator -- all four estimator types
            ``"GK"``, ``"OC"``, ``"HL"``, and ``"YZ"`` applied to the
            same synthetic OHLC DataFrame; length, finiteness, mean, and
            std are printed for each.
            Figure: logvol_all_estimators.png (four series, first 200
            time steps).

    6.  GetlogVolVar and GetlogVolVar_vs_Size
            ``GetlogVolVar`` called at two window sizes to show that
            larger windows give larger average variance (consistent with
            long-memory log-vol).  ``GetlogVolVar_vs_Size`` evaluated at
            16 log-spaced sizes; first and last values printed.
            Figure: logvol_var_vs_size.png (log-log plot of variance vs.
            window size; slope ≈ 2H for a log-SfBM process).

    7.  ComputeCovarianceMatrixLogvol  [MOCKED]
            Demonstrated with four synthetic DataFrames pre-loaded into
            ``self.Marketdata_over_assets`` (bypassing the live download).
            The 4×4 log-vol covariance matrix diagonal, the number of
            eigen-portfolios, and the length of each factor are printed.

    8.  CreateMktDataRandomAssetPairsDict  [MOCKED]
            ``pandas.read_excel`` and ``ComputeLogVolEstimator`` are
            mocked so the method can run with a synthetic MultiIndex
            DataFrame.  The number of pairs, type of returned values,
            and first-element length are printed for the
            ``logvols_flag=True`` variant.

    9.  Ticker-list constants overview
            All eight class-level ticker constants are listed with their
            count and first three entries, confirming that the
            doc-7 asset lists were correctly promoted.

    10. LogVolOverAssets  [MOCKED, Yahoo Finance source]
            ``IndicesCharging`` and ``ComputeLogVolEstimator`` are
            mocked to demonstrate the ``{symbol: logvol_array}`` dict
            structure returned by the method, together with per-symbol
            length, mean, and standard deviation.
"""
import os
import unittest.mock as mock

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from MarketDataManipulation import DataAcquisition

FIGURES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "figures_dataacquisition")
os.makedirs(FIGURES_DIR, exist_ok=True)


def section(title: str) -> None:
    print(); print("=" * 68); print(title); print("=" * 68)


def save_fig(name: str) -> None:
    fig = plt.gcf()
    if fig.get_axes():
        path = os.path.join(FIGURES_DIR, f"{name}.png")
        fig.savefig(path, dpi=110, bbox_inches="tight")
        print(f"  [figure -> figures_dataacquisition/{name}.png]")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Shared synthetic data
# ---------------------------------------------------------------------------

np.random.seed(2024)
N = 500

_close  = np.cumprod(1 + np.random.normal(0, 0.01, N)) * 100
_high   = _close * np.random.uniform(1.001, 1.02, N)
_low    = _close * np.random.uniform(0.98, 0.999, N)
_open   = _close * np.random.uniform(0.99, 1.01, N)

OHLC = pd.DataFrame({"Open": _open, "High": _high,
                      "Low": _low,  "Close": _close})

PRICES = pd.DataFrame({
    f"Asset{k}": np.cumprod(1 + np.random.normal(0, 0.01, N)) * 100
    for k in range(5)
})

LOGVOL_SIGNAL = np.cumsum(np.random.normal(0, 0.05, N))


# ===========================================================================
# 1. Construction
# ===========================================================================

section("1. Construction and repr")

da_yahoo  = DataAcquisition("Yahoo finance")
da_oxford = DataAcquisition("OxfordManInstitute", Filepath="/tmp/oxford.csv")

print(f"\n  {da_yahoo}")
print(f"  {da_oxford}")
print(f"\n  da_yahoo.source      = {da_yahoo.source!r}")
print(f"  da_yahoo.Filepath    = {da_yahoo.Filepath!r}")
print(f"  da_oxford.Filepath   = {da_oxford.Filepath!r}")


# ===========================================================================
# 2. Static utilities
# ===========================================================================

section("2. Static utilities")

# clean_array
a_dirty = np.array([1.0, np.inf, 3.0, -np.inf, 5.0])
a_clean = DataAcquisition.clean_array(a_dirty)
print(f"\n  clean_array({a_dirty}) -> {a_clean.round(3)}")

# remove_zeros
s = np.array([0.0, 0.0, 1.0, 0.0, 3.0, 4.0])
s_clean = DataAcquisition.remove_zeros(s)
print(f"  remove_zeros({s}) -> {s_clean.round(3)}")

# download_yahoo (mocked)
fake_df = OHLC.copy()
with mock.patch("MarketDataManipulation.DataAcquisition.download_yahoo",
                return_value=fake_df) as m:
    df = DataAcquisition.download_yahoo("AAPL", "2020-01-01", "2023-12-31")
print(f"  download_yahoo('AAPL', ...) [MOCKED] -> DataFrame shape {df.shape}")

# sample_random_pairs
pairs = DataAcquisition.sample_random_pairs(4, 10)
print(f"  sample_random_pairs(4, 10) -> {pairs}")


# ===========================================================================
# 3. NormalizeAssetReturnData
# ===========================================================================

section("3. NormalizeAssetReturnData -- standardized returns")

da = DataAcquisition("Yahoo finance")
norm_returns = da.NormalizeAssetReturnData(PRICES)
print(f"\n  Input:  PRICES shape         = {PRICES.shape}")
print(f"  Output: norm_returns shape   = {norm_returns.shape}")
print(f"  Column means (should be ~0): {norm_returns.mean().round(6).values}")
print(f"  Column stds  (should be ~1): {norm_returns.std().round(4).values}")


# ===========================================================================
# 4. ConstructReturnsFromAssets
# ===========================================================================

section("4. ConstructReturnsFromAssets -- Close / All")

quote_dict = {
    f"A{k}": {
        "Open":      PRICES[f"Asset{k}"] * 0.999,
        "Close":     PRICES[f"Asset{k}"] * 1.001,
        "Adj Close": PRICES[f"Asset{k}"] * 0.998,
    }
    for k in range(3)
}

returns_close = da.ConstructReturnsFromAssets(quote_dict, "Close")
returns_all   = da.ConstructReturnsFromAssets(quote_dict, "All")

print(f"\n  ConstructReturnsFromAssets(..., 'Close') -> {type(returns_close).__name__}"
      f" shape {returns_close.shape}")
print(f"  ConstructReturnsFromAssets(..., 'All')   -> dict keys {list(returns_all.keys())}")


# ===========================================================================
# 5. ComputeLogVolEstimator -- all four types
# ===========================================================================

section("5. ComputeLogVolEstimator -- GK / OC / HL / YZ")

print()
plt.figure(figsize=(10, 5))
for i, est in enumerate(("GK", "OC", "HL", "YZ")):
    lv = da.ComputeLogVolEstimator(est, OHLC, nan_threshold=None)
    print(f"  {est}: length={len(lv)}, finite={np.all(np.isfinite(lv))}, "
          f"mean={lv.mean():.3f}, std={lv.std():.3f}")
    plt.plot(lv[:200], label=est, alpha=0.75)

plt.xlabel("t"); plt.ylabel("log-vol"); plt.legend()
plt.title("Log-volatility estimates (synthetic OHLC)")
plt.grid(); plt.tight_layout()
save_fig("logvol_all_estimators")


# ===========================================================================
# 6. GetlogVolVar and GetlogVolVar_vs_Size
# ===========================================================================

section("6. GetlogVolVar and GetlogVolVar_vs_Size")

var_50  = da.GetlogVolVar(LOGVOL_SIGNAL, Size=50)
var_100 = da.GetlogVolVar(LOGVOL_SIGNAL, Size=100)
print(f"\n  GetlogVolVar(signal, Size=50)  = {var_50:.6f}")
print(f"  GetlogVolVar(signal, Size=100) = {var_100:.6f}")

sizes, variances = da.GetlogVolVar_vs_Size(LOGVOL_SIGNAL, nn=16)
print(f"\n  GetlogVolVar_vs_Size (nn=16):")
print(f"    window sizes : {sizes[:5]} ... {sizes[-3:]}")
print(f"    variances    : {np.round(variances[:5], 5)} ... {np.round(variances[-3:], 5)}")

plt.figure(figsize=(8, 4))
plt.loglog(sizes, variances, "o-")
plt.xlabel("Window size"); plt.ylabel("Average variance")
plt.title("Log-vol variance vs. window size")
plt.grid(); plt.tight_layout()
save_fig("logvol_var_vs_size")


# ===========================================================================
# 7. ComputeCovarianceMatrixLogvol (mock)
# ===========================================================================

section("7. ComputeCovarianceMatrixLogvol [MOCKED]")

print("""
  Real call requires live Yahoo Finance data:
      da.GetCompleteData_withlogvol(['AAPL', 'MSFT', 'GOOGL'])
      cov_lv, lv_factors, rt_factors = da.ComputeCovarianceMatrixLogvol(...)

  Demonstrated here with pre-built synthetic signals:
""")

n_assets = 4
n_obs    = 300

# Build synthetic "complete data" DataFrames mimicking GetCompleteData_withlogvol
rng     = np.random.default_rng(5)
signals = []
for k in range(n_assets):
    close  = np.cumprod(1 + rng.normal(0, 0.01, n_obs)) * 100
    open_  = close * rng.uniform(0.99, 1.01, n_obs)
    logvol = np.cumsum(rng.normal(0, 0.05, n_obs))
    df     = pd.DataFrame({"Close": close, "Open": open_, "logVol": logvol})
    signals.append(df)

# Patch the internal data store and call the method
da_cov = DataAcquisition("Yahoo finance")
da_cov.logvolcolumnexists     = True
da_cov.Marketdata_over_assets = signals

cov_lv, lv_factors, rt_factors = da_cov.ComputeCovarianceMatrixLogvol([])
print(f"  Covariance matrix shape : {cov_lv.shape}")
print(f"  Diagonal (variances)    : {np.diag(cov_lv).round(5)}")
print(f"  Number of LV factors    : {len(lv_factors)}")
print(f"  Length of each factor   : {len(lv_factors[0])}")


# ===========================================================================
# 8. CreateMktDataRandomAssetPairsDict (mock)
# ===========================================================================

section("8. CreateMktDataRandomAssetPairsDict [MOCKED]")

print("""
  Real call reads an Excel file with MultiIndex columns:
      da = DataAcquisition('Yahoo finance', Filepath='market_data.xlsx')
      pairs = da.CreateMktDataRandomAssetPairsDict(logvols_flag=True)

  Demonstrated with a patched Excel read:
""")

# Build a synthetic DataFrame with MultiIndex columns
assets_names = ["AAPL", "MSFT", "GOOGL", "TSLA"]
tuples = []
for name in assets_names:
    for col in ["Open", "High", "Low", "Close"]:
        tuples.append((name, col))

multi_cols = pd.MultiIndex.from_tuples(tuples)
synthetic_df = pd.DataFrame(
    np.random.randn(100, len(tuples)),
    columns=multi_cols,
)
# Ensure numeric data for OHLC (positive for log operations)
synthetic_df = synthetic_df.abs() + 1.0

da_pairs = DataAcquisition("Yahoo finance", Filepath="")
da_pairs.Filepath = "/fake/market_data.xlsx"

with mock.patch("pandas.read_excel", return_value=synthetic_df):
    # patch ComputeLogVolEstimator to avoid actual log operations on synthetic data
    with mock.patch.object(da_pairs, "ComputeLogVolEstimator",
                           return_value=np.random.randn(99)):
        pairs_dict = da_pairs.CreateMktDataRandomAssetPairsDict(
            logvols_flag=True, maxnumber=4
        )

print(f"  Number of pairs returned : {len(pairs_dict)}")
for k, (pair, val) in enumerate(pairs_dict.items()):
    print(f"  Pair {pair}: type(value) = {type(val).__name__}, "
          f"len(val[0]) = {len(val[0])}")
    if k >= 2:
        break


# ===========================================================================
# 9. Ticker-list constants overview
# ===========================================================================

section("9. Class-level ticker constants")

constants = {
    "CAC40_TICKERS":      DataAcquisition.CAC40_TICKERS,
    "SP500_TOP_TICKERS":  DataAcquisition.SP500_TOP_TICKERS,
    "SP500_TICKERS":      DataAcquisition.SP500_TICKERS,
    "WORLD_INDICES":      DataAcquisition.WORLD_INDICES,
    "COMM_FUTURES":       DataAcquisition.COMM_FUTURES,
    "IND_FUTURES":        DataAcquisition.IND_FUTURES,
    "BOND_FUTURES":       DataAcquisition.BOND_FUTURES,
    "CURRENCIES_FUTURES": DataAcquisition.CURRENCIES_FUTURES,
}
print()
for name, tickers in constants.items():
    print(f"  {name:<25}: {len(tickers):>4} tickers  "
          f"(first 3: {tickers[:3]})")


# ===========================================================================
# 10. LogVolOverAssets (mock, Yahoo Finance)
# ===========================================================================

section("10. LogVolOverAssets [MOCKED -- Yahoo Finance source]")

print("""
  Real call:
      da = DataAcquisition("Yahoo finance")
      synthesis = da.LogVolOverAssets(["AAPL", "MSFT"])

  Demonstrated with mocked IndicesCharging and ComputeLogVolEstimator:
""")

da_lv = DataAcquisition("Yahoo finance")

def _fake_charging(symbol, first_date="", last_date=""):
    da_lv.dataframe_indices = OHLC.copy()

with mock.patch.object(da_lv, "IndicesCharging", side_effect=_fake_charging):
    with mock.patch.object(da_lv, "ComputeLogVolEstimator",
                           return_value=LOGVOL_SIGNAL[:N]):
        synthesis = da_lv.LogVolOverAssets(["AAPL", "MSFT"])

print(f"  synthesis keys : {list(synthesis.keys())}")
for sym, lv in synthesis.items():
    print(f"  {sym}: length={len(lv)}, mean={np.mean(lv):.4f}, "
          f"std={np.std(lv):.4f}")


section("Done -- see ./figures_dataacquisition/ for saved plots")
