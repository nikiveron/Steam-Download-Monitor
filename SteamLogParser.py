import re
import winreg
import time
from datetime import datetime
from pathlib import Path

PAUSED_KEYWORDS = ('Suspended', 'Stopping', 'canceled')
DOWNLOADING_KEYWORDS = ('Downloading', 'Preallocating', 'Verifying', 'Running Update,Downloading')

def get_steam_path():
    """Поиск пути к папке Steam, с помощью редактора реестра"""
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
        steam_path = winreg.QueryValueEx(key, "SteamPath")[0]
        winreg.CloseKey(key)
        return steam_path
    except:
        return "C:\\Program Files (x86)\\Steam"

def monitor_downloads(duration_minutes=5, interval_seconds=60):
    """Метод запуска анализа логов в течении заданного времени"""
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)

    steam_path = get_steam_path()
    log_file = Path(steam_path) / "logs" / "content_log.txt"

    print(f"Мониторинг загрузок Steam... (папка: {steam_path})")
    print("=" * 60)

    for minutes in range(duration_minutes):
        if not log_file.exists():
            print(f"Файл логов не найден: {log_file}")
            return

        analyze_logs(log_file, steam_path)
        if minutes < duration_minutes - 1:
            time.sleep(interval_seconds)

    print("Мониторинг успешно завершен!")

def analyze_logs(log_file, steam_path):
    """Метод получающий текст из файла логов и анализирующий его"""
    try:
        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

            downloading_games = set()
            paused_games = set()
            finished_games = set()
            current_speed = "0 Mbps"

            # Ищем скорость в последних строках
            for line in reversed(lines[-50:]):
                if 'Current download rate:' in line:
                    match = re.search(r'Current download rate: ([\d.]+) Mbps', line)
                    if match:
                        current_speed = f"{match.group(1)} Mbps"
                        break

            for line in lines[-100:]:
                if 'AppID' in line and ': ' in line and is_log_recent(line):
                    appid_match = re.search(r'AppID (\d+)', line)
                    if appid_match:
                        appid = appid_match.group(1)
                        name = get_game_name_from_appid(appid, steam_path)

                        status_part = line.split(': ', 1)[1].strip().rstrip(',')

                        # 1. ПРИОСТАНОВЛЕНЫЕ ИГРЫ
                        if any(keyword in status_part for keyword in PAUSED_KEYWORDS):
                            if name not in paused_games:
                                paused_games.add(name)
                            if name in downloading_games:
                                downloading_games.remove(name)
                            if name in finished_games:
                                finished_games.remove(name)

                        # 2. СКАЧИВАЮЩИЕСЯ ИГРЫ
                        elif any(keyword in status_part for keyword in DOWNLOADING_KEYWORDS):
                            if name not in downloading_games:
                                downloading_games.add(name)
                            if name in paused_games:
                                paused_games.remove(name)
                            if name in finished_games:
                                finished_games.remove(name)

                        # 3. ЗАВЕРШЕННЫЕ ИГРЫ
                        elif 'None' in status_part or 'finished update' in line or 'Fully Installed' in status_part:
                            if name not in finished_games:
                                finished_games.add(name)
                            if name in downloading_games:
                                downloading_games.remove(name)
                            if name in paused_games:
                                paused_games.remove(name)

            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"\n[{timestamp}]")

            if downloading_games or paused_games or finished_games:
                if downloading_games:
                    print(f"Скачивается: {', '.join(downloading_games)}")
                if paused_games:
                    print(f"Скачивание приостановлено: {', '.join(paused_games)}")
                if finished_games:
                    print(f"Установка завершена: {', '.join(finished_games)}")
                if downloading_games:
                    print(f"Текущая скорость: {current_speed}")
            else:
                print("Нет активных загрузок")

            print("-" * 40)

    except Exception as e:
        print(f"Ошибка: {e}")


def is_log_recent(log_line, max_minutes=5):
    """
    Проверяет, что время в логе не старше max_minutes минут
    Возвращает True если разница менее max_minutes минут
    """
    try:
        time_match = re.search(r'\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})]', log_line)
        if not time_match:
            return False

        log_time_str = time_match.group(1)
        log_time = datetime.strptime(log_time_str, '%Y-%m-%d %H:%M:%S')
        current_time = datetime.now()
        time_diff = current_time - log_time
        return time_diff.total_seconds() < max_minutes * 60

    except Exception as e:
        print(f"Ошибка парсинга времени: {e}")
        return False


def get_game_name_from_appid(app_id, steam_path):
    """Получить имя игры по AppID"""
    steamapps_path = Path(steam_path) / "steamapps"
    manifest_file = steamapps_path / f"appmanifest_{app_id}.acf"

    if manifest_file.exists():
        with open(manifest_file, 'r', encoding='utf-8') as f:
            content = f.read()
            name_match = re.search(r'"name"\s+"([^"]+)"', content)
            if name_match:
                return name_match.group(1)

    return f"App_{app_id}"