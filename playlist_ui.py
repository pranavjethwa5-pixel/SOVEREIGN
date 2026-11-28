"""Personal playlists: named, ordered, encrypted; no network calls."""
import json
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QListWidget,QListWidgetItem,QInputDialog,QMessageBox,QPushButton
from PySide6.QtCore import Qt
import personal_playlists as pl
def add_selected(w):
 i=w.selected
 if not i or i.get("kind")!="VIDEO":return
 ps=pl.entries(w.db)
 choices=["+ New playlist"]+[p["name"] for p in ps]
 name,ok=QInputDialog.getItem(w,"Add to playlist","Choose a playlist",choices,0,False)
 if not ok:return
 try:
  if name==choices[0]:
   name,ok=QInputDialog.getText(w,"Create playlist","Playlist name")
   if not ok:return
   p=pl.create(w.db,name)
  else:p=next(p for p in ps if p["name"]==name)
  added=pl.add(p,i["id"]);w.vault.save(w.db);w.status.setText("Added to "+p["name"] if added else "Already in "+p["name"])
 except ValueError as e:QMessageBox.warning(w,"Playlist",str(e))
def manager(w):
 d=QDialog(w);d.setWindowTitle("My playlists");d.resize(850,590)
 outer=QVBoxLayout(d);split=QHBoxLayout();outer.addLayout(split,1);left=QListWidget();right=QListWidget();split.addWidget(left,1);split.addWidget(right,3)
 def btn(label,fn,bar):
  b=QPushButton(label);b.clicked.connect(fn);bar.addWidget(b);return b
 def selected():
  a=left.currentItem()
  return next((p for p in pl.entries(w.db) if a and p["id"]==a.data(Qt.ItemDataRole.UserRole)),None)
 def refresh(keep=None):
  left.blockSignals(True);left.clear()
  for p in pl.entries(w.db):
   a=QListWidgetItem(f"{p['name']} ({len(p['videos'])})");a.setData(Qt.ItemDataRole.UserRole,p["id"]);left.addItem(a)
   if p["id"]==keep:left.setCurrentItem(a)
  if left.currentRow()<0 and left.count():left.setCurrentRow(0)
  left.blockSignals(False);show_videos()
 def show_videos(*_):
  right.clear();p=selected()
  if not p:return
  for k in p["videos"]:
   a=w.index.db.execute("SELECT payload FROM videos WHERE id=?",(k,)).fetchone()
   i=json.loads(a[0]) if a else next((v for v in w.db["items"] if v["id"]==k),None)
   e=QListWidgetItem(i["title"] if i else "Unavailable video");e.setData(Qt.ItemDataRole.UserRole,k);right.addItem(e)
 def update(fn):
  try:keep=fn();w.vault.save(w.db);refresh(keep)
  except ValueError as e:QMessageBox.warning(d,"Playlist",str(e))
 def new():
  n,ok=QInputDialog.getText(d,"New playlist","Name")
  if ok:update(lambda:pl.create(w.db,n)["id"])
 def rename():
  p=selected()
  if not p:return
  n,ok=QInputDialog.getText(d,"Rename playlist","Name",text=p["name"])
  if ok:update(lambda:(pl.rename(w.db,p,n),p["id"])[1])
 def delete():
  p=selected()
  if p and QMessageBox.question(d,"Delete playlist","Delete this playlist only? Videos remain in your library.")==QMessageBox.StandardButton.Yes:update(lambda:pl.remove_playlist(w.db,p))
 def action(kind):
  p=selected();e=right.currentItem()
  if not p or not e:return
  key=e.data(Qt.ItemDataRole.UserRole);row=right.currentRow()
  if kind=="remove":update(lambda:(pl.remove(p,key),p["id"])[1])
  else:
   offset=-1 if kind=="up" else 1
   if pl.move(p,key,offset):w.vault.save(w.db);show_videos();right.setCurrentRow(row+offset)
 def watch(*_):
  e=right.currentItem()
  if not e:return
  k=e.data(Qt.ItemDataRole.UserRole);a=w.index.db.execute("SELECT payload FROM videos WHERE id=?",(k,)).fetchone()
  i=json.loads(a[0]) if a else next((v for v in w.db["items"] if v["id"]==k),None)
  if i:d.accept();w.open_item(i)
 left.currentItemChanged.connect(show_videos);right.itemDoubleClicked.connect(watch)
 a=QHBoxLayout();outer.addLayout(a);btn("New",new,a);btn("Rename",rename,a);btn("Delete playlist",delete,a)
 b=QHBoxLayout();outer.addLayout(b);btn("Watch selected",watch,b);btn("Move up",lambda:action("up"),b);btn("Move down",lambda:action("down"),b);btn("Remove video",lambda:action("remove"),b);btn("Close",d.accept,b)
 refresh();d.exec()
