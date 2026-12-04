@echo off
setlocal
pushd "%~dp0" || exit /b 1

set "PYTHON_CMD=python"
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 (
    set "PYTHON_CMD=py -3"
    py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
    if errorlevel 1 (
        echo Instala Python 3.10 o posterior para preparar las rutas.
        goto :error
    )
)

where /q npm.cmd
if errorlevel 1 (
    echo Instala Node.js con npm para arrancar Miniverse.
    goto :error
)

echo Preparando las rutas de los casinos...
call :generar-ruta casino casino-plan.ejemplo.json rutas.json || goto :error
call :generar-ruta casino casino-plan.turno-corto.json rutas-turno-corto.json || goto :error
call :generar-ruta casino-2 casino-2-plan.ejemplo.json rutas.json || goto :error
call :generar-ruta casino-2 casino-2-plan.turno-corto.json rutas-turno-corto.json || goto :error

cd miniverse || goto :error
if not exist "node_modules\.bin\vite.cmd" (
    call npm.cmd ci || goto :error
)
call npm.cmd run build --workspace=packages/core || goto :error

echo Arrancando Miniverse. Pulsa Ctrl+C para detenerlo.
call npm.cmd run dev --workspace=demo -- --open "/?world=casino&vista=plano" || goto :error
popd
exit /b 0

:generar-ruta
set "RUTA=miniverse\demo\public\worlds\%~1\%~3"
if exist "%RUTA%" exit /b 0
%PYTHON_CMD% -B -m backend.miniverse_routes "miniverse\docs\%~2" -o "%RUTA%"
exit /b %errorlevel%

:error
echo Miniverse no pudo arrancar. Revisa el mensaje anterior.
popd
pause
exit /b 1
