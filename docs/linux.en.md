# AntiGravity-SKVOZA-UI for Linux

**English** · [Русский](linux.ru.md)

## Install

1. Locate your stock **Antigravity Desktop** directory. It contains the `antigravity` executable and `resources/app.asar`. The patch archive supports x86_64 and aarch64. You need permission to write to the parent directory and free space for one more copy of the app.
2. Download `AntiGravity-SKVOZA-UI-r13-Linux.tar.gz`. Open a terminal in the download directory and extract the archive outside the application. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r13/AntiGravity-SKVOZA-UI-r13-Linux.tar.gz)

   ```sh
   tar -xzf AntiGravity-SKVOZA-UI-r13-Linux.tar.gz
   cd AntiGravity-SKVOZA-UI-r13-Linux
   ```

3. Save your work and quit Antigravity, including the system tray process. Run `./Install.sh`. If you extracted the client to a custom directory, supply it explicitly. Replace the example path with your installation.

   ```sh
   ./Install.sh --app "$HOME/Applications/Antigravity-x64"
   ```

4. Wait for `UI patch installed`, then launch Antigravity as usual. Right-click a local file link in chat and look for **Show in file manager**. Image thumbnails use `gdk-pixbuf-thumbnailer`. Check availability with `command -v gdk-pixbuf-thumbnailer`.

## Check without installing

**Upgrading QuickLook to r13.** If the current version of Antigravity already has an older patch, quit the app completely. From the extracted r13 archive, run `Uninstall.sh`, wait for `Original Antigravity restored`, then run `Install.sh`. If restoration fails, stop and keep the backup.

**After an Antigravity update**, quit the app and run `Install.sh` again. The installer checks the code it needs and keeps a separate backup for each app version. A version bump alone will not block installation. This release supports the 2.40.0, 2.41.3, 2.42.0, 2.43.0 and 2.43.1 interfaces. For 2.39.0, use [r5](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r5).

Run `Check.sh` to test compatibility without installing. A message starting with `Compatible Antigravity Desktop` followed by the version means the checks passed. If required code in `main.js` or `dist/` is missing, the installer stops before replacing the application. That build may require a new patch.

For a custom installation, specify the path manually.

```sh
./Check.sh --app "$HOME/Applications/Antigravity-x64"
```

If you get a permission error, check write access to the installation’s parent directory. Ask the administrator of a system-wide installation to apply the patch. A user-owned copy can normally be patched with your own account.

## Uninstall

Quit Antigravity. Run `./Uninstall.sh`, or supply the same custom path you used during installation.

```sh
./Uninstall.sh --app "$HOME/Applications/Antigravity-x64"
```

After `Original Antigravity restored`, launch the app again. The original directory is back in place, and your profile with settings and chats is stored separately. Uninstall the patch before an official update. If you see `contents have changed`, keep the current installation and its backup. If the operation was interrupted during the swap, run the uninstaller again for the same path.
