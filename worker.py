"""Windows job object: kill all assigned media processes on close."""
import ctypes as c
from ctypes import wintypes as w
import subprocess

class Basic(c.Structure):
    _fields_=[("PerProcessUserTimeLimit",c.c_int64),("PerJobUserTimeLimit",c.c_int64),
    ("LimitFlags",w.DWORD),("MinimumWorkingSetSize",c.c_size_t),("MaximumWorkingSetSize",c.c_size_t),
    ("ActiveProcessLimit",w.DWORD),("Affinity",c.c_size_t),("PriorityClass",w.DWORD),("SchedulingClass",w.DWORD)]
class IO(c.Structure):
    _fields_=[(x,c.c_uint64) for x in ("ReadOperationCount","WriteOperationCount","OtherOperationCount",
    "ReadTransferCount","WriteTransferCount","OtherTransferCount")]
class Extended(c.Structure):
    _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),("ProcessMemoryLimit",c.c_size_t),
    ("JobMemoryLimit",c.c_size_t),("PeakProcessMemoryUsed",c.c_size_t),("PeakJobMemoryUsed",c.c_size_t)]
class Worker:
    def __init__(self,args,log):
        k=self.k=c.WinDLL("kernel32",use_last_error=True)
        k.CreateJobObjectW.argtypes=[c.c_void_p,w.LPCWSTR]
        k.CreateJobObjectW.restype=w.HANDLE
        k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
        k.SetInformationJobObject.restype=w.BOOL
        k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
        k.AssignProcessToJobObject.restype=w.BOOL
        k.CloseHandle.argtypes=[w.HANDLE]
        k.CloseHandle.restype=w.BOOL
        self.handle=k.CreateJobObjectW(None,None)
        if not self.handle: raise c.WinError(c.get_last_error())
        self.proc=None
        try:
            lim=Extended()
            lim.BasicLimitInformation.LimitFlags=0x2000 # KILL_ON_JOB_CLOSE
            if not k.SetInformationJobObject(self.handle,9,c.byref(lim),c.sizeof(lim)):
                raise c.WinError(c.get_last_error())
            startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=subprocess.SW_HIDE
            self.proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                startupinfo=startup,creationflags=subprocess.CREATE_NO_WINDOW)
            if not k.AssignProcessToJobObject(self.handle,int(self.proc._handle)):
                self.proc.kill()
                self.proc.wait()
                raise c.WinError(c.get_last_error())
        except BaseException:
            self.close()
            raise
    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle=None
        if self.proc:
            self.proc.wait(timeout=5)
