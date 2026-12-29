"""Recompute threshold voltages and reference errors from published or new I–V sweeps."""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def read_csv(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load_atlas(p):
    log = (p / "console.txt").read_text(errors="replace")
    if (
        "finished at" not in log
        or "Compliance reached" not in log
        or "Cannot trap" in log
    ):
        raise ValueError(f"Unfinished run {p}")
    lines = (p / "iv.log").read_text().splitlines()
    names = next(s.split()[2:] for s in lines if s.startswith("f "))
    if names not in [
        ['"anode"', '"cathode"'],
        ['"anode"', '"ring"', '"cathode"'],
        ['"anode"', '"ring"', '"ring2"', '"cathode"'],
    ]:
        raise ValueError(names)
    fields = ["G_total", "G_main", "G_under", "G_tip", "G_outer"]
    if [s.split()[-1] for s in lines if s.startswith("o ")][-5:] != [
        "allg",
        "main",
        "under",
        "tip",
        "outer",
    ]:
        raise ValueError("Probe order mismatch")
    n = len(names) - 2
    for s in lines:
        if s.startswith("d "):
            a = list(map(float, s.split()[1:]))
            yield dict(
                Va_ext=a[0],
                Va_int=a[1],
                Ia=a[2],
                Vc_ext=a[3 + 3 * n],
                Vc_int=a[4 + 3 * n],
                Ic=a[5 + 3 * n],
                Ir1=a[5] if n else 0,
                Ir2=a[8] if n == 2 else 0,
                **dict(zip(fields, a[-5:])),
            )


def voltage(t):
    return t["Vc_int"] - t["Va_int"]


def imbalance(t):
    return (
        100
        * abs(t["Ia"] + t["Ic"] + t["Ir1"] + t["Ir2"])
        / max(abs(t["Ia"]), abs(t["Ic"]), 1e-30)
    )


def threshold(sweep, current):
    for a, b in zip(sweep, sweep[1:]):
        if 0 < a["Ic"] <= current <= b["Ic"] and b["Ic"] > a["Ic"]:
            kcl = max(imbalance(a), imbalance(b))
            if kcl >= 5:
                return None, kcl, "KCL"
            if voltage(b) < voltage(a):
                return None, kcl, "voltage_backtrack"
            w = (current - a["Ic"]) / (b["Ic"] - a["Ic"])
            return {k: (1 - w) * a[k] + w * b[k] for k in a}, kcl, "pass"
    return None, None, "no_crossing"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runs",
        type=Path,
        help="Analyze finished case folders under this path instead of the published data.",
    )
    folder = parser.parse_args().runs
    out = folder or DATA
    cases = {r["case"]: r for r in read_csv(DATA / "cases.csv")}
    refs = {
        (int(r["figure"]), int(r["x_um"])): float(r["BV_V"])
        for r in read_csv(DATA / "paper.csv")
    }
    sweeps = defaultdict(list)
    if folder:
        for k in cases:
            if (folder / k / "iv.log").exists():
                sweeps[k] = list(load_atlas(folder / k))
    else:
        for row in read_csv(DATA / "iv.csv"):
            k = row.pop("case")
            sweeps[k].append({c: float(v) for c, v in row.items()})
        if set(sweeps) != set(cases):
            raise ValueError("Case list mismatch")
    if not sweeps:
        raise ValueError("No results found")
    rows = []
    groups = defaultdict(list)
    for k, a in sorted(sweeps.items()):
        r = cases[k]
        if max(t["Ic"] for t in a) < 3e-8:
            raise ValueError(k + " missing compliance")
        z, e, status = threshold(a, 1e-8)
        t, _, status20 = threshold(a, 2e-8)
        if not z:
            raise ValueError(f"{k} failed at 10 nA/um: {status}")
        if (
            abs(
                sum(z[s] for s in ("G_main", "G_under", "G_tip", "G_outer"))
                / z["G_total"]
                - 1
            )
            > 1e-6
        ):
            raise ValueError("Inconsistent integrated generation " + k)
        v = voltage(z)
        v20 = voltage(t) if t else None
        if not folder:
            for u, col in [(v, "BV10"), (v20, "BV20")]:
                if (u is None) != (not r[col]) or (
                    u is not None and abs(u - float(r[col])) > 1e-7
                ):
                    raise ValueError(k + " archive mismatch " + col)
        target = 498.57 if k == "N000" else refs.get((int(r["figure"]), int(r["x_um"])))
        err = v - target if target else None
        if err is not None:
            groups[k[0]].append((err, target))
        rows.append(
            dict(
                case=k,
                figure=r["figure"],
                x_um=r["x_um"],
                BV10=v,
                BV20=v20,
                status20=status20,
                KCL_max_pct=e,
                paper_V=target,
                delta_V=err,
                APE_pct=100 * abs(err) / target if target else None,
                tip_pct=100 * z["G_tip"] / z["G_total"],
                outer_pct=100 * z["G_outer"] / z["G_total"],
            )
        )
    write_csv(out / "results.csv", rows)
    metrics = []
    for g, pairs in sorted(groups.items()):
        n = len(pairs)
        metrics.append(
            dict(
                group=g,
                n=n,
                MAE_V=sum(abs(e) for e, _ in pairs) / n,
                RMSE_V=math.sqrt(sum(e * e for e, _ in pairs) / n),
                MAPE_pct=100 * sum(abs(e) / p for e, p in pairs) / n,
            )
        )
    if metrics:
        write_csv(out / "errors.csv", metrics)
    print(f"{len(rows)} cases, {sum(map(len, sweeps.values()))} samples. Output: {out}")


if __name__ == "__main__":
    main()
