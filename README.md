# GrievanceIQ starter
Windows 11 setup:
1. Install Python 3.11+ and enable Add Python to PATH.
2. Open this folder in VS Code, then Terminal > New Terminal.
3. Run:
   py -m venv .venv
   .venv\\Scripts\\Activate.ps1
   py -m pip install -r requirements.txt
   py app.py
4. Visit http://127.0.0.1:5000
If PowerShell blocks activation, use Command Prompt and run `.venv\\Scripts\\activate.bat`.
Click "Load sample data" in the dashboard to try the demo.
The AI root-cause output is a hypothesis for human verification, not a proven cause.
