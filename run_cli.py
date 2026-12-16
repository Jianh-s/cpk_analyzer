# run_cli.py
import os
import yaml
from parser import parse_folder
from cpk import compute_summary

def main():
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    os.makedirs("output", exist_ok=True)
    df, files = parse_folder("reports", cfg)
    print(f"已解析 {len(files)} 份报告，{len(df)} 条记录")
    if df.empty:
        print("无数据，检查 reports 目录和 config.yaml 的 sections")
        return
    summary = compute_summary(df, cfg)
    summary.to_excel("output/cpk_summary.xlsx", index=False)
    print("完成：output/cpk_summary.xlsx")

if __name__ == "__main__":
    main()