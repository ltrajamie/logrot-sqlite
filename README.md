# logrot-sqlite

nginx access logs grow until the disk fills. this rotates them by size, gzips
the closed file, and records every archive in a sqlite index.

    python -m logrot.cli --dir /var/log/nginx --max-bytes 10m --keep 7

archives land beside the live file as `access.log.<utc-stamp>.gz`. the index
defaults to `.logrot.sqlite3` in the same directory; `--db` points elsewhere.
`--keep` prunes the oldest archives per source file, `--dry-run` reports
without touching anything.

stdlib only, python 3.10+. tests: `python -m unittest discover -s tests`

source: https://github.com/ltrajamie/logrot-sqlite
