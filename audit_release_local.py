import os,sys,time,hashlib,sqlite3,contextlib,tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
import sovereign,mono_skin
r=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix='sv-public-audit-') as temp:
 os.environ['LOCALAPPDATA']=temp
 QSettings.setDefaultFormat(QSettings.Format.IniFormat)
 QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,temp)
 app=QApplication([]);mono_skin.apply('dark',False)
 w=sovereign.Main(r);w.resize(1500,900);w.show()
 try:
  end=time.monotonic()+12
  while (not w.cards or w._rank_waiting) and time.monotonic()<end:app.processEvents();time.sleep(.01)
  assert w.cards and not w._rank_waiting
  assert not w.sfx.local_mode and not w.music.available
  assert w.theme_btn.isVisible() and w.sfx_btn.isVisible()
  w.theme_btn.click();app.processEvents();assert mono_skin.mode=='light'
  w.theme_btn.click();app.processEvents();assert mono_skin.mode=='dark'
  print('CLEAN_PUBLIC_UI_PASS',len(w.cards),flush=True)
 finally:w.close();app.processEvents()
