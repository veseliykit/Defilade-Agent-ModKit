@echo off
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
if not defined MODKIT_VALIDATOR_MODULE if exist "%~dp0.runtime\node_modules\gltf-validator" set "MODKIT_VALIDATOR_MODULE=%~dp0.runtime\node_modules\gltf-validator"
if not defined MODKIT_BLENDER if exist "%~dp0.runtime\blender.txt" set /p MODKIT_BLENDER=<"%~dp0.runtime\blender.txt"
if defined MODKIT_PYTHON (
  "%MODKIT_PYTHON%" -B -m modkit %*
) else if exist "%~dp0.runtime\Scripts\python.exe" (
  "%~dp0.runtime\Scripts\python.exe" -B -m modkit %*
) else (
  python -B -m modkit %*
)
set result=%errorlevel%
exit /b %result%
