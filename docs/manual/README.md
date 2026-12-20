# Мануалы ZVER L8

| Ревизия | Клиентский: корпус, распиновка, подключение | Для себя: по плате |
|---|---|---|
| v3 — 8 каналов, Superseal 34 | [ZVER_L8_datasheet.pdf](../../PCB/v3/docs/datasheet/ZVER_L8_datasheet.pdf) | [board-v3.md](board-v3.md) |
| v2 — 6 каналов, XT60 + JST VH | [ZVER_L8_v2_datasheet.pdf](../../PCB/v2/docs/datasheet/ZVER_L8_v2_datasheet.pdf) | [board-v2.md](board-v2.md) |

Клиентские PDF собираются скриптами рядом с ними, руками не правятся:

```sh
enclosure/.venv/bin/python PCB/v3/docs/datasheet/gen_datasheet.py
enclosure/.venv/bin/python PCB/v2/docs/datasheet/gen_datasheet.py
```

Мануал v2 берёт оформление из генератора v3, контакты — из `PCB/v2/gen/model.py`,
размеры корпуса — из `enclosure/enclosure.py`.
