from pathlib import Path
import pandas as pd
import requests

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://api.mfapi.in/mf/{code}"

# Codes taken from the Day 1 task spec; verify against 01_fund_master.csv after ingestion.
SCHEMES = {
    125497: "hdfc_top_100_direct",
    119551: "sbi_bluechip",
    120503: "icici_bluechip",
    118632: "nippon_large_cap",
    119092: "axis_bluechip",
    120841: "kotak_bluechip",
}


def fetch_scheme(code: int, slug: str) -> Path:
    response = requests.get(BASE_URL.format(code=code), timeout=30)
    response.raise_for_status()
    payload = response.json()

    meta = payload.get("meta", {})
    records = payload.get("data", [])
    if not records:
        raise ValueError(f"No NAV rows returned for AMFI code {code}")

    df = pd.DataFrame(records)
    df["amfi_code"] = str(meta.get("scheme_code", code)).strip()
    df["scheme_name"] = meta.get("scheme_name", slug)
    df["fund_house"] = meta.get("fund_house", "")
    df["scheme_category"] = meta.get("scheme_category", "")
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")

    out_file = RAW_DIR / f"live_nav_{code}_{slug}.csv"
    df.to_csv(out_file, index=False)
    print(f"[OK] {code} ({slug}) -> {out_file} ({len(df)} rows)")
    return out_file


def main() -> None:
    for code, slug in SCHEMES.items():
        try:
            fetch_scheme(code, slug)
        except Exception as exc:
            print(f"[ERR] {code} ({slug}): {exc}")


if __name__ == "__main__":
    main()