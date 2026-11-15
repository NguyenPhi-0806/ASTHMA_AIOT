"""Pytest: dua goc repo vao sys.path de cac test trong tests/ import duoc
dashboard/, tools/, train_pipeline.py ma khong can PYTHONPATH tay.
(Tu 09/11/2026 — truoc day pytest tests/ chet o collection:
ModuleNotFoundError: No module named 'dashboard'.)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
