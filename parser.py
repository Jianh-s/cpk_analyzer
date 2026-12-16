# parser.py
import os
import glob
import yaml
import pandas as pd

def load_config(path="config.yaml"):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)

def _to_float(s):
    try:
        return float(str(s).strip())
    except (ValueError, TypeError):
        return None

def _parse_limit(s):
    s = str(s).strip()
    if "~" not in s:
        return None, None
    a, b = s.split("~", 1)
    lsl, usl = _to_float(a), _to_float(b)
    if lsl is None or usl is None:
        return None, None
    return lsl, usl

def parse_report(path, cfg):
    sections = set(cfg["sections"])
    skip_zero = cfg.get("skip_zero_limit", True)

    with open(path, encoding="utf-8-sig", errors="ignore") as f:
        lines = f.read().splitlines()

    # ---- 头部信息 ----
    meta = {"DUT_MAC": "", "DUT_SN": "", "TESTER_SN": "",
            "ELAPSED_TIME_S": "", "TEST_RESULT": ""}
    for raw in lines:
        if "," not in raw:
            continue
        k, _, v = raw.partition(",")
        k = k.strip()
        if k in meta:
            meta[k] = v.strip()
        if k == "TEST_RESULT":
            break

    records = []
    section = None
    headers = None

    for raw in lines:
        if not raw.strip():
            continue
        cells = [c.strip() for c in raw.split(",")]

        if len(cells) == 1 and cells[0] in sections:
            section = cells[0]
            headers = None
            continue

        if cells[0] == "FlowIndex":
            headers = cells
            continue

        if headers is None or not cells[0].isdigit():
            continue

        row = cells + [""] * (len(headers) - len(cells))
        base = {
            "section": section,
            "FlowIndex": row[0],
            "FreqMHz": row[1],
            "DataRate": row[2],
            "PacketFormat": row[3],
            "Ant": row[4],
            "DUT_SN": meta["DUT_SN"],
            "TESTER_SN": meta["TESTER_SN"],
            "file": os.path.basename(path),
        }

        for i, h in enumerate(headers):
            if h != "Limit" or i < 1:
                continue
            measure_col = headers[i - 1]
            if measure_col in ("Limit", "Result"):
                continue
            lsl, usl = _parse_limit(row[i])
            if lsl is None:
                continue
            if skip_zero and lsl == 0.0 and usl == 0.0:
                continue
            value = _to_float(row[i - 1])
            if value is None:
                continue
            records.append({
                **base,
                "item": measure_col,
                "value": value,
                "lsl": lsl,
                "usl": usl,
                "result": row[i + 1] if i + 1 < len(row) else "",
            })
    return records

def parse_folder(folder, cfg, progress_cb=None):
    files = sorted(glob.glob(os.path.join(folder, "*.csv")))
    all_recs = []
    for idx, fp in enumerate(files, 1):
        recs = parse_report(fp, cfg)
        all_recs.extend(recs)
        if progress_cb:
            progress_cb(idx, len(files), os.path.basename(fp))
    df = pd.DataFrame(all_recs)

    if cfg.get("dedup_by_dut", False) and not df.empty and "DUT_SN" in df.columns:
        df = df.sort_values("file").drop_duplicates(
            subset=["DUT_SN", "section", "FlowIndex", "item"], keep="last"
        )
    return df, files