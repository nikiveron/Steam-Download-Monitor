import SteamLogParser

def main():
    try:
        SteamLogParser.monitor_downloads()
    except KeyboardInterrupt:
        print("\nМониторинг остановлен пользователем")
    except Exception as e:
        print(f"Ошибка: {e}")

if __name__ == '__main__':
    main()
