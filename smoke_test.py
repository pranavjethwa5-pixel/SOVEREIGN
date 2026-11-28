from pathlib import Path
import sqlite3,hashlib,os,sys,subprocess
import media,search_metadata,security,native_rank,thumb_store
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
r=Path(__file__).resolve().parent
security.self_test()
assert hashlib.sha256(search_metadata.WHEEL.read_bytes()).hexdigest()==search_metadata.SHA256
for tool in ('yt-dlp','ffmpeg','ffprobe'):
 p=subprocess.run([media.executable(tool),'--version' if tool=='yt-dlp' else '-version'],capture_output=True,timeout=20);assert p.returncode==0,tool
import native_mpv
assert Path(native_mpv.binary()).is_file()
with sqlite3.connect(r/'public-catalog.sqlite') as c:
 assert c.execute('pragma quick_check').fetchone()[0]=='ok'
 rank=native_rank.Ranker(c);assert rank.n>0;assert len(rank.rank({}))==rank.n
assert thumb_store.get('test') is None
app=QApplication([]);assert not QIcon(str(r/'sovereign.ico')).isNull()
import sovereign
print('SMOKE PASS')
