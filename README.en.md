# AntiGravity-SKVOZA-UI

**English** · [Русский](README.md)

An unofficial patch for **Antigravity Desktop**. It adds a file menu to chat, lets you attach large local files by path, and shows which model ran a subagent. Download one archive to install. Python and Go are only needed for development.

## 💛 Support the author

A **SKVOZA VPN** subscription helps fund development of this patch. It includes unlimited VPN traffic, servers for accessing Google Gemini, and a separate data allowance for connections on networks restricted by allowlists.

[**Get a subscription**](https://skvoza.online/buy) · [**Try it free on Telegram**](https://t.me/SkvozaBot) · [Author on Telegram · @cors_ai](https://t.me/cors_ai)

You can also support the project directly with **USDT on Ethereum (ERC-20)**.

```text
0xa27E0ABB5d839eBdf72B714682c489DE5447965b
```

![File context menu in Antigravity’s dark theme](menu-r3.png)

## Download and install

| Platform | Download for x64 and ARM64 | Step-by-step guide |
|---|---|---|
| Windows | [Download ZIP](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r13/AntiGravity-SKVOZA-UI-r13-Windows.zip) | [Windows in English](docs/windows.en.md) |
| macOS | [Download ZIP](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r13/AntiGravity-SKVOZA-UI-r13-macOS.zip) | [macOS in English](docs/macos.en.md) |
| Linux | [Download TAR.GZ](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r13/AntiGravity-SKVOZA-UI-r13-Linux.tar.gz) | [Linux in English](docs/linux.en.md) |

Each archive includes an installer, an uninstaller and both language guides. The patch is for **Antigravity Desktop**. The separate Antigravity IDE is unsupported.

**r13 fixes image previews in subagent tabs.** If you have r12 or an earlier patch, quit Antigravity completely. Run `Uninstall` from the new archive, then run `Install` once the original has been restored. If you use AutoPatch, upgrade it and resume checks.

**AutoPatch for Windows.** Extract the ZIP and open `AutoPatch.exe`. Click **Patch now** to apply the patch once. Turn on **AutoPatch** to apply it automatically after compatible updates. By default it checks Antigravity every minute and GitHub every 15 minutes. If it detects an update while you work, it waits for the app to exit. To switch from r8–r12, click **Upgrade AutoPatch to r13** in the new window. [Windows instructions](docs/windows.en.md#autopatch).

![AutoPatch on Windows with the Russian locale](docs/autopatch.png)

**Manual installation after an Antigravity update.** Quit the app and run the same `Install` again. Starting with r7, the installer checks the code the patch depends on. A version bump or repackaging is fine if that code is compatible. If a required section has changed, the installer reports the problem before replacing the app. Run `Check` to test compatibility without installing.

Each version gets its own backup. `Uninstall` restores the original for the current version. This release supports the 2.40.0, 2.41.3, 2.42.0, 2.43.0 and 2.43.1 interfaces. For 2.39.0, use [r5](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r5).

**macOS** requires a valid Apple Development or Developer ID Application certificate with its private key in Keychain. Installation and rollback for r13 were tested on Windows x64. Linux, macOS and Windows ARM64 packages were built without runtime testing for this release.

## Try it

- Right-click a local file in a message. Open it in the default app, reveal it in the file manager, or copy its path. Copying a relative path is available when the chat has a known workspace.
- Antigravity controls HTML preview in the side panel. If it shows source code, right-click the file link and choose **Open in default app**. This opens the page in your browser if it handles `.html` files.
- Drop a file larger than 20 MiB or an unsupported binary into the composer. The chat gets a local file reference. Hold Alt (Option on Mac) while dropping a small file to attach it the same way.
- Click an image in the main chat to use the right panel. In a subagent tab, hover for a thumbnail, click for QuickLook, and press Esc to return to the same spot. Scroll to zoom and drag with the left mouse button to pan.
- Check the badge on the subagent card and tab. It uses recorded generation metadata. `≠` marks a different model family from the parent, and `↻` marks a model switch in the available steps. While the model is unknown, the current UI displays “Модель не указана” (model not reported).

See the [build guide](docs/build.md) to modify the patch or rebuild the installers. Checksums are included in [release r13](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/r13).
