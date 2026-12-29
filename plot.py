import csv
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "figures"
OUT.mkdir(exist_ok=True)

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt

mpl.rcParams.update(
    {
        "font.family": os.environ.get("PIN_FONT", "Microsoft YaHei"),
        "axes.unicode_minus": False,
        "font.size": 10,
    }
)
with (ROOT / "data/results.csv").open(encoding="utf-8-sig") as f:
    data18 = {r["case"]: {"BV10": float(r["BV10"])} for r in csv.DictReader(f)}
ref = list(csv.DictReader((ROOT / "data/paper.csv").open(encoding="utf-8-sig")))
ink = "#17334c"
orange = "#be5029"
green = "#00776d"
blue = "#607591"
fig, axes = plt.subplots(1, 3, figsize=(16.8, 6.35))
fig.subplots_adjust(left=0.046, right=0.98, bottom=0.21, top=0.71, wspace=0.22)
fig.text(
    0.023,
    0.927,
    "成员 B   /   硅 PIN 保护环    ·    第十八轮仿真与论文对照",
    fontsize=19,
    color=ink,
    weight="bold",
)
fig.text(
    0.023,
    0.862,
    "击穿电压取反向幅值，单位 V。标注为仿真值，连线仅连接已完成的采样点。",
    color=blue,
    fontsize=11,
)


def one(ax, i):
    g = ["K", "W", "S"][i - 14]
    title = ["首环与有源区的距离", "第一环宽度", "两环之间的净距"][i - 14]
    sub = [
        "环宽固定为 10 μm",
        "首环净距固定为 60 μm",
        "首环净距 60 μm，两环各宽 40 μm",
    ][i - 14]
    ax.set_title(
        "图 " + str(i) + "    " + title,
        loc="left",
        fontsize=14,
        weight="bold",
        color=ink,
        pad=23,
    )
    ax.text(0, 1.026, sub, transform=ax.transAxes, fontsize=9.5, color=blue)
    points = [(int(t["x_um"]), float(t["BV_V"])) for t in ref if int(t["figure"]) == i]
    ax.plot(
        *zip(*points),
        color=orange,
        marker="o",
        lw=1.7,
        ms=5,
        ls="--" if i == 14 else "-",
        label="论文估读" if i == 14 else "论文表值",
    )
    if i == 14:
        ax.fill_between([60, 120], [680, 680], [690, 690], color=orange, alpha=0.12)
    for key in [g, "L"] if i == 14 else [g]:
        pts = sorted(
            (int(k[1:]), r["BV10"]) for k, r in data18.items() if k.startswith(key)
        )
        col = green if key == g else blue
        ax.plot(
            *zip(*pts),
            color=col,
            marker="o" if key == g else "s",
            ms=6,
            mec="white",
            mew=0.75,
            lw=2 if key == g else 1.1,
            ls="-" if key == g else ":",
            label="外伸金属环仿真" if key == g else "纯扩散环对照",
        )
        for x, y in pts:
            dy = 10 if key == g else -16
            if i == 14 and key == "L" and x in [20, 60, 120]:
                dy = -17 if x != 20 else 10
            dx = 6 if x == 20 else -6 if x in [120, 100, 75] else 0
            if i == 14 and x == 35:
                dy = -14
            if i == 14 and x == 50:
                dy = -26
            if i == 14 and x == 60 and key == "K":
                dx = 11
            ax.annotate(
                f"{y:.2f}",
                (x, y),
                xytext=(dx, dy),
                textcoords="offset points",
                ha="center",
                color=col,
                weight="bold",
                fontsize=8.7,
            )
    ax.set_xlim(*[(12, 128), (13, 82), (11, 109)][i - 14])
    ax.set_ylim(*[(260, 760), (535, 752), (540, 755)][i - 14])
    ax.set_xticks(
        [[20, 35, 50, 60, 70, 90, 120], [20, 30, 40, 50, 75], list(range(20, 101, 10))][
            i - 14
        ]
    )
    ax.set_yticks([300, 400, 500, 600, 700] if i == 14 else [550, 600, 650, 700, 750])
    ax.set_xlabel(
        ["首环净距 d (μm)", "第一环宽度 w (μm)", "双环净距 s (μm)"][i - 14],
        color=ink,
        labelpad=7,
    )
    ax.set_ylabel("击穿电压 (V)", color=ink)
    ax.grid(axis="y", color="#dee7eb")
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=6, colors=blue)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        frameon=False,
        ncol=3,
        fontsize=9,
        columnspacing=1.1,
        handlelength=1.9,
    )


for i, ax in enumerate(axes, 14):
    one(ax, i)
    f, a = plt.subplots(figsize=(7.6, 4.85))
    f.subplots_adjust(left=0.12, right=0.966, top=0.81, bottom=0.265)
    one(a, i)
    f.savefig(OUT / f"Fig{i}.png", dpi=180)
    plt.close(f)
fig.savefig(OUT / "comparison.png", dpi=170)
