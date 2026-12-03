from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.gridspec as gridspec
from matplotlib.patches import Patch
import matplotlib.pyplot as plt
import pandas as pd

try:
    from policy_rate_transmission.config import PROJECT_DIR, ROLLING_WINDOW_MONTHS
except ImportError:
    from config import PROJECT_DIR, ROLLING_WINDOW_MONTHS


def export_policy_artifacts(
        results: dict[str, object],
        output_dir: Path = PROJECT_DIR,
) -> None:
    """Exports the aligned monthly panel CSV and renders a 3-panel policy transmission figure."""
    csv_path = output_dir / "fedfunds_selic_dataset.csv"
    chart_path = output_dir / "fedfunds_selic_transmission.png"

    panel: pd.DataFrame = results["enriched_panel"].copy()
    lead_lag_df: pd.DataFrame = results["lead_lag_table"].copy()
    level_table: pd.DataFrame = results["level_table"].copy()
    level_model = results["level_model"]

    # Bounded rolling level correlation (avoids ZLB near-zero variance spike in 2022)
    panel["rolling_level_corr"] = (
        panel["selic_rate"]
        .rolling(ROLLING_WINDOW_MONTHS)
        .corr(panel["fed_funds_rate"])
    )

    # 1. Export clean monthly panel to CSV
    export_df = panel.round(4)
    export_df.to_csv(csv_path, index=True)

    # 2. Build 3-panel diagnostic figure
    fig = plt.figure(figsize=(12, 9.5), dpi=300)
    gs = gridspec.GridSpec(2, 2, height_ratios=[1.22, 1.0], hspace=0.36, wspace=0.25)

    # Panel 1 (Top, full width): US Fed Funds vs. Brazil Selic Rate & Carry Spread
    ax1 = fig.add_subplot(gs[0, :])
    ax1.plot(
        panel.index,
        panel["selic_rate"],
        color="#1b9e77",
        linewidth=2.2,
        label="Brazil Effective Selic Rate (% p.a., BCB SGS 4189)",
    )
    ax1.plot(
        panel.index,
        panel["fed_funds_rate"],
        color="#1f4e78",
        linewidth=2.2,
        label="US Effective Federal Funds Rate (% p.a., FRED FEDFUNDS)",
    )
    ax1.fill_between(
        panel.index,
        panel["fed_funds_rate"],
        panel["selic_rate"],
        where=(panel["selic_rate"] >= panel["fed_funds_rate"]),
        color="#1b9e77",
        alpha=0.12,
        label="Nominal Policy Spread (Selic − Fed Funds, pp)",
    )

    beta_lvl = float(level_table.loc[level_table["term"] == "fed_funds_rate", "coef"].iloc[0])
    pval_lvl = float(level_table.loc[level_table["term"] == "fed_funds_rate", "p_value"].iloc[0])
    mean_spread = float(panel["rate_spread"].mean())

    ax1.set_ylim(-0.3, 18.2)
    ax1.set_title(
        f"US–Brazil Benchmark Policy Rates & Nominal Carry Spread (2015–Present)\n"
        f"Mean Spread: +{mean_spread:.2f} pp | Level Newey–West HAC Slope β = {beta_lvl:.2f} "
        f"(p = {pval_lvl:.4f}, R² = {level_model.rsquared:.2f})",
        fontsize=11,
        fontweight="bold",
        pad=10,
    )
    ax1.set_ylabel("Annualized Policy Rate (% p.a.)", fontweight="bold")
    ax1.xaxis.set_major_locator(mdates.YearLocator())
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.grid(True, linestyle=":", alpha=0.55)
    ax1.legend(loc="upper left", ncol=2, frameon=True, fontsize=8.8)

    # Panel 2 (Bottom Left): Lead-Lag Cross-Correlation Profile
    ax2 = fig.add_subplot(gs[1, 0])
    bar_colors = [
        "#1b9e77" if sig == "Yes" else "#8da0cb"
        for sig in lead_lag_df["significant_5pct"]
    ]
    bars = ax2.bar(
        lead_lag_df["lag_months"],
        lead_lag_df["pearson_r"],
        color=bar_colors,
        alpha=0.88,
        width=0.68,
        zorder=3,
    )
    ax2.axhline(0, color="#444444", linewidth=0.9, zorder=2)
    ax2.axvline(0, color="#d95f02", linestyle="--", linewidth=1.1, zorder=2)
    ax2.set_ylim(-0.18, 0.46)
    ax2.set_xticks(lead_lag_df["lag_months"])
    ax2.set_title(
        "Lead–Lag Cross-Correlation: Corr(ΔFedFunds(t), ΔSelic(t+k))",
        fontsize=10.2,
        fontweight="bold",
    )
    ax2.set_xlabel("Lag k in Months (k < 0: Selic Leads | k > 0: Fed Leads)", fontsize=9)
    ax2.set_ylabel("Pearson Correlation (r)", fontweight="bold", fontsize=9.5)
    ax2.grid(axis="y", linestyle=":", alpha=0.55, zorder=1)

    for bar in bars:
        h = bar.get_height()
        y_pos = h + 0.015 if h >= 0 else h - 0.02
        va = "bottom" if h >= 0 else "top"
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            y_pos,
            f"{h:.2f}",
            ha="center",
            va=va,
            fontsize=7.6,
            bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.75),
            zorder=4,
            )

    legend_handles = [
        Patch(facecolor="#1b9e77", alpha=0.88, label="Significant (p < 0.05)"),
        Patch(facecolor="#8da0cb", alpha=0.88, label="Not Significant (p ≥ 0.05)"),
    ]
    ax2.legend(handles=legend_handles, loc="upper right", frameon=True, fontsize=8.5)

    # Panel 3 (Bottom Right): 24-Month Rolling Policy Regime Co-Movement
    ax3 = fig.add_subplot(gs[1, 1])
    rolling_valid = panel.dropna(subset=["rolling_level_corr", "rolling_diff_corr"])
    ax3.plot(
        rolling_valid.index,
        rolling_valid["rolling_level_corr"],
        color="#2b8cbe",
        linewidth=2.0,
        label=f"{ROLLING_WINDOW_MONTHS}M Rolling Level Correlation (r)",
    )
    ax3.plot(
        rolling_valid.index,
        rolling_valid["rolling_diff_corr"],
        color="#d95f02",
        linestyle="--",
        linewidth=1.9,
        label=f"{ROLLING_WINDOW_MONTHS}M Rolling Rate-Change Corr (r)",
    )
    ax3.axhline(0, color="#444444", linewidth=0.9)
    ax3.set_ylim(-1.12, 1.45)
    ax3.set_title(
        f"Time-Varying Co-Movement ({ROLLING_WINDOW_MONTHS}-Month Rolling Window)",
        fontsize=10.5,
        fontweight="bold",
    )
    ax3.set_ylabel("Rolling Pearson Correlation (r)", fontweight="bold", fontsize=9.5)
    ax3.xaxis.set_major_locator(mdates.YearLocator(2))
    ax3.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax3.grid(True, linestyle=":", alpha=0.55)
    ax3.legend(loc="upper left", frameon=True, fontsize=8.5)

    plt.savefig(chart_path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print(f"\nSaved dataset to: {csv_path.name} ({len(export_df)} rows, {export_df.shape[1]} columns)")
    print(f"Saved chart to:   {chart_path.name}")