$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$root=$PSScriptRoot
function Refresh-Path {
 $env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')+';'+$env:Path
}
function Ensure-Package($id){
 if(-not (Get-Command winget -ErrorAction SilentlyContinue)){throw "Install $id manually; Windows Package Manager not found."}
 & winget install --id $id --exact --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity
 if($LASTEXITCODE -ne 0){throw "Installation failed for $id ($LASTEXITCODE)."}
 Refresh-Path
}
$py=Get-Command py -ErrorAction SilentlyContinue
$ok=$false
if($py){ & py -3.12 -c "import struct; assert struct.calcsize('P')==8" 2>$null; $ok=$LASTEXITCODE -eq 0 }
if(-not $ok){
 $pythonCmd=Get-Command python -ErrorAction SilentlyContinue
 if($pythonCmd){ & python -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" 2>$null; $ok=$LASTEXITCODE -eq 0 }
}
if(-not $ok){Ensure-Package 'Python.Python.3.12'}
if(Get-Command py -ErrorAction SilentlyContinue){ & py -3.12 -m venv .venv }
else{ & python -m venv .venv }
if($LASTEXITCODE -ne 0){throw 'Python 3.12 x64 installation failed. Reopen Setup.cmd if PATH has not refreshed.'}
$python=Join-Path $root '.venv\Scripts\python.exe'
& $python -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8"
if($LASTEXITCODE -ne 0){throw 'Python 3.12 x64 required.'}
& $python -m pip install -r requirements-r05.3.lock
if($LASTEXITCODE -ne 0){throw 'Python dependency installation failed.'}
if(-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)){Ensure-Package 'yt-dlp.FFmpeg'}
if(-not (Get-Command deno -ErrorAction SilentlyContinue)){Ensure-Package 'DenoLand.Deno'}
foreach($tool in @('ffmpeg','ffprobe','deno')){
 if(-not (Get-Command $tool -ErrorAction SilentlyContinue)){throw "Reopen Setup.cmd to refresh PATH for $tool."}
}
function Fetch([string]$url,[string]$path,[string]$hash){
 if(Test-Path $path){if((Get-FileHash $path).Hash.ToLower() -eq $hash){return};throw "Existing file hash mismatch: $path"}
 $temp=$path+'.download';Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $temp
 if((Get-FileHash $temp).Hash.ToLower() -ne $hash){throw "SHA256 mismatch: $url"}
 Move-Item $temp $path
}
New-Item -ItemType Directory -Force runtime\yt-dlp-2026.11.23,runtime\search-wheel,runtime\.setup | Out-Null
Fetch 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.11.23/yt-dlp.exe' 'runtime\yt-dlp-2026.11.23\yt-dlp.exe' '622ed48023cac1daa52a3bf3a6ac38f03514de214b5f0fa069389fd0f6d17e5c'
if(-not (Test-Path 'runtime\search-wheel\yt_dlp-2026.11.23-py3-none-any.whl')){
 & $python -m pip download --no-deps --only-binary=:all: --dest runtime\search-wheel yt-dlp==2026.11.23
 if($LASTEXITCODE -ne 0){throw 'yt-dlp wheel download failed.'}
}
if((Get-FileHash 'runtime\search-wheel\yt_dlp-2026.11.23-py3-none-any.whl').Hash.ToLower() -ne 'e9188e0c559905f7ee05acc1ba0b6fb3f310e7565bf6dea5f62b5300e0775e35'){throw 'yt-dlp wheel hash mismatch.'}
if(-not (Test-Path 'runtime\mpv\mpv.exe')){
 Fetch 'https://github.com/shinchiro/mpv-winbuild-cmake/releases/download/20261105/mpv-x86_64-20261105-git-3138fc8eea.7z' 'runtime\.setup\mpv.7z' '89aa56f9769f81f783576183212e7b4802c91909ecf860b4468113cbfd106d93'
 New-Item -ItemType Directory -Force runtime\mpv | Out-Null
 & tar.exe -xf runtime\.setup\mpv.7z -C runtime\mpv
 if($LASTEXITCODE -ne 0 -or -not (Test-Path 'runtime\mpv\mpv.exe')){throw 'mpv extraction failed; use 7-Zip to extract the verified archive into runtime\mpv.'}
}
& $python restore_catalog.py
if($LASTEXITCODE -ne 0){throw 'Catalog restore failed.'}
& $python smoke_test.py
if($LASTEXITCODE -ne 0){throw 'Startup dependency checks failed.'}
$desk=[Environment]::GetFolderPath('DesktopDirectory')
$link=Join-Path $desk 'SOVEREIGN.lnk'
if(Test-Path $link){Write-Output 'Existing SOVEREIGN shortcut retained; use Launch.cmd or rename the old shortcut before rerunning Setup.'}
else{
 $s=(New-Object -ComObject WScript.Shell).CreateShortcut($link)
 $s.TargetPath=Join-Path $root '.venv\Scripts\pythonw.exe'
 $s.Arguments='"'+(Join-Path $root 'sovereign.py')+'"'
 $s.WorkingDirectory=$root
 $s.IconLocation=(Join-Path $root 'sovereign.ico')+',0'
 $s.Description='SOVEREIGN - Technical videos';$s.Save()
}
Write-Output 'Setup complete. Open Launch.cmd or the desktop shortcut.'
