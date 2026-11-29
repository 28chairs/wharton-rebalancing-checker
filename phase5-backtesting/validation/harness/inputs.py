"""Historical inputs (Phase 1 proxy series) used by every check.

Default source is the research data layer (research_snapshot/data.py: French proxies
spliced to SPMO/QUAL/QQQ/BIL/SGOV/SPY). A Phase 4/1 module may supply its own
`monthly_returns()`; the harness then uses that for replay and the data-layer checks.
"""
import io
import numpy as np, pandas as pd
from .research_env import load

GW = {"MSFT": 3, "AVGO": 2.5, "TSM": 2.5, "ANET": 2, "ADBE": 2.5, "NWSA": 1.5, "ADSK": 1.5, "SHOP": 1.5, "FIG": 1, "SCHL": 1, "DUOL": 1}

class Inputs:
    def __init__(self, returns=None):
        data, engine, configs = load()
        self.research_df = data.build_long()
        self.df = self.research_df if returns is None else returns
        self.source = "research_snapshot/data.py build_long()" if returns is None else "implementation monthly_returns()"
        self.sig = data.signals(self.research_df)
        self.yr = data.yr
        self.umd = self._umd(data.D)

    @staticmethod
    def _umd(D):
        lines = open(f"{D}/F-F_Momentum_Factor.csv").read().splitlines()
        i = next(k for k, l in enumerate(lines) if l.startswith(",Mom")); rows = []
        for l in lines[i + 1:]:
            if not l.strip() or not l.strip()[0].isdigit(): break
            rows.append(l)
        u = pd.read_csv(io.StringIO(lines[i] + "\n" + "\n".join(rows)), index_col=0)["Mom"] / 100
        u.index = pd.PeriodIndex([f"{str(s)[:4]}-{str(s)[4:]}" for s in u.index], freq="M")
        return u

    def variant(self, name):
        """'spliced' (1963+), 'etf_qqq' (real ETFs, QQQ growth sleeve), 'etf_basket' (real 11-name basket, results3.py)."""
        if name in ("spliced", "etf_qqq"):
            return self.df
        if name == "etf_basket":
            idx = pd.period_range("2015-11", "2026-09", freq="M")
            R = self.yr[list(GW)].reindex(idx)
            w = pd.DataFrame([GW] * len(idx), index=idx).where(R.notna())
            basket = (R.fillna(0) * w).sum(axis=1) / w.sum(axis=1)
            d2 = self.df.loc[idx].copy(); d2["GRO"] = basket
            return d2
        raise ValueError(name)

    def series(self, name):
        return self.umd if name == "UMD" else self.df[name]
