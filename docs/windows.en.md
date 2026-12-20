# AntiGravity-SKVOZA-UI for Windows

**English** · [Русский](windows.ru.md)

## AutoPatch

1. Download the [Windows ZIP](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r9/AntiGravity-SKVOZA-UI-r9-Windows.zip) and extract the entire folder. Open **`AutoPatch.exe`** next to `bin`. Opening the window leaves the app and schedule unchanged.
2. Check the version shown next to Antigravity. For a custom location, click the folder icon and select the directory containing `Antigravity.exe`. Turn off AutoPatch before switching folders.
3. **To patch once**, save your work, quit Antigravity from the tray, and click **Patch now**. Wait for **Patch installed** before starting Antigravity.
4. **To patch automatically**, turn on **AutoPatch**. The first check runs immediately. After a compatible update, patching runs at the next check with the client closed. Windows Task Scheduler runs checks while you are signed in. You can close the window.
5. Select an interval in each row. Antigravity supports 5, 10, 15, 30 or 60 minutes. GitHub supports 1, 3, 6, 12 or 24 hours. Defaults are 10 minutes and 24 hours. Settings save immediately. Turning AutoPatch off stops both checks.
6. **To restore the original**, quit Antigravity, click **Remove patch** and confirm. This pauses AutoPatch. To remove the schedule and keep the patch, turn off the switch or run `Disable AutoPatch.cmd`.

**If r8 is already enabled**, open the new program in the r9 folder and toggle AutoPatch off and back on. You can keep a working patch.

New release notifications offer to open GitHub. AutoPatch never downloads executables from the network. The footer links to [the author on Telegram](https://t.me/cors_ai) and [SKVOZA VPN](https://skvoza.online/).

The last attempt log is stored at `%LOCALAPPDATA%\AntiGravity-SKVOZA-UI\Auto\last.log`. Use `Check.cmd` for compatibility diagnostics. AutoPatch is an x64 executable and needs x64 emulation on ARM64. The regular installer includes native x64 and ARM64 builds.

## Manual installation

1. Make sure you have **Antigravity Desktop** for x64 or ARM64 installed.
2. Download `AntiGravity-SKVOZA-UI-r9-Windows.zip` and extract the whole archive to a separate folder such as Downloads. Keep `Install.cmd`, `Uninstall.cmd`, and `bin` together. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r9/AntiGravity-SKVOZA-UI-r9-Windows.zip)
3. Save your work. Right-click Antigravity’s system tray icon and choose **Quit**. Also quit any older portable copy you may have been using.
4. Double-click `Install.cmd`. It selects the correct CPU architecture. You need permission to write to the installation’s parent directory and free space for one more copy of the app. These Windows files are distributed without an Authenticode signature. Checksums are available on the [release page](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/r9).
5. Wait for `UI patch installed`, then launch Antigravity from Start. Right-click a local file link in a chat. **Copy path** should have an icon.

## Updates and installation path

**After an Antigravity update**, quit the app and run `Install.cmd` again. The installer checks the code it needs and keeps a separate backup for each app version. A version bump alone will not block installation. This release supports the 2.40.0 and 2.42.0 interfaces. For 2.39.0, use [r5](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r5).

Run `Check.cmd` to test compatibility without installing. A message starting with `Compatible Antigravity Desktop` followed by the version means the checks passed. If required code in `main.js` or `dist/` is missing, the installer stops before replacing the application. That build may require a new patch.

If the installer selected a different copy, specify the correct directory manually.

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
