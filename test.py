import sys
import psutil
import PySide6
import pyqtgraph
import mysql.connector
import pandas
import numpy
import dotenv
import pytest

print("=" * 50)
print("SYSTEM PERFORMANCE MONITOR - ENVIRONMENT TEST")
print("=" * 50)

print("Python:", sys.version.split()[0])
print("Psutil:", psutil.__version__)
print("PySide6:", PySide6.__version__)
print("PyQtGraph:", pyqtgraph.__version__)
print("MySQL Connector:", mysql.connector.__version__)
print("Pandas:", pandas.__version__)
print("NumPy:", numpy.__version__)
print("Pytest:", pytest.__version__)
print("Python-dotenv: OK")

print("=" * 50)
print("All libraries imported successfully!")
print("=" * 50)
