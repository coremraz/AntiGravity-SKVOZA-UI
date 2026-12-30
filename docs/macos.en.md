# AntiGravity-SKVOZA-UI for macOS

**English** · [Русский](macos.ru.md)

## Before you start

This release targets **Antigravity Desktop** on Apple Silicon and Intel. Patching changes the signed application bundle. To sign the modified app, you need a valid **Apple Development** or **Developer ID Application** identity with its private key in your Keychain. Check in Terminal:

```sh
security find-identity -v -p codesigning
```

If no matching identity appears, stop here. This release archive is distributed without Apple notarization. The archive includes builds for both architectures. Installation and execution on a real Mac have not yet been verified.

## Updates and compatibility

**Upgrading QuickLook to r13.** If the current version of Antigravity already has an older patch, quit the app completely. From the extracted r13 archive, run `Uninstall.command`, wait for `Original Antigravity restored`, then run `Install.command`. If restoration fails, stop and keep the backup.

**After an Antigravity update**, quit the app and run `Install.command` again. The installer checks the code it needs and keeps a separate backup for each app version. A version bump alone will not block installation. This release supports the 2.40.0, 2.41.3, 2.42.0, 2.43.0 and 2.43.1 interfaces. For 2.39.0, use [r5](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r5).

Run `Check.command` to test compatibility without installing. A message starting with `Compatible Antigravity Desktop` followed by the version means the checks passed. If required code in `main.js` or `dist/` is missing, the installer stops before replacing the application. That build may require a new patch.

## Install

1. Download and fully extract `AntiGravity-SKVOZA-UI-r13-macOS.zip`, for example into Downloads. Keep the installer outside `Antigravity.app`. [Download the archive](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r13/AntiGravity-SKVOZA-UI-r13-macOS.zip)
2. Save your work and quit Antigravity using **⌘Q** or **Quit Antigravity**. You need permission to write to the directory containing `Antigravity.app` and free space for one more copy of the app.
3. Open `Install.command` in Finder. It looks in `/Applications` and `~/Applications`, selects an available signing identity, signs the patched copy, and verifies its signature before swapping the bundles.
4. After `UI patch installed`, launch Antigravity from Applications. Right-click a local file link in chat and look for **Show in Finder**. macOS may ask for permissions again because the signing identity has changed.

For a custom installation, open Terminal in the extracted folder and pass the path to the `.app` bundle. To select a particular certificate, use the identity hash shown by `security find-identity`.

```sh
./Install.command --app "$HOME/Applications/Antigravity.app"
# Use this instead if you need a specific identity
./Install.command --app "$HOME/Applications/Antigravity.app" --identity "YOUR_CERTIFICATE_SHA1"
```

## Restore the original app

Quit Antigravity and open `Uninstall.command`. If you supplied a path during installation, pass the same one again:

```sh
./Uninstall.command --app "$HOME/Applications/Antigravity.app"
```

Wait for `Original Antigravity restored`. The uninstaller restores the original Google-signed bundle. Your user profile is stored separately. Restore the original before updating Antigravity. If you see `contents have changed`, keep both the current bundle and its backup. If the swap was interrupted, run the uninstaller again for the same path.
