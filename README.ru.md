<div align="center">

<a href="https://github.com/oviron/yandex-station-mcp"><img src="https://raw.githubusercontent.com/oviron/oviron/main/brand/banner-yandex-station-mcp.jpg" alt="Yandex Station MCP: агент говорит через ваши колонки с Алисой" width="100%"></a>

[English](README.md) · **Русский**

<p>
<a href="https://github.com/oviron/yandex-station-mcp/releases/latest"><img src="https://img.shields.io/github/v/release/oviron/yandex-station-mcp?style=flat-square&labelColor=162B3D&color=A78BFA" alt="Последний релиз"></a>
<a href="https://github.com/oviron/yandex-station-mcp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/oviron/yandex-station-mcp/ci.yml?branch=main&label=CI&style=flat-square&labelColor=162B3D" alt="CI"></a>
<img src="https://img.shields.io/badge/python-3.11--3.14-2B6CB0?style=flat-square&labelColor=162B3D" alt="Python 3.11-3.14">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2B6CB0?style=flat-square&labelColor=162B3D" alt="Лицензия MIT"></a>
</p>

</div>

# yandex-station-mcp

MCP-сервер, через который ИИ-агент пользуется вашими Яндекс Станциями: произносит текст вслух, отправляет Алисе команду,
как будто её сказали голосом, меняет громкость. Он работает через облако Яндекса, поэтому доступен откуда угодно, а не
только из домашней сети.

Официальный API Умного дома Яндекса этого не умеет. Сервер использует API веб-приложения `yandex.ru/iot` — так же, как
[AlexxIT/YandexStation](https://github.com/AlexxIT/YandexStation) для Home Assistant. Вход — по QR-коду, пароль сервер
не видит.

**Статус:** бета. Python 3.11–3.14, MCP SDK 1.x и 2.x; в CI проверяется на Linux и macOS, на Windows не проверялся.
Неофициальный проект: с Яндексом не связан, а API не документирован и может измениться.

## Пример

> Скажи на кухне, что ужин готов, и поставь там громкость 3.

Агент вызывает (пример, названия вымышлены):

```text
say(speaker="Кухня", text="Ужин готов")
  -> {"speaker": "Станция Мини", "household": "Дом", "done": "said"}
set_volume(speaker="Кухня", level=3)
  -> {"speaker": "Станция Мини", "household": "Дом", "done": "volume 3"}
```

## Что сервер читает и что меняет

- **Читает:** колонки аккаунта — id, название, дом, комнату, модель и состояние «в сети».
- **Управляет колонкой:** произносит текст, отправляет команды Алисе, меняет громкость. Это слышат люди в комнате.
- **Оставляет в аккаунте:** по одному служебному сценарию на колонку с названием `MCP <первые 8 символов id>`. Он
  появляется при первом действии и дальше используется повторно.
- **`command` даёт широкие возможности:** он выполняет всё, что Алиса умеет по голосовой команде на этой колонке,
  включая управление другими устройствами умного дома.

Ответы инструментов получают ваш MCP-клиент и языковая модель, с которой он работает. Инструменты, которые что-то
меняют, помечены особо, чтобы клиент мог спрашивать вас перед каждым вызовом.

## Установка

Нужны [uv](https://docs.astral.sh/uv/getting-started/installation/) и Git. Если подходящего Python нет, uv скачает его
сам.

```bash
uv tool install git+https://github.com/oviron/yandex-station-mcp
```

Если после этого терминал не находит команду, выполните `uv tool update-shell` и откройте новое окно.

Чтобы остаться на одной версии, добавьте в конец адреса её тег: `@v0.1.2`. В
[релизах](https://github.com/oviron/yandex-station-mcp/releases) лежат также wheel, `SHA256SUMS` и подтверждение сборки,
которое можно проверить через GitHub CLI:

```bash
gh release download v0.1.2 --repo oviron/yandex-station-mcp --pattern '*.whl'
gh attestation verify yandex_station_mcp-0.1.2-py3-none-any.whl --repo oviron/yandex-station-mcp
```

## Вход

```bash
yandex-station-mcp login
yandex-station-mcp status
```

`login` печатает QR-код и ссылку. Отсканируйте код камерой телефона или приложением Яндекса либо откройте ссылку и
подтвердите вход. `--png qr.png` сохранит код картинкой, `--timeout` задаёт время ожидания в секундах (по умолчанию
600). `status` показывает, какой аккаунт сохранён.

Данные аккаунта с токеном хранятся в `~/.config/yandex-station-mcp/account.json`, см.
[Безопасность](#безопасность-и-отзыв-доступа).

## Подключение клиента

MCP-клиент — это программа, в которой работает агент. Она сама запускает сервер и общается с ним через stdio.

**Claude Code**

```bash
claude mcp add --scope user yandex-station -- yandex-station-mcp
```

**Codex**

```bash
codex mcp add yandex-station -- yandex-station-mcp
```

или в `~/.codex/config.toml`:

```toml
[mcp_servers.yandex-station]
command = "yandex-station-mcp"
```

**Claude Desktop**

Откройте **Settings > Developer > Edit Config**, добавьте сервер в `claude_desktop_config.json`, затем полностью
закройте и снова откройте приложение. Настольные приложения часто не видят `PATH` терминала, поэтому укажите полный
путь: его выведет `which yandex-station-mcp`.

```json
{
  "mcpServers": {
    "yandex-station": {
      "command": "/full/path/to/yandex-station-mcp"
    }
  }
}
```

**Cursor**

В `~/.cursor/mcp.json` или, для одного проекта, в `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "yandex-station": {
      "type": "stdio",
      "command": "/full/path/to/yandex-station-mcp"
    }
  }
}
```

## Инструменты

| Инструмент      | Доступ        | Что делает                                                          |
| --------------- | ------------- | ------------------------------------------------------------------- |
| `list_speakers` | чтение        | Колонки: id, название, дом, комната, платформа, в сети ли           |
| `say`           | **изменение** | Произнести текст вслух, до 1000 символов                            |
| `command`       | **изменение** | Отправить Алисе текстовую команду: «включи радио», «стоп», «громче» |
| `set_volume`    | **изменение** | Установить громкость от 0 до 10                                     |

`speaker` — это id, название, комната или часть названия, которая подходит только одной колонке.

## Настройка

Обязательных настроек нет. Переменные окружения:

| Переменная              | По умолчанию                                | Назначение                   |
| ----------------------- | ------------------------------------------- | ---------------------------- |
| `YANDEX_STATION_CONFIG` | `~/.config/yandex-station-mcp/account.json` | Где хранятся данные аккаунта |

Чтобы подключить второй аккаунт, войдите с `YANDEX_STATION_CONFIG`, указывающей на другой файл, и добавьте сервер в
клиент ещё раз — под другим именем и с той же переменной:

```bash
YANDEX_STATION_CONFIG=~/.config/yandex-station-mcp/second.json yandex-station-mcp login
claude mcp add --scope user yandex-station-2 -e YANDEX_STATION_CONFIG="$HOME/.config/yandex-station-mcp/second.json" -- yandex-station-mcp
```

## Как это работает

1. `login` обменивает подтверждённый QR-код на x-token — такой токен используют мобильные приложения Яндекса — и
   сохраняет его.
2. При первом обращении сервер получает из x-token веб-куки и держит их только в памяти.
3. Для каждой колонки есть один сценарий со скрытым голосовым триггером. Действие переписывает его единственный шаг
   (произнести текст или выполнить команду) и запускает сценарий.
4. `set_volume` — это текстовая команда «громкость N».

Сервер обращается к `passport.yandex.ru`, `mobileproxy.passport.yandex.net`, `iot.quasar.yandex.ru` и `yandex.ru`.

## Ограничения

- Ответ Алисы не возвращается: инструмент сообщает, что действие запущено, а не что она сказала.
- Колонки, которыми с вами поделились, не показываются, как и устройства без облачных сценариев: приставки Яндекс Модуль
  и телевизоры.
- Команды пишутся по-русски, так же, как вы говорите их Алисе.
- У действий одной колонки общий сценарий, поэтому сервер выполняет их по очереди. Два клиента, каждый со своим
  сервером, друг друга не ждут, и одно действие может подменить другое.

## Безопасность и отзыв доступа

x-token открывает **весь ваш аккаунт Яндекса**, а не только колонки. Он лежит открытым текстом в
`~/.config/yandex-station-mcp/account.json`, читать файл может только ваш пользователь (права `0600`). Не передавайте
этот файл и не добавляйте его в git. Если каталога нет, сервер создаёт его с правами `0700`; права существующего
каталога он не меняет.

Чтобы закрыть доступ, откройте [Яндекс ID, «Безопасность»](https://id.yandex.ru/security), раздел **Устройства**, и
нажмите **Выйти везде**. Выход произойдёт и на ваших собственных устройствах. Виден ли там сервер отдельным устройством,
не проверялось.

Как сообщить об уязвимости — в [политике безопасности](https://github.com/oviron/.github/blob/main/SECURITY.md).

## Обновление и удаление

```bash
uv tool upgrade yandex-station-mcp
```

После обновления перезапустите клиент. Что изменилось — в [CHANGELOG](CHANGELOG.md) (на английском).

Чтобы удалить всё вместе с данными аккаунта:

```bash
claude mcp remove --scope user yandex-station   # или: codex mcp remove yandex-station
uv tool uninstall yandex-station-mcp
rm -r ~/.config/yandex-station-mcp
```

Затем удалите сценарии `MCP ...` в приложении умного дома Яндекса.

Удаление сервера не отзывает доступ к аккаунту; как это сделать — [выше](#безопасность-и-отзыв-доступа).

## Если что-то не работает

| Сообщение                             | Что делать                                                                                                                                 |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `not logged in`                       | Выполните `yandex-station-mcp login`.                                                                                                      |
| `the Yandex login has expired`        | x-token больше не действует. Выполните `yandex-station-mcp login` и перезапустите MCP-сервер или клиент.                                   |
| `speaker ... is ambiguous or unknown` | В сообщении перечислены известные колонки. Если названия совпадают, укажите id.                                                            |
| `... is offline`                      | Яндекс считает колонку отключённой. Проверьте питание и Wi-Fi.                                                                             |
| `QR login timed out`                  | Запустите `login` ещё раз; если не хватает времени, увеличьте `--timeout`.                                                                 |
| `request to Yandex failed: ...`       | Нет связи с Яндексом или ответ не пришёл вовремя. Проверьте сеть. Колонка могла выполнить команду: убедитесь в этом, прежде чем повторять. |

Если клиент вообще не может запустить сервер, укажите полный путь к команде, как в примере для Claude Desktop.

## Разработка

```bash
git clone https://github.com/oviron/yandex-station-mcp
cd yandex-station-mcp
uv run pytest                            # без сети и аккаунта
uv run --with 'mcp<2' python -m pytest   # то же с MCP SDK 1.x
uv run ruff check . && uv run ruff format --check .
uv build
```

При отправке тега `v*` GitHub Actions собирает пакет и публикует релиз.
[Как участвовать](https://github.com/oviron/.github/blob/main/CONTRIBUTING.md).

## Связанные проекты

- [xiaomi-cloud-mcp](https://github.com/oviron/xiaomi-cloud-mcp): устройства Xiaomi Mi Home, например Yeelight и Mijia.
- [tuya-sharing-mcp](https://github.com/oviron/tuya-sharing-mcp): устройства Tuya из Smart Life и Tuya Smart.
- [yandex-iot-mcp](https://github.com/oviron/yandex-iot-mcp): устройства, группы и сценарии Умного дома Яндекса через
  официальный API.
- [dreame-cli](https://github.com/oviron/dreame-cli): CLI и MCP-сервер для роботов-пылесосов Dreame.

## Лицензия и благодарности

[MIT](LICENSE). Вход и работа со сценариями сделаны по образцу
[AlexxIT/YandexStation](https://github.com/AlexxIT/YandexStation) (MIT).
