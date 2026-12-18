import argparse
import multiprocessing
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Photo Sort — отбор фотографий")
    parser.add_argument("folder", nargs="?", type=Path, help="Открыть папку при запуске")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Использовать тестовые оценки и пары")
    mode.add_argument("--core", action="store_true", help="Использовать только модули core")
    args = parser.parse_args()
    from PySide6.QtWidgets import QApplication

    from app.main_window import MainWindow
    from app.theme import apply_theme

    application = QApplication([sys.argv[0]])
    application.setApplicationName("Photo Sort")
    apply_theme(application)
    has_core = (Path(__file__).parent / "core").is_dir()
    window = MainWindow(demo=args.demo or (not args.core and not has_core))
    window.show()
    if args.folder:
        window.open_folder(args.folder.expanduser().absolute())
    return application.exec()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
