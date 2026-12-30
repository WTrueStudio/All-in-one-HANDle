@echo off
setlocal DisableDelayedExpansion
set "CASINO_PLAN_PATH="
set "CASINO_QLEARNING="
if /I "%~1"=="--qlearning" set "CASINO_QLEARNING=1"
if "%~1"=="" set "CASINO_QLEARNING=1"
if not "%~1"=="" if not defined CASINO_QLEARNING set "CASINO_PLAN_PATH=%~f1"
set "CASINO_START_URL=/"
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

echo Preparando las rutas de las pruebas del casino...
call :generar-ruta casino-plan.ejemplo.json rutas.json || goto :error
call :generar-ruta casino-plan.turno-corto.json rutas-turno-corto.json || goto :error

set "CASINO_DAY=1"
if defined CASINO_QLEARNING (
    echo Dias de testeo: 1 = 21 de agosto ... 10 = 30 de agosto
    set /p "CASINO_DAY=Elige dia (Enter = 1): "
)

if defined CASINO_QLEARNING (
    %PYTHON_CMD% -B -m backend.miniverse_qlearning --partition 3 --day "%CASINO_DAY%" --scenario normal || goto :error
    set "CASINO_START_URL=/?prueba=plan-equipo"
) else if defined CASINO_PLAN_PATH (
    %PYTHON_CMD% -B -m backend.miniverse_routes "%CASINO_PLAN_PATH%" --equipo || goto :error
    set "CASINO_START_URL=/?prueba=plan-equipo"
)

cd miniverse || goto :error
if not exist "node_modules\.bin\vite.cmd" (
    call npm.cmd ci || goto :error
)

echo Arrancando Miniverse. Pulsa Ctrl+C para detenerlo.
call npm.cmd run dev --workspace=demo -- --open "%CASINO_START_URL%" || goto :error
popd
exit /b 0

:generar-ruta
set "RUTA=miniverse\demo\public\worlds\casino\%~2"
%PYTHON_CMD% -B -m backend.miniverse_routes "miniverse\docs\%~1" -o "%RUTA%" --actualizar-ejemplo
exit /b %errorlevel%

:error
echo Miniverse no pudo arrancar. Revisa el mensaje anterior.
popd
pause
exit /b 1