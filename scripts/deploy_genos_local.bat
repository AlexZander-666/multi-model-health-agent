@echo off
REM Genos-1.2B 本地部署一键脚本 (Windows)
REM 使用方法: scripts\deploy_genos_local.bat [--skip-download] [--use-mirror]

echo ============================================================
echo Genos-1.2B 本地部署脚本 (Windows)
echo ============================================================

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 未安装或不在 PATH 中
    exit /b 1
)

REM 运行 Python 部署脚本
python scripts\deploy_genos_local.py %*

if errorlevel 1 (
    echo.
    echo [ERROR] 部署失败，请检查上述错误信息
    pause
    exit /b 1
)

echo.
echo ============================================================
echo 部署完成！
echo ============================================================
echo.
echo 启动服务:
echo   set INLINE_SERVICES=true
echo   uvicorn agent_core.app:app --reload
echo.
echo 或使用 Docker:
echo   docker compose up --build
echo.
pause
