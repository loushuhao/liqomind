#!/usr/bin/env bash
# Guard against silently truncating the audit ledger.
# Lesson: an earlier script rewrote it with an empty string and all four copies went
# to 0 bytes; the only surviving copy was inside a tar.gz in /tmp.
set -uo pipefail
LEDGER="$HOME/dsh_out/paper_work/AUDIT_LEDGER.md"
MIRRORS=("$LEDGER" "$HOME/dsh_out/gh_release/liqomind/AUDIT_LEDGER.md" \
         "$HOME/dsh_out/gh_release/lhe/AUDIT_LEDGER.md" \
         "AUDIT_LEDGER.md")
fail=0
for f in "${MIRRORS[@]}"; do
  if [ ! -s "$f" ]; then echo "  EMPTY OR MISSING: $f"; fail=1; continue; fi
  n=$(grep -cE '^\| \*\*[0-9]+\*\*' "$f" || true)
  sz=$(stat -f%z "$f" 2>/dev/null || echo 0)
  if [ "${n:-0}" -lt 40 ] || [ "$sz" -lt 20000 ]; then
    echo "  SUSPICIOUS: $f  ${sz} B, ${n:-0} entries"; fail=1
  else
    echo "  ok: $(basename $(dirname "$f"))/$(basename "$f")  ${sz} B, ${n} entries"
  fi
done
mkdir -p "$HOME/dsh_out/backups"
if [ "$fail" -eq 0 ]; then
  cp "$LEDGER" "$HOME/dsh_out/backups/AUDIT_LEDGER_$(date +%H%M%S).md"
  echo "  backup written"
else
  echo "  LEDGER DAMAGED — restore from \$HOME/dsh_out/backups/ or a tar.gz"
fi
exit "$fail"
