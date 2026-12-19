import pandas as pd, glob, numpy as np
cols = ["gid","date","gnum","appdate","team","pid","slot","seq","home","opp","park",
 "B_G","B_PA","B_AB","B_R","B_H","B_TB","B_2B","B_3B","B_HR","B_HR4","B_RBI","B_GW","B_BB","B_IBB","B_SO","B_GDP","B_HP","B_SH","B_SF","B_SB","B_CS","B_XI","B_G_DH","B_G_PH","B_G_PR",
 "P_G","P_GS","P_CG","P_SHO","P_GF","P_W","P_L","P_SV","P_OUT","P_TBF","P_AB","P_R","P_ER","P_H","P_TB","P_2B","P_3B","P_HR","P_HR4","P_BB","P_IBB","P_SO","P_GDP","P_HP","P_SH","P_SF","P_XI","P_WP","P_BK","P_IR","P_IRS"]
dfs=[]
for f in sorted(glob.glob("daily/*.csv")):
    d=pd.read_csv(f,header=None,names=cols,dtype={"date":str,"gid":str})
    dfs.append(d)
d=pd.concat(dfs,ignore_index=True)
d=d.drop(columns=["appdate","B_GW","B_XI","P_XI","B_HR4","P_HR4","gnum"])
num=[c for c in d.columns if c.startswith(("B_","P_"))]
d[num]=d[num].fillna(0).astype("int16")
d["date"]=pd.to_datetime(d["date"],format="%Y%m%d")
# franchise normalize
fr={"MON":"WAS","FLO":"MIA","OAK":"ATH"}
d["team"]=d["team"].replace(fr); d["opp"]=d["opp"].replace(fr)
d.to_parquet("work/games.parquet")
print(d.shape, d.date.min(), d.date.max())
print(d.team.nunique(), sorted(d.opp.unique()))
# check: Aaron Judge 2022 HR (62), Ohtani 2023?
for pid,y in [("judga001",2022),("ohtas001",2024),("bondb001",2001)]:
    s=d[(d.pid==pid)&(d.date.dt.year==y)]
    print(pid,y,"G",s.B_G.sum(),"H",s.B_H.sum(),"HR",s.B_HR.sum(),"RBI",s.B_RBI.sum(),"SB",s.B_SB.sum())
