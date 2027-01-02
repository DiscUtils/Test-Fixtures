@echo off
rem Runs inside the installation. INSTALL.TXT says how far it came; the host reads it from the FAT disk.
echo started > C:\HOST\INSTALL.TXT
start /wait C:\HOST\JOB.EXE /version
echo job.exe loads: %errorlevel% (0 is good) >> C:\HOST\INSTALL.TXT
start /wait C:\HOST\JOB.EXE /install
echo service: %errorlevel% (0 is good) >> C:\HOST\INSTALL.TXT
if "%errorlevel%" == "0" goto done
copy C:\HOST\JOB.EXE %SystemRoot%\job.exe
regedit /s C:\HOST\SERVICE.REG
echo the registry file was used >> C:\HOST\INSTALL.TXT
:done
echo finished >> C:\HOST\INSTALL.TXT
