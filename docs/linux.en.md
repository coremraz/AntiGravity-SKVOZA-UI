# AntiGravity-SKVOZA-UI for Linux

**English** · [Русский](linux.ru.md)

## Install

1. Locate your stock **Antigravity Desktop 2.40.0** directory. It contains the `antigravity` executable and `resources/app.asar`. The patch archive supports x86_64 and aarch64. You need permission to write to the parent directory and free space for one more copy of the app.
2. Download `AntiGravity-SKVOZA-UI-2.40.0-r6-Linux.tar.gz`. Open a terminal in the download directory and extract the archive outside the application. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/v2.40.0-r6/AntiGravity-SKVOZA-UI-2.40.0-r6-Linux.tar.gz)

   ```sh
   tar -xzf AntiGravity-SKVOZA-UI-2.40.0-r6-Linux.tar.gz
   cd AntiGravity-SKVOZA-UI-2.40.0-r6-Linux
   ```

3. Save your work and quit Antigravity, including the system tray process. Run `./Install.sh`. If you extracted the client to a custom directory, supply it explicitly. Replace the example path with your installation.

   ```sh
   ./Install.sh --app "$HOME/Applications/Antigravity-x64"
   ```

4. Wait for `UI patch installed`, then launch Antigravity as usual. Right-click a local file link in chat and look for **Show in file manager**. Image thumbnails use `gdk-pixbuf-thumbnailer`. Check availability with `command -v gdk-pixbuf-thumbnailer`.

## Check without installing

From the extracted folder, run the following against your installation. On aarch64, use `patch-arm64` in place of `patch-amd64`.

```sh
./bin/patch-amd64 check --app "$HOME/Applications/Antigravity-x64"
```

If you get a permission error, check write access to the installation’s parent directory. Ask the administrator of a system-wide installation to apply the patch. A user-owned copy can normally be patched with your own account.

## Uninstall

Quit Antigravity. Run `./Uninstall.sh`, or supply the same custom path you used during installation.

```sh
./Uninstall.sh --app "$HOME/Applications/Antigravity-x64"
```

After `Original Antigravity restored`, launch the app again. The original directory is back in place, and your profile with settings and chats is stored separately. Uninstall the patch before an official update. If you see `contents have changed`, keep the current installation and its backup. If the operation was interrupted during the swap, run the uninstaller again for the same path.
