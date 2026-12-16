cd /tmp/cp_esc
for u in https://www.zora.uzh.ch/id/eprint/271181/1/ZORA_271181.pdf https://www.zora.uzh.ch/id/eprint/271181/1/ehae178.pdf; do
curl -sSL -A "Mozilla/5.0" -o t.pdf -w "%{http_code} " "$u"; head -c 5 t.pdf; echo; pdftotext -l 1 t.pdf - 2>/dev/null | head -5; rm -f t.pdf
done
