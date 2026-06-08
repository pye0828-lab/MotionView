"""
MotionView - Acceleration Sensor Visualization Tool
Current stage: Console-based Hello World
"""
from core.config import APP_NAME, APP_VERSION


def main():
    print("=" * 40)
    print(f"  {APP_NAME} {APP_VERSION}")
    print("=" * 40)
    print()
    print("Hello, World!")
    print()
    input("Press Enter to exit...")


if __name__ == "__main__":
    main()
