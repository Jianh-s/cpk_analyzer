# gui.py
import os
import sys
import threading
import yaml
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from parser import parse_folder
from cpk import compute_summary, compute_by_tester

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Wi-Fi TX 测试 CPK 自动分析工具")
        self.geometry("980x640")
        self.cfg = yaml.safe_load(open(resource_path("config.yaml"), encoding="utf-8"))
        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self, padding=10); top.pack(fill="x")
        ttk.Label(top, text="报告目录：").pack(side="left")
        self.dir_var = tk.StringVar(value="reports")
        ttk.Entry(top, textvariable=self.dir_var, width=60).pack(side="left", padx=5)
        ttk.Button(top, text="浏览...", command=self.choose_dir).pack(side="left")
        self.btn_run = ttk.Button(top, text="开始分析", command=self.start)
        self.btn_run.pack(side="left", padx=10)

        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", padx=10, pady=5)
        self.status = tk.StringVar(value="就绪")
        ttk.Label(self, textvariable=self.status).pack(anchor="w", padx=10)

        mid = ttk.Frame(self, padding=10); mid.pack(fill="both", expand=True)
        cols = ("section","FreqMHz","DataRate","item","n","mean","std","lsl","usl","cp","cpk","grade")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", height=16)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=80, anchor="center")
        vsb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        bottom = ttk.Frame(self, padding=10); bottom.pack(fill="x")
        ttk.Button(bottom, text="导出 Excel 到 output/", command=self.export_excel).pack(side="left")
        ttk.Button(bottom, text="按 Tester 对比图", command=self.plot_tester).pack(side="left", padx=8)
        ttk.Button(bottom, text="退出", command=self.destroy).pack(side="right")

    def choose_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.dir_var.set(d)

    def start(self):
        self.btn_run.config(state="disabled")
        self.status.set("解析中...")
        threading.Thread(target=self._run, daemon=True).start()

    def _progress_cb(self, cur, total, name):
        self.progress["value"] = cur / total * 100
        self.status.set(f"解析 {cur}/{total}: {name}")

    def _run(self):
        try:
            folder = self.dir_var.get()
            df, files = parse_folder(folder, self.cfg, self._progress_cb)
            if df.empty:
                messagebox.showerror("错误", "没有解析到数据，检查目录和 config.yaml")
                return
            self.df = df
            self.summary = compute_summary(df, self.cfg)
            self._fill_tree(self.summary)
            self.status.set(f"完成：{len(files)} 份报告，{len(self.summary)} 个测试项")
        except Exception as e:
            messagebox.showerror("解析失败", str(e))
        finally:
            self.btn_run.config(state="normal")

    def _fill_tree(self, summary):
        for r in self.tree.get_children():
            self.tree.delete(r)
        for _, row in summary.iterrows():
            self.tree.insert("", "end", values=(
                row["section"], row["FreqMHz"], row["DataRate"], row["item"],
                row["n"], f"{row['mean']:.3f}" if pd.notna(row['mean']) else "",
                f"{row['std']:.3f}" if pd.notna(row['std']) else "",
                row["lsl"], row["usl"],
                f"{row['cp']:.3f}" if pd.notna(row['cp']) else "",
                f"{row['cpk']:.3f}" if pd.notna(row['cpk']) else "",
                row["grade"]))

    def export_excel(self):
        if not hasattr(self, "summary"):
            messagebox.showinfo("提示", "请先开始分析")
            return
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "cpk_summary.xlsx")
        self.summary.to_excel(path, index=False)

        for sec, g in self.summary.groupby("section"):
            fig, ax = plt.subplots(figsize=(max(10, len(g)*0.45), 6))
            vals = g["cpk"].fillna(0).values
            colors = ["#e74c3c" if v < 1.33 else "#f39c12" if v < 1.67 else "#27ae60" for v in vals]
            ax.bar(range(len(g)), vals, color=colors)
            ax.axhline(1.33, ls="--", color="orange", label="Cpk=1.33")
            ax.axhline(1.67, ls="--", color="green", label="Cpk=1.67")
            ax.set_xticks(range(len(g)))
            ax.set_xticklabels(g["FreqMHz"].astype(str) + "/" + g["DataRate"] + "/" + g["item"],
                               rotation=75, ha="right", fontsize=7)
            ax.set_ylabel("CPK"); ax.set_title(f"{sec} 各测试项 CPK"); ax.legend()
            plt.tight_layout()
            fig.savefig(os.path.join("output", f"cpk_{sec.replace(' ','_')}.png"), dpi=150)
            plt.close(fig)
        messagebox.showinfo("完成", f"已导出到 {os.path.abspath('output')}")

    def plot_tester(self):
        if not hasattr(self, "df"):
            messagebox.showinfo("提示", "请先开始分析")
            return
        s2 = compute_by_tester(self.df, self.cfg)
        os.makedirs("output", exist_ok=True)
        fig, ax = plt.subplots(figsize=(14, 7))
        for tester, g in s2.groupby("TESTER_SN"):
            ax.bar(range(len(g)), g["cpk"].fillna(0), alpha=0.7, label=tester)
        ax.axhline(1.33, ls="--", color="orange")
        ax.axhline(1.67, ls="--", color="green")
        ax.set_xticks(range(len(s2)))
        ax.set_xticklabels(s2["label"], rotation=75, ha="right", fontsize=6)
        ax.set_ylabel("CPK"); ax.set_title("按 Tester 对比 CPK"); ax.legend()
        plt.tight_layout()
        fig.savefig(os.path.join("output", "cpk_by_tester.png"), dpi=150)
        plt.close(fig)
        messagebox.showinfo("完成", "已生成 output/cpk_by_tester.png")

if __name__ == "__main__":
    App().mainloop()