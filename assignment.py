#!/usr/bin/env python3
"""
Pyro Internship Assignment - Part D (Python)
Author: Vinayaka

Q13  Read the OTA CSV, print the delivery-slot table, save ota_slots.png,
     and cope with FAILED / NULL / malformed rows without crashing.
Q14  TBCD helpers: decode_tbcd() and encode_tbcd().

Usage:
    python assignment.py                       # uses ota_report_sample.csv
    python assignment.py path/to/file.csv -o chart.png
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # no display needed
import matplotlib.pyplot as plt
import pandas as pd

# Slot edges in SECONDS, half-open [lo, hi): exactly 300 s belongs to "5-10 min".
SLOT_EDGES = [0, 300, 600, 900, 3600, float("inf")]
SLOT_LABELS = ["0-5 min", "5-10 min", "10-15 min", "15-60 min", "over 60 min"]


# ---------------------------------------------------------------- Q13 ------
def load_data(path):
    """Read the CSV and clean it. Returns (clean_df, number_of_dropped_rows)."""
    # TIMSI must stay a string, otherwise the leading zeros are lost.
    df = pd.read_csv(path, dtype={"TIMSI": str}, skipinitialspace=True)
    df.columns = df.columns.str.strip().str.upper()

    missing = {"TIMSI", "CDT", "MDT", "DLR_STATUS"} - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing column(s): {sorted(missing)}")

    df["TIMSI"] = df["TIMSI"].str.strip()
    df["DLR_STATUS"] = df["DLR_STATUS"].astype(str).str.strip().str.upper()
    # Empty / unparsable timestamps become NaT instead of raising.
    df["CDT"] = pd.to_datetime(df["CDT"], errors="coerce")
    df["MDT"] = pd.to_datetime(df["MDT"], errors="coerce")

    # A row without a TIMSI or creation time cannot be analysed at all.
    bad = df["TIMSI"].isna() | (df["TIMSI"] == "") | df["CDT"].isna()
    return df[~bad].copy(), int(bad.sum())


def delivery_times(df):
    """One row per TIMSI: first CDT -> last MDT of its DELIVERED rows."""
    delivered_rows = df[(df["DLR_STATUS"] == "DELIVERED") & df["MDT"].notna()]
    first_cdt = df.groupby("TIMSI")["CDT"].min().rename("first_cdt")
    last_mdt = delivered_rows.groupby("TIMSI")["MDT"].max().rename("last_mdt")

    out = pd.concat([first_cdt, last_mdt], axis=1)   # TIMSI without delivery -> NaT
    out["delivered"] = out["last_mdt"].notna()
    out["delivery_seconds"] = (out["last_mdt"] - out["first_cdt"]).dt.total_seconds()
    out["delivery_minutes"] = (out["delivery_seconds"] / 60).round(2)
    return out


def slot_table(times):
    """Slot, count, percentage, cumulative percentage (delivered TIMSIs only)."""
    ok = times[times["delivered"] & (times["delivery_seconds"] >= 0)]
    slot = pd.cut(ok["delivery_seconds"], bins=SLOT_EDGES, labels=SLOT_LABELS,
                  right=False)
    counts = slot.value_counts().reindex(SLOT_LABELS, fill_value=0)

    total = int(counts.sum())
    table = counts.rename("timsi_count").to_frame()
    if total:
        table["pct"] = (100 * counts / total).round(2)
        # cumulate the raw counts, not the rounded pct, so it ends at exactly 100
        table["cumulative_pct"] = (100 * counts.cumsum() / total).round(2)
    else:
        table["pct"] = table["cumulative_pct"] = 0.0
    table.index.name = "slot"
    return table


def save_chart(table, out_path):
    fig, ax = plt.subplots(figsize=(7, 4.2))
    bars = ax.bar(table.index, table["pct"], color="#c8501e", width=0.65)
    for bar, n, p in zip(bars, table["timsi_count"], table["pct"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.8,
                f"{p:.1f}%\n(n={n})", ha="center", va="bottom", fontsize=9)
    ax.set_ylim(0, max(table["pct"].max() * 1.35, 10))
    ax.set_ylabel("Share of delivered TIMSIs (%)")
    ax.set_xlabel("Delivery time (first CDT to last MDT)")
    ax.set_title("OTA delivery-time distribution")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_analysis(csv_path, out_png):
    try:
        df, dropped = load_data(csv_path)
    except FileNotFoundError:
        sys.exit(f"File not found: {csv_path}")
    except (ValueError, pd.errors.EmptyDataError) as exc:
        sys.exit(f"Cannot read {csv_path}: {exc}")

    if df.empty:
        sys.exit("No usable rows in the CSV.")
    if dropped:
        print(f"Note: {dropped} unusable row(s) skipped (missing TIMSI/CDT).\n")

    times = delivery_times(df)
    negative = times[times["delivery_seconds"] < 0]
    if len(negative):
        print(f"Warning: MDT earlier than CDT for {list(negative.index)}; excluded.\n")

    print("Delivery time per TIMSI")
    print(times[["first_cdt", "last_mdt", "delivery_seconds", "delivery_minutes"]]
          .to_string(), "\n")

    table = slot_table(times)
    print("Slot distribution (delivered TIMSIs only)")
    print(table.to_string(), "\n")

    undelivered = list(times.index[~times["delivered"]])
    print(f"Never delivered ({len(undelivered)}): {undelivered}")

    if table["timsi_count"].sum() == 0:
        print("No delivered TIMSIs - chart not created.")
        return
    save_chart(table, out_png)
    print(f"Chart saved to {out_png}")


# ---------------------------------------------------------------- Q14 ------
def decode_tbcd(hex_string):
    """Decode TBCD hex (nibbles swapped, F filler) into a digit string.

    decode_tbcd("00 01 01 21 43 65 87 F9") -> "001010123456789"
    """
    cleaned = "".join(str(hex_string).split()).replace("0x", "").replace("0X", "")
    if not cleaned or len(cleaned) % 2:
        raise ValueError("TBCD hex must contain a whole number of bytes")
    try:
        data = bytes.fromhex(cleaned)
    except ValueError:
        raise ValueError(f"not valid hex: {hex_string!r}") from None

    digits = []
    for i, byte in enumerate(data):
        low, high = byte & 0x0F, byte >> 4          # low nibble comes first
        last = i == len(data) - 1
        for nib, is_high in ((low, False), (high, True)):
            if nib == 0xF:
                # F is only legal as filler: the high nibble of the LAST byte.
                if not (last and is_high):
                    raise ValueError("filler F in the middle of the number")
                continue
            if nib > 9:
                raise ValueError(f"nibble {nib:X} is not a digit (IMSI has 0-9 only)")
            digits.append(str(nib))
    return "".join(digits)


def encode_tbcd(digits):
    """Encode a digit string into TBCD hex (uppercase, space separated).

    encode_tbcd("001010123456789") -> "00 01 01 21 43 65 87 F9"
    """
    digits = str(digits).strip()
    if not digits.isascii() or not digits.isdigit():
        raise ValueError("IMSI must contain digits 0-9 only")
    if len(digits) % 2:
        digits += "F"                               # odd length: pad the last high nibble
    return " ".join(f"{digits[i + 1]}{digits[i]}" for i in range(0, len(digits), 2))


def tbcd_selftest():
    assert decode_tbcd("00 01 01 21 43 65 87 F9") == "001010123456789"
    assert encode_tbcd("001010123456789") == "00 01 01 21 43 65 87 F9"
    assert decode_tbcd(encode_tbcd("404450123456789")) == "404450123456789"
    assert decode_tbcd(encode_tbcd("2345")) == "2345"            # even length, no filler
    assert decode_tbcd("00010121436587f9") == "001010123456789"  # no spaces, lowercase
    for bad in ("", "0", "ZZ", "1F 21", "A1"):
        try:
            decode_tbcd(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad!r} should have been rejected")
    print('decode_tbcd("00 01 01 21 43 65 87 F9") =',
          decode_tbcd("00 01 01 21 43 65 87 F9"))
    print('encode_tbcd("001010123456789")          =', encode_tbcd("001010123456789"))
    print("TBCD self-test passed.")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="OTA delivery analysis + TBCD helpers")
    ap.add_argument("csv", nargs="?", default=str(here / "ota_report_sample.csv"))
    ap.add_argument("-o", "--out", default=str(here / "ota_slots.png"))
    args = ap.parse_args()
    run_analysis(args.csv, args.out)
    print("\n--- Q14: TBCD ---")
    tbcd_selftest()
