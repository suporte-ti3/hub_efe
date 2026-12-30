"""Windows storage: per-user preferences and administrator-managed machine credentials."""
import json
import os
import sys
import subprocess
from pathlib import Path
import winreg
import ctypes
import win32crypt

ASSETS = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
DATA = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'GrupoEFE' / 'BalcaoEmpreendedor'
KEY = r'Software\GrupoEFE\BalcaoEmpreendedor'
VIEW = winreg.KEY_WOW64_64KEY
FIELDS = ('TENANT_ID','CLIENT_ID','CLIENT_SECRET')

def read_settings():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_READ | VIEW) as key:
            return json.loads(winreg.QueryValueEx(key,'Settings')[0])
    except FileNotFoundError:
        return {}

def write_settings(data):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE | VIEW) as key:
        winreg.SetValueEx(key,'Settings',0,winreg.REG_SZ,json.dumps(data,ensure_ascii=False))

def is_admin():
    return bool(ctypes.windll.shell32.IsUserAnAdmin())

def read_credentials():
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, KEY, 0, winreg.KEY_READ | VIEW) as key:
        blob=winreg.QueryValueEx(key,'Credentials')[0]
    data=json.loads(win32crypt.CryptUnprotectData(blob,None,None,None,1)[1].decode('utf-8'))
    if not all(isinstance(data.get(k),str) and data[k].strip() for k in FIELDS):
        raise ValueError('Credenciais incompletas.')
    return data

def write_credentials(data):
    if not is_admin():
        raise PermissionError('Administrador necessário.')
    if not all(isinstance(data.get(k),str) and data[k].strip() and not any(x in data[k] for x in '\r\n') for k in FIELDS):
        raise ValueError('Preencha todos os campos.')
    blob=win32crypt.CryptProtectData(json.dumps({k:data[k].strip() for k in FIELDS}).encode('utf-8'),
                                    'Grupo EFE',None,None,None,5)
    # HKLM Software normally inherits read access for Users and write access for Administrators.
    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, KEY, 0, winreg.KEY_SET_VALUE | VIEW) as key:
        winreg.SetValueEx(key,'Credentials',0,winreg.REG_BINARY,blob)

def launch_admin_editor():
    from win32com.shell import shell, shellcon
    import win32event
    import win32process
    import win32api
    args=['--configure-credentials'] if getattr(sys,'frozen',False) else [str(ASSETS/'app.py'),'--configure-credentials']
    result=shell.ShellExecuteEx(fMask=shellcon.SEE_MASK_NOCLOSEPROCESS,lpVerb='runas',
        lpFile=sys.executable,lpParameters=subprocess.list2cmdline(args),nShow=1)
    handle=result['hProcess']
    try:
        win32event.WaitForSingleObject(handle,win32event.INFINITE)
        return win32process.GetExitCodeProcess(handle)==0
    finally:
        win32api.CloseHandle(handle)

def admin_editor():
    import tkinter as tk
    from tkinter import messagebox
    if not is_admin():
        return 1
    root=tk.Tk()
    root.title('Grupo EFE - Credenciais Microsoft')
    root.geometry('480x280')
    root.resizable(False,False)
    try:
        root.iconbitmap(str(ASSETS/'Ícone-EFE-Contabilidade-v2.ico'))
    except Exception:
        pass
    tk.Label(root,text='Configuração administrativa da API Microsoft',font=('Segoe UI',12,'bold')).pack(pady=12)
    entries={}
    for field in FIELDS:
        tk.Label(root,text=field).pack()
        entry=tk.Entry(root,width=55,show='*' if field=='CLIENT_SECRET' else '')
        entry.pack(pady=3)
        entries[field]=entry
    result=1
    def save():
        nonlocal result
        try:
            write_credentials({k:v.get() for k,v in entries.items()})
        except Exception:
            messagebox.showerror('Erro','Não foi possível salvar. Verifique os campos e permissões.',parent=root)
            return
        result=0
        messagebox.showinfo('Grupo EFE','Credenciais atualizadas.',parent=root)
        root.destroy()
    tk.Button(root,text='Salvar credenciais',command=save).pack(pady=12)
    root.mainloop()
    return result
