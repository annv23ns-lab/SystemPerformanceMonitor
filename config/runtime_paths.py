"""Separate bundled read-only assets from user-editable configuration."""
from pathlib import Path
import sys

from dotenv import load_dotenv


def resource_root():
    """Source root, or PyInstaller's internal bundle directory."""
    return Path(__file__).resolve().parent.parent


def application_dir():
    """Source root when developing; executable directory when frozen."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return resource_root()


def env_path():
    return application_dir() / '.env'


def load_database_environment():
    """Load only the explicit .env file; existing environment wins."""
    return load_dotenv(dotenv_path=env_path(), override=False)


def theme_path():
    return resource_root() / 'ui' / 'themes' / 'dark.qss'
