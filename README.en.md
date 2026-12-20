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
| Windows | [Download ZIP](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r8/AntiGravity-SKVOZA-UI-r8-Windows.zip) | [Windows in English](docs/windows.en.md) |
| macOS | [Download ZIP](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r8/AntiGravity-SKVOZA-UI-r8-macOS.zip) | [macOS in English](docs/macos.en.md) |
| Linux | [Download TAR.GZ](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/download/r8/AntiGravity-SKVOZA-UI-r8-Linux.tar.gz) | [Linux in English](docs/linux.en.md) |

Each archive includes an installer, an uninstaller and both language guides. The patch is for **Antigravity Desktop**. The separate Antigravity IDE is unsupported.

**AutoPatch for Windows.** Extract the ZIP and open `AutoPatch.exe`. Once enabled, it checks Antigravity every 10 minutes and applies the patch to a compatible update after you quit the app. It checks GitHub daily for a newer patch and notifies you. No resident process is required. [Enable or disable AutoPatch](docs/windows.en.md#autopatch).

**Manual installation after an Antigravity update.** Quit the app and run the same `Install` again. Starting with r7, the installer checks the code the patch depends on. A version bump or repackaging is fine if that code is compatible. If a required section has changed, the installer reports the problem before replacing the app. Run `Check` to test compatibility without installing.

Each version gets its own backup. `Uninstall` restores the original for the current version. This release supports the 2.40.0 and 2.42.0 interfaces. If r6 or r7 is already working, you can keep it. For 2.39.0, use [r5](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/v2.39.0-r5).

**macOS** requires a valid Apple Development or Developer ID Application certificate with its private key in Keychain. Installation and rollback for r8 were tested on Windows x64. Linux, macOS and Windows ARM64 packages were built without runtime testing for this release.

## Try it

- Right-click a local file in a message. Open it in the default app, reveal it in the file manager, or copy its path. Copying a relative path is available when the chat has a known workspace.
- Drop a file larger than 20 MiB or an unsupported binary into the composer. The chat gets a local file reference. Hold Alt (Option on Mac) while dropping a small file to attach it the same way.
- Click an image in the main chat to use the right panel. In a subagent tab, hover for a thumbnail, click for QuickLook, and press Esc to return to the same spot. Scroll to zoom and drag with the left mouse button to pan.
- Check the badge on the subagent card and tab. It uses recorded generation metadata. `≠` marks a different model family from the parent, and `↻` marks a model switch in the available steps. While the model is unknown, the current UI displays “Модель не указана” (model not reported).

See the [build guide](docs/build.md) to modify the patch or rebuild the installers. Checksums are included in [release r8](https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/r8).
