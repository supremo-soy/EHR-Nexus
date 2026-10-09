"""
Launcher script for EHR NEXUS AI Microservice on Port 5001.
"""

import sys
import os
from pathlib import Path

# Ensure current directory is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from clinical_core.runtime_secrets import load_ai_environment, internal_secret
load_ai_environment(Path(__file__).resolve().parent)

import uvicorn

if __name__ == "__main__":
    if '--check' in sys.argv:
        import main
        if not internal_secret():
            print('AI startup check failed: configure the shared internal AI secret.')
            sys.exit(1)
        print('AI startup check passed: imports and internal authentication are configured.')
        sys.exit(0)
    print("=" * 60)
    print("Starting EHR NEXUS AI Microservice on http://127.0.0.1:5001")
    print("Interactive Swagger API Docs available at http://127.0.0.1:5001/docs")
    print("=" * 60)
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=5001,
        reload=os.getenv('APP_ENV', 'development') == 'development',
        access_log=False,
        log_level="info"
    )
