// SOVEREIGN: bounded native Win32 transient-window diagnostics.
// No injection, no global hooks in other processes, no window modification.
#include <windows.h>
#include <cstdio>
#include <mutex>
#include <deque>
#include <string>
#include <atomic>
#include <cwchar>
static std::mutex mu;
static std::deque<std::string> events;
static HWINEVENTHOOK hook=nullptr;
static DWORD owner=0;
static void CALLBACK event_cb(HWINEVENTHOOK,DWORD ev,HWND h,LONG obj,LONG child,DWORD,DWORD stamp) {
 if(!h || obj!=OBJID_WINDOW || child!=CHILDID_SELF || ev!=EVENT_OBJECT_SHOW || GetAncestor(h,GA_ROOT)!=h || !IsWindowVisible(h))return;
 RECT r{};if(!GetWindowRect(h,&r))return;
 int w=r.right-r.left,ht=r.bottom-r.top;
 if(w<10||ht<8||w>750||ht>450)return;
 DWORD pid=0;GetWindowThreadProcessId(h,&pid);
 wchar_t cls[128]{};GetClassNameW(h,cls,128);
 char buf[256]{};WideCharToMultiByte(CP_UTF8,0,cls,-1,buf,256,nullptr,nullptr);
 // No window titles or other personal content.
 wchar_t image[1024]{};DWORD length=1024;
 HANDLE process=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,pid);
 if(process){QueryFullProcessImageNameW(process,0,image,&length);CloseHandle(process);}
 const wchar_t* name=wcsrchr(image,L'\\');name=name?name+1:image;
 char exe[256]{};WideCharToMultiByte(CP_UTF8,0,name,-1,exe,256,nullptr,nullptr);
 char line[768]{};
 std::snprintf(line,sizeof line,"%lu pid=%lu own=%d exe=%s class=%s rect=%ld,%ld,%dx%d owner=%p style=%llx\n",(unsigned long)stamp,(unsigned long)pid,pid==owner,exe,buf,(long)r.left,(long)r.top,w,ht,(void*)GetWindow(h,GW_OWNER),(unsigned long long)GetWindowLongPtrW(h,GWL_EXSTYLE));
 std::lock_guard<std::mutex> lk(mu);if(events.size()>=128)events.pop_front();events.emplace_back(line);
}
extern "C" __declspec(dllexport) int start_monitor(){
 if(hook)return 1;owner=GetCurrentProcessId();
 hook=SetWinEventHook(EVENT_OBJECT_SHOW,EVENT_OBJECT_SHOW,nullptr,event_cb,0,0,WINEVENT_OUTOFCONTEXT);
 return hook?1:0;
}
extern "C" __declspec(dllexport) int drain_events(char* out,int cap){
 if(!out||cap<=0)return 0;
 std::lock_guard<std::mutex> lk(mu);int n=0;
 while(!events.empty() && n+(int)events.front().size()<cap){
  const auto& e=events.front();memcpy(out+n,e.data(),e.size());n+=(int)e.size();events.pop_front();
 }
 out[n]=0;return n;
}
extern "C" __declspec(dllexport) void stop_monitor(){
 if(hook){UnhookWinEvent(hook);hook=nullptr;}
 std::lock_guard<std::mutex> lk(mu);events.clear();
}

