# Build / Сборка

## English

**Build the release archives.** From the repository root, run `python installer/package_release.py` with Python 3.11+ and Go 1.22+ on PATH. The script cross-compiles the six installers using the embedded patch plan, includes the matching Russian and English guides, and writes the archives and `SHA256SUMS.txt` to `dist/`. The standalone Windows x64 executables are also written there.

**Change the patch itself.** Run `python installer/make_plan.py` from the repository root after changing the patch. This rebuilds `installer/plan.json.gz` from the source rules and JavaScript modules. The installer locates the embedded ZIP inside the installed language server, checks the required bindings and edit locations, and preserves unrelated changes. No platform binaries are needed to compile the plan.

**Build a separate Windows copy.** With stock Antigravity installed, `python build.py` creates `Desktop-r7/`. This copy runs against the ordinary user profile. Quit any other Antigravity instance first. For a build with local UI contributions, pass `--output Desktop-with-plugin --plugin example.plugin.json`. The output directory must be new.

## Русский

**Сборка архивов.** Из корня репозитория запустите `python installer/package_release.py`. Требуются Python 3.11+ и Go 1.22+ в PATH. Скрипт собирает шесть установщиков по встроенному плану патча, добавляет инструкции на двух языках и записывает архивы, отдельные EXE для Windows x64 и `SHA256SUMS.txt` в папку `dist/`.

**Изменение патча.** После правок выполните `python installer/make_plan.py` из корня репозитория. Команда соберёт `installer/plan.json.gz` из правил замены и модулей JavaScript. Установщик сам находит встроенный ZIP в языковом сервере, проверяет нужные функции и места правок, сохраняя посторонние изменения. Для сборки правил не нужно скачивать клиент под каждую платформу.

**Отдельная копия Windows.** При установленном штатном Antigravity команда `python build.py` создаёт папку `Desktop-r7/`. Копия использует обычный профиль. Перед её запуском завершите остальные экземпляры Antigravity. Для сборки со своим манифестом добавьте `--output Desktop-with-plugin --plugin example.plugin.json`. Выходная папка должна быть новой.

## Tests / Проверки

```sh
python -m unittest discover -s tests -v
node --test tests/native.test.cjs
cd installer
go test ./...
```

The Python browser tests require Playwright and a Chromium browser. On Windows, `python tests/desktop_smoke.py Desktop-r7` also uses psutil and FFmpeg to test a built copy in a temporary profile.

Для браузерных тестов Python нужны Playwright и браузер на Chromium. На Windows команда `python tests/desktop_smoke.py Desktop-r7` дополнительно использует psutil и FFmpeg для проверки отдельной сборки во временном профиле.

## UI contributions / Расширения интерфейса

| Contribution point | Actions / Действия |
|---|---|
| `contextMenus` | `open`, `reveal`, `copyPath`, `copyRelative`, `quickLook`, plugin command |
| `dropHandlers` | `reference`, `inline` |
| `hoverProviders` | `image`, `metadata` |
| `previewProviders` | `image`, `video`, `audio`, `metadata` |
| `subagentBadges` | Model match + title / Модель и подпись |

Each entry has an `id`, a `title`, and a case-insensitive `match` pattern. An asterisk matches any number of characters. Для примеров правил и команд используйте [example.plugin.json](../example.plugin.json).
