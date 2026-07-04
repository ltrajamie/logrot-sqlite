# logrot-sqlite

rotate nginx access logs by size, gzip the closed file, keep a sqlite index
of what was archived.

    python -m logrot.cli --dir /var/log/nginx --max-bytes 10m --keep 7

source: https://github.com/ltrajamie/logrot-sqlite
