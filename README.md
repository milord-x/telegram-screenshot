# Telegram Screenshot для Windows

Python-скрипт отправляет снимок основного экрана в настроенные группы Telegram по сочетанию Ctrl+Alt+Shift+I. Токен и идентификаторы групп хранятся в локальных настройках и не входят в репозиторий.

Требуется Python и библиотека Pillow. Скрипт поддерживает команды `setup`, `add ID`, `groups` и `listen`. Для автозапуска можно создать ярлык на `pythonw.exe windows.py listen` в папке `shell:startup`. Скрипт запускается после входа в Windows.
