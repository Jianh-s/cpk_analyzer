# cpk.py
import numpy as np
import pandas as pd

def calc_cpk(values, lsl, usl):
    arr = np.asarray(values, dtype=float)
    n = len(arr)
    if n < 2:
        return dict(n=n, mean=np.nan, std=np.nan, cp=np.nan, cpk=np.nan, pass_rate=np.nan)
    mean = arr.mean()
    std = arr.std(ddof=1)
    if std == 0 or np.isnan(std):
        return dict(n=n, mean=mean, std=0.0, cp=np.nan, cpk=np.nan,
                    pass_rate=float(((arr >= lsl) & (arr <= usl)).mean()))
    cp = (usl - lsl) / (6 * std)
    cpk = min((usl - mean) / (3 * std), (mean - lsl) / (3 * std))
    pass_rate = float(((arr >= lsl) & (arr <= usl)).mean())
    return dict(n=n, mean=mean, std=std, cp=cp, cpk=cpk, pass_rate=pass_rate)

def grade(cpk, thr):
    if cpk is None or np.isnan(cpk):
        return "N/A"
    if cpk >= thr["excellent"]:
        return "优秀"
    if cpk >= thr["qualified"]:
        return "合格"
    if cpk >= thr["marginal"]:
        return "临界"
    return "不足"

def compute_summary(df, cfg):
    group_keys = cfg["group_keys"]
    min_n = cfg["min_samples"]
    thr = cfg["cpk_thresholds"]
    rows = []
    for keys, g in df.groupby(group_keys, dropna=False):
        key_dict = dict(zip(group_keys, keys))
        lsl, usl = g["lsl"].iloc[0], g["usl"].iloc[0]
        res = calc_cpk(g["value"].values, lsl, usl)
        if res["n"] < min_n:
            res["cpk"] = np.nan
            res["cp"] = np.nan
            res["grade"] = "样本不足"
        else:
            res["grade"] = grade(res["cpk"], thr)
        rows.append({**key_dict, "lsl": lsl, "usl": usl, **res})

    summary = pd.DataFrame(rows)
    summary["label"] = (summary["section"] + " | " +
                        summary["FreqMHz"].astype(str) + " | " +
                        summary["DataRate"] + " | " + summary["item"])
    return summary.sort_values(["section", "item", "FreqMHz", "DataRate"]).reset_index(drop=True)

def compute_by_tester(df, cfg):
    cfg2 = dict(cfg)
    cfg2["group_keys"] = ["TESTER_SN"] + cfg["group_keys"]
    return compute_summary(df, cfg2)