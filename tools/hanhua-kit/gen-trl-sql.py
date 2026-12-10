# Generate SQL to import iDempiere zh_CN translation pack (Gitee wenbin151/chinese-translation v10)
# Replicates official mechanism: MLanguage.addTable (clone missing _Trl rows)
# + TranslationHandler (UPDATE ... WHERE key=id AND ad_language='zh_CN')
# Usage: python gen-trl-sql.py <trlmeta.txt> <xml_dir> <out.sql> [schema]
import os
import sys
import xml.etree.ElementTree as ET

meta_path, xml_dir, out_sql = sys.argv[1], sys.argv[2], sys.argv[3]
schema = sys.argv[4] if len(sys.argv) > 4 else "adempiere"

tables = {}
for line in open(meta_path, encoding="utf-8"):
    line = line.strip()
    if not line or "|" not in line:
        continue
    tname, cols = line.split("|", 1)
    tables[tname] = set(cols.split(","))

STANDARD = {"ad_language", "istranslated", "ad_client_id", "ad_org_id",
            "created", "createdby", "updated", "updatedby", "isactive"}


def esc(s):
    return "'" + s.replace("'", "''") + "'"


out = [f"SET search_path TO {schema},pg_catalog;"]

# Phase 1: clone missing _Trl rows for every trl table (official validateLanguage/maintain)
cloned = 0
for tname in sorted(tables):
    base = tname[:-4]  # strip _trl
    keycol = base + "_id"
    if keycol not in tables[tname]:
        continue
    tcols = [c for c in sorted(tables[tname])
             if c not in STANDARD and c != keycol and not c.endswith("_uu")]
    if not tcols:
        continue
    col_list = ", ".join(tcols)
    out.append(
        f"INSERT INTO {tname} (ad_language, istranslated, ad_client_id, ad_org_id, "
        f"created, createdby, updated, updatedby, {keycol}, {col_list}) "
        f"SELECT 'zh_CN', 'N', ad_client_id, ad_org_id, now(), 0, now(), 0, {keycol}, {col_list} "
        f"FROM {base} WHERE {keycol} NOT IN "
        f"(SELECT {keycol} FROM {tname} WHERE ad_language='zh_CN');"
    )
    cloned += 1

# Phase 2: UPDATEs from pack XMLs (official TranslationHandler)
upd = 0
skipped_tables = set()
skipped_cols = set()
for fname in sorted(os.listdir(xml_dir)):
    if not fname.endswith(".xml"):
        continue
    root = ET.parse(os.path.join(xml_dir, fname)).getroot()
    tbl = (root.get("table") or "").strip()
    tname = (tbl + "_trl").lower()
    if tname not in tables:
        skipped_tables.add(fname)
        continue
    keycol = tbl.lower() + "_id"
    cols = tables[tname]
    for row in root.iter("row"):
        rid = (row.get("id") or "").strip()
        trl = (row.get("trl") or "").strip()
        sets = []
        for v in row.findall("value"):
            col = (v.get("column") or "").strip().lower()
            if col not in cols:
                skipped_cols.add(tbl + "." + col)
                continue
            sets.append(f"{col}={esc(v.text or '')}")
        if not rid.isdigit():
            continue
        istr = esc(trl) if trl in ("Y", "N") else "'Y'"
        setsql = ", ".join(sets)
        if setsql:
            setsql += ", "
        out.append(
            f"UPDATE {tname} SET {setsql}updated=now(), istranslated={istr} "
            f"WHERE {keycol}={rid} AND ad_language='zh_CN';"
        )
        upd += 1

# Phase 3: roll-out language + set System users to zh_CN
out.append("UPDATE ad_language SET issystemlanguage='Y' WHERE ad_language='zh_CN';")

# Phase 4: verification
out.append("\\echo === verification ===")
out.append("SELECT 'element' k, count(*) FROM ad_element_trl WHERE ad_language='zh_CN' AND istranslated='Y'")
out.append("UNION ALL SELECT 'menu', count(*) FROM ad_menu_trl WHERE ad_language='zh_CN' AND istranslated='Y'")
out.append("UNION ALL SELECT 'window', count(*) FROM ad_window_trl WHERE ad_language='zh_CN' AND istranslated='Y'")
out.append("UNION ALL SELECT 'message', count(*) FROM ad_message_trl WHERE ad_language='zh_CN' AND istranslated='Y'")
out.append("UNION ALL SELECT 'field', count(*) FROM ad_field_trl WHERE ad_language='zh_CN' AND istranslated='Y';")
out.append("SELECT ad_element_id, name FROM ad_element_trl WHERE ad_language='zh_CN' AND ad_element_id=1990;")
out.append("SELECT name FROM ad_menu_trl WHERE ad_language='zh_CN' AND ad_menu_id=155;")

with open(out_sql, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(out) + "\n")

print(f"trl tables cloned: {cloned}, update statements: {upd}")
if skipped_tables:
    print(f"tables skipped (not in v13): {sorted(skipped_tables)}")
if skipped_cols:
    print(f"columns skipped (not in v13): {sorted(skipped_cols)}")
