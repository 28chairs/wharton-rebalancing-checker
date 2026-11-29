from data import *
px = yf
EP = {"GFC":("2007-10-09","2009-03-09"),"COVID":("2020-02-19","2020-03-23"),"2022 rate shock":("2022-01-03","2022-10-12"),"2018 Q4":("2018-09-20","2018-12-24"),"2025 tariff shock":("2025-02-19","2025-04-08"),"Dot-com bust":("2000-03-24","2002-10-09")}
for nm,(a,b) in EP.items():
    row={}
    for t in ["^GSPC","SPY","SPMO","MTUM","QUAL","QQQ","XLK","BIL","SGOV"]:
        s=px[t].dropna()
        if s.index[0] > pd.Timestamp(a): continue
        row[t]=round(s.loc[:b].iloc[-1]/s.loc[:a].iloc[-1]-1,3)
    print(nm,a,b,row)
# 2020 momentum rotation & recovery: SPMO vs SPY 2020-03-23..2020-12-31
for a,b in [("2020-03-23","2020-08-31"),("2009-03-09","2009-12-31"),("2022-10-12","2023-12-29")]:
    print(a,b,{t: round(px[t].dropna().loc[:b].iloc[-1]/px[t].dropna().loc[:a].iloc[-1]-1,3) for t in ["SPY","SPMO","MTUM","QUAL","QQQ"] if px[t].first_valid_index()<=pd.Timestamp(a)})
