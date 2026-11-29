@echo off
chcp 65001 >nul
title SDS - редактор сайта
cd /d "%~dp0"
echo Редактор сайта SDS открывается в браузере.
echo Пока правишь, не закрывай это окно. Закрыл окно — редактор выключился.
echo.
python tools\editor.py
pause
