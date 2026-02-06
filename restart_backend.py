#!/usr/bin/env python3
"""
Script to restart the backend server after code changes
"""
import subprocess
import sys
import time
import os
import signal

def restart_backend():
    """Restart the backend server"""
    print("🔄 Restarting backend server...")
    
    # Find and kill existing backend processes
    try:
        # Try to find the process
        result = subprocess.run(
            ["pgrep", "-f", "python.*main.py"],
            capture_output=True,
            text=True
        )
        if result.stdout.strip():
            pids = result.stdout.strip().split('\n')
            for pid in pids:
                try:
                    os.kill(int(pid), signal.SIGTERM)
                    print(f"   Stopped process {pid}")
                except:
                    pass
        time.sleep(1)
    except:
        pass
    
    # Start backend
    backend_dir = os.path.join(os.path.dirname(__file__), "backend")
    os.chdir(backend_dir)
    
    print("   Starting backend server...")
    subprocess.Popen(
        [sys.executable, "main.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    # Wait a moment for server to start
    time.sleep(2)
    
    # Test if server is running
    try:
        import urllib.request
        response = urllib.request.urlopen("http://localhost:8000/api/health", timeout=2)
        if response.status == 200:
            print("✅ Backend restarted successfully!")
            print("📡 Backend running on http://localhost:8000")
            return True
    except:
        print("⚠️  Backend may still be starting...")
        return False

if __name__ == "__main__":
    restart_backend()
