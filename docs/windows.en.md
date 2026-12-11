# AntiGravity-SKVOZA-UI for Windows

**English** · [Русский](windows.ru.md)

## Install

1. Check the version in Antigravity Desktop’s About screen. This release targets **2.39.0** on x64 and ARM64.
2. Download `AntiGravity-SKVOZA-UI-2.39.0-r4-Windows.zip` and extract the whole archive to a separate folder such as Downloads. Keep `Install.cmd`, `Uninstall.cmd`, and `bin` together. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/v2.39.0-r4/AntiGravity-SKVOZA-UI-2.39.0-r4-Windows.zip)
3. Save your work. Right-click Antigravity’s system tray icon and choose **Quit**. Also quit any older portable copy you may have been using.
4. Double-click `Install.cmd`. It selects the correct CPU architecture. You need permission to write to the installation’s parent directory and free space for one more copy of the app. These Windows files are distributed without an Authenticode signature. Checksums are available on the [release page](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r4).
5. Wait for `UI patch installed`, then launch Antigravity from Start. Right-click a local file link in a chat. **Copy path** should have an icon.

## Select a particular installation

Double-click `Check.cmd` in the extracted archive. Antigravity can stay open during this check. If it says `Compatible stock`, quit Antigravity and run `Install.cmd`. If it says `UI patch is installed`, the installer has already verified the installed patch.

`Unsupported app.asar` (shown as `unsupported or already modified app.asar` in r3) means the installer stopped before changing any files. Compare the `Installation` path to the running app’s folder in Task Manager. In r4, use `Version in app.asar` and `Found SHA-256` to choose the next step.

| Check result | Next step |
|---|---|
| The path points to another copy | Pass the directory containing the intended `Antigravity.exe` with `--app`, as shown below. |
| Version earlier than 2.39.0, or only Antigravity IDE installed | Install the official **Antigravity App 2.39.0** for your CPU, then run `Check.cmd` again. [Windows x64](https://storage.googleapis.com/antigravity-public/antigravity-hub/2.39.0-6460267027103744/windows-x64/Antigravity-x64.exe) · [Windows ARM64](https://storage.googleapis.com/antigravity-public/antigravity-hub/2.39.0-6460267027103744/windows-arm/Antigravity-arm64.exe) |
| Version later than 2.39.0 | Use a patch built for that version. Installing Google's 2.39.0 package over it would downgrade the client. |
| Version 2.39.0 with a different SHA-256, or version `unknown` | If you previously patched this copy, check its backup and use the matching uninstaller. To restore stock files, use Google's full installer and rerun the check. Keep any existing backup. |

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
