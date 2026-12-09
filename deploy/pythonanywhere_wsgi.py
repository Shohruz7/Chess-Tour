# PythonAnywhere WSGI file for ClubBoard.
# Copy this into the WSGI file linked on your PythonAnywhere "Web" tab
# (/var/www/shohruz_pythonanywhere_com_wsgi.py), replacing everything there.
# Replace the SECRET_KEY placeholder ON THE SERVER ONLY. Never commit the real value.
import os
import sys

PROJECT = "/home/shohruz/Chess-Tour"
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

os.environ["CHESS_DB"] = PROJECT + "/chess.db"  # absolute path, required on PythonAnywhere
os.environ["SECRET_KEY"] = "PASTE-A-RANDOM-STRING-HERE"

from app import app as application  # noqa: E402
