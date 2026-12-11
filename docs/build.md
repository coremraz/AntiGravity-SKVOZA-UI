# Build / Сборка

## English

**Build the release archives.** From the repository root, run `python installer/package_release.py` with Python 3.11+ and Go 1.22+ on PATH. The script cross-compiles the six installers using the embedded patch plan, includes the matching Russian and English guides, and writes the archives and `SHA256SUMS.txt` to `dist/`. The standalone Windows x64 executables are also written there.

**Change the patch itself.** After modifying the renderer or Electron integration, regenerate `installer/plan.json.gz` before building the archives. Run `python installer/make_plan.py` with six directories from the stock 2.39.0 distributions. The first is the Windows x64 `resources` directory with `app.asar` and `bin/language_server.exe`. Supply the equivalent directories for Windows ARM64, macOS Intel and Apple Silicon, and Linux x64 and ARM64. The generator verifies the original shell and renderer and records the archive offsets for the supplied binaries.

**Build a separate Windows copy.** With stock Antigravity installed, `python build.py` creates `Desktop-2.39.0-r3/`. This copy runs against the ordinary user profile. Quit any other Antigravity instance first. For a build with local UI contributions, pass `--output Desktop-with-plugin --plugin example.plugin.json`. The output directory must be new.

## Русский

**Сборка архивов.** Из корня репозитория запустите `python installer/package_release.py`. Требуются Python 3.11+ и Go 1.22+ в PATH. Скрипт собирает шесть установщиков по встроенному плану патча, добавляет инструкции на двух языках и записывает архивы, отдельные EXE для Windows x64 и `SHA256SUMS.txt` в папку `dist/`.

**Если изменился сам патч.** После правок интерфейса или оболочки сначала обновите `installer/plan.json.gz`. Передайте `python installer/make_plan.py` шесть каталогов из штатных пакетов 2.39.0. Первый — `resources` из Windows x64 с `app.asar` и `bin/language_server.exe`. Остальные — соответствующие каталоги из Windows ARM64, macOS Intel и Apple Silicon, Linux x64 и ARM64. Скрипт сверяет оболочку и интерфейс, затем записывает смещения архива для переданных исполняемых файлов.

**Отдельная копия Windows.** При установленном штатном Antigravity команда `python build.py` создаёт папку `Desktop-2.39.0-r3/`. Копия использует обычный профиль. Перед её запуском завершите остальные экземпляры Antigravity. Для сборки со своим манифестом добавьте `--output Desktop-with-plugin --plugin example.plugin.json`. Выходная папка должна быть новой.

## Tests / Проверки

```sh
python -m unittest discover -s tests -v
node --test tests/native.test.cjs
cd installer
go test ./...
```

The Python browser tests require Playwright and a Chromium browser. On Windows, `python tests/desktop_smoke.py Desktop-2.39.0-r3` also uses psutil and FFmpeg to test a built copy in a temporary profile.

Для браузерных тестов Python нужны Playwright и браузер на Chromium. На Windows команда `python tests/desktop_smoke.py Desktop-2.39.0-r3` дополнительно использует psutil и FFmpeg для проверки отдельной сборки во временном профиле.

## UI contributions / Расширения интерфейса

| Contribution point | Actions / Действия |
|---|---|
| `contextMenus` | `open`, `reveal`, `copyPath`, `copyRelative`, `quickLook`, plugin command |
| `dropHandlers` | `reference`, `inline` |
| `hoverProviders` | `image`, `metadata` |
| `previewProviders` | `image`, `video`, `audio`, `metadata` |
| `subagentBadges` | Model match + title / Модель и подпись |

Each entry has an `id`, a `title`, and a case-insensitive `match` pattern. An asterisk matches any number of characters. Для примеров правил и команд используйте [example.plugin.json](../example.plugin.json).
