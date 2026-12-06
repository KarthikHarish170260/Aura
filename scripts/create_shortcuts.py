"""Script to generate desktop and start menu shortcuts for Aura on Windows."""

import os
import sys
from pathlib import Path


def create_shortcut(target_exe: Path, shortcut_path: Path, icon_path: Path, work_dir: Path) -> bool:
    try:
        import win32com.client  # type: ignore
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(str(shortcut_path))
        shortcut.TargetPath = str(target_exe)
        shortcut.WorkingDirectory = str(work_dir)
        shortcut.IconLocation = str(icon_path)
        shortcut.Description = "Aura - Offline AI 3D Wellness Copilot"
        shortcut.save()
        print(f"[+] Shortcut created successfully at: {shortcut_path}")
        return True
    except Exception as e:
        print(f"[-] win32com failed ({e}), falling back to PowerShell...")
        ps_cmd = (
            f'$ws = New-Object -ComObject WScript.Shell; '
            f'$s = $ws.CreateShortcut("{str(shortcut_path)}"); '
            f'$s.TargetPath = "{str(target_exe)}"; '
            f'$s.WorkingDirectory = "{str(work_dir)}"; '
            f'$s.IconLocation = "{str(icon_path)}"; '
            f'$s.Description = "Aura - Offline AI 3D Wellness Copilot"; '
            f'$s.Save()'
        )
        import subprocess
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
        if res.returncode == 0:
            print(f"[+] PowerShell created shortcut at: {shortcut_path}")
            return True
        else:
            print(f"[!] Failed to create shortcut at {shortcut_path}: {res.stderr}")
            return False


def main():
    root = Path(__file__).resolve().parent.parent
    target_exe = root / "dist" / "Aura" / "Aura.exe"
    icon_path = root / "assets" / "icon.ico"
    work_dir = target_exe.parent

    if not target_exe.exists():
        print(f"[!] Target executable does not exist yet: {target_exe}")
        sys.exit(1)

    # Detect user desktops
    user_home = Path.home()
    destinations = [
        user_home / "OneDrive" / "Desktop",
        user_home / "Desktop"
    ]

    created = 0
    for dest in destinations:
        if dest.exists():
            sc_path = dest / "Aura.lnk"
            if create_shortcut(target_exe, sc_path, icon_path, work_dir):
                created += 1

    if created > 0:
        print(f"[+] Successfully installed {created} desktop shortcut(s).")
        sys.exit(0)
    else:
        print("[!] No desktop directory found.")
        sys.exit(1)


if __name__ == "__main__":
    main()
