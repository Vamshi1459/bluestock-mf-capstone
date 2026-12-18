from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")
REPORT_FILE = Path("reports/day1_data_quality_summary.md")
AMFI_COLS = ("amfi_code", "scheme_code", "code")


def find_column(df: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    mapping = {col.strip().lower(): col for col in df.columns}
    for cand in candidates:
        if cand in mapping:
            return mapping[cand]
    return None


def load_raw_csvs() -> dict[str, pd.DataFrame]:
    files = sorted(
        p for p in RAW_DIR.glob("*.csv") if not p.name.startswith("live_nav_")
    )
    datasets: dict[str, pd.DataFrame] = {}

    for path in files:
        df = pd.read_csv(path, low_memory=False)
        datasets[path.name] = df
        null_cols = df.columns[df.isna().any()].tolist()
        print(f"\n=== {path.name} ===")
        print(f"shape: {df.shape}")
        print(df.dtypes)
        print(df.head(5))
        print(f"anomalies -> duplicates={df.duplicated().sum()}, null_cols={null_cols}")

    return datasets


def pick_by_token(datasets: dict[str, pd.DataFrame], token: str) -> tuple[str, pd.DataFrame] | None:
    for name, df in datasets.items():
        if token in name.lower():
            return name, df
    return None


def main() -> None:
    datasets = load_raw_csvs()
    summary_lines = [
        "# Day 1 Data Quality Summary",
        "",
        f"- Total non-API CSVs loaded: {len(datasets)}",
    ]

    fm_entry = pick_by_token(datasets, "fund_master")
    nav_entry = pick_by_token(datasets, "nav_history")

    if not fm_entry:
        print("\n[WARN] fund_master CSV not found in data/raw/")
        return

    fm_name, fm = fm_entry
    print(f"\n--- Fund Master Exploration ({fm_name}) ---")

    checks = [
        ("fund_houses", ("fund_house", "amc")),
        ("categories", ("category", "scheme_category")),
        ("sub_categories", ("sub_category", "subcategory")),
        ("risk_grades", ("risk_grade", "risk_category", "riskometer")),
    ]
    for label, candidates in checks:
        col = find_column(fm, candidates)
        if col:
            unique_vals = sorted(fm[col].dropna().astype(str).unique())
            print(f"{label} ({col}, n={len(unique_vals)}): {unique_vals}")
            summary_lines.append(f"- `{label}` (`{col}`): {len(unique_vals)} unique values")

    fm_amfi = find_column(fm, AMFI_COLS)
    if fm_amfi:
        codes = fm[fm_amfi].dropna().astype(str).str.strip()
        lengths = codes.str.len().value_counts().to_dict()
        non_numeric = codes[~codes.str.isdigit()].tolist()
        print(f"AMFI code structure: unique={codes.nunique()}, lengths={lengths}, non_numeric={non_numeric}")
        summary_lines.append(
            f"- AMFI codes: {codes.nunique()} unique, lengths={lengths}, non_numeric={non_numeric}"
        )

    if nav_entry and fm_amfi:
        nav_name, nav = nav_entry
        nav_amfi = find_column(nav, AMFI_COLS)
        if nav_amfi:
            fm_set = set(fm[fm_amfi].dropna().astype(str).str.strip())
            nav_set = set(nav[nav_amfi].dropna().astype(str).str.strip())
            missing = sorted(fm_set - nav_set)
            print(f"\nAMFI validation ({fm_name} -> {nav_name}): missing={len(missing)}")
            if missing:
                print("Missing codes:", missing[:25])
            summary_lines.append(
                f"- AMFI coverage in `{nav_name}`: {len(fm_set) - len(missing)}/{len(fm_set)} matched"
            )
            if missing:
                summary_lines.append(f"- Missing AMFI codes (sample): {missing[:25]}")

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    print(f"\n[OK] Summary written to {REPORT_FILE}")


if __name__ == "__main__":
    main()