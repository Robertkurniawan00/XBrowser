"""
XBrowser - Build & Packaging Automation Script
Produces:
1. Standalone Application Folder (dist/XBrowser/XBrowser.exe) with portable runtime.
2. Bundled assets, Tor engine binaries, and PyQt6-WebEngine resources.
3. Automatically synchronized Desktop & Start Menu shortcuts with the new bear mascot icon.
"""

import os
import sys
import shutil
import subprocess

def build():
    project_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_dir)

    icon_path = os.path.join(project_dir, "assets", "xbrowser_icon.ico")
    main_py = os.path.join(project_dir, "main.py")

    print("=" * 70)
    print("      XBROWSER DESKTOP BUILD AUTOMATION (WINDOWS 10 / 11)")
    print("=" * 70)
    print(f"[*] Project Directory : {project_dir}")
    print(f"[*] Main entry        : {main_py}")
    print(f"[*] App Icon          : {icon_path}")

    # Step 0: Terminate running instances to prevent file lock
    try:
        subprocess.run(["taskkill", "/F", "/IM", "XBrowser.exe"], capture_output=True)
    except Exception:
        pass

    # Step 1: Run PyInstaller (uses relative paths inside XBrowser.spec)
    print("\n[1/3] Packaging XBrowser with PyInstaller...")
    spec_path = os.path.join(project_dir, "XBrowser.spec")
    if os.path.exists(spec_path):
        cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", spec_path]
    else:
        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--name=XBrowser",
            "--windowed",
            "--noconfirm",
            "--clean",
            f"--icon={icon_path}",
            f"--add-data=assets{os.pathsep}assets",
            f"--add-data=bin{os.pathsep}bin",
            "--hidden-import=PyQt6.QtWidgets",
            "--hidden-import=PyQt6.QtCore",
            "--hidden-import=PyQt6.QtGui",
            "--hidden-import=PyQt6.QtWebEngineWidgets",
            "--hidden-import=PyQt6.QtWebEngineCore",
            "--hidden-import=PyQt6.QtNetwork",
            "--hidden-import=stem",
            "--hidden-import=cryptography",
            "--hidden-import=src",
            "--collect-submodules=src",
            "main.py",
        ]

    res = subprocess.run(cmd)
    if res.returncode != 0:
        print("[!] PyInstaller build failed!")
        return False

    dist_dir = os.path.join(project_dir, "dist", "XBrowser")
    dist_exe = os.path.join(dist_dir, "XBrowser.exe")

    # Step 2: Deploy to local installation directory
    print("\n[2/3] Synchronizing with local installation...")
    local_app_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "XBrowser")
    installed_exe = os.path.join(local_app_dir, "XBrowser.exe")
    if os.path.exists(dist_exe):
        try:
            os.makedirs(local_app_dir, exist_ok=True)
            shutil.copy2(dist_exe, installed_exe)
            dist_internal = os.path.join(dist_dir, "_internal")
            target_internal = os.path.join(local_app_dir, "_internal")
            if os.path.exists(dist_internal):
                if os.path.exists(target_internal):
                    shutil.rmtree(target_internal, ignore_errors=True)
                shutil.copytree(dist_internal, target_internal, dirs_exist_ok=True)
            print(f"[*] Local installation updated: {local_app_dir}")
        except Exception as e:
            print(f"[!] Warning syncing to local app dir: {e}")

    # Step 3: Update shortcuts
    print("\n[3/3] Updating Windows Shortcuts...")
    try:
        import win32com.client
        sh = win32com.client.Dispatch("WScript.Shell")

        shortcut_target = installed_exe if os.path.exists(installed_exe) else dist_exe
        shortcut_workdir = local_app_dir if os.path.exists(installed_exe) else dist_dir
        shortcut_icon = f"{shortcut_target},0"

        user_profile = os.environ.get("USERPROFILE", os.path.expanduser("~"))
        desktop_dirs = [
            os.path.join(user_profile, "Desktop"),
            os.path.join(user_profile, "OneDrive", "Desktop"),
        ]
        for d in desktop_dirs:
            if os.path.exists(d):
                dt_lnk = os.path.join(d, "XBrowser.lnk")
                s = sh.CreateShortcut(dt_lnk)
                s.TargetPath = shortcut_target
                s.WorkingDirectory = shortcut_workdir
                s.IconLocation = shortcut_icon
                s.Description = "XBrowser - Privacy-Hardened Desktop Browser"
                s.Save()

        # Start Menu
        appdata_dir = os.environ.get("APPDATA", "")
        if appdata_dir:
            programs_dir = os.path.join(appdata_dir, "Microsoft", "Windows", "Start Menu", "Programs")
            if os.path.exists(programs_dir):
                sm_lnk = os.path.join(programs_dir, "XBrowser.lnk")
                s2 = sh.CreateShortcut(sm_lnk)
                s2.TargetPath = shortcut_target
                s2.WorkingDirectory = shortcut_workdir
                s2.IconLocation = shortcut_icon
                s2.Description = "XBrowser - Privacy-Hardened Desktop Browser"
                s2.Save()
        print("[*] Desktop and Start Menu shortcuts successfully configured!")
    except Exception as e:
        print(f"[!] Warning creating shortcuts: {e}")

    print("\n" + "=" * 70)
    print("      BUILD COMPLETED SUCCESSFULLY!")
    print("=" * 70)
    return True

if __name__ == "__main__":
    build()
