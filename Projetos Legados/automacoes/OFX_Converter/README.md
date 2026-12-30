# Gerador de OFX

Aplicação desktop que converte extratos bancários em PDF para OFX.

Modelos disponíveis:

- **Bradesco - Pessoa Física**;
- **Relatório Haver**, no qual cada nota do recibo é lançada como crédito. O
  total do recibo é usado somente para validação e não é gravado como saldo;
- **Trustee - Extrato Analítico**;
- **Mercado Pago - Conta**;
- **Caixa - Conta Corrente**.

O catálogo e todos os conversores ficam centralizados em `Models.py`. Para
cadastrar um novo formato, adicione sua definição em `MODELS` e sua função de
conversão nesse arquivo.

## Executar

Com `uv` instalado:

```powershell
uv run python main.py
```

Ou usando o ambiente virtual existente:

```powershell
.\.venv\Scripts\python.exe main.py
```

Na interface, selecione o modelo, o PDF do extrato e a pasta de destino. O
arquivo gerado terá o mesmo nome do PDF, com a extensão `.ofx`.

## Releases e atualização automática

Gere uma nova versão com:

```powershell
.\release.ps1 -Bump patch
```

O processo cria o ZIP do aplicativo, o arquivo SHA-256, um manifesto pronto
para publicação e `dist\GeradorOFXLauncher.exe`. Consulte [RELEASES.md](RELEASES.md)
para a instalação e publicação completas.
