"""Figures for the README and the research note (drawn at the note's text width, 6.7 in)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from . import config as C  # noqa: E402

WIDTH = 6.7
INK, INK2, SPINE, REF = "#222222", "#555555", "#8c8c8c", "#b5b5b5"
PRO_SE, REPRESENTED = "#D55E00", "#5F6B7A"
OUTCOME_COLORS = {
    "Discharged": "#0072B2",
    "Dismissed: fee or documents": "#E69F00",
    "Dismissed: plan payments": "#F2C46D",
    "Dismissed: other or abuse": "#F8E2B2",
    "Closed without discharge": "#BDBDBD",
}


def style() -> None:
    """Three type sizes (9 titles and labels, 8 legends and notes, 7 ticks), open frame."""
    available = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams.update({
        "font.family": "Inter" if "Inter" in available else "DejaVu Sans",
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "figure.titlesize": 9,
        "axes.titlelocation": "left", "axes.titleweight": "normal", "axes.titlepad": 8,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False,
        "axes.edgecolor": SPINE, "axes.linewidth": 0.6, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK2, "ytick.color": INK2, "xtick.direction": "out", "ytick.direction": "out",
        "xtick.major.size": 3, "ytick.major.size": 3, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.04,
        "pdf.fonttype": 42, "ps.fonttype": 42,
    })


def _k(n: int) -> str:
    return f"{n / 1000:.0f}k" if n >= 10_000 else f"{n / 1000:.1f}k"


def fit_width(fig, target: float = WIDTH, tries: int = 5) -> None:
    """Resize the figure so that its tight bounding box, as saved, is `target` inches wide."""
    pad = 2 * plt.rcParams["savefig.pad_inches"]
    for _ in range(tries):
        fig.canvas.draw()
        width = fig.get_tightbbox(fig.canvas.get_renderer()).width + pad
        if abs(width - target) < 0.01:
            break
        fig.set_size_inches(fig.get_figwidth() + target - width, fig.get_figheight())


def save(fig, name: str):
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    path = C.FIGURES / f"{name}.png"
    fit_width(fig)
    fig.savefig(path)
    return path


# ------------------------------------------------------------------ figure 1
def outcomes(shares: pd.DataFrame):
    groups = [(7, "Represented"), (7, "Pro se"), (13, "Represented"), (13, "Pro se")]
    ypos = [3.5, 2.6, 1.1, 0.2]
    fig, ax = plt.subplots(figsize=(WIDTH, 2.45))
    for (ch, rep), y in zip(groups, ypos):
        row = shares[(shares["chapter"] == ch) & (shares["representation"] == rep)].iloc[0]
        parts = {
            "Discharged": row["Discharged"],
            "Dismissed: fee or documents": row["Dismissed: fee or documents"],
            "Dismissed: plan payments": row["Dismissed: plan payments"],
            "Dismissed: other or abuse": row["Dismissed: other or abuse"],
            "Closed without discharge": row["Closed, discharge withheld"] + row["Closed, no discharge (other)"],
        }
        left = 0.0
        for name, width in parts.items():
            ax.barh(y, width, left=left, height=0.72, color=OUTCOME_COLORS[name], edgecolor="white", linewidth=0.5)
            left += width
        d = parts["Discharged"]
        label = f"{d:.0f}%" if d >= 10 else f"{d:.1f}%"
        if d >= 10:
            ax.text(d - 1.2, y, label, ha="right", va="center", color="white", fontsize=8, fontweight="bold")
        else:
            ax.text(d + 1.0, y, label, ha="left", va="center", color=INK, fontsize=8, fontweight="bold")
    ax.set_yticks(ypos, [f"Chapter {ch}, {rep.lower()}  (n = {_k(int(shares[(shares['chapter'] == ch) & (shares['representation'] == rep)]['cases'].iloc[0]))})"
                         for ch, rep in groups])
    ax.tick_params(axis="y", length=0, labelsize=9, labelcolor=INK)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.3, 4.0)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("Share of cases closed in FY 2025 (%)")
    ax.set_title("Debtors without a lawyer are discharged far less often, in both chapters")
    handles = [Patch(facecolor=c, edgecolor="none", label=n) for n, c in OUTCOME_COLORS.items()]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.42, -0.30), ncol=3,
              handlelength=1.0, handleheight=0.8, columnspacing=1.4, borderaxespad=0)
    return fig


# ------------------------------------------------------------------ figure 2
def cohort(curves: pd.DataFrame, summary: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(WIDTH, 2.9))
    order = [(13, "Pro se"), (7, "Pro se"), (13, "Represented"), (7, "Represented")]
    for ch, rep in order:
        c = curves[(curves["chapter"] == ch) & (curves["representation"] == rep)]
        color = PRO_SE if rep == "Pro se" else REPRESENTED
        ax.plot(c["day"], c["dismissed_pct"], color=color, lw=1.9 if rep == "Pro se" else 1.3,
                ls="-" if ch == 13 else (0, (4, 2)))
        n = int(summary[(summary["chapter"] == ch) & (summary["representation"] == rep)]["cases"].iloc[0])
        end = c["dismissed_pct"].iloc[-1]
        ax.text(183, end, f"{rep}, chapter {ch}: {end:.0f}%  (n = {_k(n)})", va="center", ha="left",
                color=color, fontsize=8)
    ax.set_xlim(0, 180)
    ax.set_ylim(0, 100)
    ax.set_xticks(range(0, 181, 30))
    ax.set_xlabel("Days since filing")
    ax.set_ylabel("Cumulative share dismissed (%)")
    ax.margins(x=0)
    ax.set_title("Nine in ten pro se chapter 13 petitions were dismissed within six months")
    return fig


# ------------------------------------------------------------------ figure 3
SPEC_ORDER = [
    ("Raw difference", "Raw difference"),
    ("Exact match: district and petition profile", "Exact match: district + petition"),
    ("Linear probability, district fixed effects", "Linear model, district effects"),
    ("Logit, district fixed effects (effect on pro se filers)", "Logit, district effects"),
    ("Pro se at closing instead of at filing", "Representation at closing"),
    ("Single (non-joint) petitions only", "Single petitions only"),
    ("Cases with schedules filed, plus income, debt and homeownership", "Schedules filed, + finances"),
]


def gap_rows(gaps: pd.DataFrame, robust: pd.DataFrame, chapter: int) -> pd.DataFrame:
    g = gaps[(gaps["chapter"] == chapter) & (gaps["outcome"] == "discharged")].set_index("estimator")
    r = robust[robust["chapter"] == chapter].set_index("specification")
    rows = []
    for key, label in SPEC_ORDER:
        if key in g.index:
            e = g.loc[key]
            rows.append((label, e["estimate_pp"], e.get("ci_low_pp", np.nan), e.get("ci_high_pp", np.nan)))
        else:
            e = r.loc[key]
            rows.append((label, e["estimate_pp"], e["estimate_pp"] - 1.96 * e["se_pp"],
                         e["estimate_pp"] + 1.96 * e["se_pp"]))
    return pd.DataFrame(rows, columns=["label", "estimate", "low", "high"])


def gaps(gaps: pd.DataFrame, robust: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.45), sharey=True, gridspec_kw={"wspace": 0.06})
    for ax, ch in zip(axes, C.CHAPTERS):
        rows = gap_rows(gaps, robust, ch)
        y = np.arange(len(rows))[::-1]
        ax.axvline(0, color=REF, lw=0.8)
        for yi, (_, row) in zip(y, rows.iterrows()):
            if np.isfinite(row["low"]):
                ax.plot([row["low"], row["high"]], [yi, yi], color=PRO_SE, lw=1.4, solid_capstyle="butt")
            raw = row["label"] == "Raw difference"
            ax.plot(row["estimate"], yi, "o", ms=5, mfc="white" if raw else PRO_SE, mec=PRO_SE, mew=1.2)
        ax.set_xlim(-55, 3)
        ax.set_xticks(range(-50, 1, 10))
        ax.set_title(f"Chapter {ch}", fontsize=9)
        ax.tick_params(axis="y", length=0)
        ax.margins(y=0.08)
    axes[0].set_yticks(y, rows["label"], fontsize=9, color=INK)
    axes[0].spines["left"].set_visible(False)
    axes[1].spines["left"].set_visible(False)
    fig.supxlabel("Pro se minus represented discharge rate (percentage points)", fontsize=9, y=-0.04)
    fig.suptitle("The gap shrinks after adjustment but stays large in every specification",
                 x=0.0, ha="left", y=1.04, fontsize=9)
    return fig


# ------------------------------------------------------------------ figure 4
def districts(table: pd.DataFrame):
    d = table[table["ch7_pro_se_cases"] >= C.DISTRICT_MIN_PRO_SE].reset_index(drop=True)
    rng = np.random.default_rng(7)
    fig, ax = plt.subplots(figsize=(WIDTH, 2.3))
    rows = [("Pro se", "ch7_discharge_pct_pro_se", PRO_SE, 0.0), ("Represented", "ch7_discharge_pct_represented", REPRESENTED, 1.0)]
    for name, col, color, y0 in rows:
        jitter = rng.uniform(-0.14, 0.14, len(d))
        ax.scatter(d[col], y0 + jitter, s=16, color=color, alpha=0.8, linewidths=0, zorder=3)
        med = d[col].median()
        ax.plot([med, med], [y0 - 0.26, y0 + 0.26], color=INK, lw=1.6, zorder=4)
        lo, hi = d.loc[d[col].idxmin()], d.loc[d[col].idxmax()]
        for row, ha, dx in ((lo, "right", -1.2), (hi, "left", 1.2)):
            ax.annotate(f"{row['district_name']} {row[col]:.1f}%", xy=(row[col], y0 + jitter[row.name]),
                        xytext=(row[col] + dx, y0 + 0.36), ha=ha, va="center", fontsize=8, color=INK,
                        arrowprops=dict(arrowstyle="-", color=INK2, lw=0.5, shrinkA=0, shrinkB=2.5))
    ax.set_yticks([0, 1], ["Pro se", "Represented"])
    ax.tick_params(axis="y", length=0, labelsize=9, labelcolor=INK)
    ax.spines["left"].set_visible(False)
    ax.set_ylim(-0.45, 1.6)
    ax.set_xlim(25, 103)
    ax.set_xlabel("Chapter 7 discharge rate in the district (%)")
    ax.text(25.5, 1.52, f"Each dot is a district (n = {len(d)}); tick = median", fontsize=8, color=INK2, va="center")
    ax.set_title("Where a pro se debtor files matters; for represented debtors it barely does")
    return fig
