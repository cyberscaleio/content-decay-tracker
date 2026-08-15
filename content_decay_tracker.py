#!/usr/bin/env python3
"""
content-decay-tracker
======================
Findet Seiten, die zwischen zwei Zeiträumen an organischer Sichtbarkeit
verloren haben (Google Search Console Daten), und ordnet den vermutlichen
Grund grob ein (Ranking-Verlust, Sichtbarkeits-Verlust ohne Rankingabfall,
Nachfrage-Rückgang, oder unklar).

Nutzung:
    python content_decay_tracker.py period_a.csv period_b.csv

    period_a.csv = älterer Zeitraum (z.B. Q2 2026)
    period_b.csv = neuerer Zeitraum (z.B. Q3 2026)

Beide CSVs im GSC-Standardformat für die "Seiten"-Ansicht:
    page, clicks, impressions, ctr, position

Optionale Parameter:
    --min-clicks 10       Mindest-Klicks in Periode A, damit eine Seite
                           überhaupt bewertet wird (Rauschen vermeiden)
    --top 30               Wie viele Seiten in der Ausgabe (Default: 30)
    --out report.csv        Vollständigen Report zusätzlich als CSV speichern
"""

import argparse
import sys
import pandas as pd


COLUMN_ALIASES = {
    "page": ["page", "seite", "url", "landing page", "top pages"],
    "clicks": ["clicks", "klicks"],
    "impressions": ["impressions", "impressionen"],
    "ctr": ["ctr"],
    "position": ["position", "durchschnittliche position", "average position"],
}


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Erkennt Spalten unabhängig von GSC-Export-Sprache (DE/EN) und Groß-/Kleinschreibung."""
    lower_map = {c.lower().strip(): c for c in df.columns}
    rename = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in lower_map:
                rename[lower_map[alias]] = canonical
                break
    df = df.rename(columns=rename)
    missing = [c for c in ["page", "clicks", "impressions", "position"] if c not in df.columns]
    if missing:
        raise ValueError(
            f"Pflichtspalten fehlen: {missing}. "
            f"Gefundene Spalten: {list(df.columns)}"
        )
    # CTR ist optional, aus clicks/impressions ableitbar
    if "ctr" not in df.columns:
        df["ctr"] = df["clicks"] / df["impressions"].replace(0, pd.NA)
    return df


def load_period(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = normalize_columns(df)
    df["page"] = df["page"].astype(str).str.strip()
    for col in ["clicks", "impressions", "position"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # CTR kann als "3.2%" oder 0.032 vorliegen — beides normalisieren
    if df["ctr"].dtype == object:
        df["ctr"] = (
            df["ctr"].astype(str).str.replace("%", "", regex=False).astype(float) / 100
        )
    df = df.dropna(subset=["page", "clicks", "impressions", "position"])
    df = df.groupby("page", as_index=False).agg(
        clicks=("clicks", "sum"),
        impressions=("impressions", "sum"),
        position=("position", "mean"),
        ctr=("ctr", "mean"),
    )
    return df


def classify(row) -> str:
    """Grobe Root-Cause-Einordnung anhand der verfügbaren Signale.

    Ohne echte Zeitreihe (nur zwei Perioden) lässt sich "plötzlich" vs.
    "schleichend" nicht bestimmen — stattdessen wird eingeordnet, WAS
    sich verändert hat, nicht WANN.
    """
    pos_worse = row["position_change"] >= 3
    pos_stable = abs(row["position_change"]) < 1.5
    impr_drop = row["impressions_change_pct"] <= -15
    impr_stable = row["impressions_change_pct"] > -10
    ctr_drop = row["ctr_change_pct"] <= -20

    if pos_worse and impr_drop:
        return "Ranking-Verlust"
    if pos_stable and impr_stable and ctr_drop:
        return "Sichtbarkeit ohne Rankingverlust (SERP-Feature/AI-Overview-Verdacht)"
    if pos_stable and impr_drop:
        return "Nachfrage-Rückgang (Suchvolumen vermutlich gesunken)"
    if pos_worse:
        return "Leichter Ranking-Rückgang"
    return "Unklar / mehrere Faktoren"


def pct_change(old, new):
    if old in (0, None) or pd.isna(old):
        return float("nan")
    return (new - old) / old * 100


def main():
    parser = argparse.ArgumentParser(description="Findet Traffic-Decay zwischen zwei GSC-Zeiträumen.")
    parser.add_argument("period_a", help="CSV des älteren Zeitraums")
    parser.add_argument("period_b", help="CSV des neueren Zeitraums")
    parser.add_argument("--min-clicks", type=int, default=10, help="Mindest-Klicks in Periode A (Default: 10)")
    parser.add_argument("--top", type=int, default=30, help="Anzahl Seiten in der Ausgabe (Default: 30)")
    parser.add_argument("--out", help="Vollständigen Report zusätzlich als CSV speichern")
    args = parser.parse_args()

    a = load_period(args.period_a).rename(
        columns={"clicks": "clicks_a", "impressions": "impressions_a", "position": "position_a", "ctr": "ctr_a"}
    )
    b = load_period(args.period_b).rename(
        columns={"clicks": "clicks_b", "impressions": "impressions_b", "position": "position_b", "ctr": "ctr_b"}
    )

    merged = a.merge(b, on="page", how="inner")
    merged = merged[merged["clicks_a"] >= args.min_clicks].copy()

    if merged.empty:
        print(f"Keine Seiten mit >= {args.min_clicks} Klicks in Periode A gefunden, die auch in Periode B vorkommen.")
        sys.exit(0)

    merged["clicks_lost"] = merged["clicks_a"] - merged["clicks_b"]
    merged["clicks_change_pct"] = merged.apply(lambda r: pct_change(r["clicks_a"], r["clicks_b"]), axis=1)
    merged["impressions_change_pct"] = merged.apply(lambda r: pct_change(r["impressions_a"], r["impressions_b"]), axis=1)
    merged["ctr_change_pct"] = merged.apply(lambda r: pct_change(r["ctr_a"], r["ctr_b"]), axis=1)
    merged["position_change"] = merged["position_b"] - merged["position_a"]  # positiv = schlechter

    decaying = merged[merged["clicks_lost"] > 0].copy()

    if decaying.empty:
        print("Keine Seiten mit Klick-Rückgang gefunden — gute Nachrichten.")
        sys.exit(0)

    decaying["cause"] = decaying.apply(classify, axis=1)
    decaying = decaying.sort_values("clicks_lost", ascending=False)

    if args.out:
        decaying.to_csv(args.out, index=False)
        print(f"Vollständiger Report gespeichert: {args.out}\n")

    top = decaying.head(args.top)
    print(f"{len(decaying)} Seiten mit Klick-Rückgang gefunden (>= {args.min_clicks} Klicks in Periode A).")
    print(f"Top {len(top)} nach absolutem Klick-Verlust:\n")

    for _, row in top.iterrows():
        print(f"{row['page']}")
        print(
            f"  Klicks: {row['clicks_a']:.0f} → {row['clicks_b']:.0f} "
            f"({row['clicks_change_pct']:+.1f}%, -{row['clicks_lost']:.0f})"
        )
        print(
            f"  Impressionen: {row['impressions_a']:.0f} → {row['impressions_b']:.0f} "
            f"({row['impressions_change_pct']:+.1f}%)"
        )
        print(
            f"  Position: {row['position_a']:.1f} → {row['position_b']:.1f} "
            f"({row['position_change']:+.1f})"
        )
        print(f"  Vermuteter Grund: {row['cause']}")
        print()


if __name__ == "__main__":
    main()
