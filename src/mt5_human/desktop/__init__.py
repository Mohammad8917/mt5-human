"""Desktop package: MT5 process, window, and screen capture exports."""

from .mt5_launcher import MT5Launcher
from .screen_capture import ScreenCapture
from .window_focus import WindowFocus
from .window_manager import WindowInfo, WindowManager

__version__ = "1.00"
__all__ = ["MT5Launcher", "ScreenCapture", "WindowFocus", "WindowInfo", "WindowManager"]
