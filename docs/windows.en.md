# AntiGravity-SKVOZA-UI for Windows

**English** · [Русский](windows.ru.md)

## Install

1. Check the version in Antigravity Desktop’s About screen. This release targets **2.40.0** on x64 and ARM64.
2. Download `AntiGravity-SKVOZA-UI-2.40.0-r6-Windows.zip` and extract the whole archive to a separate folder such as Downloads. Keep `Install.cmd`, `Uninstall.cmd`, and `bin` together. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/v2.40.0-r6/AntiGravity-SKVOZA-UI-2.40.0-r6-Windows.zip)
3. Save your work. Right-click Antigravity’s system tray icon and choose **Quit**. Also quit any older portable copy you may have been using.
4. Double-click `Install.cmd`. It selects the correct CPU architecture. You need permission to write to the installation’s parent directory and free space for one more copy of the app. These Windows files are distributed without an Authenticode signature. Checksums are available on the [release page](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.40.0-r6).
5. Wait for `UI patch installed`, then launch Antigravity from Start. Right-click a local file link in a chat. **Copy path** should have an icon.

## Select a particular installation

**If Antigravity has already updated from 2.39.0 to 2.40.0**, quit the app and run `Install.cmd` from r6. It saves a separate backup of 2.40.0 for rollback. For clients still on 2.39.0, use [the previous r5 release](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r5).

To check while the app is open, run `Check.cmd`. The message `Compatible Antigravity Desktop 2.40.0` means the patch can be applied. An error naming a missing section of `dist/…` or a different embedded interface means that build needs different patch instructions. If the selected folder is wrong, specify it manually. [Official Antigravity App releases](https://antigravity.google/releases/?tab=hub&version=2.40.0)

Open PowerShell in the extracted folder. For a standard per-user installation, run the commands below. The first command only checks compatibility.

```powershell
$app = Join-Path $env:LOCALAPPDATA 'Programs\antigravity'
.\Check.cmd --app "$app"
.\Install.cmd --app "$app"
```

If the menu still has no icons, open Task Manager, right-click Antigravity, and choose **Open file location**. The Start shortcut and the running process should point to the directory printed by the installer. If either points to an old `Desktop-2.39.0` folder, quit that copy, correct the shortcut target, and open `Antigravity.exe` from the installed directory.

## Uninstall

1. Quit Antigravity from the system tray.
2. Run `Uninstall.cmd` from the extracted archive. For a custom location, pass the same path you installed to, for example `.\Uninstall.cmd --app "$app"` in the same PowerShell window.
3. After `Original Antigravity restored`, start the app from its usual shortcut. Settings and chat history are stored separately in your user profile.

Uninstall the patch before an official update. If the uninstaller reports `contents have changed`, application files have changed since patching. Keep the current installation and its backup. If the folder swap itself was interrupted, run `Uninstall.cmd` again with the same path.
