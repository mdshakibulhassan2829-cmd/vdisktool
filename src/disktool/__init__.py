"""VDiskTool - portable virtual disk image converter built on qemu-img."""

__version__ = "0.1.0"
APP_NAME = "VDiskTool"
APP_TAGLINE = "Virtual disk image converter"


def app_title() -> str:
    return f"{APP_NAME} {__version__}"
