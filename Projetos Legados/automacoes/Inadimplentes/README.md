Data Compiler – Guia de Uso
Script em Python para compilar dados com filtro por período de emissão.


Requisitos


Python 3.9+ instalado
Verifique com:
Shellpython --versionMostrar mais linhas

Em alguns sistemas, o comando pode ser python3.



(Opcional, recomendado) Ambiente virtual
python -m venv .venv.\.venv\Scripts\Activate.ps1
python -m venv .venv.\.venv\Scripts\activate.bat

macOS/Linux
python3 -m venv .venvsource .venv/bin/activate

Dependências do projeto (se houver requirements.txt):
pip install -r requirements.txt


Estrutura do Projeto (exemplo)
cobrancas-omie/
├─ data_compiler.py
├─ omie_api_requests
├─ README.md
└─ requirements.txt


Execução Rápida
Windows (PowerShell ou CMD)

python .\data_compiler.py --vencimento_de 01/01/2026 --vencimento_ate 31/01/2026

macOS/Linux
python3 ./data_compiler.py --vencimento_de 01/01/2026 --vencimento_ate 31/01/2026

Parâmetros

--vencimento_de (obrigatório)
Data inicial do filtro de emissão, no formato DD/MM/AAAA.

--vencimento_ate (obrigatório)
Data final do filtro de emissão, no formato DD/MM/AAAA.



Observações importantes

O formato aceito é DD/MM/AAAA (ex.: 05/02/2026).
Em geral, o intervalo é inclusivo (inclui as datas inicial e final).
Certifique-se de que vencimento_de não é posterior a vencimento_ate.


Exemplos de Uso


Compilar dados de janeiro/2026:
python .\data_compiler.py --vencimento_de 01/01/2026 --vencimento_ate 31/01/2026


Compilar dados de um dia específico:
python .\data_compiler.py --vencimento_de 15/01/2026 --vencimento_ate 15/01/2026


Usando macOS/Linux:
python3 ./data_compiler.py --vencimento_de 01/02/2026 --vencimento_ate 29/02/2026


Saída

atrasados.xls, salvo na mesma pasta do script.

Contato / Manutenção

Autor: Rodolfo Camargo de Freitas
Versão: 1.0.0 (ajuste conforme releases)
Changelog: manter histórico de alterações no final do arquivo ou em CHANGELOG.md.