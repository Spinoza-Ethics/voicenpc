@echo off
rem Builds vocal_bridge_x64.dll with any installed Visual Studio (or Build Tools) C++ toolchain.
setlocal
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" (
    echo Visual Studio Build Tools not found. Run setup-dev.ps1 for install steps.
    exit /b 1
)
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (
    echo Visual Studio is installed but the "Desktop development with C++" workload is missing.
    exit /b 1
)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
pushd "%~dp0"
if not exist build mkdir build
cl /nologo /LD /EHsc /W4 /WX /O2 /DUNICODE /D_UNICODE vocal_bridge.cpp /Fobuild\ /Fe:build\vocal_bridge_x64.dll /link /OUT:build\vocal_bridge_x64.dll
set RC=%ERRORLEVEL%
popd
exit /b %RC%
