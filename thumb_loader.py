"""Async image decode on worker threads; QPixmap creation on GUI thread."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import weakref
from PySide6.QtCore import QObject,Signal,Qt
from PySide6.QtGui import QImage,QPixmap
import thumb_store
class Loader(QObject):
 done=Signal(int,str,object)
 def __init__(self,parent):
  super().__init__(parent);self.pool=ThreadPoolExecutor(max_workers=3,thread_name_prefix="thumb");self.cache=OrderedDict();self.pending={};self.closed=False;self.generation=0
  self.done.connect(self.receive,Qt.ConnectionType.QueuedConnection)
 def request(self,key,widget):
  if self.closed:return
  if key in self.cache:
   p=self.cache[key];self.cache.move_to_end(key);widget.apply_preview(key,p);return
  ref=weakref.ref(widget)
  if key in self.pending:
   self.pending[key].append(ref);return
  self.pending[key]=[ref];generation=self.generation
  def work():
   try:
    b=thumb_store.get(key);im=QImage.fromData(b) if b else QImage()
    if not im.isNull() and (im.width()>640 or im.height()>360):im=im.scaled(640,360,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
   except Exception:im=QImage()
   if not self.closed:self.done.emit(generation,key,im)
  self.pool.submit(work)
 def receive(self,generation,key,im):
  if generation!=self.generation:return
  refs=self.pending.pop(key,[])
  if self.closed:return
  p=QPixmap.fromImage(im)
  if not p.isNull():
   self.cache[key]=p;self.cache.move_to_end(key)
   while len(self.cache)>192:self.cache.popitem(last=False)
  for ref in refs:
   w=ref()
   if w is not None:
    try:w.apply_preview(key,p)
    except RuntimeError:pass
 def clear(self):self.generation+=1;self.pending.clear();self.cache.clear()
 def close(self):
  self.closed=True;self.pending.clear();self.pool.shutdown(wait=True,cancel_futures=True)

