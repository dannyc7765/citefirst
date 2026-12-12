@echo off
rem Double-click to grade 50 answers by hand. Close it any time: it continues where it stopped.
cd /d "%~dp0.."
set PYTHONUTF8=1
call .venv\Scripts\activate.bat
python -m policy_qa.evals.hand_grade || goto failed
python -m policy_qa.evals.report || goto failed
python -m pytest -q tests || goto failed
git add README.md eval || goto failed
git commit -m "Add the owner's blind grades and update the results" || goto failed
git push || goto failed
echo.
echo Done. Your grades are saved and the README is updated.
pause
exit /b 0
:failed
echo.
echo Stopped. Your grades so far are saved. Run this again, or ask Claude to look.
pause
exit /b 1
