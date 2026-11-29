import yfinance as yf, pandas as pd, numpy as np
names="MSFT AVGO TSM ANET ADBE NWSA ADSK SHOP FIG SCHL DUOL".split()
rows=[]
for t in names:
    try:
        tk=yf.Ticker(t); q=tk.quarterly_income_stmt; b=tk.quarterly_balance_sheet; inf=tk.info
        def ttm(df,key,off=0):
            if key not in df.index: return np.nan
            v=df.loc[key].dropna(); return v.iloc[off:off+4].sum() if len(v)>=off+4 else np.nan
        ni0,ni1=ttm(q,"Net Income"),ttm(q,"Net Income",4)
        eps_chg = ni0/ni1-1 if ni1 and ni1>0 else np.nan
        eq = b.loc["Stockholders Equity"].dropna() if "Stockholders Equity" in b.index else pd.Series(dtype=float)
        roe0 = ni0/eq.iloc[0] if len(eq) else np.nan
        roe1 = ni1/eq.iloc[4] if len(eq)>4 else np.nan
        debt = b.loc["Total Debt"].dropna() if "Total Debt" in b.index else pd.Series(dtype=float)
        ebitda0=ttm(q,"EBITDA"); ebitda1=ttm(q,"EBITDA",4)
        lev0 = debt.iloc[0]/ebitda0 if len(debt) and ebitda0 else np.nan
        lev1 = debt.iloc[4]/ebitda1 if len(debt)>4 and ebitda1 else np.nan
        rows.append(dict(ticker=t, latest_q=str(q.columns[0].date()), TTM_NI_yoy=eps_chg, ROE_now=roe0, ROE_yr_ago=roe1, DebtEBITDA_now=lev0, DebtEBITDA_yr_ago=lev1,
             trailingPE=inf.get("trailingPE"), forwardPE=inf.get("forwardPE")))
    except Exception as e:
        rows.append(dict(ticker=t, err=str(e)[:60]))
o=pd.DataFrame(rows); o.to_csv("t3_snapshot.csv",index=False); pd.set_option("display.width",250); print(o.round(3).to_string())
