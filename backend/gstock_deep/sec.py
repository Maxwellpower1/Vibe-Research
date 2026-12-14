"""SEC EDGAR filings."""
from __future__ import annotations

import gstock
from gstock_deep import official as _official
from gstock_deep.common import _FORM_LABEL
from gstock_deep.official import official_get


def ticker_to_cik(ticker: str) -> dict:
    t = ticker.strip().upper()
    if not t:
        return {}
    if _official._cik_cache is None:
        raw = official_get("https://www.sec.gov/files/company_tickers.json", as_json=True)
        _official._cik_cache = raw if isinstance(raw, dict) else {}
    for _, v in (_official._cik_cache or {}).items():
        if (v or {}).get("ticker") == t:
            return {
                "ticker": t,
                "cik": str(v["cik_str"]).zfill(10),
                "company": v.get("title"),
            }
    return {}


def sec_filings(query: str, form_type: str | None = None, limit: int = 40) -> dict:
    """Company SEC filings (US only)."""
    info = gstock.resolve_symbol(query)
    if not info or info.get("market") not in ("NASDAQ", "NYSE", "US"):
        return {}
    mapping = ticker_to_cik(info["code"])
    if not mapping:
        return {}
    cik = mapping["cik"]
    data = official_get(f"https://data.sec.gov/submissions/CIK{cik}.json", as_json=True)
    recent = ((data or {}).get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    accessions = recent.get("accessionNumber") or []
    primary_docs = recent.get("primaryDocument") or []
    descriptions = recent.get("primaryDocDescription") or []
    filings = []
    for i in range(len(forms)):
        if form_type and forms[i] != form_type:
            continue
        acc = accessions[i] if i < len(accessions) else ""
        doc = primary_docs[i] if i < len(primary_docs) else ""
        filings.append({
            "form": forms[i],
            "form_label": _FORM_LABEL.get(forms[i], ""),
            "date": dates[i] if i < len(dates) else "",
            "accession_number": acc,
            "description": descriptions[i] if i < len(descriptions) else "",
            "url": (
                f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
                f"{acc.replace('-', '')}/{doc}"
                if acc and doc else None
            ),
        })
        if len(filings) >= limit:
            break
    return {
        "code": info["code"],
        "name": info["name"],
        "cik": cik,
        "company_name": (data or {}).get("name") or mapping.get("company"),
        "filings": filings,
    }

