# RPA Tributário - Econet

Aplicativo para consultar ICMS-ST, IPI, PIS e COFINS a partir de uma planilha de NCMs.

## Estrutura instalada

O aplicativo segue o mesmo modelo do Download NFSe:

```text
RPA_ST
├─ RPA_ST_Launcher.exe
└─ app
   ├─ RPA_ST.exe
   ├─ version.json
   └─ _internal
```

O usuário abre sempre `RPA_ST_Launcher.exe`. Ele consulta o manifesto da rede, atualiza somente a pasta `app` e abre o programa.

A pasta pronta para a primeira instalação é gerada em:

```text
release\RPA_ST_Instalacao
```

Copie essa pasta inteira para o computador do usuário. A subpasta `app` já estará dentro dela.

## Uso

1. Abra `RPA_ST_Launcher.exe`.
2. Clique em **Abrir navegador** e entre na Econet, se necessário.
3. Selecione a planilha de entrada e o arquivo de saída.
4. Informe `TODOS` ou as UFs desejadas, como `SP,RJ,MG`.
5. Clique em **Iniciar automação**.

O navegador deve permanecer aberto durante a execução. A pasta `debug_econet`, criada ao lado da planilha de saída, guarda evidências de eventuais erros.

## Gerar release

Com o `uv` instalado, execute no PowerShell:

```powershell
.\release.ps1
```

Para incrementar uma correção e gerar a release:

```powershell
.\release.ps1 -Bump patch
```

A pasta `release` receberá:

- `RPA_ST_Launcher.exe`;
- `RPA_ST_<VERSAO>.zip`;
- `RPA_ST_<VERSAO>.sha256.txt`;
- `manifest.json`.

Na rede, o manifesto deve ficar em:

```text
Z:\Comum\TI\Apps Instalação\RPA_ST\manifest.json
```

E os ZIPs em `Z:\Comum\TI\Apps Instalação\RPA_ST\releases`.
