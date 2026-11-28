"""Bounded Win32 window diagnostics; C++ hook, no external window changes."""
import ctypes
from pathlib import Path
from collections import deque
class Monitor:
 def __init__(self,base):
  self.dll=None;self.lines=deque(maxlen=128);self.path=Path(base)/"local-data"/"popup-diagnostics.log"
  try:
   d=ctypes.WinDLL(str(Path(__file__).resolve().parent/"runtime"/"sv_window_monitor_p04.dll"))
   d.start_monitor.restype=ctypes.c_int;d.drain_events.argtypes=[ctypes.c_void_p,ctypes.c_int];d.drain_events.restype=ctypes.c_int
   if d.start_monitor():self.dll=d
  except (OSError,AttributeError):pass
 def drain(self):
  if not self.dll:return
  b=ctypes.create_string_buffer(65536)
  if self.dll.drain_events(b,len(b)):
   self.lines.extend(b.value.decode("utf-8","replace").splitlines())
   try:self.path.write_text("\n".join(self.lines)+"\n",encoding="utf-8")
   except OSError:pass
 def close(self):
  if self.dll:self.drain();self.dll.stop_monitor();self.dll=None

