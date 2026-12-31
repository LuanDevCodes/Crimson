@echo off
REM Navigate to the project root directory (one level above Compile_project)
cd /d "%~dp0\.."

REM Activate the Python virtual environment on Windows
echo [*] Preparing build environment...
REM Without the venv, pip and pyinstaller would silently fall back to the global Python installation
if not exist venv\Scripts\activate.bat (set "MOTIVO=venv\Scripts\activate.bat not found, create the virtual environment first" & goto :falha)
call venv\Scripts\activate.bat

REM Install or verify all required dependencies for Windows packaging
echo [*] Checking required dependencies for compilation...
pip install -r Requirements\requirements_windows.txt
if errorlevel 1 (set "MOTIVO=pip could not install the dependencies" & goto :falha)

REM Standardize main icon dimensions (256x256) and convert from PNG to Windows ICO format
echo [*] Standardizing dimensions and converting PNG icon to ICO...
python -c "from PIL import Image; import glob; f = glob.glob('crimson/Icons/*Crimson*.png'); img = Image.open(f[0]).resize((256, 256)); img.save('crimson/Icons/icone.ico', format='ICO')"
if errorlevel 1 (set "MOTIVO=the icon could not be converted to ICO" & goto :falha)

REM Remove previous build artifacts to prevent packaging conflicts (same as Linux.sh)
echo [*] Cleaning previous builds...
if exist build rmdir /S /Q build
if exist dist rmdir /S /Q dist
if exist Crimson.spec del /Q Crimson.spec
REM If Crimson.exe is still open, Windows locks it and the old dist folder survives (an old .exe could end up in the ZIP)
if exist dist (set "MOTIVO=the old dist folder could not be removed, close Crimson.exe and try again" & goto :falha)

REM FFmpeg must be in ffmpeg\ffmpeg.exe before compiling
if not exist ffmpeg\ffmpeg.exe (set "MOTIVO=ffmpeg\ffmpeg.exe not found, extract the BtbN win64-gpl build into the ffmpeg folder" & goto :falha)

REM FFprobe comes in the same package, and no download works without it
if not exist ffmpeg\ffprobe.exe (set "MOTIVO=ffmpeg\ffprobe.exe not found, extract the BtbN win64-gpl build into the ffmpeg folder" & goto :falha)

REM Deno must be in deno\deno.exe before compiling
if not exist deno\deno.exe (
    echo [!] deno\deno.exe not found. Download deno-x86_64-pc-windows-msvc.zip from
    echo [!] https://github.com/denoland/deno/releases and extract deno.exe into the deno folder.
    pause
    exit /b 1
)

REM Bundle the project into a standalone single-file executable (.exe) including icons, local FFmpeg and Deno
echo [*] Starting Crimson compilation (this may take one or two minutes)...
REM --name Crimson: nome do .exe | --paths .: ensina o PyInstaller a achar o pacote 'crimson' | crimson\__main__.py: ponto de entrada
REM --add-data LICENSE / THIRD_PARTY_NOTICES.md / licenses: the GPL and the bundled libraries require their license texts to travel with the executable
REM --add-binary deno\deno.exe;deno, the JavaScript runtime goes inside the .exe, in a folder named 'deno' (see motor.py)
pyinstaller --noconsole --onefile --name Crimson --paths . --icon="crimson/Icons/icone.ico" --exclude-module setuptools --exclude-module PIL --add-data "crimson/Icons;Icons" --add-data "ffmpeg\ffmpeg.exe;ffmpeg" --add-data "ffmpeg\ffprobe.exe;ffmpeg" --add-binary "deno\deno.exe;deno" --add-data "LICENSE;." --add-data "THIRD_PARTY_NOTICES.md;." --add-data "licenses;licenses" crimson/__main__.py
if errorlevel 1 (set "MOTIVO=PyInstaller returned an error, see the messages above" & goto :falha)
if not exist dist\Crimson.exe (set "MOTIVO=PyInstaller did not create dist\Crimson.exe" & goto :falha)

REM Release folder: the .exe and every document that must travel with it (the GPL and the bundled libraries require their license texts)
echo [*] Assembling the release folder...
set PACOTE=dist\Crimson-windows-x64
if exist %PACOTE% rmdir /S /Q %PACOTE%
mkdir %PACOTE%
copy /Y dist\Crimson.exe %PACOTE%\Crimson.exe
if errorlevel 1 (set "MOTIVO=could not copy Crimson.exe" & goto :falha)
copy /Y LICENSE %PACOTE%\LICENSE.txt
if errorlevel 1 (set "MOTIVO=could not copy LICENSE" & goto :falha)
copy /Y THIRD_PARTY_NOTICES.md %PACOTE%\THIRD_PARTY_NOTICES.md
if errorlevel 1 (set "MOTIVO=could not copy THIRD_PARTY_NOTICES.md" & goto :falha)
xcopy /E /I /Y licenses %PACOTE%\licenses
if errorlevel 1 (set "MOTIVO=could not copy the licenses folder" & goto :falha)

REM Record exactly which FFmpeg build was bundled (the GPL requires offering the matching FFmpeg source code)
echo [*] Recording the bundled FFmpeg version...
ffmpeg\ffmpeg.exe -version > %PACOTE%\FFMPEG_VERSION.txt
if errorlevel 1 (set "MOTIVO=could not record the FFmpeg version" & goto :falha)

REM Pack the release folder into a single ZIP, ready to be uploaded to the GitHub release
echo [*] Creating the release ZIP...
if exist dist\Crimson-windows-x64.zip del /Q dist\Crimson-windows-x64.zip
powershell -NoProfile -NonInteractive -Command "Compress-Archive -Path '%PACOTE%' -DestinationPath 'dist\Crimson-windows-x64.zip' -Force"
if errorlevel 1 (set "MOTIVO=the release ZIP could not be created" & goto :falha)

REM Display completion message and wait for user input before closing the window
echo [*] Compilation completed successfully!
echo [*] Release package: dist\Crimson-windows-x64.zip (upload this file to the GitHub release)
echo [*] The FFmpeg source code link is explained in section 3 of THIRD_PARTY_NOTICES.md
pause
exit /b 0

REM Stops the build with a clear message, instead of continuing and packaging a broken (or old) .exe
:falha
echo.
echo [!] BUILD FAILED: %MOTIVO%
pause
exit /b 1