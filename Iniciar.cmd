@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "NoDefaultCurrentDirectoryInExePath=1"
pushd "%~dp0" || exit /b 1
echo.
echo Kowalski - Mark
echo.
if not exist "mark.py" goto extract
set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Ollama"
call :find_python
if defined MARK_PY goto ollama
echo Mark necesita Python 3.10 o posterior.
where.exe winget.exe >nul 2>&1 || goto need_python
choice /C SN /M "Instalar Python 3.13 con WinGet?"
if not "%errorlevel%"=="1" goto need_python
winget.exe install --id Python.Python.3.13 --exact --source winget --scope user
call :find_python
if not defined MARK_PY goto need_python

:ollama
if exist "%USERPROFILE%\.kowalski\config.json" goto run
where.exe ollama.exe >nul 2>&1 && goto run
echo Ollama es opcional. Permite conversar con un modelo de IA en tu equipo.
where.exe winget.exe >nul 2>&1 || goto optional
choice /C SN /M "Instalar Ollama con WinGet?"
if not "%errorlevel%"=="1" goto optional
winget.exe install --id Ollama.Ollama --exact --source winget
where.exe ollama.exe >nul 2>&1 && goto run

:optional
echo Puedes instalar Ollama luego desde https://ollama.com/download

:run
echo Iniciando Mark... Manten esta ventana abierta mientras lo usas.
%MARK_PY% -X utf8 mark.py
if errorlevel 1 goto failed
popd
exit /b 0

:find_python
set "MARK_PY="
py.exe -3 -I -S -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if "%errorlevel%"=="0" set "MARK_PY=py.exe -3"
if defined MARK_PY exit /b 0
for %%V in (314 313 312 311 310) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
        "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" -I -S -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
        if not errorlevel 1 (
            set MARK_PY="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
            exit /b 0
        )
    )
)
python.exe -I -S -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if "%errorlevel%"=="0" set "MARK_PY=python.exe"
exit /b 0

:extract
echo Primero haz clic derecho en el ZIP y selecciona Extraer todo.
goto failed

:need_python
echo Instala Python 3.10 o posterior desde https://www.python.org/downloads/windows/
echo Marca Add Python to PATH si aparece. Luego vuelve a abrir Iniciar.cmd.

:failed
echo Consulta INSTALL.md para obtener ayuda.
pause
popd
exit /b 1
