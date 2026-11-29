import yfinance as yf, pandas as pd, numpy as np
names="MSFT AVGO TSM ANET ADBE NWSA ADSK SHOP FIG SCHL DUOL".split()
rows=[]
def g(df,k,i):
    try: return float(df.loc[k].iloc[i])
    except Exception: return np.nan
for t in names:
    tk=yf.Ticker(t); a=tk.income_stmt; b=tk.balance_sheet
    eps0,eps1=g(a,"Diluted EPS",0),g(a,"Diluted EPS",1)
    ni0,ni1=g(a,"Net Income",0),g(a,"Net Income",1)
    roe0=ni0/g(b,"Stockholders Equity",0); roe1=ni1/g(b,"Stockholders Equity",1)
    l0=g(b,"Total Debt",0)/g(a,"EBITDA",0); l1=g(b,"Total Debt",1)/g(a,"EBITDA",1)
    dE = eps0/eps1-1 if eps1>0 else np.nan; dR=(roe0-roe1)*100; dL=l0-l1
    n = int(dE < -0.10 if not np.isnan(dE) else 0) + int(dR < -3 if not np.isnan(dR) else 0) + int(dL > 0.5 if not np.isnan(dL) else 0)
    rows.append(dict(ticker=t, FY=str(a.columns[0].date()), EPS=eps0, EPS_prev=eps1, dEPS=dE, ROE=roe0, dROE_pts=dR, DebtEBITDA=l0, dLev=dL, n_fail=n))
o=pd.DataFrame(rows); o.to_csv("t3_snapshot.csv",index=False); pd.set_option("display.width",250); print(o.round(3).to_string())
