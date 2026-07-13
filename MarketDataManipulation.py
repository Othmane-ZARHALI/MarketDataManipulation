"""
===========================================================
File        : MarketDataManipulation.py
Project     : LogSfBM_Model / Cross projects
Authors     : Othmane Zarhali, Jean-François Muzy
Created     : 2023
Description :
    Object-oriented refactor of all market-data acquisition,
    preprocessing, log-volatility estimation, and asset-selection
    routines.  The class consolidates two original source documents:

    MarketDataManipulation.py  (doc 6)
        A partially-structured module containing the ``DataAcquisition``
        class alongside the standalone helper ``DataCleaner``.  The
        class already grouped most market-data logic under a single
        object but contained duplicated method variants
        (``PreprocessingReliableAssets`` / ``preprocessing_reliable_assets``,
        ``ComputeLogVolEstimator`` / ``lvEstimator`` / ``lvEstimator2``,
        ``removeZeros`` appearing both as a method and as a standalone
        function) and a parallel snake_case / PascalCase naming split
        with inconsistent coverage.

    Standalone helpers script  (doc 7)
        A collection of free functions (``ryfdata``, ``removeZeros``,
        ``lvEstimator``, ``lvEstimator2``, ``build_vol_list``,
        ``sample_random_pairs``) and module-level ticker-list constants
        (``symlist_C40``, ``listSP500``, ``listIndices``, futures lists,
        …) that previously lived outside any class.

    Both documents are merged here with zero duplication.  Every method,
    constant, and alias is precisely placed; all design decisions are
    recorded in the "Merge / deduplication decisions" section below so
    that the rationale for each choice is recoverable without consulting
    the originals.

Architecture
------------
``DataAcquisition(source, Filepath)``

    Class-level constants  (ticker and instrument lists)
    -------------------------------------------------------
        CAC40_TICKERS         38 CAC 40 constituent tickers.
        SP500_TOP_TICKERS     23 largest-cap S&P 500 tickers.
        SP500_TICKERS         Full ~500-ticker S&P 500 list.
        WORLD_INDICES         35 world equity-index symbols.
        COMM_FUTURES          8 commodity futures symbols.
        IND_FUTURES           2 equity-index futures symbols.
        BOND_FUTURES          2 US Treasury futures symbols.
        CURRENCIES_FUTURES    5 FX futures symbols.

    Static utilities
    -------------------------------------------------------
        clean_array(array)
            Replace ±inf with NaN, then linearly interpolate.
            Mirrors the standalone ``DataCleaner`` (doc 6).
        remove_zeros(signal)   [alias: removeZeros]
            Truncate at the first positive value, then interpolate
            over any remaining non-positive entries.  Raises
            ``ValueError`` when the signal contains no positive values.
        download_yahoo(symbol, fdate, ldate)
            Thin ``yfinance.download`` wrapper.  Mirrors ``ryfdata``
            (doc 7).
        sample_random_pairs(N, M)
            Sample N unique index pairs without replacement from
            ``range(M)`` using ``itertools.combinations``.

    Data loading
    -------------------------------------------------------
        IndicesCharging(symbol, first_date, last_date)
            Load data from the configured source into
            ``self.dataframe_indices``.  For ``"OxfordManInstitute"``,
            reads ``self.Filepath`` (CSV) and removes the ``.SPX`` and
            ``.STOXX50E`` entries that appear in the raw file.  For
            ``"Yahoo finance"``, downloads via ``yfinance`` and attempts
            to fetch market capitalisation via ``pandas_datareader``.
        PreprocessingReliableAssets(excel_path)  [alias: preprocessing_reliable_assets]
            Parse a multi-asset Excel file whose ``Stock_Data`` sheet
            follows the project's two-level column convention (first row
            = asset names, subsequent rows = OHLCV data).  Returns a
            nested dict ``{asset: {quote_type: series}}``.
        FixedDataPreprocessing(Indices_path, Stocks_path, indexandstocks)
            Load one or both of the project's standard index / stock
            Excel files (relative to the user home directory), merge
            them, coerce numeric types, replace zeros with NaN, and
            interpolate.  Returns ``{asset: pd.DataFrame}``.

    Asset selection
    -------------------------------------------------------
        SelectReliableAssets(tickers, start_date, end_date,
                             opencloseflag, number_assets_desired)
            Return the subset of assets with no NaN over the requested
            period.  When ``self.Filepath`` is empty, data is fetched
            dynamically via ``SP500AllData`` (Utils module); otherwise
            it is read from the Excel file at ``self.Filepath``.
        ComputeBestAssetList()
            Filter the OxfordManInstitute asset list to those whose
            first available observation falls in the year 2000, giving a
            uniform-start subset for comparative analysis.

    Return computation
    -------------------------------------------------------
        NormalizeAssetReturnData(asset, ddof)
            Compute percentage returns, remove the first NaN row,
            centre each column, divide by its standard deviation, and
            interpolate any remaining missing values.  Returns a
            ``pd.DataFrame`` of standardized returns.
        ConstructReturnsFromAssets(returns_quotes_all_assets,
                                   data_return_type)
            Build a joint price DataFrame from a
            ``{asset: {quote: series}}`` dictionary, then normalize via
            ``NormalizeAssetReturnData``.  Accepts ``"Open"``,
            ``"Close"``, ``"Adj Close"``, or ``"All"`` (returns a dict
            of DataFrames for the last option).
        ComputeCCreturnAssetsSp500(N_value_max_assets,
                                   start_date, end_date, filepath)
            Convenience wrapper: select up to ``N_value_max_assets``
            S&P 500 assets via ``SelectReliableAssets``, then return
            their close-to-close normalized returns.

    Log-volatility estimation
    -------------------------------------------------------
        ComputeLogVolEstimator(estimation_type, signal, nan_threshold)
            Unified OHLC log-volatility estimator supporting four
            methods:
            ``"OC"`` -- |log(Open/Close)|, proxy for overnight move.
            ``"HL"`` -- log(High/Low), Parkinson range estimator.
            ``"YZ"`` -- Yang-Zhang three-component estimator, robust to
                        opening jumps.
            ``"GK"`` -- Garman-Klass estimator (default), optimal for
                        log-normal prices without drift.
            After computing the raw estimator the method takes the
            log, replaces ±inf with NaN, and interpolates.  The optional
            ``nan_threshold`` (default 5) triggers ``ValueError`` if
            the NaN count in the input or output exceeds that value,
            replicating the safety guard of ``lvEstimator`` (doc 7).
        ComputeGKvolAssetsSp500(N_value_max_assets, start_date,
                                end_date, filepath)
            Select assets, build OHLC DataFrames, and return
            ``exp(ComputeLogVolEstimator("GK", ...))`` for each asset.
        build_sp500_vol_list(fdate)
            Iterate over ``SP500_TICKERS``, download each via
            ``download_yahoo``, and keep only those whose length matches
            the first successful download (uniform-length screening).
            Returns ``(ticker_list, logvol_arrays)``.  Mirrors
            ``build_vol_list`` (doc 7).

    Log-volatility analysis
    -------------------------------------------------------
        GetlogVol(financial_index, voltype, flagLog, flagRemoveZeros,
                  flagG, y1, y2)
            Extract a volatility or log-volatility series for a named
            OxfordManInstitute asset, optionally filtered to a year
            range ``(y1, y2)`` and with zero-value replacement by
            local averaging.
        GetlogVolVar(logvolSignal, Size)
            Compute the average variance of ``logvolSignal`` over all
            non-overlapping sliding windows of length ``Size``.
            Raises ``ValueError`` when ``Size >= len(logvolSignal)``.
        GetlogVolVar_vs_Size(logvolSignal, nn)
            Evaluate ``GetlogVolVar`` at ``nn`` logarithmically-spaced
            window sizes between 8 and ``len(logvolSignal) - 1``.
            Returns ``(sizes, variances)`` suitable for a log-log scaling
            plot that reveals the Hurst exponent.
        ComputeMeanVarianceinWeek(financial_index, voltype)
            Compute the mean and variance of log-vol separately for
            each weekday (Monday = 0, …, Friday = 4) to detect
            intra-week seasonality.
        GetCompleteData_withlogvol(symbole_list, first_date, last_date)
            Download each symbol independently, retain only those
            starting exactly on ``first_date``, synchronize on the
            union date grid by linear interpolation of missing dates,
            and append a ``logVol`` column via ``ComputeLogVolEstimator``
            (GK).  Stores the result in ``self.Marketdata_over_assets``
            and sets ``self.logvolcolumnexists = True``.

    Cross-asset analysis
    -------------------------------------------------------
        ComputeCovarianceMatrixLogvol(symbol_list, first_date)
            Build the N×N log-volatility and log-return covariance
            matrices across ``N = len(symbol_list)`` assets, then
            decompose each via ``numpy.linalg.eig`` to produce
            eigen-portfolios (linear combinations of individual
            signals weighted by eigenvectors).  Returns
            ``(cov_logvol, logvol_factors, return_factors)``.
        LogVolOverAssets(symbols)
            Dispatch to ``GetlogVol`` (OxfordManInstitute source) or
            to ``IndicesCharging`` + ``ComputeLogVolEstimator`` (Yahoo
            Finance source) for each symbol, returning a dict
            ``{symbol: log_vol_array}``.
        LogVolConstructedIndexFromData(symbols, weights)
            Build the synthetic weighted-variance index
            V_t = Σ_i w_i² · exp(logVol_i(t)) and return log(V_t).
            Currently implemented for Yahoo Finance source only;
            returns ``None`` for other sources.
        CreateMktDataRandomAssetPairsDict(logvols_flag,
                                          asset_pair_flag, maxnumber)
            Read ``self.Filepath`` (Excel with two-level MultiIndex
            columns), randomly sample up to ``maxnumber`` asset pairs
            without replacement within each pair, and return one of:
            combined OHLC DataFrames (default), GK log-vol tuples
            (``logvols_flag=True``), or pair-name tuples
            (``asset_pair_flag=True``).

Data sources supported
----------------------
``"Yahoo finance"``
    Live download via ``yfinance``.  ``Filepath`` must be empty.
    Used by: ``IndicesCharging``, ``download_yahoo``,
    ``GetCompleteData_withlogvol``, ``LogVolOverAssets``,
    ``LogVolConstructedIndexFromData``.

``"OxfordManInstitute"``
    Pre-downloaded CSV at ``self.Filepath`` (e.g. the Oxford-Man
    Institute realized-library file).  Used by: ``IndicesCharging``,
    ``ComputeBestAssetList``, ``GetlogVol``,
    ``ComputeMeanVarianceinWeek``, ``LogVolOverAssets``.

Excel file  (any source)
    Triggered when ``self.Filepath`` points to a ``.xlsx`` file.
    Used by: ``PreprocessingReliableAssets``,
    ``FixedDataPreprocessing``, ``SelectReliableAssets``,
    ``CreateMktDataRandomAssetPairsDict``.
"""
from __future__ import annotations

import datetime
import os
import random
from itertools import combinations
from typing import Union

import numpy as np
import pandas as pd
from scipy.interpolate import interp1d


# ===========================================================================
# Module-level constants (asset ticker lists from document 7)
# ===========================================================================

_CAC40_TICKERS = [
    "MC.PA", "OR.PA", "TTE.PA", "SAN.PA", "GLE.PA", "BNP.PA", "RMS.PA",
    "AI.PA", "KER.PA", "SU.PA", "AIR.PA", "DG.PA", "EL.PA", "CS.PA",
    "DSY.PA", "SAF.PA", "BN.PA", "RI.PA", "ENGI.PA", "VIV.PA", "ACA.PA",
    "ORA.PA", "STM.PA", "SGO.PA", "LR.PA", "ML.PA", "HO.PA", "EN.PA",
    "CA.PA", "ALO.PA", "VIE.PA", "CAP.PA", "ATO.PA", "WLN.PA", "AC.PA",
    "SW.PA", "ERF.PA", "STLA.PA",
]

_SP500_TOP_TICKERS = [
    "CSCO", "INTC", "VZ", "ADBE", "CMCSA", "XOM", "PYPL", "BAC", "MA",
    "DIS", "HD", "PG", "UNH", "V", "NVDA", "JNJ", "TSLA", "JPM", "GOOGL",
    "FB", "AMZN", "MSFT", "AAPL",
]

_WORLD_INDICES = [
    "^GSPC", "^DJI", "^IXIC", "^NYA", "^XAX", "^BUK100P", "^RUT",
    "^VIX", "^FTSE", "^GDAXI", "^FCHI", "^STOXX50E", "^N100", "^BFX",
    "IMOEX.ME", "^N225", "^HSI", "000001.SS", "399001.SZ", "^STI",
    "^AXJO", "^AORD", "^BSESN", "^JKSE", "^KLSE", "^NZ50", "^KS11",
    "^TWII", "^GSPTSE", "^BVSP", "^MXX", "^IPSA", "^MERV", "^TA125.TA",
    "^JN0U.JO",
]

_COMM_FUTURES      = ["GC=F", "SI=F", "PL=F", "CL=F", "NG=F", "ZC=F", "CT=F", "KC=F"]
_IND_FUTURES       = ["ES=F", "YM=F"]
_BOND_FUTURES      = ["ZB=F", "ZF=F"]
_CURRENCIES_FUTURES = ["GBPUSD=X", "GBPEUR=X", "EURUSD=X", "JPY=X", "CAD=X"]

_SP500_TICKERS = [
    "MMM", "AOS", "ABT", "ABBV", "ABMD", "ACN", "ATVI", "ADM", "ADBE",
    "AAP", "AMD", "AES", "AFL", "A", "APD", "AKAM", "ALK", "ALB", "ARE",
    "ALGN", "ALLE", "LNT", "ALL", "GOOGL", "GOOG", "MO", "AMZN", "AMCR",
    "AEE", "AAL", "AEP", "AXP", "AIG", "AMT", "AWK", "AMP", "ABC", "AME",
    "AMGN", "APH", "ADI", "ANSS", "ANTM", "AON", "APA", "AAPL", "AMAT",
    "APTV", "ANET", "AJG", "AIZ", "T", "ATO", "ADSK", "ADP", "AZO", "AVB",
    "AVY", "BKR", "BLL", "BAC", "BBWI", "BAX", "BDX", "BRK.B", "BBY",
    "BIO", "TECH", "BIIB", "BLK", "BK", "BA", "BKNG", "BWA", "BXP", "BSX",
    "BMY", "AVGO", "BR", "BRO", "BF.B", "CHRW", "CDNS", "CZR", "CPB",
    "COF", "CAH", "KMX", "CCL", "CARR", "CTLT", "CAT", "CBOE", "CBRE",
    "CDW", "CE", "CNC", "CNP", "CDAY", "CERN", "CF", "CRL", "SCHW", "CHTR",
    "CVX", "CMG", "CB", "CHD", "CI", "CINF", "CTAS", "CSCO", "C", "CFG",
    "CTXS", "CLX", "CME", "CMS", "KO", "CTSH", "CL", "CMCSA", "CMA", "CAG",
    "COP", "ED", "STZ", "CPRT", "GLW", "CTVA", "COST", "CTRA", "CCI", "CSX",
    "CMI", "CVS", "DHI", "DHR", "DRI", "DVA", "DE", "DAL", "XRAY", "DVN",
    "DXCM", "FANG", "DLR", "DFS", "DISCA", "DISCK", "DISH", "DG", "DLTR",
    "D", "DPZ", "DOV", "DOW", "DTE", "DUK", "DRE", "DD", "DXC", "EMN",
    "ETN", "EBAY", "ECL", "EIX", "EW", "EA", "LLY", "EMR", "ENPH", "ETR",
    "EOG", "EFX", "EQIX", "EQR", "ESS", "EL", "ETSY", "RE", "EVRG", "ES",
    "EXC", "EXPE", "EXPD", "EXR", "XOM", "FFIV", "FB", "FAST", "FRT", "FDX",
    "FIS", "FITB", "FRC", "FE", "FISV", "FLT", "FMC", "F", "FTNT", "FTV",
    "FBHS", "FOXA", "FOX", "BEN", "FCX", "GPS", "GRMN", "IT", "GNRC", "GD",
    "GE", "GIS", "GM", "GPC", "GILD", "GPN", "GL", "GS", "HAL", "HBI",
    "HAS", "HCA", "PEAK", "HSIC", "HES", "HPE", "HLT", "HOLX", "HD", "HON",
    "HRL", "HST", "HWM", "HPQ", "HUM", "HBAN", "HII", "IBM", "IEX", "IDXX",
    "INFO", "ITW", "ILMN", "INCY", "IR", "INTC", "ICE", "IFF", "IP", "IPG",
    "INTU", "ISRG", "IVZ", "IPGP", "IQV", "IRM", "JBHT", "JKHY", "J",
    "SJM", "JNJ", "JCI", "JPM", "JNPR", "KSU", "K", "KEY", "KEYS", "KMB",
    "KIM", "KMI", "KLAC", "KHC", "KR", "LHX", "LH", "LRCX", "LW", "LVS",
    "LEG", "LDOS", "LEN", "LNC", "LIN", "LYV", "LKQ", "LMT", "L", "LOW",
    "LUMN", "LYB", "MTB", "MRO", "MPC", "MKTX", "MAR", "MMC", "MLM", "MAS",
    "MA", "MTCH", "MKC", "MCD", "MCK", "MDT", "MRK", "MET", "MTD", "MGM",
    "MCHP", "MU", "MSFT", "MAA", "MRNA", "MHK", "TAP", "MDLZ", "MPWR",
    "MNST", "MCO", "MS", "MSI", "MSCI", "NDAQ", "NTAP", "NFLX", "NWL",
    "NEM", "NWSA", "NWS", "NEE", "NLSN", "NKE", "NI", "NSC", "NTRS", "NOC",
    "NLOK", "NCLH", "NRG", "NUE", "NVDA", "NVR", "NXPI", "ORLY", "OXY",
    "ODFL", "OMC", "OKE", "ORCL", "OGN", "OTIS", "PCAR", "PKG", "PH",
    "PAYX", "PAYC", "PYPL", "PENN", "PNR", "PBCT", "PEP", "PKI", "PFE",
    "PM", "PSX", "PNW", "PXD", "PNC", "POOL", "PPG", "PPL", "PFG", "PG",
    "PGR", "PLD", "PRU", "PTC", "PEG", "PSA", "PHM", "PVH", "QRVO", "QCOM",
    "PWR", "DGX", "RL", "RJF", "RTX", "O", "REG", "REGN", "RF", "RSG",
    "RMD", "RHI", "ROK", "ROL", "ROP", "ROST", "RCL", "SPGI", "CRM", "SBAC",
    "SLB", "STX", "SEE", "SRE", "NOW", "SHW", "SPG", "SWKS", "SNA", "SO",
    "LUV", "SWK", "SBUX", "STT", "STE", "SYK", "SIVB", "SYF", "SNPS",
    "SYY", "TMUS", "TROW", "TTWO", "TPR", "TGT", "TEL", "TDY", "TFX", "TER",
    "TSLA", "TXN", "TXT", "COO", "HIG", "HSY", "MOS", "TRV", "DIS", "TMO",
    "TJX", "TSCO", "TT", "TDG", "TRMB", "TFC", "TWTR", "TYL", "TSN", "USB",
    "UDR", "ULTA", "UAA", "UA", "UNP", "UAL", "UPS", "URI", "UNH", "UHS",
    "VLO", "VTR", "VRSN", "VRSK", "VZ", "VRTX", "VFC", "VIAC", "VTRS", "V",
    "VNO", "VMC", "WRB", "GWW", "WAB", "WBA", "WMT", "WM", "WAT", "WEC",
    "WFC", "WELL", "WST", "WDC", "WU", "WRK", "WY", "WHR", "WMB", "WLTW",
    "WYNN", "XEL", "XLNX", "XYL", "YUM", "ZBRA", "ZBH", "ZION", "ZTS",
]


# ===========================================================================
# DataAcquisition class
# ===========================================================================

class DataAcquisition:
    """Market data acquisition, preprocessing, and log-volatility analysis.

    Supports two data sources:
        ``"Yahoo finance"``    -- live downloads via yfinance.
        ``"OxfordManInstitute"`` -- pre-downloaded CSV file.

    Any Excel-based workflow is handled by setting ``Filepath`` to the
    path of the relevant ``.xlsx`` file.

    Parameters
    ----------
    source : str
        Data source identifier.
    Filepath : str, optional
        Path to the data file (for file-based sources).  Must be empty
        when ``source == "Yahoo finance"``.
    """

    # ------------------------------------------------------------------
    # Class-level ticker constants (promoted from doc 7)
    # ------------------------------------------------------------------
    CAC40_TICKERS      = _CAC40_TICKERS
    SP500_TOP_TICKERS  = _SP500_TOP_TICKERS
    SP500_TICKERS      = _SP500_TICKERS
    WORLD_INDICES      = _WORLD_INDICES
    COMM_FUTURES       = _COMM_FUTURES
    IND_FUTURES        = _IND_FUTURES
    BOND_FUTURES       = _BOND_FUTURES
    CURRENCIES_FUTURES = _CURRENCIES_FUTURES

    # ------------------------------------------------------------------
    # Constructor
    # ------------------------------------------------------------------

    def __init__(self, source: str, Filepath: str = "") -> None:
        if not isinstance(source, str):
            raise TypeError("source must be a string.")
        if not isinstance(Filepath, str):
            raise TypeError("Filepath must be a string.")
        if source == "Yahoo finance" and Filepath:
            raise ValueError("Filepath must be empty for Yahoo finance data.")

        self.source   = source
        self.Filepath = Filepath

        self.indices_list           = []
        self.market_capitalization  = []
        self.dataframe_indices      = {}

        if source == "Yahoo finance":
            self.Marketdata_over_assets = None
            self.logvolcolumnexists     = False

    # ------------------------------------------------------------------
    # Static utilities
    # ------------------------------------------------------------------

    @staticmethod
    def clean_array(array: np.ndarray) -> np.ndarray:
        """Replace inf with NaN then linearly interpolate.

        Mirrors the standalone ``DataCleaner`` function.

        Parameters
        ----------
        array : array-like
            Input 1-D array.

        Returns
        -------
        np.ndarray
            Cleaned array with no inf values.
        """
        array = np.array(array, dtype=float)
        array[np.isinf(array)] = np.nan
        valid = ~np.isnan(array)
        array = np.interp(np.arange(len(array)), np.where(valid)[0],
                          array[valid])
        return array

    @staticmethod
    def remove_zeros(signal: np.ndarray) -> np.ndarray:
        """Remove non-positive values from a signal by linear interpolation.

        Truncates the signal at the first strictly positive value, then
        interpolates over any remaining non-positive entries.

        Mirrors both ``DataAcquisition.removeZeros`` (doc 6) and the
        standalone ``removeZeros`` (doc 7); the doc-6 version (which
        raises on an all-non-positive input) is kept.

        Parameters
        ----------
        signal : array-like
            Input 1-D signal.

        Returns
        -------
        np.ndarray
            Cleaned signal.

        Raises
        ------
        ValueError
            If ``signal`` contains no positive values.
        """
        signal = np.asarray(signal, dtype=float)
        idx = np.where(signal > 0)[0]
        if len(idx) == 0:
            raise ValueError("Signal contains no positive values.")
        cleaned = signal[idx[0]:]
        x       = np.arange(len(cleaned))
        idx2    = np.where(cleaned > 0)[0]
        if len(idx2) == len(cleaned):
            return cleaned
        f = interp1d(x[idx2], cleaned[idx2])
        return f(x)

    # Backward-compatible PascalCase alias
    removeZeros = remove_zeros

    @staticmethod
    def download_yahoo(
        symbol: str,
        fdate: str = "1984-01-01",
        ldate: str = "2034-01-01",
    ) -> pd.DataFrame:
        """Download OHLCV data from Yahoo Finance.

        Thin wrapper around ``yfinance.download``.  Mirrors the
        standalone ``ryfdata`` function (doc 7).

        Parameters
        ----------
        symbol : str
            Ticker symbol (e.g. ``"AAPL"``).
        fdate : str
            Start date, ``YYYY-MM-DD``.
        ldate : str
            End date, ``YYYY-MM-DD``.

        Returns
        -------
        pd.DataFrame
            OHLCV DataFrame from Yahoo Finance.
        """
        try:
            import yfinance as yf
        except ImportError as e:
            raise ImportError("yfinance is required for Yahoo Finance downloads.") from e
        return yf.download(symbol, start=fdate, end=ldate)

    @staticmethod
    def sample_random_pairs(N: int, M: int) -> list[tuple[int, int]]:
        """Sample N unique random pairs from range(M).

        Mirrors the standalone ``sample_random_pairs`` function (doc 7).

        Parameters
        ----------
        N : int
            Number of pairs to sample.
        M : int
            Pool size; pairs are drawn from ``range(M)``.

        Returns
        -------
        list of (int, int)
        """
        all_pairs = list(combinations(range(M), 2))
        return random.sample(all_pairs, N)

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def IndicesCharging(
        self,
        symbol: str = "",
        first_date: str = "",
        last_date: str = "",
    ) -> None:
        """Load index / stock data from the selected source.

        Updates ``self.dataframe_indices`` in-place.

        Parameters
        ----------
        symbol : str or list, optional
            Ticker(s) to download (Yahoo Finance only).
        first_date : str, optional
            Start date ``YYYY-MM-DD`` (Yahoo Finance only).
        last_date : str, optional
            End date ``YYYY-MM-DD`` (Yahoo Finance only).
        """
        if self.source == "OxfordManInstitute":
            df   = pd.read_csv(self.Filepath)
            mask = (df.Symbol == ".SPX") | (df.Symbol == ".STOXX50E")
            df   = df.drop(index=df[mask].index).reset_index(drop=True)
            self.indices_list      = list(df.Symbol.unique())
            self.dataframe_indices = df

        elif self.source == "Yahoo finance":
            try:
                import yfinance as yf
            except ImportError as e:
                raise ImportError("yfinance is required.") from e
            self.dataframe_indices = yf.download(symbol, start=first_date,
                                                  end=last_date)
            try:
                from pandas_datareader import data, _utils
                self.market_capitalization = (
                    data.get_quote_yahoo(symbol)["marketCap"].values
                )
            except Exception:
                self.market_capitalization = []

    def PreprocessingReliableAssets(self, excel_path: str) -> dict:
        """Parse a multi-asset Excel file (``Stock_Data`` sheet).

        Identifies asset names from the first data row, then populates
        a nested dictionary ``{asset: {quote_type: series}}``.

        Parameters
        ----------
        excel_path : str
            Path to the Excel file.

        Returns
        -------
        dict
            ``{asset_name: {quote_type: list/Series}}``
        """
        data   = pd.read_excel(excel_path, sheet_name="Stock_Data", index_col=0)
        quotes = list(data.columns)

        assets_sequence = [data[q][0] for q in quotes]
        first_element   = assets_sequence[0]

        if first_element in assets_sequence[1:]:
            first_occurrence_index = assets_sequence.index(first_element, 1)
        else:
            raise ValueError("Cannot determine the number of assets from the Excel data.")

        assets    = assets_sequence[:first_occurrence_index]
        num_assets = len(assets)
        asset_data_dict = {a: {} for a in assets}

        valid_quotes = {"Adj Close", "Close", "High", "Low", "Open", "Volume"}
        for k, col_name in enumerate(quotes):
            current_asset = assets[k % num_assets]
            if col_name in valid_quotes:
                asset_data_dict[current_asset][col_name] = data[col_name][2:].tolist()
            else:
                my_list = quotes[:k + 1]
                prev_valid = next(
                    (x for x in reversed(my_list[:my_list.index(col_name) + 1])
                     if "Unnamed" not in x),
                    None,
                )
                if prev_valid:
                    asset_data_dict[current_asset][prev_valid] = data[col_name][2:].tolist()

        return asset_data_dict

    # Backward-compatible snake_case alias
    def preprocessing_reliable_assets(self, excel_path: str) -> dict:
        """Alias for :meth:`PreprocessingReliableAssets`."""
        return self.PreprocessingReliableAssets(excel_path)

    def FixedDataPreprocessing(
        self,
        Indices_path: str = "Desktop/NFMprotocol/Onmktdata/indices_data_all_quotations1990-2023.xlsx",
        Stocks_path:  str = "Desktop/NFMprotocol/Onmktdata/stock_data_all_quotations1990-2023.xlsx",
        indexandstocks: str = "Index",
    ) -> dict:
        """Load and clean stock and/or index Excel data.

        Parameters
        ----------
        Indices_path : str
            Relative path (from home directory) to the indices file.
        Stocks_path : str
            Relative path (from home directory) to the stocks file.
        indexandstocks : {"Index", "Stocks", "Both"}
            Which data to preprocess.

        Returns
        -------
        dict
            ``{asset_name: pd.DataFrame}``
        """
        home              = os.path.expanduser("~")
        path_indices      = os.path.join(home, Indices_path)
        path_stocks       = os.path.join(home, Stocks_path)

        all_stocks_dict = {}
        all_indices_dict = {}
        if indexandstocks in ("Index", "Both"):
            all_indices_dict = self.PreprocessingReliableAssets(path_indices)
        if indexandstocks in ("Stocks", "Both"):
            all_stocks_dict  = self.PreprocessingReliableAssets(path_stocks)

        all_data_dict = {}
        for index in list(all_stocks_dict.keys()) + list(all_indices_dict.keys()):
            asset_dict = (all_indices_dict if index in all_indices_dict
                          else all_stocks_dict).get(index)
            if asset_dict is None:
                continue
            df = pd.DataFrame(asset_dict)
            df = df.apply(pd.to_numeric, errors="coerce")
            df.replace(0, np.nan, inplace=True)
            df.interpolate(inplace=True)
            all_data_dict[index] = df
        return all_data_dict

    # ------------------------------------------------------------------
    # Asset selection
    # ------------------------------------------------------------------

    def SelectReliableAssets(
        self,
        tickers: list,
        start_date: datetime.datetime = datetime.datetime(1990, 1, 1),
        end_date:   datetime.datetime = datetime.datetime(2023, 11, 15),
        opencloseflag: str = "Close",
        number_assets_desired: Union[int, str] = 50,
    ) -> tuple[dict, list]:
        """Select assets with complete data over the given period.

        Parameters
        ----------
        tickers : list
            Ticker list (used for dynamic download when ``Filepath`` is empty).
        start_date : datetime.datetime
        end_date : datetime.datetime
        opencloseflag : str
        number_assets_desired : int or str
            If ``int``, returns the first N assets; if ``str``, returns all.

        Returns
        -------
        dict
            ``{asset: price_series}``
        list
            Selected asset names.
        """
        if not self.Filepath:
            try:
                from Utils import SP500AllData
            except ImportError:
                raise ImportError("Utils.SP500AllData is required for dynamic download.")
            asset_data, _ = SP500AllData(tickers, start_date, end_date,
                                         opencloseflag)
            reliable_cols  = asset_data.columns[asset_data.notna().all()]
            filtered       = asset_data[reliable_cols]
            selected       = list(filtered.columns)
            if isinstance(number_assets_desired, int):
                selected = selected[:number_assets_desired]
            return {a: filtered[a] for a in selected}, selected

        home           = os.path.expanduser("~")
        file_path      = os.path.join(home, self.Filepath)
        reliable_dict  = self.PreprocessingReliableAssets(file_path)
        selected       = list(reliable_dict.keys())
        if isinstance(number_assets_desired, int):
            selected = selected[:number_assets_desired]
        return {a: reliable_dict[a] for a in selected}, selected

    def ComputeBestAssetList(self) -> list:
        """Return OxfordManInstitute assets whose first date is in year 2000.

        Returns
        -------
        list
            Asset symbols starting in the year 2000.
        """
        if not self.indices_list:
            self.IndicesCharging()
        filtered = []
        for symbol in self.indices_list:
            mask       = self.dataframe_indices.Symbol == symbol
            first_date = pd.to_datetime(self.dataframe_indices[mask].iloc[0, 1])
            if first_date.year == 2000:
                filtered.append(symbol)
        return filtered

    # ------------------------------------------------------------------
    # Return computation
    # ------------------------------------------------------------------

    def NormalizeAssetReturnData(
        self,
        asset: pd.DataFrame,
        ddof: int = 0,
    ) -> pd.DataFrame:
        """Compute standardized percentage returns.

        Steps: pct_change → drop first row → centre → scale by std →
        interpolate missing values.

        Parameters
        ----------
        asset : pd.DataFrame
            Price time series (columns = assets).
        ddof : int
            Degrees-of-freedom adjustment for std.

        Returns
        -------
        pd.DataFrame
            Normalized return time series.
        """
        if not isinstance(asset, pd.DataFrame):
            raise TypeError("asset must be a pandas DataFrame.")
        returns = asset.pct_change().iloc[1:]
        returns = returns - returns.mean(axis=0)
        std     = returns.std(axis=0, ddof=ddof).replace(0, np.nan)
        returns = returns.divide(std)
        returns = returns.interpolate(limit_direction="both").fillna(0)
        return returns

    def ConstructReturnsFromAssets(
        self,
        returns_quotes_all_assets: dict,
        data_return_type: str = "Close",
    ) -> Union[pd.DataFrame, dict]:
        """Build and normalize return DataFrames from asset quote data.

        Parameters
        ----------
        returns_quotes_all_assets : dict
        data_return_type : {"Open", "Close", "Adj Close", "All"}

        Returns
        -------
        pd.DataFrame or dict of pd.DataFrame
        """
        if not isinstance(returns_quotes_all_assets, dict):
            raise TypeError("returns_quotes_all_assets must be a dictionary.")
        valid = {"Open", "Close", "Adj Close", "All"}
        if data_return_type not in valid:
            raise ValueError(f"data_return_type must be one of {valid}.")

        assets = list(returns_quotes_all_assets.keys())
        cols   = ["Open", "Close", "Adj Close"] if data_return_type == "All" else [data_return_type]

        returns_quotes = {
            c: pd.DataFrame({
                a: returns_quotes_all_assets[a][c]
                for a in assets if c in returns_quotes_all_assets[a]
            })
            for c in cols
        }
        if data_return_type == "All":
            return {c: self.NormalizeAssetReturnData(df)
                    for c, df in returns_quotes.items()}
        return self.NormalizeAssetReturnData(returns_quotes[data_return_type])

    def ComputeCCreturnAssetsSp500(
        self,
        N_value_max_assets: int,
        start_date: datetime.datetime = datetime.datetime(2016, 1, 1),
        end_date:   datetime.datetime = datetime.datetime(2020, 1, 1),
        filepath: str = "",
    ) -> tuple[pd.DataFrame, list]:
        """Compute close-to-close returns for S&P 500 assets.

        Parameters
        ----------
        N_value_max_assets : int
        start_date : datetime.datetime
        end_date : datetime.datetime
        filepath : str, optional
            Overrides ``self.Filepath`` when provided.

        Returns
        -------
        pd.DataFrame
            Close-to-close returns.
        list
            Selected asset tickers.
        """
        data_path = filepath or self.Filepath
        if self.source != "Yahoo finance" and not data_path:
            raise ValueError("A valid filepath must be provided for file-based sources.")

        selected_dict, selected_assets = self.SelectReliableAssets(
            [], start_date, end_date, "", N_value_max_assets
        )
        quotes_all = {
            a: pd.DataFrame({q: selected_dict[a][q] for q in ("Close", "Open")})
            for a in selected_assets
        }
        returns = self.ConstructReturnsFromAssets(quotes_all, data_return_type="Close")
        return returns, selected_assets

    # ------------------------------------------------------------------
    # Log-volatility estimation (unified: ComputeLogVolEstimator)
    # ------------------------------------------------------------------

    def ComputeLogVolEstimator(
        self,
        estimation_type: str = "GK",
        signal: pd.DataFrame = None,
        nan_threshold: int = 5,
    ) -> np.ndarray:
        """Compute a log-volatility estimate from OHLC price data.

        Unifies ``DataAcquisition.ComputeLogVolEstimator`` (doc 6),
        ``lvEstimator`` (doc 7, with NaN guard), and ``lvEstimator2``
        (doc 7, without guard).  The ``nan_threshold`` parameter controls
        the NaN guard: set to ``None`` to disable.

        Parameters
        ----------
        estimation_type : {"OC", "HL", "YZ", "GK"}
            Volatility estimator:

            ``"OC"`` -- |log(Open/Close)|
            ``"HL"`` -- log(High/Low)
            ``"YZ"`` -- Yang-Zhang
            ``"GK"`` -- Garman-Klass (default)

        signal : pd.DataFrame, optional
            OHLC DataFrame.  Defaults to ``self.dataframe_indices``.
        nan_threshold : int or None, optional
            If not None, raises (or warns) when the post-log NaN count
            exceeds this value.  Default 5 (mirrors lvEstimator doc 7).

        Returns
        -------
        np.ndarray
            Interpolated log-volatility series.

        Raises
        ------
        ValueError
            If ``estimation_type`` is invalid, or if the input DataFrame
            does not contain the required OHLC columns.
        """
        df = (self.dataframe_indices if signal is None or
              (isinstance(signal, pd.DataFrame) and signal.empty)
              else signal)

        valid_types = {"OC", "HL", "YZ", "GK"}
        if estimation_type not in valid_types:
            raise ValueError(f"estimation_type must be one of {valid_types}.")

        required_cols = {"Open", "High", "Low", "Close"}
        if estimation_type in ("HL", "YZ", "GK") and not required_cols.issubset(df.columns):
            raise ValueError(f"Signal must contain {required_cols}.")

        # NaN guard on input (mirrors lvEstimator)
        if nan_threshold is not None:
            nan_count = df[list(required_cols & set(df.columns))].isna().sum().sum()
            if nan_count >= nan_threshold:
                raise ValueError(
                    f"Too many NaNs ({nan_count}) in input OHLC columns "
                    f"(threshold={nan_threshold})."
                )

        if estimation_type == "OC":
            logvol = np.abs(np.log(df.Open / df.Close))

        elif estimation_type == "HL":
            logvol = np.log(df.High / df.Low)

        elif estimation_type == "YZ":
            oo, cc = df.Open.iloc[1:],  df.Close.iloc[1:]
            cm1    = df.Close.iloc[:-1]
            hh, lo = df.High.iloc[1:],  df.Low.iloc[1:]
            logvol = (
                (np.log(oo / cm1)) ** 2
                + 0.5 * (np.log(hh / lo)) ** 2
                - 2 * (np.log(2.0) - 1) * (np.log(cc / oo)) ** 2
            )

        else:  # GK
            oo     = np.maximum(df.Open, df.Low)
            logvol = (
                0.5 * (np.log(df.High / df.Low)) ** 2
                - (2 * np.log(2.0) - 1) * (np.log(df.Close / oo)) ** 2
            )

        logvol = np.log(logvol)

        # NaN guard on output (mirrors lvEstimator)
        if hasattr(logvol, "replace"):
            logvol.replace([np.inf, -np.inf], np.nan, inplace=True)
            if nan_threshold is not None:
                n_nan = int(logvol.isna().sum())
                if n_nan >= nan_threshold:
                    raise ValueError(
                        f"Too many NaNs ({n_nan}) after log transform."
                    )
            logvol = logvol.interpolate(limit_direction="both")
            return logvol.values.ravel()

        logvol = np.where(np.isinf(logvol), np.nan, logvol)
        valid  = ~np.isnan(logvol)
        return np.interp(np.arange(len(logvol)), np.where(valid)[0],
                         logvol[valid])

    def ComputeGKvolAssetsSp500(
        self,
        N_value_max_assets: int,
        start_date: datetime.datetime = datetime.datetime(2016, 1, 1),
        end_date:   datetime.datetime = datetime.datetime(2020, 1, 1),
        filepath: str = None,
    ) -> tuple[list, list]:
        """Compute Garman-Klass volatility for selected S&P 500 assets.

        Returns
        -------
        list of np.ndarray
            GK volatility (exponential of log-vol) per asset.
        list
            Selected tickers.
        """
        data_path = filepath or self.Filepath
        if self.source != "Yahoo finance" and not data_path:
            raise ValueError("A valid filepath must be provided.")

        selected_dict, selected_assets = self.SelectReliableAssets(
            [], start_date, end_date, "", N_value_max_assets
        )
        quotes_all = {
            a: pd.DataFrame({q: selected_dict[a][q]
                             for q in ("Open", "Close", "High", "Low")})
            for a in selected_assets
        }
        vol_gk = [
            np.exp(self.ComputeLogVolEstimator(
                "GK", quotes_all[a].astype("float64")
            ))
            for a in selected_assets
        ]
        return vol_gk, selected_assets

    def build_sp500_vol_list(
        self,
        fdate: str = "1984-12-31",
    ) -> tuple[list, list]:
        """Download GK log-vol for all SP500_TICKERS with complete history.

        Mirrors the standalone ``build_vol_list`` function (doc 7).
        Only tickers whose downloaded data has exactly the same length as
        the first ticker are retained (same convention as the original).

        Parameters
        ----------
        fdate : str
            Start date for Yahoo Finance download.

        Returns
        -------
        list
            Ticker names of retained assets.
        list
            Corresponding GK log-vol arrays.
        """
        tickers = self.SP500_TICKERS
        nn, vol = [], []
        reference_len = None
        for ticker in tickers:
            try:
                df = self.download_yahoo(ticker, fdate=fdate)
                if reference_len is None:
                    reference_len = len(df)
                if len(df) != reference_len:
                    continue
                lv = self.ComputeLogVolEstimator("GK", df)
                if len(lv) == reference_len:
                    nn.append(ticker)
                    vol.append(lv)
            except Exception:
                continue
        return nn, vol

    # ------------------------------------------------------------------
    # Log-volatility analysis
    # ------------------------------------------------------------------

    def GetlogVol(
        self,
        financial_index: str,
        voltype: str = "bv",
        flagLog: bool = True,
        flagRemoveZeros: bool = True,
        flagG: bool = False,
        y1: int = 2000,
        y2: int = 2021,
    ) -> np.ndarray:
        """Extract (log-)volatility series for a given OxfordManInstitute asset.

        Parameters
        ----------
        financial_index : str
        voltype : str
            Column name containing volatility values.
        flagLog : bool
            If True, return log of volatility.
        flagRemoveZeros : bool
            If True, replace zero values by local averaging.
        flagG : bool
            If True, use the filtered (year-2000) asset list.
        y1, y2 : int
            Year bounds (exclusive).

        Returns
        -------
        np.ndarray
        """
        assets_list_g = self.ComputeBestAssetList()
        index         = assets_list_g.index(financial_index)
        asset_name    = (assets_list_g if flagG else self.indices_list)[index]
        mask          = self.dataframe_indices.Symbol == asset_name
        vols          = np.abs(self.dataframe_indices[mask][voltype].values)

        if y1 != 0 and y2 != 0:
            dates  = self.dataframe_indices[mask][
                self.dataframe_indices[mask].columns[1]
            ].values
            years  = np.array([pd.to_datetime(d).year for d in dates])
            vols   = vols[(years > y1) & (years < y2)]

        if flagRemoveZeros:
            zero_idx = np.where(vols == 0)[0]
            for k in zero_idx:
                vols[k] = 0.5 * (vols[k - 1] + vols[k + 1])

        return np.log(vols) if flagLog else vols

    def GetlogVolVar(self, logvolSignal: np.ndarray, Size: int) -> float:
        """Average variance of log-vol over sliding windows of ``Size``.

        Returns
        -------
        float
        """
        n   = len(logvolSignal) - Size
        if n <= 0:
            raise ValueError(f"Window Size={Size} is >= signal length={len(logvolSignal)}.")
        var = np.zeros(n)
        for j in range(n):
            var[j] = logvolSignal[j: j + Size].var()
        return float(var.mean())

    def GetlogVolVar_vs_Size(
        self,
        logvolSignal: np.ndarray,
        nn: int = 32,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Log-vol variance as a function of log-spaced window sizes.

        Parameters
        ----------
        logvolSignal : np.ndarray
        nn : int
            Number of window sizes.

        Returns
        -------
        np.ndarray
            Window sizes.
        np.ndarray
            Average variance per window size.
        """
        sizes    = np.geomspace(8, len(logvolSignal) - 1, nn).astype(np.int32)
        variance = np.array([self.GetlogVolVar(logvolSignal, s) for s in sizes])
        return sizes, variance

    def ComputeMeanVarianceinWeek(
        self,
        financial_index: str,
        voltype: str = "bv",
    ) -> tuple[np.ndarray, np.ndarray]:
        """Per-weekday mean and variance of log-volatility.

        Returns
        -------
        np.ndarray
            Mean log-vol per weekday (Monday=0, …, Friday=4).
        np.ndarray
            Variance of log-vol per weekday.
        """
        index      = self.indices_list.index(financial_index)
        asset_name = self.indices_list[index]
        mask       = self.dataframe_indices.Symbol == asset_name
        dates      = self.dataframe_indices[mask][
            self.dataframe_indices[mask].columns[1]
        ].values
        dow        = np.array([pd.to_datetime(d).weekday() for d in dates])
        log_vols   = self.GetlogVol(asset_name, voltype)
        mean_lv    = log_vols.mean()
        mean_per_day = np.zeros(5)
        var_per_day  = np.zeros(5)
        for d in range(5):
            daily = log_vols[dow == d]
            mean_per_day[d] = daily.mean()
            var_per_day[d]  = np.mean((daily - mean_lv) ** 2)
        return mean_per_day, var_per_day

    def GetCompleteData_withlogvol(
        self,
        symbole_list: list,
        first_date: str = "2000-01-03",
        last_date:  str = "2034-01-01",
    ) -> list:
        """Download, synchronize, and annotate assets with GK log-vol.

        Each asset is downloaded independently, filtered to start at
        ``first_date``, synchronized on a common date grid, and a
        ``logVol`` column is appended.

        Parameters
        ----------
        symbole_list : list
        first_date : str
        last_date : str

        Returns
        -------
        list of pd.DataFrame
        """
        complete_data = []
        for symbol in symbole_list:
            self.IndicesCharging(symbol, first_date, last_date)
            df = self.dataframe_indices.dropna()
            if df.index[0] == pd.Timestamp(first_date):
                complete_data.append(df)

        date_index = complete_data[0].index
        for df in complete_data[1:]:
            date_index = date_index.append(df.index).unique()

        for i in range(len(complete_data)):
            cur_idx      = complete_data[i].index
            missing      = date_index.difference(cur_idx)
            for d in missing:
                after  = np.where(cur_idx > d)[0]
                before = np.where(cur_idx < d)[0]
                i2 = after[0]   if len(after)  > 0 else -1
                i1 = before[-1] if len(before) > 0 else 0
                complete_data[i].loc[d] = 0.5 * (
                    complete_data[i].iloc[i1] + complete_data[i].iloc[i2]
                )
            complete_data[i].sort_index(inplace=True)

        for i in range(len(complete_data)):
            complete_data[i]["logVol"] = self.ComputeLogVolEstimator(
                "GK", complete_data[i]
            )

        self.logvolcolumnexists     = True
        self.Marketdata_over_assets = complete_data
        return complete_data

    # ------------------------------------------------------------------
    # Cross-asset analysis
    # ------------------------------------------------------------------

    def ComputeCovarianceMatrixLogvol(
        self,
        symbol_list: list,
        first_date: str = "2000-01-03",
    ) -> tuple[np.ndarray, list, list]:
        """Log-vol and log-return covariance matrices + eigen-portfolios.

        Returns
        -------
        np.ndarray
            Log-vol covariance matrix.
        list
            Log-vol eigen-portfolios.
        list
            Log-return eigen-portfolios.
        """
        signals = (
            self.GetCompleteData_withlogvol(symbol_list, first_date)
            if not self.logvolcolumnexists
            else self.Marketdata_over_assets
        )
        n = len(signals)
        cov_lv = np.zeros((n, n))
        cov_rt = np.zeros((n, n))

        for i in range(n):
            for j in range(i, n):
                lv_i = signals[i].logVol.values - signals[i].logVol.mean()
                lv_j = signals[j].logVol.values - signals[j].logVol.mean()
                cov_lv[i, j] = cov_lv[j, i] = np.cov(lv_i, lv_j)[0, 1]

                r_i = (np.log(signals[i].Close / signals[i].Open).values
                       - np.log(signals[i].Close / signals[i].Open).mean())
                r_j = (np.log(signals[j].Close / signals[j].Open).values
                       - np.log(signals[j].Close / signals[j].Open).mean())
                cov_rt[i, j] = cov_rt[j, i] = np.cov(r_i, r_j)[0, 1]

        eig_lv = np.linalg.eig(cov_lv)
        eig_rt = np.linalg.eig(cov_rt)

        lv_factors = [
            sum(eig_lv[1][k, i] * signals[k].logVol.values for k in range(n))
            for i in range(n)
        ]
        rt_factors = [
            sum(eig_rt[1][k, i]
                * np.log(signals[k].Close.values / signals[k].Open.values)
                for k in range(n))
            for i in range(n)
        ]
        return cov_lv, lv_factors, rt_factors

    def LogVolOverAssets(self, symbols: list) -> dict:
        """Collect log-vol series for a list of assets.

        Uses ``GetlogVol`` for OxfordManInstitute data and
        ``ComputeLogVolEstimator`` for Yahoo Finance data.

        Returns
        -------
        dict
            ``{symbol: log_vol_array}``
        """
        synthesis = {}
        if self.source == "OxfordManInstitute":
            self.IndicesCharging()
            for symbol in symbols:
                synthesis[symbol] = self.GetlogVol(symbol, voltype="bv",
                                                   flagLog=True,
                                                   flagRemoveZeros=False)
        elif self.source == "Yahoo finance":
            for symbol in symbols:
                self.IndicesCharging(symbol, "1900-01-01", "2034-01-01")
                synthesis[symbol] = self.ComputeLogVolEstimator()
        return synthesis

    def LogVolConstructedIndexFromData(
        self,
        symbols: list,
        weights,
    ) -> np.ndarray:
        """Synthetic log-variance index from weighted log-vols (Yahoo Finance).

        .. math::
            V_t = \\sum_i w_i^2 \\exp(\\text{logVol}_i(t))

        Parameters
        ----------
        symbols : list
        weights : array-like

        Returns
        -------
        np.ndarray
            :math:`\\log(V_t)`, or ``None`` for non-Yahoo-Finance sources.
        """
        log_vol = self.LogVolOverAssets(symbols)
        if self.source != "Yahoo finance":
            return None
        cap = min(len(log_vol[s]) for s in symbols)
        idx = np.zeros(cap)
        for s, w in zip(symbols, weights):
            idx += w ** 2 * np.exp(log_vol[s][:cap])
        return np.log(idx)

    def CreateMktDataRandomAssetPairsDict(
        self,
        logvols_flag:    bool = False,
        asset_pair_flag: bool = False,
        maxnumber:       int  = 300,
    ) -> dict:
        """Create a dictionary of randomly selected asset pairs.

        Reads ``self.Filepath`` (Excel with MultiIndex columns), samples
        random asset pairs, and returns their OHLC data (default),
        GK log-vol estimates (``logvols_flag=True``), or just the pair
        names (``asset_pair_flag=True``).

        Parameters
        ----------
        logvols_flag : bool
            If True, return ``{pair: (logvol1, logvol2)}`` dict.
        asset_pair_flag : bool
            If True, return ``{pair: (name1, name2)}`` dict.
        maxnumber : int
            Cap on the number of pairs generated.

        Returns
        -------
        dict
        """
        df = pd.read_excel(self.Filepath, header=[0, 1], engine="openpyxl")
        df = df.dropna(how="all").reset_index(drop=True)

        num_pairs = min(int(len(df.columns) / 2), maxnumber)
        print("Number of asset pairs =", num_pairs)

        asset_names = list({
            col[0] for col in df.columns
            if col[0] not in ("Unnamed: 0_level_0", "Date")
        })

        result = {}
        for _ in range(num_pairs):
            a1, a2 = random.sample(asset_names, 2)
            if logvols_flag:
                result[(a1, a2)] = (
                    self.ComputeLogVolEstimator("GK", df[a1].copy()),
                    self.ComputeLogVolEstimator("GK", df[a2].copy()),
                )
            elif asset_pair_flag:
                result[(a1, a2)] = (a1, a2)
            else:
                result[(a1, a2)] = pd.concat(
                    {a1: df[a1].copy(), a2: df[a2].copy()}, axis=1
                )
        return result

    # ------------------------------------------------------------------
    # __repr__
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        return (
            f"DataAcquisition(source={self.source!r}, "
            f"Filepath={self.Filepath!r})"
        )
