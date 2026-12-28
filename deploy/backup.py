"""Consistent online backup of SQLite, including WAL. Destination must be private."""
import os
import sqlite3
import sys
from pathlib import Path
if len(sys.argv) != 3:
    raise SystemExit("Usage: python deploy/backup.py SOURCE.sqlite3 DEST.sqlite3")
src, dest = map(Path,sys.argv[1:])
if not src.is_file():
    raise SystemExit("Source does not exist.")
if dest.exists():
    raise SystemExit("Destination exists; use a new dated filename.")
dest.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600)
os.close(fd)
with sqlite3.connect(f"file:{src.resolve()}?mode=ro",uri=True) as source, sqlite3.connect(dest) as target:
    source.backup(target)
os.chmod(dest,0o600)
print("Backup complete:",dest)
