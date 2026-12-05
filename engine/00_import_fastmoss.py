#!/usr/bin/env python3
"""FastMoss CSV / XLSX / TXT Smart Bulk Importer for TikTok Factory.

Automatically parses FastMoss exported tables (both Chinese and English column headers):
- Extracts TikTok/Douyin video URLs (strictly skips /photo/ slideshow posts)
- Excludes target market region (default: excludes Vietnam/VN so ads stay 100% cross-region fresh)
- Sorts by Views / Likes descending (highest-performing viral videos first)
- Caps max videos per creator (default: 1 per creator -> 100 videos = 100 different creators!)
- Writes clean deduplicated URLs to products/<sku>/raw_videos/urls.txt + import_summary.json
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile


URL_RE = re.compile(r"https?://(?:www\.|vm\.|vt\.)?(?:tiktok\.com|douyin\.com|youtube\.com|youtu\.be)/[^\s\"',;]+", re.I)
VN_MARKERS = {"vn", "vietnam", "viet nam", "việt nam", "越南"}


def parse_number(val: str) -> float:
    if not val:
        return 0.0
    s = str(val).strip().lower().replace(",", "").replace(" ", "")
    m = re.match(r"^([0-9.]+)\s*([kmw万亿]?)$", s)
    if not m:
        digits = re.sub(r"[^0-9.]", "", s)
        try:
            return float(digits) if digits else 0.0
        except ValueError:
            return 0.0
    num = float(m.group(1))
    unit = m.group(2)
    mult = {"k": 1e3, "m": 1e6, "w": 1e4, "万": 1e4, "亿": 1e8}.get(unit, 1.0)
    return num * mult


def read_xlsx_rows(path: Path) -> list[list[str]]:
    """Dependency-free XLSX reader using stdlib zipfile + ElementTree."""
    rows: list[list[str]] = []
    with zipfile.ZipFile(path, "r") as zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    txt = "".join(t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t")
                    shared.append(txt)
        sheet_name = next((n for n in sorted(zf.namelist()) if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")), None)
        if not sheet_name:
            return rows
        sroot = ET.fromstring(zf.read(sheet_name))
        for row_el in sroot.iter():
            if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                continue
            vals = []
            for c_el in row_el:
                if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                    continue
                ctype = c_el.attrib.get("t", "")
                val = ""
                if ctype == "inlineStr":
                    val = "".join(t.text or "" for t in c_el.iter() if t.tag.endswith("}t") or t.tag == "t")
                else:
                    v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                    if v_el is not None and v_el.text is not None:
                        if ctype == "s":
                            idx = int(v_el.text)
                            val = shared[idx] if 0 <= idx < len(shared) else ""
                        else:
                            val = v_el.text
                vals.append(val.strip())
            if any(vals):
                rows.append(vals)
    return rows


def read_csv_rows(path: Path) -> list[list[str]]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")
    return list(csv.reader(io.StringIO(text)))


def find_col(headers: list[str], keywords: tuple[str, ...]) -> int:
    for i, h in enumerate(headers):
        hl = h.strip().lower()
        if any(k in hl for k in keywords):
            return i
    return -1


def extract_creator(url: str, cell_creator: str = "") -> str:
    if cell_creator.strip():
        return cell_creator.strip().lstrip("@").lower()
    m = re.search(r"@([^/?&]+)", url)
    return m.group(1).lower() if m else url[-16:]


def parse_fastmoss_file(
    src_path: Path,
    exclude_vn: bool = True,
    max_per_creator: int = 1,
    limit: int = 150,
) -> tuple[list[dict], dict]:
    ext = src_path.suffix.lower()
    if ext == ".xlsx":
        rows = read_xlsx_rows(src_path)
    elif ext in (".csv", ".tsv"):
        rows = read_csv_rows(src_path)
    else:
        rows = [[ln.strip()] for ln in src_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]

    if not rows:
        return [], {"total_rows": 0, "kept": 0}

    headers = rows[0]
    has_header = not bool(URL_RE.search(" ".join(headers)))
    data_rows = rows[1:] if has_header else rows

    col_url = find_col(headers, ("视频链接", "链接", "url", "link")) if has_header else -1
    col_region = find_col(headers, ("国家", "地区", "站点", "region", "country", "market")) if has_header else -1
    col_views = find_col(headers, ("播放", "浏览", "views", "play")) if has_header else -1
    col_likes = find_col(headers, ("点赞", "喜欢", "likes", "digg")) if has_header else -1
    col_creator = find_col(headers, ("达人", "作者", "博主", "账号", "creator", "author", "handle")) if has_header else -1

    stats = {
        "total_rows": len(data_rows),
        "skipped_no_url": 0,
        "skipped_photo": 0,
        "skipped_vn": 0,
        "skipped_dup_creator": 0,
        "kept": 0,
    }

    parsed = []
    seen_urls = set()
    for r in data_rows:
        # Locate URL from column or scan entire row
        url = ""
        if 0 <= col_url < len(r):
            m = URL_RE.search(r[col_url])
            if m:
                url = m.group(0)
        if not url:
            for cell in r:
                m = URL_RE.search(cell)
                if m:
                    url = m.group(0)
                    break
        if not url:
            stats["skipped_no_url"] += 1
            continue
        if "/photo/" in url.lower():
            stats["skipped_photo"] += 1
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)

        region = r[col_region].strip() if (0 <= col_region < len(r)) else ""
        if exclude_vn and region.lower() in VN_MARKERS:
            stats["skipped_vn"] += 1
            continue

        views = parse_number(r[col_views]) if (0 <= col_views < len(r)) else 0.0
        likes = parse_number(r[col_likes]) if (0 <= col_likes < len(r)) else 0.0
        creator = extract_creator(url, r[col_creator] if (0 <= col_creator < len(r)) else "")

        parsed.append({
            "url": url,
            "creator": creator,
            "region": region or "UNKNOWN",
            "views": views,
            "likes": likes,
        })

    # Sort highest views (then likes) first
    parsed.sort(key=lambda x: (x["views"], x["likes"]), reverse=True)

    kept = []
    creator_counts: dict[str, int] = {}
    for item in parsed:
        cr = item["creator"]
        if creator_counts.get(cr, 0) >= max_per_creator:
            stats["skipped_dup_creator"] += 1
            continue
        creator_counts[cr] = creator_counts.get(cr, 0) + 1
        kept.append(item)
        if len(kept) >= limit:
            break

    stats["kept"] = len(kept)
    return kept, stats


def import_into_sku(src_path: Path, sku_dir: Path, exclude_vn: bool = True, max_per_creator: int = 1, limit: int = 150) -> dict:
    kept, stats = parse_fastmoss_file(src_path, exclude_vn=exclude_vn, max_per_creator=max_per_creator, limit=limit)
    raw_dir = sku_dir / "raw_videos"
    raw_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        f"# Imported from FastMoss ({src_path.name}) | kept={stats['kept']} | exclude_vn={exclude_vn} | max_per_creator={max_per_creator}",
        *[item["url"] for item in kept],
    ]
    (raw_dir / "urls.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = {"source_file": src_path.name, "stats": stats, "top_preview": kept[:15]}
    (raw_dir / "fastmoss_import_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="FastMoss exported .csv, .xlsx, or .txt file")
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--include-vn", action="store_true", help="Do not exclude Vietnam region rows")
    ap.add_argument("--max-per-creator", type=int, default=1)
    ap.add_argument("--limit", type=int, default=150)
    args = ap.parse_args()

    summary = import_into_sku(
        Path(args.file),
        Path(args.sku_dir),
        exclude_vn=not args.include_vn,
        max_per_creator=args.max_per_creator,
        limit=args.limit,
    )
    print(json.dumps(summary["stats"], ensure_ascii=False))


if __name__ == "__main__":
    main()
