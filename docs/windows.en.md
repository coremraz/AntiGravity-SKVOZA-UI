# AntiGravity-SKVOZA-UI for Windows

**English** · [Русский](windows.ru.md)

## AutoPatch

1. Download the [Windows ZIP](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r13/AntiGravity-SKVOZA-UI-r13-Windows.zip) and extract the entire folder. Open **`AutoPatch.exe`** next to `bin`. Opening the window leaves the app and schedule unchanged.
2. Check the version shown next to Antigravity. For a custom location, click the folder icon and select the directory containing `Antigravity.exe`. Turn off AutoPatch before switching folders.
3. **To patch once**, click **Patch now**. If Antigravity is running, save your work and quit from the tray. Keep the AutoPatch panel open until it says **Patch installed**. With automatic checks off, click **Cancel waiting** or close the panel to cancel the pending installation.
4. **To patch automatically**, turn on **AutoPatch**. The first check runs immediately. Windows Task Scheduler handles subsequent checks while you are signed in. You can close the panel. When AutoPatch detects an update during use, a temporary process waits for Antigravity to exit and starts the installation. If the wait is interrupted, scheduled checks take over. Save your work and quit from the tray when convenient.
5. Select an interval in each row. Antigravity supports 1, 2, 5, 10, 15, 30 or 60 minutes. GitHub supports 5, 15 or 30 minutes and 1, 3, 6, 12 or 24 hours. Defaults are **1 minute for Antigravity and 15 minutes for GitHub**. Settings save immediately. Turning AutoPatch off stops both checks and cancels any background wait.
6. Click **Check GitHub now** to check for releases even when automatic checks are off. If a newer release is available, AutoPatch offers to open its GitHub page. You choose when to download and install the new AutoPatch version.
7. **To restore the original**, quit Antigravity, click **Remove patch** and confirm. This pauses AutoPatch. To remove the schedule and keep the patch, turn off the switch or run `Disable AutoPatch.cmd`.

**Upgrading from r8–r12.** Extract r13 into a fresh folder. Close the older AutoPatch window and dismiss its notifications. Open the new program and, if automatic checks are on, click **Upgrade AutoPatch to r13**. To fix QuickLook in an already patched client, follow the reinstall steps below. Settings from r10–r12 carry over. The default r9 schedule changes to 1 minute and 15 minutes.

The footer links to [the author on Telegram](https://t.me/cors_ai) and [SKVOZA VPN](https://skvoza.online/).

The last attempt log is stored at `%LOCALAPPDATA%\AntiGravity-SKVOZA-UI\Auto\last.log`. Use `Check.cmd` for compatibility diagnostics. AutoPatch is an x64 executable and needs x64 emulation on ARM64. The regular installer includes native x64 and ARM64 builds.

## Manual installation

1. Make sure you have **Antigravity Desktop** for x64 or ARM64 installed.
2. Download `AntiGravity-SKVOZA-UI-r13-Windows.zip` and extract the whole archive to a separate folder such as Downloads. Keep `Install.cmd`, `Uninstall.cmd`, and `bin` together. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r13/AntiGravity-SKVOZA-UI-r13-Windows.zip)
3. Save your work. Right-click Antigravity’s system tray icon and choose **Quit**. Also quit any older portable copy you may have been using.
4. Double-click `Install.cmd`. It selects the correct CPU architecture. You need permission to write to the installation’s parent directory and free space for one more copy of the app. These Windows files are distributed without an Authenticode signature. Checksums are available on the [release page](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/r13).
5. Wait for `UI patch installed`, then launch Antigravity from Start. Right-click a local file link in a chat. **Copy path** should have an icon.

## Updates and installation path

**Antigravity 2.43.0 and 2.43.1.** If you see `main.js: unknown renderer layout`, extract r13 into a new folder. Quit Antigravity from its tray icon. Open the new `AutoPatch.exe`, upgrade AutoPatch if enabled, and click **Patch now**. For a one-time installation, just run `Install.cmd` from the new archive.

**Antigravity 2.41.3.** If the old installer reported `main.js: file references changed` or `missing "function qy"`, quit Antigravity and run `Install.cmd` from the r13 ZIP. That error occurred before the app was replaced. Keep the original application and backups.

**Upgrading QuickLook to r13.** If the current version of Antigravity already has an older patch, quit the app completely. From the extracted r13 archive, run `Uninstall.cmd`, wait for `Original Antigravity restored`, then run `Install.cmd`. If restoration fails, stop and keep the backup. If automatic checks were enabled, open the new `AutoPatch.exe`, upgrade AutoPatch and resume checks.

**After an Antigravity update**, quit the app and run `Install.cmd` again. The installer checks the code it needs and keeps a separate backup for each app version. A version bump alone will not block installation. This release supports the 2.40.0, 2.41.3, 2.42.0, 2.43.0 and 2.43.1 interfaces. For 2.39.0, use [r5](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r5).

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
