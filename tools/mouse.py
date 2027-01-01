# -*- coding: utf-8 -*-
"""Relative mouse move/click helper for H&D Deluxe menu (raw-input pointer).
Usage: python -I -X utf8 tools/mouse.py move DX DY | click | rclick
"""
import ctypes, sys, time
u = ctypes.windll.user32
cmd = sys.argv[1] if len(sys.argv) > 1 else ''
if cmd == 'move':
    dx, dy = int(sys.argv[2]), int(sys.argv[3])
    n = max(1, int(max(abs(dx), abs(dy)) / 20))
    for i in range(n):
        u.mouse_event(1, int(round(dx / n)), int(round(dy / n)), 0, 0)
        time.sleep(0.02)
    time.sleep(0.3)
elif cmd == 'click':
    u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(0.5)
elif cmd == 'rclick':
    u.mouse_event(8, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(16, 0, 0, 0, 0)
    time.sleep(0.5)
