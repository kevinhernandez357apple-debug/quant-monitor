"""Crea la figura del rapporto dai soli dati aggregati pubblicati."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def euro_number(value):
    return f"{value:,.0f}".replace(",", ".")


def draw(folder):
    scenarios = json.loads((folder / "replay.json").read_text())["scenarios"]
    months = ["2026-09", "2026-10", "2026-11"]
    fig, (equity, outcomes) = plt.subplots(
        1, 2, figsize=(9, 3.9), gridspec_kw={"width_ratios": [1, 1.2]}
    )
    palette = {"base": "#006e66", "adverse": "#995815"}
    series = [("base", "Costi base"), ("adverse", "Costi avversi")]
    for name, label in series:
        account = scenarios[name]["accounts"]["0"]
        nav = [10000, *(account["month_end_usd"][m] for m in months)]
        equity.plot(range(4), nav, marker="o", lw=2.2, color=palette[name], label=label)
    equity.axhline(10000, color="#53636e", lw=1, ls="--", zorder=0)
    equity.set_xticks(range(4), ["3 set", "30 set", "31 ott", "28 nov"])
    equity.set_ylim(8610, 10500)
    equity.set_yticks(
        [9000, 9500, 10000, 10500], ["9.000", "9.500", "10.000", "10.500"]
    )
    equity.set_ylabel("Saldo del conto (USD)")
    equity.legend(frameon=False, loc="lower left", ncol=1, fontsize=9)
    equity.set_title("Conto da 10.000 USD, senza apporti", loc="left", size=12, pad=12)
    names = [
        "Target 3 fisso",
        "Esclusi 3 segnali\ndiscrezionali",
        "Base",
        "Costi avversi",
        "PAC oro base",
    ]
    values = [
        scenarios[k]["accounts"]["0"]["net_usd"]
        for k in ("fixed_TP3", "strict_visual", "base", "adverse")
    ]
    values.append(scenarios["base"]["accounts"]["0"]["pac_gold_usd"] - 10000)
    colors = ["#607b87", "#607b87", palette["base"], palette["adverse"], "#677077"]
    outcomes.barh(range(len(values)), values, color=colors, height=0.58)
    outcomes.set_xlim(-2070, 35)
    outcomes.set_xticks([-1800, -1200, -600, 0], ["−1.800", "−1.200", "−600", "0"])
    outcomes.set_yticks(range(len(values)), names)
    outcomes.invert_yaxis()
    for i, value in enumerate(values):
        outcomes.text(
            value + 30,
            i,
            "−" + euro_number(abs(value)),
            color="white",
            ha="left",
            va="center",
            fontsize=9,
            fontweight="bold",
        )
    outcomes.set_title("Risultato finale dopo i costi", loc="left", size=12, pad=12)
    outcomes.set_xlabel("Guadagno o perdita (USD)")
    for axis in (equity, outcomes):
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color("#bfc9ce")
        axis.tick_params(length=0, labelsize=9, pad=5)
    equity.grid(axis="y", alpha=0.22)
    fig.tight_layout(w_pad=2.4)
    fig.savefig(folder / "conto-e-sensibilita.png", dpi=150, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    draw(parser.parse_args().folder)
