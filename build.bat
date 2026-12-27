@echo off
rem Rebuilds "release\SSA Rarity Calculator.exe" from ssa_calculator.py
rem Needs: pip install pyinstaller customtkinter pillow
set "HERE=%~dp0"
cd /d "%HERE%"
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name "SSA Rarity Calculator" ^
  --icon "%HERE%assets\icon.ico" --version-file "%HERE%version_info.txt" --add-data "%HERE%assets;assets" --collect-data customtkinter ^
  --exclude-module numpy --exclude-module pandas --exclude-module matplotlib --exclude-module scipy --exclude-module PyQt5 --exclude-module cv2 --exclude-module IPython ^
  --distpath release --workpath "%TEMP%\ssa_calculator_build" --specpath "%TEMP%\ssa_calculator_build" ssa_calculator.py
if errorlevel 1 exit /b 1
copy /y "SSA Rarity Calculator.ahk" release >nul
