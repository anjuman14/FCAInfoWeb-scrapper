"""Estimate how retail food prices moved around India's March 2020 lockdown.

Design choices (see README for the reasoning):
  * Outcomes are log prices, so coefficients read as approximate % changes.
  * Category outcomes are indices: the mean over a category's items of
    log(price) minus that state's own pre-lockdown mean log price for the item.
    This stops expensive items (e.g. tea) from dominating and stops missing
    items from shifting the average.
  * Missing prices are interpolated within each state over time (never across
    states) and results are also shown without interpolation.
  * State fixed effects, standard errors clustered by state.
  * Two specifications: post-lockdown dummy only; dummy plus a linear weekly trend.

Example:
    python src/analysis.py --data data/processed/panel_data.csv
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS

GROUPS = {
    "Perishable": ["Milk @", "Potato", "Onion", "Tomato"],
    "Other non-perishable": ["Rice", "Wheat", "Atta (Wheat)", "Gur", "Tea Loose", "Salt Pack (Iodised)", "Sugar"],
    "Pulses": ["Gram Dal", "Tur/Arhar Dal", "Urad Dal", "Moong Dal", "Masoor Dal"],
    "Oils": ["Groundnut Oil (Packed)", "Mustard Oil (Packed)", "Vanaspati (Packed)",
             "Soya Oil (Packed)", "Sunflower Oil (Packed)", "Palm Oil (Packed)"],
}
ITEMS = [item for items in GROUPS.values() for item in items]
ITEM_GROUP = {item: g for g, items in GROUPS.items() for item in items}
COLORS = dict(zip(GROUPS, plt.rcParams["axes.prop_cycle"].by_key()["color"]))
SPECS = [("post only", False), ("post + weekly trend", True)]


# --------------------------------------------------------------------------- data
def load_panel(path):
    panel = pd.read_csv(path, parse_dates=["Date"])
    if panel.duplicated(["State", "Date"]).any():
        raise SystemExit("panel has duplicate State/Date rows; rebuild it with src/build_panel.py")
    return panel


def prepare(panel, cutoff, interpolate):
    df = panel.sort_values(["State", "Date"]).reset_index(drop=True)
    df[ITEMS] = df[ITEMS].where(df[ITEMS] > 0)  # logs need positive prices
    if interpolate:
        df[ITEMS] = df.groupby("State")[ITEMS].transform(lambda s: s.interpolate(limit_area="inside"))

    df["post"] = (df["Date"] >= pd.Timestamp(cutoff)).astype(int)
    df["trend"] = (df["Date"] - df["Date"].min()).dt.days / 7  # weeks since first date

    logp = np.log(df[ITEMS])
    pre_mean = logp[df["post"] == 0].groupby(df["State"]).mean()
    dev = logp - pre_mean.reindex(df["State"]).to_numpy()  # log points vs own pre-lockdown mean
    for item in ITEMS:
        df[f"log_{item}"] = logp[item]
        df[f"dev_{item}"] = dev[item]
    for group, items in GROUPS.items():
        df[f"idx_{group}"] = dev[items].mean(axis=1, skipna=True)
    return df


# ----------------------------------------------------------------------- estimation
def fit_fe(df, outcome, trend):
    cols = ["post"] + (["trend"] if trend else [])
    d = df.set_index(["State", "Date"])[cols + [outcome]].dropna()
    return PanelOLS(d[outcome], d[cols], entity_effects=True).fit(cov_type="clustered", cluster_entity=True)


def tidy(res, level, outcome, group, spec):
    b, se, p = res.params["post"], res.std_errors["post"], res.pvalues["post"]
    lo, hi = res.conf_int().loc["post"]
    pct = lambda x: (np.exp(x) - 1) * 100
    return {
        "level": level, "outcome": outcome, "group": group, "spec": spec,
        "coef_log": b, "se": se, "p_value": p,
        "pct_change": pct(b), "pct_ci_low": pct(lo), "pct_ci_high": pct(hi),
        "within_r2": res.rsquared_within, "n_obs": int(res.nobs), "n_states": int(res.entity_info["total"]),
    }


def run_all(df, include_items=True):
    rows = []
    for spec, trend in SPECS:
        for group in GROUPS:
            rows.append(tidy(fit_fe(df, f"idx_{group}", trend), "category", group, group, spec))
        if include_items:
            for item in ITEMS:
                rows.append(tidy(fit_fe(df, f"log_{item}", trend), "item", item, ITEM_GROUP[item], spec))
    return pd.DataFrame(rows)


# -------------------------------------------------------------------------- output
def stars(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""


def md_table(frame, label_col):
    lines = [f"| {label_col} | Change (%) | 95% CI | p-value | Within R² | Obs. |", "|---|---|---|---|---|---|"]
    for _, r in frame.iterrows():
        lines.append(
            f"| {r['outcome']} | {r['pct_change']:+.2f}{stars(r['p_value'])} | "
            f"[{r['pct_ci_low']:+.2f}, {r['pct_ci_high']:+.2f}] | {r['p_value']:.3f} | "
            f"{r['within_r2']:.3f} | {r['n_obs']} |"
        )
    return "\n".join(lines)


def write_summary(path, main, robust, cutoff):
    text = [
        "# Results summary",
        "",
        f"Lockdown cutoff: **{cutoff}** (first day the lockdown was in force). "
        "Dependent variables are log prices; 'Change (%)' is the estimated difference between "
        "the post- and pre-lockdown periods. State fixed effects, standard errors clustered by state. "
        "\\*p<0.1, \\*\\*p<0.05, \\*\\*\\*p<0.01.",
        "",
    ]
    for spec, _ in SPECS:
        sub = main[main["spec"] == spec]
        text += [f"## Categories, {spec}", "", md_table(sub[sub["level"] == "category"], "Category"), ""]
    for spec, _ in SPECS:
        sub = main[(main["spec"] == spec) & (main["level"] == "item")].sort_values("pct_change", ascending=False)
        text += [f"## Individual commodities, {spec}", "", md_table(sub, "Commodity"), ""]
    text += ["## Robustness: category effects under alternative choices", ""]
    for name, sub in robust.groupby("config", sort=False):
        for spec, _ in SPECS:
            part = sub[sub["spec"] == spec]
            text += [f"**{name}, {spec}**", "", md_table(part, "Category"), ""]
    Path(path).write_text("\n".join(text), encoding="utf-8")


def fig_group_trends(df, cutoff, path):
    daily = df.groupby("Date")[[f"idx_{g}" for g in GROUPS]].mean() * 100
    fig, axes = plt.subplots(2, 2, figsize=(12, 7), sharex=True)
    for ax, group in zip(axes.ravel(), GROUPS):
        s = daily[f"idx_{group}"]
        ax.plot(s.index, s, color=COLORS[group], alpha=0.35, lw=1, label="daily")
        ax.plot(s.index, s.rolling(7, min_periods=3, center=True).mean(), color=COLORS[group], lw=2, label="7-day mean")
        ax.axvline(pd.Timestamp(cutoff), color="k", ls="--", lw=1)
        ax.axhline(0, color="grey", lw=0.6)
        ax.set_title(group)
        ax.set_ylabel("% vs state's pre-lockdown mean")
        ax.legend(frameon=False, fontsize=8)
    fig.suptitle("Category price indices around the lockdown (dashed line = cutoff)")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_item_trends(df, cutoff, path):
    daily = df.groupby("Date")[[f"dev_{i}" for i in ITEMS]].mean() * 100
    fig, axes = plt.subplots(4, 6, figsize=(20, 11), sharex=True)
    for ax, item in zip(axes.ravel(), ITEMS):
        s = daily[f"dev_{item}"]
        ax.plot(s.index, s, color=COLORS[ITEM_GROUP[item]], lw=1)
        ax.axvline(pd.Timestamp(cutoff), color="k", ls="--", lw=0.8)
        ax.axhline(0, color="grey", lw=0.5)
        ax.set_title(item, fontsize=9)
        ax.tick_params(labelsize=7)
    for ax in axes.ravel()[len(ITEMS):]:
        ax.axis("off")
    fig.suptitle("Commodity prices, % vs each state's pre-lockdown mean (national average)")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_state_changes(df, path):
    fig, axes = plt.subplots(2, 2, figsize=(14, 13))
    post = df[df["post"] == 1]
    for ax, group in zip(axes.ravel(), GROUPS):
        s = (post.groupby("State")[f"idx_{group}"].mean() * 100).dropna().sort_values()
        ax.barh(s.index, s.values, color=COLORS[group])
        ax.axvline(0, color="k", lw=0.8)
        ax.set_title(group)
        ax.set_xlabel("Mean post-lockdown price vs pre-lockdown mean (%)")
        ax.tick_params(axis="y", labelsize=8)
    fig.suptitle("State-wise price change after the lockdown")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_coefficients(main, path):
    sub = main[(main["level"] == "item") & (main["spec"] == "post only")].sort_values("pct_change")
    fig, ax = plt.subplots(figsize=(8, 9))
    y = np.arange(len(sub))
    for yi, (_, r) in zip(y, sub.iterrows()):
        c = COLORS[r["group"]]
        ax.errorbar(r["pct_change"], yi, xerr=[[r["pct_change"] - r["pct_ci_low"]], [r["pct_ci_high"] - r["pct_change"]]],
                    fmt="o", color=c, capsize=3)
    ax.set_yticks(y, sub["outcome"], fontsize=8)
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlabel("Post-lockdown price change (%), 95% CI (state-clustered)")
    handles = [plt.Line2D([], [], marker="o", ls="", color=c, label=g) for g, c in COLORS.items()]
    ax.legend(handles=handles, frameon=False, loc="lower right")
    ax.set_title("Commodity-level estimates (state FE, post-lockdown dummy)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", default="data/processed/panel_data.csv")
    parser.add_argument("--cutoff", default="2020-03-25",
                        help="First day counted as post-lockdown (default 2020-03-25, the first day the "
                             "lockdown was in force; it was announced on 24 March)")
    parser.add_argument("--no-interpolate", action="store_true", help="Use observed prices only")
    parser.add_argument("--results", default="results")
    parser.add_argument("--figures", default="figures")
    args = parser.parse_args()

    results_dir, fig_dir = Path(args.results), Path(args.figures)
    results_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    panel = load_panel(args.data)
    df = prepare(panel, args.cutoff, interpolate=not args.no_interpolate)
    main_res = run_all(df)
    main_res.to_csv(results_dir / "regression_results.csv", index=False)

    configs = [(f"Cutoff {c}, interpolated", c, True) for c in ("2020-03-24", "2020-03-25")]
    configs.append((f"Cutoff {args.cutoff}, observed prices only", args.cutoff, False))
    robust = []
    for name, cutoff, interp in configs:
        r = run_all(prepare(panel, cutoff, interp), include_items=False)
        robust.append(r.assign(config=name))
    robust = pd.concat(robust, ignore_index=True)
    robust.to_csv(results_dir / "robustness_results.csv", index=False)

    write_summary(results_dir / "summary.md", main_res, robust, args.cutoff)
    fig_group_trends(df, args.cutoff, fig_dir / "category_trends.png")
    fig_item_trends(df, args.cutoff, fig_dir / "commodity_trends.png")
    fig_state_changes(df, fig_dir / "state_changes.png")
    fig_coefficients(main_res, fig_dir / "commodity_coefficients.png")

    print(f"{df['State'].nunique()} states, {df['Date'].nunique()} days, {len(df)} rows")
    print(f"Wrote {results_dir}/summary.md, regression_results.csv, robustness_results.csv and 4 figures in {fig_dir}/")


if __name__ == "__main__":
    main()
