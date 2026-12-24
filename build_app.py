from __future__ import annotations

import os
import platform
import struct
import subprocess
import sys
from pathlib import Path
# Исправление кодировки консоли Windows и GitHub Actions
os.environ["PYTHONIOENCODING"] = "utf-8"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
APP = ROOT / "rolling_mill_app_optimized.py"
CATALOG = ROOT / "CCCCCTM_catalogs.json"
DIST = ROOT / "dist"
BUILD = ROOT / "build"


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def platform_target() -> tuple[str, str, Path]:
    bits = struct.calcsize("P") * 8
    system = platform.system().lower()
    if system == "windows":
        arch = "x86" if bits == 32 else "x64"
        return f"windows-{arch}", f"RollingMillApp-windows-{arch}", DIST / f"RollingMillApp-windows-{arch}.exe"
    if system == "linux" and bits == 64 and platform.machine().lower() in {"x86_64", "amd64"}:
        return "linux-x86_64", "RollingMillApp-linux-x86_64", DIST / "RollingMillApp-linux-x86_64"
    raise SystemExit(
        f"Неподдерживаемая среда сборки: {platform.system()} {platform.machine()} {bits}-bit. "
        "Поддерживаются Windows x86/x64 и Linux x86_64. Собирать нужно на целевой ОС/архитектуре."
    )


def main() -> None:
    if not APP.is_file() or not CATALOG.is_file():
        raise SystemExit("В одной папке должны находиться rolling_mill_app_optimized.py и CCCCCTM_catalogs.json.")

    target, executable_name, expected_output = platform_target()
    bits = struct.calcsize("P") * 8
    expected_bits = os.environ.get("ROLLINGMILL_EXPECT_BITS")
    if expected_bits and bits != int(expected_bits):
        raise SystemExit(f"Нужен Python {expected_bits}-bit, сейчас запущен {bits}-bit.")

    try:
        import tkinter  # noqa: F401
    except Exception as exc:
        raise SystemExit("Для сборки GUI нужен Python с установленным Tkinter.") from exc

    print(f"Целевая сборка: {target}; Python: {sys.version.split()[0]} ({bits}-bit)")
    print("Шаг 1/3: контрольные тесты исходной программы")
    run([sys.executable, str(APP), "--self-test"])

    try:
        import PyInstaller  # noqa: F401
    except ImportError as exc:
        raise SystemExit("PyInstaller не установлен. Выполните: python -m pip install -r requirements-build.txt") from exc

    DIST.mkdir(exist_ok=True)
    BUILD.mkdir(exist_ok=True)
    for path in (DIST / executable_name, expected_output):
        if path.is_file():
            path.unlink()

    print("Шаг 2/3: сборка автономного приложения")
    add_data = f"{CATALOG}{os.pathsep}."
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", executable_name,
        "--distpath", str(DIST),
        "--workpath", str(BUILD),
        "--specpath", str(BUILD),
        "--add-data", add_data,
        str(APP),
    ]
    run(command)

    if not expected_output.is_file():
        raise SystemExit(f"PyInstaller не создал ожидаемый файл: {expected_output}")

    print("Шаг 3/3: проверка готового бинарного файла")
    run([str(expected_output), "--self-test"])
    print(f"ГОТОВО: {expected_output}")


if __name__ == "__main__":
    main()
