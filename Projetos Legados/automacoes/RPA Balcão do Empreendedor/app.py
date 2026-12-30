import webview
import base64
from io import BytesIO
from PIL import Image
import threading
import sys
from windows_storage import ASSETS, write_settings, launch_admin_editor, admin_editor, read_credentials
import json
from pathlib import Path
from datetime import datetime
from rpa_workflow import ROOT, load_clients, load_settings, valid_email, norm, DEFAULT_TEMPLATE, TEMPLATE_FIELDS, SAMPLE_VALUES, render_template
import main

class Bridge:
    def __init__(self):
        self._window=None
        self._path=None
        self._busy=False
        self._pdf=None
        self._authorized=False
        self._logs=[]
        self._lock=threading.RLock()

    def _log(self,text):
        with self._lock:
            self._logs.append(datetime.now().strftime('[%H:%M:%S] ')+text)

    def state(self):
        with self._lock:
            return {'busy':self._busy,'file':self._path.name if self._path else '',
                    'logs':list(self._logs),'download':self._pdf is not None and not self._busy}

    def choose(self):
        with self._lock:
            if self._busy: return
            paths=self._window.create_file_dialog(webview.OPEN_DIALOG,allow_multiple=False,file_types=('Excel (*.xlsx;*.xls)',))
            if not paths: return
            try:
                load_clients(paths[0])
                self._path=Path(paths[0])
                self._log('Planilha validada.')
            except Exception:
                self._path=None
                self._log('Planilha inválida. Padrão: Razão Social | CNPJ/CPF | E-mail')
                return 'Planilha inválida. Padrão: Razão Social | CNPJ/CPF | E-mail'

    def run(self):
        with self._lock:
            if self._busy or not self._path: return
            settings=load_settings()
            self._busy=True
            self._authorized=False
            self._pdf=None
            self._logs=[]
            path=self._path
        def work():
            try:
                result=main.run_process(path,on_status=self._log,settings=settings)
                with self._lock:
                    self._pdf=result['pdf']
            except Exception:
                self._log('Execução interrompida. Consulte o log em %LOCALAPPDATA%/GrupoEFE/BalcaoEmpreendedor.')
            finally:
                with self._lock: self._busy=False
        threading.Thread(target=work,daemon=True).start()

    def download(self):
        with self._lock:
            if self._busy or not self._pdf: return
            paths=self._window.create_file_dialog(webview.SAVE_DIALOG,save_filename='Relatorio_Balcao_Empreendedor.pdf',file_types=('PDF (*.pdf)',))
            if paths:
                path=Path(paths if isinstance(paths,str) else paths[0])
                if path.suffix.lower()!='.pdf': path=path.with_suffix('.pdf')
                path.write_bytes(self._pdf)
                self._log('Relatório salvo.')

    def settings(self):
        return load_settings()

    def template_info(self):
        return {'default':DEFAULT_TEMPLATE,'fields':TEMPLATE_FIELDS}

    def preview_template(self, template):
        try:
            return {'text':render_template(template,SAMPLE_VALUES)}
        except ValueError as error:
            return {'error':str(error)}

    def save_settings(self, data):
        with self._lock:
            if self._busy: return False
            if not valid_email(data['sender']) or not data['recipients'] or not all(valid_email(x) for x in data['recipients']): return False
            if any(v not in ('cliente','legal') for v in data['rules'].values()): return False
            if len({norm(k) for k in data['rules']})!=len(data['rules']): return False
            try:
                render_template(data.get('client_template',DEFAULT_TEMPLATE),SAMPLE_VALUES)
            except ValueError:
                return False
            try:
                write_settings(data)
            except OSError:
                return False
            return True

    def lock(self):
        pass

    def credentials_configured(self):
        try:
            read_credentials()
            return True
        except Exception:
            return False

    def configure_credentials(self):
        with self._lock:
            if self._busy:
                return False
            try:
                return launch_admin_editor()
            except Exception:
                return False

if __name__=='__main__':
    if '--configure-credentials' in sys.argv:
        sys.exit(admin_editor())
    bridge=Bridge()
    bridge._log('Interface inicializada.')
    html = (ASSETS / 'Interface' / 'index.html').read_text(encoding='utf-8')
    for marker, filename in (
        ('__EFE_ICON__', 'Ícone-EFE-Contabilidade-v2.ico'),
        ('__CONFIG_ICON__', 'configs.png'),
    ):
        with Image.open(ASSETS / filename) as image:
            buffer = BytesIO()
            image.convert('RGBA').save(buffer, format='PNG')
        html = html.replace(marker, 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii'))
    bridge._window=webview.create_window('RPA Balcão do Empreendedor',html=html,js_api=bridge,width=650,height=580,min_size=(480,450))
    # Set the native WinForms icon on the UI thread after the window is shown.
    def set_native_icon():
        try:
            import clr
            clr.AddReference('System.Drawing')
            from System import Action
            from System.Drawing import Icon
            native = bridge._window.native
            def apply():
                native.Icon = Icon(str(ASSETS / 'Ícone-EFE-Contabilidade-v2.ico'))
                native.ShowIcon = True
            native.Invoke(Action(apply))
        except Exception:
            bridge._log('Aviso: não foi possível aplicar o ícone nativo da janela.')
    import sys
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('GrupoEFE.BalcaoEmpreendedor')
        bridge._window.events.shown += set_native_icon
    webview.start(debug=False,gui='edgechromium')
