"""Smoke test script for compiled Aura standalone executable."""

import os
import subprocess
import sys
import time
from pathlib import Path


def smoke_test(exe_path: str = "dist/Aura/Aura.exe") -> bool:
    target = Path(exe_path).resolve()
    print(f"[*] Commencing smoke test on: {target}")
    if not target.exists():
        print(f"[!] Executable not found at {target}")
        return False

    # Launch process
    proc = subprocess.Popen([str(target)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    print(f"[*] Process spawned with PID: {proc.pid}. Waiting 4 seconds for UI initialization...")
    time.sleep(4)

    poll = proc.poll()
    if poll is not None and poll != 0:
        print(f"[!] Process terminated prematurely with returncode: {poll}")
        stdout, stderr = proc.communicate()
        print("STDOUT:", stdout.decode("utf-8", errors="ignore"))
        print("STDERR:", stderr.decode("utf-8", errors="ignore"))
        return False

    print("[*] Executable is alive and healthy. Sending graceful termination...")
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()

    print("[+] SMOKE TEST PASSED: Executable starts and initializes cleanly!")
    return True


if __name__ == "__main__":
    exe = sys.argv[1] if len(sys.argv) > 1 else "dist/Aura/Aura.exe"
    success = smoke_test(exe)
    sys.exit(0 if success else 1)
