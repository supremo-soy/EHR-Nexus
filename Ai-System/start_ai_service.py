"""
Launcher script for EHR NEXUS AI Microservice on Port 5001.
"""

import sys
import os

# Ensure current directory is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uvicorn

if __name__ == "__main__":
    print("=" * 60)
    print("Starting EHR NEXUS AI Microservice on http://127.0.0.1:5001")
    print("Interactive Swagger API Docs available at http://127.0.0.1:5001/docs")
    print("=" * 60)
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=5001,
        reload=True,
        log_level="info"
    )
