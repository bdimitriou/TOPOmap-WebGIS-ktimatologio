@echo off
rem Φτιάχνει το dist\Stoixeia_Simeiou_EGSA87.exe (Windows, Python 3.10 ή νεότερη από python.org).
cd /d "%~dp0"
py -m pip install --upgrade pyinstaller || goto :err
py -m PyInstaller --noconfirm --onefile --windowed --name Stoixeia_Simeiou_EGSA87 ^
  --icon stoixeia_simeiou\data\icon.ico ^
  --add-data "stoixeia_simeiou\data;stoixeia_simeiou\data" ^
  run.pyw || goto :err
echo.
echo Έτοιμο: dist\Stoixeia_Simeiou_EGSA87.exe
pause
exit /b 0
:err
echo Η δημιουργία απέτυχε.
pause
exit /b 1
