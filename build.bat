@echo off
rem ---------------------------------------------------------------------------
rem rrr-flag-kit - rebuild everything from svg/*.svg
rem
rem   build.bat           clean, build the kit (fonts, CSS, SVG, JSON) and the React package, run tests
rem   build.bat fonts     only the kit (Python part), no React package
rem   build.bat nojs      same as "fonts"
rem
rem Needs Python 3.11+ (py launcher or python on PATH) and Node.js 20+ (for the React package).
rem ---------------------------------------------------------------------------
setlocal EnableExtensions
cd /d "%~dp0"

set "MODE=all"
if /i "%~1"=="fonts" set "MODE=fonts"
if /i "%~1"=="nojs"  set "MODE=fonts"
if /i "%~1"=="-h"    goto :usage
if /i "%~1"=="/?"    goto :usage

rem ---- Python --------------------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY call :fail "Python not found. Install Python 3.11+ from https://www.python.org/" & exit /b 1

echo.
echo === [1/4] Clean old build output
if exist dist rmdir /s /q dist
if exist out  rmdir /s /q out
if exist packages\react\dist      rmdir /s /q packages\react\dist
if exist packages\react\build-css rmdir /s /q packages\react\build-css

echo.
echo === [2/4] Python environment (.venv)
if not exist .venv\Scripts\python.exe (
    %PY% -m venv .venv || (call :fail "could not create .venv" & exit /b 1)
)
.venv\Scripts\python.exe -m pip install --quiet --upgrade pip || (call :fail "pip upgrade failed" & exit /b 1)
.venv\Scripts\python.exe -m pip install --quiet -r build\requirements.txt || (call :fail "installing build\requirements.txt failed" & exit /b 1)

echo.
echo === [3/4] Kit: fonts, CSS, SVG, JSON  -^>  dist\
.venv\Scripts\python.exe build\build.py || (call :fail "kit build failed" & exit /b 1)

if "%MODE%"=="fonts" goto :done

echo.
echo === [4/4] React package  -^>  packages\react\dist\
where npm >nul 2>nul || (call :fail "Node.js/npm not found. Install Node.js 20+ from https://nodejs.org/ or run: build.bat fonts" & exit /b 1)
pushd packages\react
call npm ci --no-audit --no-fund || (popd & call :fail "npm ci failed" & exit /b 1)
call npm run build || (popd & call :fail "React package build failed" & exit /b 1)
call npm test || (popd & call :fail "React package tests failed" & exit /b 1)
popd

:done
echo.
echo === Done
echo   dist\fonts\rrr-flag-kit.ttf / .woff2, dist\css\, dist\svg\, dist\rrr-flag-kit.json
echo   dist\demo.html  - open in a browser to preview all flags
if not "%MODE%"=="fonts" echo   packages\react\dist\  - React package (npm pack / npm publish from packages\react)
endlocal
exit /b 0

:usage
echo Usage: build.bat [fonts]
echo   (none)  clean and rebuild everything: kit + React package + tests
echo   fonts   only the kit (fonts, CSS, SVG, JSON), skip the React package
exit /b 0

:fail
echo.
echo *** BUILD FAILED: %~1
exit /b 1
