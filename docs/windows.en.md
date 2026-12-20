# AntiGravity-SKVOZA-UI for Windows

**English** · [Русский](windows.ru.md)

## AutoPatch

1. Download the [Windows ZIP](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r8/AntiGravity-SKVOZA-UI-r8-Windows.zip) and extract the entire folder. Open `AutoPatch.exe` next to `bin` and confirm. For a custom location, run `.\AutoPatch.exe --enable "D:\Apps\Antigravity"` in PowerShell with your own path.
2. The first check runs immediately. If Antigravity is open, save your work and quit from the tray. Leave it closed until you receive the notification. Windows Task Scheduler checks every 10 minutes while you are signed in.
3. A daily check for new GitHub releases offers to open the release page. To upgrade, download the new ZIP, extract it and run its `AutoPatch.exe`. AutoPatch never downloads executable files from the network.
4. Run `Disable AutoPatch.cmd` from the extracted archive to remove the schedule. To restore the original client, also run `Uninstall.cmd`. Running `Uninstall.cmd` by itself pauses automatic checks.

Files and the last attempt log (`last.log`) are saved in `%LOCALAPPDATA%\AntiGravity-SKVOZA-UI\Auto`. Run `Check.cmd` for compatibility diagnostics. An incompatible build is skipped until the client changes or you enable AutoPatch again. AutoPatch is an x64 executable and needs x64 emulation on ARM64. The regular installer ships native x64 and ARM64 builds.

## Manual installation

1. Make sure you have **Antigravity Desktop** for x64 or ARM64 installed.
2. Download `AntiGravity-SKVOZA-UI-r8-Windows.zip` and extract the whole archive to a separate folder such as Downloads. Keep `Install.cmd`, `Uninstall.cmd`, and `bin` together. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r8/AntiGravity-SKVOZA-UI-r8-Windows.zip)
3. Save your work. Right-click Antigravity’s system tray icon and choose **Quit**. Also quit any older portable copy you may have been using.
4. Double-click `Install.cmd`. It selects the correct CPU architecture. You need permission to write to the installation’s parent directory and free space for one more copy of the app. These Windows files are distributed without an Authenticode signature. Checksums are available on the [release page](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/r8).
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
