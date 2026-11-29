from engine import default_cfg
def orig(which="all"):
    c = default_cfg()
    if which in ("all","t1"): c["t1"] = dict(mode="deploy", scaled=(0.10,0.15), exit="dd", exit_dd=0.05, floor=0.0)
    if which in ("all","t2"): c["t2"] = dict(k=3, delta=0.0, shift=0.175, exit="k")
    if which in ("all","t4"): c["t4"] = dict(z=2.0, d12=None, trim=0.5, zexit=1.0)
    return c
def opt(which="all"):
    c = default_cfg()
    if which in ("all","t1"): c["t1"] = dict(mode="defend", tiers=[(0.10,0.35),(0.15,0.50)], exit="sma")
    if which in ("all","t2"): c["t2"] = dict(k=3, delta=0.015, shift=0.10, exit="hold", hold=6)
    if which in ("all","t4"): c["t4"] = dict(z=2.0, d12=0.22, trim=0.5, zexit=0.5)
    return c
