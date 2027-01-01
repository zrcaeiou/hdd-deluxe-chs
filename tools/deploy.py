# -*- coding: utf-8 -*-
"""Deploy the Chinese data.dta + language switch + layout hook (no exe modification).

What it does:
  1. backup original data.dta / data.cnt / bin/itabler2.dll to _orig (once)
  2. copy out/data.dta -> HD Deluxe/data/data.dta, remove data.cnt (rebuilt by game)
  3. copy out/sounds_japan.dta (built by tools/make_sounds_japan.py from
     sounds_english.dta with entries renamed sounds\english -> sounds\japan)
     so the game's language=Japan mode finds the English voice files
  4. set the virtualized registry value
     HKCU\\Software\\Classes\\VirtualStore\\MACHINE\\SOFTWARE\\WOW6432Node\\
     Lonely Cat Games\\Hidden and Dangerous Deluxe\\1.50\\language = "Japan"
  5. install the itabler2.dll proxy (hook/itabler2.dll + hook/itabler2.ini) and the
     original DLL as itabler2_orig.dll.  The proxy scales wide-text font size and
     fixes the y coordinate space (1920 -> 1440, matching the narrow font layout).

Usage:
  python -I -X utf8 tools/deploy.py            # deploy
  python -I -X utf8 tools/deploy.py --restore  # restore original state
"""
import hashlib
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.environ.get('HDD_GAME_DIR', r'D:\Games\Steam\steamapps\common\Hidden and Dangerous\HD Deluxe')
GAME_DATA = os.path.join(GAME, 'data')
GAME_BIN = os.path.join(GAME, 'bin')
ORIG_DTA = os.path.join(ROOT, '_orig', 'data.dta.orig')
ORIG_CNT = os.path.join(ROOT, '_orig', 'data.cnt.orig')
ORIG_ITABLER = os.path.join(ROOT, '_orig', 'itabler2.dll.orig')
NEW_DTA = os.path.join(ROOT, 'out', 'data.dta')
NEW_SOUNDS_JP = os.path.join(ROOT, 'out', 'sounds_japan.dta')
GAME_DTA = os.path.join(GAME_DATA, 'data.dta')
GAME_CNT = os.path.join(GAME_DATA, 'data.cnt')
SOUNDS_EN = os.path.join(GAME_DATA, 'sounds_english.dta')
SOUNDS_JP = os.path.join(GAME_DATA, 'sounds_japan.dta')
SOUNDS_JP_CNT = os.path.join(GAME_DATA, 'sounds_japan.cnt')
HOOK_DLL = os.path.join(ROOT, 'hook', 'itabler2.dll')
HOOK_INI = os.path.join(ROOT, 'hook', 'itabler2.ini')
GAME_ITABLER = os.path.join(GAME_BIN, 'itabler2.dll')
GAME_ITABLER_ORIG = os.path.join(GAME_BIN, 'itabler2_orig.dll')
GAME_HOOK_INI = os.path.join(GAME_BIN, 'itabler2.ini')

REG_PATH = (r'HKCU:\Software\Classes\VirtualStore\MACHINE\SOFTWARE\WOW6432Node'
            r'\Lonely Cat Games\Hidden and Dangerous Deluxe\1.50')


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


def ps(cmd):
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', cmd], check=False)


def set_lang(value):
    if value is None:
        ps("Remove-ItemProperty -Path '%s' -Name language -ErrorAction SilentlyContinue" % REG_PATH)
    else:
        ps("$p='%s'; if(-not (Test-Path $p)){New-Item -Path $p -Force | Out-Null}; "
           "Set-ItemProperty -Path $p -Name language -Value '%s'" % (REG_PATH, value))


def game_running():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq hde.exe'], capture_output=True)
    return b'hde.exe' in out.stdout


def main():
    if game_running():
        print('ERROR: hde.exe is running; close the game first')
        sys.exit(1)
    if '--restore' in sys.argv:
        assert os.path.exists(ORIG_DTA), '_orig/data.dta.orig not found; cannot restore'
        shutil.copy2(ORIG_DTA, GAME_DTA)
        if os.path.exists(ORIG_CNT):
            shutil.copy2(ORIG_CNT, GAME_CNT)
        if os.path.exists(SOUNDS_JP):
            os.remove(SOUNDS_JP)
        if os.path.exists(SOUNDS_JP_CNT):
            os.remove(SOUNDS_JP_CNT)
        if os.path.exists(ORIG_ITABLER):
            shutil.copy2(ORIG_ITABLER, GAME_ITABLER)
        for p in (GAME_ITABLER_ORIG, GAME_HOOK_INI):
            if os.path.exists(p):
                os.remove(p)
        set_lang(None)
        print('restored original data.dta (md5 %s), removed sounds_japan, removed hook, language value removed' % md5(GAME_DTA))
        return
    assert os.path.exists(GAME_DATA) and os.path.exists(GAME_BIN), 'game folder not found: ' + GAME
    assert os.path.exists(NEW_DTA), 'run build.py first'
    assert os.path.exists(NEW_SOUNDS_JP), 'run tools/make_sounds_japan.py first'
    assert os.path.exists(HOOK_DLL), 'run hook build first'
    # first run / release zip: create the _orig backups from the game folder
    os.makedirs(os.path.dirname(ORIG_DTA), exist_ok=True)
    if not os.path.exists(ORIG_DTA) and os.path.exists(GAME_DTA):
        if md5(GAME_DTA) != md5(NEW_DTA):
            shutil.copy2(GAME_DTA, ORIG_DTA)
            print('backed up original data.dta -> _orig/data.dta.orig')
        else:
            print('WARNING: _orig/data.dta.orig missing and game data.dta is already patched; --restore will not be able to restore it')
    if not os.path.exists(ORIG_ITABLER) and os.path.exists(GAME_ITABLER) and md5(GAME_ITABLER) != md5(HOOK_DLL):
        shutil.copy2(GAME_ITABLER, ORIG_ITABLER)
        print('backed up original itabler2.dll -> _orig/itabler2.dll.orig')
    if not os.path.exists(ORIG_CNT) and os.path.exists(GAME_CNT):
        shutil.copy2(GAME_CNT, ORIG_CNT)
    shutil.copy2(NEW_DTA, GAME_DTA)
    if os.path.exists(GAME_CNT):
        os.remove(GAME_CNT)
        print('removed data.cnt')
    shutil.copy2(NEW_SOUNDS_JP, SOUNDS_JP)
    print('deployed sounds_japan.dta (entries renamed sounds\\english -> sounds\\japan)')
    if os.path.exists(SOUNDS_JP_CNT):
        os.remove(SOUNDS_JP_CNT)
    if os.path.exists(ORIG_ITABLER):
        shutil.copy2(ORIG_ITABLER, GAME_ITABLER_ORIG)
    else:
        print('WARNING: _orig/itabler2.dll.orig missing; cannot create itabler2_orig.dll')
    shutil.copy2(HOOK_DLL, GAME_ITABLER)
    shutil.copy2(HOOK_INI, GAME_HOOK_INI)
    set_lang('Japan')
    print('deployed data.dta md5 %s; language=Japan; hook itabler2.dll md5 %s' % (md5(GAME_DTA), md5(GAME_ITABLER)))


if __name__ == '__main__':
    main()
