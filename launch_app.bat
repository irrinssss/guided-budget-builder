@echo off
cd /d "%~dp0"
echo Starting Guided Budget Builder on http://localhost:8501 ...
"C:\Users\Acer\AppData\Local\Programs\Python\Python312\python.exe" -m streamlit run app.py --server.port 8501
pause
