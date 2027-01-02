# WhoOptimize 2.0

Бесплатная утилита для оптимизации, очистки и диагностики Windows 10/11 с открытым исходным кодом.

- **Сайт:** https://driverrrrrr.github.io/WhoOptimizeSite/
- **Telegram разработчика:** https://t.me/wh0amit
- **Релизы:** https://github.com/driverrrrrr/WhoOptimize/releases/latest

## Возможности
- Умная диагностика ПК (оценка 0–100) и исправление в 1 клик с авто-бэкапом реестра
- Отчёт «До / После» с предпросмотром прямо в приложении и сохранением PNG
- 72 твика Windows в 14 категориях (с откатом и экспортом `.REG` / `.PS1` / `.JSON`)
- 40 DNS-серверов с параллельным UDP/TCP бенчмарком и автоподбором лучшего
- Установка 15 популярных программ через `winget` (включая Process Lasso)
- **Удаление программ** с мгновенным поиском (как Everything) и открытием папки
- Менеджер автозагрузки с чтением реального статуса `StartupApproved`
- Вкладка «Безопасность» (Microsoft Defender, `hosts`, проверка файлов по SHA-256 через VirusTotal)

## Сборка из исходников
1. Установите Python 3.10+ (с галочкой `Add python.exe to PATH`).
2. (Опционально) Установите [Inno Setup 6](https://jrsoftware.org/isinfo.php) для сборки `WhoOptimize_Setup.exe`.
3. Запустите `Build_EXE.bat` — соберётся `dist\WhoOptimize\` и `dist\WhoOptimize_Setup.exe`.
4. Либо запускайте напрямую без сборки через `Run_WhoOptimize.bat`.
