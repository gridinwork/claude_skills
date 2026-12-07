# Открытые схемы Eagle как первоисточник пин-карты; SimpleFOC на STM32duino 3.x

Записано 24.11.2026 (проект 175, плата GIMBAL — клон STorM32 BGC v1.3x).

## 1. Пин-карту клонируемой платы снимать со схемы, а не с wiki

Wiki/форумы дают только названия разъёмов. Если у проекта есть Eagle-схема (`.sch` версии 6+ — это XML), нетлист «вывод МК → цепь» снимается скриптом за секунды: пройти `sheet/net/segment/pinref`, сопоставить `gate/pin` с `pad` через `deviceset/device/connect` библиотеки внутри файла. Готовый скрипт — `175 -DIY quad\08 - GIMBAL\reference_STorM32_v130\eagle_pins.py` (`py -3.12 -I -X utf8 eagle_pins.py "<file>.sch" IC1 JP7 …`). Результат сверять хотя бы с одним независимым источником (код, форум, фото платы).

STorM32: железо всех версий открыто (TAPR OHL) в github.com/olliw42/storm32bgc (`old/storm32-bgc/…v130…`), прошивка o323BGC — бесплатные бинарники без исходников (не модифицировать, указывать автора), v2.74 (2025) ещё поддерживает v1.3x на STM32F103RC.

## 2. SimpleFOC 2.4.0 + ядро STMicroelectronics:stm32 3.1.0 — не собирается без патча

Ошибка: `stm32_mcu.cpp: cannot convert 'TIM_HandleTypeDef*' to 'TIM_TypeDef*'` — в ядре 3.x `enableTimerClock()` принимает `TIM_TypeDef*`. Патч в `src/drivers/hardware_specific/stm32/stm32_mcu.cpp`:

```cpp
#if !defined(__MBED__) && defined(STM32_CORE_VERSION) && (STM32_CORE_VERSION >= 0x03000000)
  enableTimerClock(handle->Instance);
#else
  enableTimerClock(handle);
#endif
```

Скрипт — `175 -DIY quad\08 - GIMBAL\firmware_GEC-BGC\patch_simplefoc.py`. После `lib upgrade` накладывать заново. Проверка: 3 × `BLDCDriver3PWM` + `MPU6050_light` на Generic F103RCTx с USB CDC — 76.8 КБ.

## 3. Драйверы гимбал-моторов на LCSC (24.11.2026)

DRV8313PWPR (классика STorM32/SimpleFOC) — 0 шт. на LCSC. В наличии: DRV8311HRRWR (3–20 В, 5 А пик, 3x PWM: INLx=1 → OUTx повторяет INHx; MODE=AVDD; nSLEEP с внутренним пулдауном → подтяжка обязательна), L6234PD013TR (7–52 В, старый), DRV8316RRGFR (40 В, SPI). Выбор по напряжению батареи: до 4S — DRV8311, 6S — DRV8316/L6234.

## 4. `python` в Git Bash на ПК Олега — заглушка Microsoft Store

`python …` печатает «Python» и ничего не делает. Всегда `py -3.12 -I -X utf8 …` (`-X utf8` обязателен для вывода кириллицы/символов из PDF, иначе cp1251 UnicodeEncodeError).
