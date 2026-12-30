from pathlib import Path
from windows_storage import DATA

# Downloads e navegador
downloads_path = str(Path.home() / "Downloads")
arguments = ["--start-maximized"]
browser_channel = "chrome"

# Portal
entreprising_url = r"https://web21.cijun.sp.gov.br/pmj/be/ListarSolicitacaoServico.aspx"

# Diagnósticos locais, separados dos relatórios Excel
logs_path = DATA / "execution_log.txt"
