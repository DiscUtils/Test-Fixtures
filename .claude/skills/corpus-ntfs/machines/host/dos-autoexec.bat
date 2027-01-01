@echo off
echo DOS: started > COM1
if not exist C:\I386\WINNT.EXE goto nodisk
LBACACHE.COM
echo DOS: the cache answered %errorlevel% > COM1
echo DOS: starts setup > C:\HOST\DOS.TXT
echo DOS: starts setup > COM1
C:
cd \I386
WINNT.EXE /B /S:C:\I386 /U:C:\HOST\UNATTEND.TXT
echo DOS: setup came back %errorlevel% >> C:\HOST\DOS.TXT
echo DOS: setup came back %errorlevel% > COM1
A:\FDAPM.COM WARMBOOT
:nodisk
echo DOS: C: has no setup files > COM1
