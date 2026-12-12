"""Desktop package: window and screen capture exports."""

from .screen_capture import ScreenCapture
from .window_manager import WindowInfo, WindowManager

__version__ = "1.00"
__all__ = ["ScreenCapture", "WindowInfo", "WindowManager"]
