"""Prepare standalone Silvaco ATLAS decks. Solving requires explicit --solve."""

import argparse
import csv
import os
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
raw = (ROOT / "model/template.in").read_text().splitlines()
X = {float(t.split("=")[-1]) for t in raw if t.startswith("x.mesh")}
Y = np.array(
    [
        float(t.split("=")[-1])
        for t in raw
        if t.startswith("y.mesh") and float(t.split("=")[-1]) >= 0
    ]
)


def geom(k):
    g = k[0]
    v = int(k[1:])
    if g == "N":
        return [], False
    if g == "S":
        return [(1560, 1600), (1600 + v, 1640 + v)], True
    if g == "W":
        return [(1560, 1560 + v)], True
    if g == "K" and v < 35:
        raise ValueError("Metal overlap")
    assert g in "LK"
    return [(1500 + v, 1510 + v)], g == "K"


def nodes(k):
    rings, metal = geom(k)
    x = set(X)
    for l, r in rings:
        for h in [l, r]:
            for t in [0, 0.05, 0.14, 0.4, 1, 2.4]:
                for z in [h - t, h + t]:
                    if min(abs(z - a) for a in x) > 0.035:
                        x.add(z)
        if metal:
            for t in [r + 14.75, r + 15, r + 15.25]:
                x.add(t)
            assert {l + 1, r - 1} <= x
        if r > 1630:
            for t in range(1640, r, 10):
                if min(abs(t - a) for a in x) > 3:
                    x.add(t)
    return np.array(sorted(x))


@lru_cache(None)
def profile_data():
    with np.load(ROOT / "model/boron_profile.npz") as a:
        return a["x"], a["y"], a["log10_boron"]


def remap(k, p):
    ax, ay, c = profile_data()
    x = nodes(k)
    z = x - 1500
    for l, r in geom(k)[0]:
        z = np.minimum(z, np.maximum(l - x, x - r))
    b = np.array(
        [
            10 ** np.interp(Y, ay, u)
            for u in np.array([np.interp(1 + z, ax, v) for v in c.T]).T
        ]
    )
    np.savetxt(
        p / "boron.dat",
        np.c_[x.repeat(len(Y)), np.tile(Y, len(x)), b.ravel()],
        fmt="%.9f %.9f %.9e",
    )


def deck(k):
    x = nodes(k)
    rings, metal = geom(k)
    a = raw.copy()
    a[1] = "# scan18 " + k
    a[2] = f"mesh nx={len(x)} ny=55"
    a[3 : next(i for i, t in enumerate(a) if t.startswith("y.mesh"))] = [
        f"x.mesh node={i} loc={z:.8f}" for i, z in enumerate(x, 1)
    ]
    prev = 1535
    for j, (l, r) in enumerate(rings):
        name = ["ring", "ring2"][j]
        if metal:
            assert l + 1 > prev
            prev = r + 15
            i = a.index("electrode name=cathode bottom")
            a[i:i] = [
                f"electrode name={name} x.min={l + 1} x.max={r - 1} y.min=-1 y.max=0",
                f"electrode name={name} top x.min={r - 1} x.max={r + 15}",
            ]
            a.insert(
                a.index("contact name=anode resistance=1e9"),
                f"contact name={name} current",
            )
        a.insert(
            next(i for i, t in enumerate(a) if t.startswith("method ")),
            f"probe name=phi{j + 1} x={(l + r) / 2} y=0.05 potential",
        )
    i = a.index("output e.field impact")
    a[i:i] = [
        f"probe name={n} generation integrated x.min={l} x.max={r} y.min=0 y.max=550"
        for n, l, r in [
            ("allg", 0, 2500),
            ("main", 0, 1505),
            ("under", 1505, 1525),
            ("tip", 1525, 1540),
            ("outer", 1540, 2500),
        ]
    ]
    if k in ["L020", "L025", "L030", "L035", "K035", "K040", "L040"]:
        a = [
            t.replace("vfinal=-450", "vfinal=-210").replace(
                "vanode=-454", "vanode=-214"
            )
            for t in a
        ]
    return "\n".join(a) + "\n"


def main():
    with (ROOT / "data/cases.csv").open(encoding="utf-8-sig") as f:
        cases = [r["case"] for r in csv.DictReader(f)]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="+", help="One or more published IDs, or all")
    parser.add_argument("--solve", action="store_true")
    parser.add_argument("--atlas", default=os.environ.get("ATLAS_EXE", "atlas"))
    parser.add_argument("--out", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    jobs = cases if args.cases == ["all"] else args.cases
    if set(jobs) - set(cases) or len(jobs) != len(set(jobs)):
        parser.error("Choose distinct published case IDs from data/cases.csv")
    for k in jobs:
        p = args.out / k
        if p.exists():
            parser.error(f"{p} exists. Choose a new --out directory.")
    for k in jobs:
        p = args.out / k
        inp = deck(k)
        if inp != (ROOT / "decks" / f"{k}.in").read_text():
            raise ValueError(f"Deck mismatch {k}")
        p.mkdir(parents=True)
        remap(k, p)
        (p / "case.in").write_text(inp, encoding="ascii")
        (p / "run.atl").write_text(inp.split("\n", 1)[1], encoding="ascii")
        print(k, p, flush=True)
        if args.solve:
            with (p / "console.txt").open("wb") as f:
                subprocess.run(
                    [args.atlas, "run.atl"],
                    cwd=p,
                    stdout=f,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
            msg = (p / "console.txt").read_text(errors="replace")
            if (
                "Compliance reached" not in msg
                or "finished at" not in msg
                or "Cannot trap" in msg
            ):
                raise RuntimeError(f"Inspect {p}/console.txt")


if __name__ == "__main__":
    main()
