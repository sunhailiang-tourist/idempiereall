# -*- coding: utf-8 -*-
# 把 translations.py 的中文映射生成 _trl 表 UPDATE SQL
# 用法: python -I gen-mfg-trl.py <json_dir> <out.sql> [schema]
import json, sys, io, importlib.util

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

json_dir, out_sql = sys.argv[1], sys.argv[2]
schema = sys.argv[3] if len(sys.argv) > 3 else "adempiere"

spec = importlib.util.spec_from_file_location("translations", json_dir + "/translations.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

def load(name):
    rows = {}
    with open(f"{json_dir}/{name}.json", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                rows[r["id"]] = r
    return rows

# table -> (key_col, cols_json_name, update_cols)
def q(s):
    return "'" + s.replace("'", "''") + "'"

stmts, warns = [], []

def emit(tbl, keycol, tid, cols):
    sets = ", ".join(f"{c}={q(v)}" for c, v in cols.items())
    stmts.append(f"UPDATE {schema}.{tbl}_trl SET {sets}, istranslated='Y' WHERE ad_language='zh_CN' AND {keycol}={tid};")

MENU_KEYS = {53300: "生产工单 (Manufacturing Order)", 53301: "供应链与生产制造"}  # 新建菜单占位，不在 UPDATE 范围

data = {}
for name in ("menu", "window", "tab", "process", "form", "workflow", "reference", "reflist", "message", "element"):
    data[name] = load(name)

for tid, zh in T.MENU.items():
    if tid in MENU_KEYS:
        continue
    if tid not in data["menu"]:
        warns.append(f"menu {tid} 不在导出中")
        continue
    emit("ad_menu", "ad_menu_id", tid, {"name": zh})
for tid, zh in T.WINDOW.items():
    if tid not in data["window"]:
        warns.append(f"window {tid} 不在导出中")
        continue
    emit("ad_window", "ad_window_id", tid, {"name": zh})
for tid, zh in T.TAB.items():
    if tid not in data["tab"]:
        warns.append(f"tab {tid} 不在导出中")
        continue
    emit("ad_tab", "ad_tab_id", tid, {"name": zh})
for tid, zh in T.PROCESS.items():
    if tid not in data["process"]:
        warns.append(f"process {tid} 不在导出中")
        continue
    emit("ad_process", "ad_process_id", tid, {"name": zh})
for tid, zh in T.FORM.items():
    if tid not in data["form"]:
        warns.append(f"form {tid} 不在导出中")
        continue
    emit("ad_form", "ad_form_id", tid, {"name": zh})
for tid, zh in T.WORKFLOW.items():
    if tid not in data["workflow"]:
        warns.append(f"workflow {tid} 不在导出中")
        continue
    emit("ad_workflow", "ad_workflow_id", tid, {"name": zh})
for tid, zh in T.REFERENCE.items():
    if tid not in data["reference"]:
        warns.append(f"reference {tid} 不在导出中")
        continue
    emit("ad_reference", "ad_reference_id", tid, {"name": zh})
for tid, zh in T.REFLIST.items():
    if tid not in data["reflist"]:
        warns.append(f"reflist {tid} 不在导出中")
        continue
    emit("ad_ref_list", "ad_ref_list_id", tid, {"name": zh})
for tid, zh in T.MESSAGE.items():
    if tid not in data["message"]:
        warns.append(f"message {tid} 不在导出中")
        continue
    emit("ad_message", "ad_message_id", tid, {"msgtext": zh})
for tid, (name, pname) in T.ELEMENT.items():
    if tid not in data["element"]:
        warns.append(f"element {tid} 不在导出中")
        continue
    cols = {"name": name, "printname": pname}
    emit("ad_element", "ad_element_id", tid, cols)

# 缺翻译告警（导出了但没给翻译的）
for name, m in (("menu", T.MENU), ("window", T.WINDOW), ("tab", T.TAB), ("process", T.PROCESS),
                ("form", T.FORM), ("workflow", T.WORKFLOW), ("reference", T.REFERENCE),
                ("reflist", T.REFLIST), ("message", T.MESSAGE), ("element", T.ELEMENT)):
    missing = [i for i in data[name] if i not in m and not (name == "menu" and i in MENU_KEYS)]
    if missing:
        warns.append(f"{name} 缺翻译 {len(missing)} 条: {missing[:20]}{'...' if len(missing) > 20 else ''}")

with open(out_sql, "w", encoding="utf-8", newline="\n") as f:
    f.write("BEGIN;\n")
    f.write("\n".join(stmts))
    f.write("\nCOMMIT;\n")

print(f"生成 {len(stmts)} 条 UPDATE -> {out_sql}")
for w in warns:
    print("WARN:", w)
