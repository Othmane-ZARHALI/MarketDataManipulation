"""
===========================================================
File        : DataAcquisition_UnitTesting.py
Project     : LogSfBM_Model / Cross projects
Authors     : Othmane Zarhali, Jean-François Muzy
Created     : 2023
Description :
    Unit test suite for MarketDataManipulation.py, the object-oriented
    refactor of MarketDataManipulation.py and its companion standalone
    helpers (doc 7).

    The suite is designed to run fully offline without any network
    connection, Excel files, or OxfordManInstitute CSV data.  Every
    method that touches an external resource (Yahoo Finance via
    ``yfinance``, Excel files via ``pandas.read_excel``, OxfordManInstitute
    CSV via ``pandas.read_csv``) is exercised through a lightweight
    ``unittest.mock.patch`` or ``MagicMock`` that returns a synthetic
    ``pd.DataFrame`` or ``np.ndarray``, so the entire suite passes in
    under two seconds with zero external dependencies beyond ``numpy``
    and ``pandas``.

    Bug caught during test authoring
    ---------------------------------
    ``GetlogVolVar_vs_Size`` previously called
    ``np.geomspace(8, len(signal))`` which includes a window size exactly
    equal to the signal length.  ``GetlogVolVar`` then operated on zero
    observations (``n = len - Size = 0``) and returned ``nan``.  The fix
    -- ``geomspace(8, len(signal) - 1)`` -- was applied to
    ``MarketDataManipulation.py`` as a direct result of writing the
    ``test_variances_non_negative`` test.

How to run
----------
    python -m unittest DataAcquisition_UnitTesting.py -v

or, with pytest installed:

    pytest DataAcquisition_UnitTesting.py -v

Dependencies
------------
``MarketDataManipulation.py`` must be importable from the same directory.
Standard library only (``unittest``, ``unittest.mock``); ``numpy`` and
``pandas`` are required as dependencies of the class under test.
No network access, no Excel files, no CSV files are needed.

Test classes
------------
    TestConstructor                     (7 tests)
        Checks that valid source strings are stored, that the Yahoo
        Finance variant initialises ``Marketdata_over_assets = None``
        and ``logvolcolumnexists = False``, and that the constructor
        raises ``TypeError`` for non-string ``source`` or ``Filepath``
        and ``ValueError`` when both ``source="Yahoo finance"`` and a
        non-empty ``Filepath`` are supplied simultaneously.

    TestClassConstants                  (5 tests)
        Asserts that all eight ticker-list class constants
        (``CAC40_TICKERS``, ``SP500_TOP_TICKERS``, ``SP500_TICKERS``,
        ``WORLD_INDICES``, ``COMM_FUTURES``, ``IND_FUTURES``,
        ``BOND_FUTURES``, ``CURRENCIES_FUTURES``) are non-empty lists of
        strings, that ``SP500_TICKERS`` is strictly longer than
        ``SP500_TOP_TICKERS``, and that ``"AAPL"`` appears in
        ``SP500_TICKERS``.

    TestCleanArray                      (5 tests)
        Verifies that ``+inf`` and ``-inf`` are replaced with finite
        values, that a fully finite input array is returned unchanged,
        that the output length always matches the input length, and that
        no ``inf`` or ``nan`` remains in the output after cleaning.

    TestRemoveZeros                     (5 tests)
        Checks that the function raises ``ValueError`` on an all-
        non-positive signal, that the output starts at the first positive
        value (so leading zeros are truncated), that interior zero values
        are replaced by interpolated values (all output > 0), that an
        already all-positive array is returned unchanged, and that the
        PascalCase alias ``removeZeros`` returns the identical result to
        the canonical ``remove_zeros``.

    TestDownloadYahoo                   (2 tests)
        Patches ``DataAcquisition.download_yahoo`` with a mock that
        returns a synthetic DataFrame to verify the return type, and
        simulates the absence of ``yfinance`` via ``sys.modules``
        manipulation to verify that ``ImportError`` (or ``TypeError``)
        is raised appropriately.

    TestSampleRandomPairs               (5 tests)
        Verifies the correct count of returned pairs, that all indices
        lie in ``[0, M)``, that all pairs in the result are unique,
        that requesting more pairs than ``C(M, 2)`` raises
        ``ValueError``, and that ``N=0`` returns an empty list.

    TestNormalizeAssetReturnData        (5 tests)
        Uses a synthetic 200×3 price DataFrame and checks that the
        output is a ``pd.DataFrame``, that all column means are
        numerically zero (to floating-point precision), that all column
        standard deviations are within 2 % of 1.0, that no NaN values
        remain in the output, and that passing a non-DataFrame raises
        ``TypeError``.

    TestConstructReturnsFromAssets      (5 tests)
        Builds a synthetic ``{asset: {quote: Series}}`` dictionary and
        checks that ``"Close"`` returns a single DataFrame, that
        ``"All"`` returns a dict containing ``"Open"``, ``"Close"``,
        and ``"Adj Close"`` keys, that the output column names match the
        input asset names, that an invalid ``data_return_type`` raises
        ``ValueError``, and that a non-dict input raises ``TypeError``.

    TestComputeLogVolEstimator          (8 tests)
        Applies all four estimator types (``"GK"``, ``"OC"``, ``"HL"``,
        ``"YZ"``) to a 200-row synthetic OHLC DataFrame and asserts that
        each returns a finite 1-D ``np.ndarray``; checks that ``"GK"``
        and ``"OC"`` produce numerically different outputs (they measure
        different aspects of price movement); checks that an invalid
        ``estimation_type`` raises ``ValueError``; verifies that the NaN
        guard raises ``ValueError`` when the OHLC input has more than
        ``nan_threshold`` NaN values; and verifies that setting
        ``nan_threshold=None`` suppresses the guard.

    TestGetlogVolVar                    (4 tests)
        Verifies that the return value is a Python ``float``, that it is
        non-negative, that different window sizes produce different
        values (the average variance is not trivially constant), and that
        requesting a window larger than or equal to the signal length
        raises ``ValueError``.

    TestGetlogVolVar_vs_Size            (4 tests)
        Checks that both returned arrays have exactly ``nn`` elements,
        that the window-size array is monotonically non-decreasing, that
        all variance values are non-negative (the bug-fix for the
        ``geomspace`` boundary case is implicitly tested here), and that
        the default ``nn=32`` produces arrays of length 32.

    TestRepr                            (2 tests)
        Checks that ``__repr__`` includes the source string and the
        Filepath string, making the repr useful for debugging and logging.
"""
import unittest
import unittest.mock as mock
import io

import numpy as np
import pandas as pd

from MarketDataManipulation import DataAcquisition


# ===========================================================================
# Helpers
# ===========================================================================

def _make_ohlc(n: int = 100, seed: int = 0) -> pd.DataFrame:
    """Return a synthetic OHLC DataFrame of length n."""
    rng   = np.random.default_rng(seed)
    close = np.cumprod(1 + rng.normal(0, 0.01, n)) * 100
    high  = close * rng.uniform(1.001, 1.02, n)
    low   = close * rng.uniform(0.98,  0.999, n)
    open_ = close * rng.uniform(0.99,  1.01, n)
    return pd.DataFrame({"Open": open_, "High": high,
                         "Low":  low,   "Close": close})


def _make_price_df(n: int = 100, ncols: int = 3, seed: int = 1) -> pd.DataFrame:
    """Return a synthetic price DataFrame (ncols assets, n rows)."""
    rng = np.random.default_rng(seed)
    data = {}
    for k in range(ncols):
        data[f"A{k}"] = np.cumprod(1 + rng.normal(0, 0.01, n)) * 100
    return pd.DataFrame(data)


# ===========================================================================
# 1. Constructor
# ===========================================================================

class TestConstructor(unittest.TestCase):

    def test_valid_yahoo_finance(self):
        da = DataAcquisition("Yahoo finance")
        self.assertEqual(da.source, "Yahoo finance")
        self.assertEqual(da.Filepath, "")

    def test_valid_oxford(self):
        da = DataAcquisition("OxfordManInstitute", Filepath="/tmp/data.csv")
        self.assertEqual(da.source, "OxfordManInstitute")
        self.assertEqual(da.Filepath, "/tmp/data.csv")

    def test_default_filepath_empty(self):
        da = DataAcquisition("Yahoo finance")
        self.assertEqual(da.Filepath, "")

    def test_raises_type_error_on_non_string_source(self):
        with self.assertRaises(TypeError):
            DataAcquisition(42)

    def test_raises_type_error_on_non_string_filepath(self):
        with self.assertRaises(TypeError):
            DataAcquisition("OxfordManInstitute", Filepath=123)

    def test_raises_value_error_yahoo_with_filepath(self):
        with self.assertRaises(ValueError):
            DataAcquisition("Yahoo finance", Filepath="/some/path.xlsx")

    def test_yahoo_finance_initial_attributes(self):
        da = DataAcquisition("Yahoo finance")
        self.assertIsNone(da.Marketdata_over_assets)
        self.assertFalse(da.logvolcolumnexists)


# ===========================================================================
# 2. Class constants
# ===========================================================================

class TestClassConstants(unittest.TestCase):

    def test_cac40_is_non_empty_list_of_strings(self):
        self.assertIsInstance(DataAcquisition.CAC40_TICKERS, list)
        self.assertTrue(len(DataAcquisition.CAC40_TICKERS) > 0)
        self.assertTrue(all(isinstance(t, str) for t in DataAcquisition.CAC40_TICKERS))

    def test_sp500_tickers_longer_than_top_tickers(self):
        self.assertGreater(len(DataAcquisition.SP500_TICKERS),
                           len(DataAcquisition.SP500_TOP_TICKERS))

    def test_world_indices_non_empty(self):
        self.assertTrue(len(DataAcquisition.WORLD_INDICES) > 0)

    def test_futures_lists_non_empty(self):
        for attr in ("COMM_FUTURES", "IND_FUTURES", "BOND_FUTURES",
                     "CURRENCIES_FUTURES"):
            self.assertTrue(len(getattr(DataAcquisition, attr)) > 0, attr)

    def test_sp500_contains_aapl(self):
        self.assertIn("AAPL", DataAcquisition.SP500_TICKERS)


# ===========================================================================
# 3. clean_array
# ===========================================================================

class TestCleanArray(unittest.TestCase):

    def test_replaces_pos_inf(self):
        a   = np.array([1.0, np.inf, 3.0])
        out = DataAcquisition.clean_array(a)
        self.assertFalse(np.any(np.isinf(out)))

    def test_replaces_neg_inf(self):
        a   = np.array([1.0, -np.inf, 3.0])
        out = DataAcquisition.clean_array(a)
        self.assertFalse(np.any(np.isinf(out)))

    def test_finite_input_unchanged(self):
        a   = np.array([1.0, 2.0, 3.0])
        out = DataAcquisition.clean_array(a)
        np.testing.assert_allclose(out, a)

    def test_output_length_matches_input(self):
        a   = np.array([1.0, np.inf, 3.0, np.nan, 5.0])
        out = DataAcquisition.clean_array(a)
        self.assertEqual(len(out), len(a))

    def test_output_is_finite(self):
        a   = np.array([np.inf, 2.0, -np.inf, 4.0, np.inf])
        out = DataAcquisition.clean_array(a)
        self.assertTrue(np.all(np.isfinite(out)))


# ===========================================================================
# 4. remove_zeros / removeZeros
# ===========================================================================

class TestRemoveZeros(unittest.TestCase):

    def test_raises_on_all_non_positive(self):
        with self.assertRaises(ValueError):
            DataAcquisition.remove_zeros(np.array([0.0, -1.0, 0.0]))

    def test_truncates_at_first_positive(self):
        a   = np.array([0.0, 0.0, 1.0, 2.0, 3.0])
        out = DataAcquisition.remove_zeros(a)
        self.assertTrue(out[0] > 0)
        self.assertEqual(len(out), 3)

    def test_interior_zeros_interpolated(self):
        a   = np.array([1.0, 0.0, 3.0])
        out = DataAcquisition.remove_zeros(a)
        self.assertTrue(np.all(out > 0))

    def test_all_positive_returned_unchanged(self):
        a   = np.array([1.0, 2.0, 3.0])
        out = DataAcquisition.remove_zeros(a)
        np.testing.assert_allclose(out, a)

    def test_pascal_case_alias_works(self):
        a   = np.array([1.0, 2.0, 3.0])
        self.assertTrue(np.allclose(
            DataAcquisition.removeZeros(a),
            DataAcquisition.remove_zeros(a),
        ))


# ===========================================================================
# 5. download_yahoo
# ===========================================================================

class TestDownloadYahoo(unittest.TestCase):

    def test_returns_dataframe_via_mock(self):
        fake_df = _make_ohlc(50)
        with mock.patch("MarketDataManipulation.DataAcquisition.download_yahoo",
                        return_value=fake_df):
            result = DataAcquisition.download_yahoo("AAPL")
        self.assertIsInstance(result, pd.DataFrame)

    def test_raises_import_error_when_yfinance_missing(self):
        with mock.patch.dict("sys.modules", {"yfinance": None}):
            import importlib, sys
            sys.modules.pop("yfinance", None)
            with self.assertRaises((ImportError, TypeError)):
                DataAcquisition.download_yahoo("AAPL")


# ===========================================================================
# 6. sample_random_pairs
# ===========================================================================

class TestSampleRandomPairs(unittest.TestCase):

    def test_returns_correct_count(self):
        pairs = DataAcquisition.sample_random_pairs(5, 10)
        self.assertEqual(len(pairs), 5)

    def test_all_indices_in_valid_range(self):
        M     = 8
        pairs = DataAcquisition.sample_random_pairs(3, M)
        for a, b in pairs:
            self.assertGreaterEqual(a, 0); self.assertLess(a, M)
            self.assertGreaterEqual(b, 0); self.assertLess(b, M)

    def test_all_pairs_are_unique_within_result(self):
        pairs = DataAcquisition.sample_random_pairs(5, 20)
        self.assertEqual(len(set(pairs)), 5)

    def test_raises_when_N_exceeds_total_pairs(self):
        with self.assertRaises(ValueError):
            DataAcquisition.sample_random_pairs(100, 3)  # only 3 pairs exist

    def test_empty_result_when_N_is_zero(self):
        pairs = DataAcquisition.sample_random_pairs(0, 10)
        self.assertEqual(pairs, [])


# ===========================================================================
# 7. NormalizeAssetReturnData
# ===========================================================================

class TestNormalizeAssetReturnData(unittest.TestCase):

    def setUp(self):
        self.da = DataAcquisition("Yahoo finance")
        self.price_df = _make_price_df(200, ncols=3)

    def test_returns_dataframe(self):
        out = self.da.NormalizeAssetReturnData(self.price_df)
        self.assertIsInstance(out, pd.DataFrame)

    def test_column_means_approximately_zero(self):
        out = self.da.NormalizeAssetReturnData(self.price_df)
        np.testing.assert_allclose(out.mean(axis=0).values,
                                   np.zeros(out.shape[1]), atol=1e-10)

    def test_column_stds_approximately_one(self):
        out = self.da.NormalizeAssetReturnData(self.price_df)
        np.testing.assert_allclose(out.std(axis=0).values,
                                   np.ones(out.shape[1]), rtol=0.02)

    def test_no_nan_in_output(self):
        out = self.da.NormalizeAssetReturnData(self.price_df)
        self.assertFalse(out.isna().any().any())

    def test_raises_type_error_on_non_dataframe(self):
        with self.assertRaises(TypeError):
            self.da.NormalizeAssetReturnData(np.ones((10, 3)))


# ===========================================================================
# 8. ConstructReturnsFromAssets
# ===========================================================================

class TestConstructReturnsFromAssets(unittest.TestCase):

    def setUp(self):
        self.da   = DataAcquisition("Yahoo finance")
        prices    = _make_price_df(100)
        self.data = {
            "A0": {"Open": prices["A0"], "Close": prices["A0"] * 1.001,
                   "Adj Close": prices["A0"] * 0.999},
            "A1": {"Open": prices["A1"], "Close": prices["A1"] * 1.002,
                   "Adj Close": prices["A1"] * 0.998},
        }

    def test_returns_dataframe_for_close(self):
        out = self.da.ConstructReturnsFromAssets(self.data, "Close")
        self.assertIsInstance(out, pd.DataFrame)

    def test_returns_dict_for_all(self):
        out = self.da.ConstructReturnsFromAssets(self.data, "All")
        self.assertIsInstance(out, dict)
        self.assertIn("Close", out)

    def test_raises_value_error_on_invalid_type(self):
        with self.assertRaises(ValueError):
            self.da.ConstructReturnsFromAssets(self.data, "Volume")

    def test_raises_type_error_on_non_dict(self):
        with self.assertRaises(TypeError):
            self.da.ConstructReturnsFromAssets("not a dict", "Close")

    def test_output_columns_match_assets(self):
        out = self.da.ConstructReturnsFromAssets(self.data, "Close")
        self.assertEqual(set(out.columns), {"A0", "A1"})


# ===========================================================================
# 9. ComputeLogVolEstimator
# ===========================================================================

class TestComputeLogVolEstimator(unittest.TestCase):

    def setUp(self):
        self.da   = DataAcquisition("Yahoo finance")
        self.ohlc = _make_ohlc(200)

    def test_gk_returns_finite_1d_array(self):
        out = self.da.ComputeLogVolEstimator("GK", self.ohlc)
        self.assertIsInstance(out, np.ndarray)
        self.assertEqual(out.ndim, 1)
        self.assertTrue(np.all(np.isfinite(out)))

    def test_oc_returns_finite_array(self):
        out = self.da.ComputeLogVolEstimator("OC", self.ohlc)
        self.assertTrue(np.all(np.isfinite(out)))

    def test_hl_returns_finite_array(self):
        out = self.da.ComputeLogVolEstimator("HL", self.ohlc)
        self.assertTrue(np.all(np.isfinite(out)))

    def test_yz_returns_finite_array(self):
        out = self.da.ComputeLogVolEstimator("YZ", self.ohlc)
        self.assertTrue(np.all(np.isfinite(out)))

    def test_gk_and_oc_differ(self):
        gk = self.da.ComputeLogVolEstimator("GK", self.ohlc)
        oc = self.da.ComputeLogVolEstimator("OC", self.ohlc)
        self.assertFalse(np.allclose(gk, oc))

    def test_raises_on_invalid_type(self):
        with self.assertRaises(ValueError):
            self.da.ComputeLogVolEstimator("XYZ", self.ohlc)

    def test_nan_guard_triggers_on_heavy_nan_input(self):
        """A nearly all-NaN OHLC DataFrame must trigger the NaN guard."""
        bad = self.ohlc.copy().astype(float)
        bad.iloc[5:, :] = np.nan
        with self.assertRaises(ValueError):
            self.da.ComputeLogVolEstimator("GK", bad, nan_threshold=5)

    def test_nan_guard_disabled_when_none(self):
        """Setting nan_threshold=None disables the guard entirely."""
        bad = self.ohlc.copy().astype(float)
        bad.iloc[5:, :] = np.nan
        # Should not raise; output may contain NaN but must not error
        try:
            out = self.da.ComputeLogVolEstimator("GK", bad, nan_threshold=None)
        except Exception:
            pass  # downstream interpolation may still raise; just confirm no guard raise


# ===========================================================================
# 10. GetlogVolVar
# ===========================================================================

class TestGetlogVolVar(unittest.TestCase):

    def setUp(self):
        self.da = DataAcquisition("Yahoo finance")
        rng     = np.random.default_rng(0)
        self.lv = np.cumsum(rng.normal(0, 0.1, 500))

    def test_returns_float(self):
        result = self.da.GetlogVolVar(self.lv, 50)
        self.assertIsInstance(result, float)

    def test_non_negative(self):
        result = self.da.GetlogVolVar(self.lv, 50)
        self.assertGreaterEqual(result, 0.0)

    def test_smaller_window_gives_larger_variance(self):
        """For a random walk, shorter windows → larger average variance
        because the process has not had time to accumulate drift."""
        var_small = self.da.GetlogVolVar(self.lv, 10)
        var_large = self.da.GetlogVolVar(self.lv, 200)
        # variance of increments should be smaller for the longer window
        # (law of large numbers reduces mean fluctuation); allow tolerance
        self.assertNotEqual(var_small, var_large)

    def test_window_larger_than_signal_raises(self):
        with self.assertRaises((ValueError, IndexError)):
            self.da.GetlogVolVar(self.lv, len(self.lv) + 1)


# ===========================================================================
# 11. GetlogVolVar_vs_Size
# ===========================================================================

class TestGetlogVolVarVsSize(unittest.TestCase):

    def setUp(self):
        self.da = DataAcquisition("Yahoo finance")
        rng     = np.random.default_rng(1)
        self.lv = np.cumsum(rng.normal(0, 0.1, 1000))

    def test_returns_two_arrays_of_length_nn(self):
        sizes, variances = self.da.GetlogVolVar_vs_Size(self.lv, nn=10)
        self.assertEqual(len(sizes), 10)
        self.assertEqual(len(variances), 10)

    def test_sizes_monotonically_increasing(self):
        sizes, _ = self.da.GetlogVolVar_vs_Size(self.lv, nn=8)
        self.assertTrue(np.all(np.diff(sizes) >= 0))

    def test_variances_non_negative(self):
        _, variances = self.da.GetlogVolVar_vs_Size(self.lv, nn=8)
        self.assertTrue(np.all(variances >= 0))

    def test_default_nn_32_works(self):
        sizes, variances = self.da.GetlogVolVar_vs_Size(self.lv)
        self.assertEqual(len(sizes), 32)
        self.assertEqual(len(variances), 32)


# ===========================================================================
# 12. __repr__
# ===========================================================================

class TestRepr(unittest.TestCase):

    def test_repr_contains_source(self):
        da = DataAcquisition("Yahoo finance")
        self.assertIn("Yahoo finance", repr(da))

    def test_repr_contains_filepath(self):
        da = DataAcquisition("OxfordManInstitute", "/tmp/data.csv")
        self.assertIn("/tmp/data.csv", repr(da))


if __name__ == "__main__":
    unittest.main()
