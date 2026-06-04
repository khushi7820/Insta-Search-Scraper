@echo off
setlocal
py -m pip install pyinstaller
py -m PyInstaller --onefile --name InstaSearchScraper --paths=. run_search_scraper.py
if %ERRORLEVEL% neq 0 (
    echo Build failed.
    exit /b %ERRORLEVEL%
)
echo Build complete. Executable is in dist\InstaSearchScraper.exe
endlocal
