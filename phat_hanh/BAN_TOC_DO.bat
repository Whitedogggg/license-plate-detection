@echo off
rem BAN TOC DO: noi STM32 (bo do toc do TFmini Plus) qua USB-TTL.
rem Sua COM5 thanh cong COM cua USB-TTL (Device Manager > Ports (COM ^& LPT)).
rem Sua 20 thanh nguong toc do (km/h). Demo tren ban nen de 2.
cd /d "%~dp0"
BienSo.exe --serial COM5 --limit 20
pause
