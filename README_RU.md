# Rolling Mill App — сборки для Windows и Linux

## Важное про совместимость

Одного универсального `.exe` для Windows и Linux не существует: это разные форматы исполняемых файлов. В комплекте настроена сборка трёх отдельных файлов:

- `RollingMillApp-windows-x86.exe` — Windows 32-bit; также запускается на Windows 64-bit (через WoW64).
- `RollingMillApp-windows-x64.exe` — Windows 64-bit.
- `RollingMillApp-linux-x86_64` — Linux 64-bit для процессоров Intel/AMD x86_64.

Это автономные сборки: `CCCCCTM_catalogs.json` включается внутрь исполняемого файла. Устанавливать Python на целевой компьютер не требуется.

## Самый простой способ получить все три файла

В папке `.github/workflows` находится готовый сценарий GitHub Actions (`main.yml`). Он устанавливает PyInstaller напрямую и не требует отдельного `requirements-build.txt`. Сценарий ищет файлы проекта как в корне репозитория, так и в подпапке `RollingMillApp_CrossPlatform`.

1. Создайте пустой репозиторий на GitHub.
2. Загрузите **всё содержимое** папки `RollingMillApp_CrossPlatform`, включая `rolling_mill_app_optimized.py`, `CCCCCTM_catalogs.json`, `build_app.py` и скрытую папку `.github`. Не загружайте только файл workflow.
3. Откройте вкладку **Actions**.
4. Выберите **Build Rolling Mill App for all platforms** и нажмите **Run workflow**.
5. После завершения скачайте артефакт **RollingMillApp-AllPlatforms**. Внутри ZIP будут все три файла и контрольная SHA-256 сумма.

Сценарий собирает каждую версию на соответствующей ОС/архитектуре, запускает `--self-test` и проверяет готовый бинарный файл.

## Локальная сборка

Требуется интернет на время установки PyInstaller.

### Windows 32-bit

Установите 32-разрядный Python 3.12 с python.org, затем запустите `build_windows_x86.bat`.
Результат: `dist/RollingMillApp-windows-x86.exe`.

### Windows 64-bit

Установите 64-разрядный Python 3.12, затем запустите `build_windows_x64.bat`.
Результат: `dist/RollingMillApp-windows-x64.exe`.

### Linux 64-bit

Нужен 64-разрядный Python 3 с Tkinter. В Ubuntu/Debian Tkinter можно установить командой `sudo apt install python3-tk`. Затем выполните:

```bash
./build_linux_x64.sh
```

Результат: `dist/RollingMillApp-linux-x86_64`.

## Проверка без сборки

```bash
python rolling_mill_app_optimized.py --self-test
```

## Ограничения

- Linux-сборка в этом проекте предназначена для x86_64, не для ARM и не для 32-bit Linux.
- Windows x86-сборка подходит для 32-bit Windows и обычно запускается на 64-bit Windows. Windows x64-сборка предназначена для 64-bit Windows.
- Для более старых версий ОС совместимость зависит от системных библиотек ОС.
