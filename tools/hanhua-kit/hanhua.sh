#!/bin/bash
# iDempiere zh_CN 汉化一键脚本（复刻官方 TranslationImpExp + MLanguage.addTable + TranslationHandler 算法）
# 用法: ./hanhua.sh -h <DB主机> -p <端口> -d <库名> -U <用户> -w <密码> [-L zh_CN]
#   docker 部署且宿主机无 psql 时加: --psql-cmd "docker exec -i <pg容器名> psql -U <用户> -d <库名>"
# 依赖: bash, python3, psql（或 --psql-cmd 提供的等价命令）
set -euo pipefail

DB_HOST=127.0.0.1; DB_PORT=5432; DB_NAME=adempiere; DB_USER=adempiere; DB_PASS=""
LANG_CODE=zh_CN; PSQL_CMD=""
KIT_DIR="$(cd "$(dirname "$0")" && pwd)"

ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --psql-cmd) PSQL_CMD="$2"; shift 2 ;;
    *) ARGS+=("$1"); shift ;;
  esac
done
set -- "${ARGS[@]}"

while getopts "h:p:d:U:w:L:" opt; do
  case $opt in
    h) DB_HOST=$OPTARG ;; p) DB_PORT=$OPTARG ;; d) DB_NAME=$OPTARG ;;
    U) DB_USER=$OPTARG ;; w) DB_PASS=$OPTARG ;; L) LANG_CODE=$OPTARG ;;
    *) echo "未知参数"; exit 1 ;;
  esac
done

WORK="$KIT_DIR/work-$$"
mkdir -p "$WORK"; trap 'rm -rf "$WORK"' EXIT

if [ -n "$PSQL_CMD" ]; then
  psqlq() { $PSQL_CMD -tAc "$1"; }
  psqlf() { $PSQL_CMD -v ON_ERROR_STOP=1 -1 -q -f - < "$1"; }
else
  export PGPASSWORD="$DB_PASS"
  psqlq() { psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tAc "$1"; }
  psqlf() { psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 -1 -q -f - < "$1"; }
fi

echo "== 1/6 检查连接与语言注册"
psqlq "SELECT 1" >/dev/null || { echo "数据库连接失败"; exit 1; }
LANG_EXISTS=$(psqlq "SELECT count(*) FROM ad_language WHERE ad_language='$LANG_CODE'")
if [ "$LANG_EXISTS" = "0" ]; then echo "AD_Language 中不存在 $LANG_CODE，请在系统里先启用该语言"; exit 1; fi

echo "== 2/6 导出翻译表元数据"
psqlq "SELECT table_name || '|' || string_agg(column_name, ',' ORDER BY ordinal_position) \
  FROM information_schema.columns WHERE table_schema=current_schema() AND table_name LIKE '%\\_trl' \
  GROUP BY table_name ORDER BY table_name" > "$WORK/trlmeta.txt"
echo "  trl 表数量: $(wc -l < "$WORK/trlmeta.txt")"

echo "== 3/6 生成导入 SQL（复刻官方算法）"
SCHEMA=$(psqlq "SELECT current_schema()")
PY=python3; command -v python3 >/dev/null 2>&1 && python3 -c "" 2>/dev/null || PY=python
"$PY" -I "$KIT_DIR/gen-trl-sql.py" "$WORK/trlmeta.txt" "$KIT_DIR/$LANG_CODE" "$WORK/import.sql" "$SCHEMA"

echo "== 4/6 执行导入（单事务）+ 启用语言标志"
psqlf "$WORK/import.sql"
psqlq "UPDATE ad_language SET issystemlanguage='Y', isloginlocale='Y' WHERE ad_language='$LANG_CODE'" >/dev/null

echo "== 5/6 规范化空字符串为 NULL（关键：空 MsgTip 会导致桌面 JS 损坏无法加载）"
psqlq "SELECT 'UPDATE ' || quote_ident(table_schema) || '.' || quote_ident(table_name) || ' SET ' || quote_ident(column_name) || '=NULL WHERE ad_language=''$LANG_CODE'' AND ' || quote_ident(column_name) || '='''';' \
  FROM information_schema.columns \
  WHERE table_schema=current_schema() AND table_name LIKE '%\\_trl' \
    AND data_type IN ('character varying','text','character') AND is_nullable='YES' \
    AND column_name NOT IN ('ad_language','istranslated') AND column_name NOT LIKE '%\\_uu'" > "$WORK/fix-empty.sql"
psqlf "$WORK/fix-empty.sql"

echo "== 6/6 同步术语（把元素翻译传播到字段/菜单/窗口）"
psqlf "$KIT_DIR/SynchronizeTerminology.sql"

echo "== 完成，翻译统计："
psqlq "SELECT string_agg(k || '=' || c, ', ') FROM ( \
  SELECT 'element' k, count(*) c FROM ad_element_trl WHERE ad_language='$LANG_CODE' AND istranslated='Y' \
  UNION ALL SELECT 'field', count(*) FROM ad_field_trl WHERE ad_language='$LANG_CODE' AND istranslated='Y' \
  UNION ALL SELECT 'menu', count(*) FROM ad_menu_trl WHERE ad_language='$LANG_CODE' AND istranslated='Y' \
  UNION ALL SELECT 'window', count(*) FROM ad_window_trl WHERE ad_language='$LANG_CODE' AND istranslated='Y') t"

echo "请重启 iDempiere 应用服务（docker restart <app容器> 或 systemctl restart idempiere），"
echo "然后浏览器打开 WebUI，登录页语言选择 '$LANG_CODE' 即可。"
