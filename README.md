# Claude Skills

Навыки Claude по 3D-моделированию, Blender, сборкам, анимации, 3D-печати, слайсерам и печатным платам (GEC Engineering / TehnoLab).

| Навык | О чём |
|---|---|
| [3d-modeling](skills/3d-modeling/) | 3D modeling for printing — create printable STL models of real parts from a name/part number, photos with measurements, existing models found online, or messy 3D scans (merge scan pieces, denoise, close holes, smooth, re |
| [3d-printers-studio](skills/3d-printers-studio/) | Принтеры студии 3D-печати TechnoLab (Олег Гридин, ПМР) и как на них печатать - Bambu Lab A1, A1 mini, A2L (AMS на 4 цвета), Anycubic Kobra 3 / Kobra 3 Combo (ACE на 4 цвета), Kobra 2 Max |
| [blender-assembly](skills/blender-assembly/) | Сборка 3D-моделей в Blender на компьютере пользователя |
| [clear-parts-100](skills/clear-parts-100/) | Прозрачные детали 3D-печати (фары, фонари, стёкла, линзы, маячок, всё из прозрачного PETG или PLA) всегда печатаются со 100 % заполнения |
| [display-animation](skills/display-animation/) | Анимация и графика на маленьких дисплеях, подключённых к микроконтроллеру (ESP32-S3/STM32 + SPI TFT 2,4–3,5" — ILI9341, ST7789, ST7796, ILI9488; 240x320, 320x480 и др.) - расчёт бюджета кадра (байт/точку x частота SPI),  |
| [easy-eda](skills/easy-eda/) | EasyEDA Pro (JLCEDA Pro) — работа со схемами и печатными платами через живой API-мост |
| [electronics](skills/electronics/) | Единый навык Олега Гридина (GEC Engineering) по разработке электроники от ТЗ до заказа - составление ТЗ на схему и на прошивку и сверка схемы с обоими, выбор компонентов по требованиям, проверка остатка LCSC/JLCPCB на ск |
| [gec-3d-master](skills/gec-3d-master/) | Единый большой навык Олега Гридина (GEC Engineering / TechnoLab) по всему 3D - генерация деталей кодом (CadQuery), сборки в Blender (суставы, ползунки, анимации, разрезы, видео), правка моделей по замечаниям и фото реаль |
| [gec-assembly](skills/gec-assembly/) | Навык сборки в Blender (аналог SolidWorks для сборки и инженерных проверок) для Олега Гридина - сопряжения (зазор, параллельность, соосность по осям отверстий и валов из сетки, угол) с подсчётом степеней свободы; фиксаци |
| [gec-learn-corrections](skills/gec-learn-corrections/) | Превращает замечания Олега Гридина (исправления моделей, сборок, анимаций PAROL6) в строгие правила с причиной и кладёт их в gec-3d-master |
| [pcb-design-rules](skills/pcb-design-rules/) | Правила проектирования печатных плат GEC/TechnoLab — ограничения завода JLCPCB/GLC-PCB (трассы, зазоры, via, маска, SMT), разводка ESP32/STM32/AVR/антенн/кварцев/USB, DC-DC и питание, ширина трасс по току, зазоры 230 В,  |
| [pcb-layout-guide](skills/pcb-layout-guide/) | Проектирование печатных плат GEC/TechnoLab от выбора числа слоёв до готовой разводки — когда плате хватает 2 слоёв, а когда обязательны 4 (по контроллеру ESP32/ESP32-S3/C3/C6/ESP8266/STM32/AVR/RP2040/nRF52, по узлам — ус |
| [print-tolerances](skills/print-tolerances/) | Допуски 3D-печати TehnoLab: одна таблица значений для сайта, слайсера (расчёт модели клиента) и 3D-моделирования (генераторы шестерён и болтов, подгонка модели) |
| [slicer-and-model-search](skills/slicer-and-model-search/) | Bambu Studio: проверка 3MF из командной строки, поддержки и качество печати, поиск готовых 3D-моделей в интернете. |
| [text-relief-04](skills/text-relief-04/) | Правила для рельефного текста и логотипов под сопло 0,4 мм (двухцветные таблички, надписи белым на чёрном, шильдики, значки) |
| [business-cards](skills/business-cards/) | Визитки и тонкие таблички с мелким текстом: минимальные линии и зазоры. |
| [constructor-3d](skills/constructor-3d/) | Порядок разработки печатного конструктора: вопросы, электроника, блоки, детали, столы, инструкция; шаблон проекта. |
| [robot-kit-release](skills/robot-kit-release/) | Выпуск версии робота-конструктора: крепёж, цветные 3MF, фото, видео, инструкции, пакет сайта, заморозка версии. |
| [studio-print-workflow](skills/studio-print-workflow/) | Как студия запускает печать: «да» и пустой стол, поддержки всегда, многоцветные детали на Bambu с AMS Lite, отправка по физическим слотам при неверных метках, нарезка проектов окна OrcaSlicer из командной строки, разбиение стола |
| [3d-print](skills/3d-print/) | Печать заказов с сайта на Bambu A1 с AMS Lite: цепочка сайт → агент → программа печати → Bambu Studio, двухцветный order.3mf, поиск готовых моделей |
| [3d-skills](skills/3d-skills/) | Главный указатель по 3D: задача → навык → программа, сквозной конвейер, формулы себестоимости (без цен) |
| [frames-technolab](skills/frames-technolab/) | Сборка, починка и подготовка к печати многодетальных рамок для номерных знаков в Blender + Python: стыковка основания, накладки, поле для текста, экспорт STL/3MF (пример заказа обезличен) |
| [blender-toolbox](skills/blender-toolbox/) | Blender: библиотека компонентов (Toolbox) - крепёж, подшипники, моторы, шкивы, ремни с размерами и STL; правится из разных источников. |

## Как подключить
Скопировать нужную папку из `skills/` в `~/.claude/skills/` (Windows: `%USERPROFILE%\.claude\skills\`).
Пути в скриптах привязаны к исходному проекту: перед запуском замените их на свои.

## Правило публикации
Новый навык сначала проверяется (работает, нет паролей, ключей, адресов, данных клиентов и цен), потом добавляется сюда.
