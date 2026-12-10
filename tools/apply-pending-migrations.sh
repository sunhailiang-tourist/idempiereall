#!/bin/bash
set -u
export PGPASSWORD=adempiere
SRC="D:/workspace/workspace/idempiereall/idempiere/migration"
LOG=downloads/langpack/migration-apply.log
: > "$LOG"
apply_one() {
  local f="$1" path out=/tmp/mig-out.txt
  path=$(find "$SRC" -name "$f" -path "*/postgresql/*" | head -1)
  echo "== $f" | tee -a "$LOG"
  if ! docker exec -i idempiere-pg psql -b -U adempiere -d adempiere < "$path" > "$out" 2>&1; then
    echo "PSQL-FAILED $f" | tee -a "$LOG"; cat "$out"; return 1
  fi
  if grep -q "^ERROR:" "$out"; then
    echo "SQL-ERROR in $f" | tee -a "$LOG"; cat "$out"; return 1
  fi
  grep -c "successfully registered" "$out" | xargs -I{} echo "OK {} registered: $f" | tee -a "$LOG"
}
while read -r f; do
  apply_one "$f" || { echo "ABORT at $f"; exit 1; }
done < downloads/langpack/pending2.txt
echo "== post-migration processes =="
for p in 01_add_missing_translations.sql 02_SynchronizeTerminology.sql 03_update_sequences.sql 04_role_access_update.sql; do
  echo "== POST $p" | tee -a "$LOG"
  docker exec -i idempiere-pg psql -b -U adempiere -d adempiere < "D:/workspace/workspace/idempiereall/idempiere/migration/processes_post_migration/postgresql/$p" > "$out" 2>&1 || { echo "POST-FAILED $p"; cat "$out"; exit 1; }
  grep "^ERROR:" "$out" && { echo "POST-SQL-ERROR $p"; cat "$out"; exit 1; }
  echo "POST OK $p" | tee -a "$LOG"
done
echo "ALL DONE"
