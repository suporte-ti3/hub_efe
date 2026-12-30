# Publicação e atualização do Gerador de OFX

## Estrutura instalada

O usuário abre sempre o launcher. A estrutura local deve ser:

```text
Gerador_OFX
├─ GeradorOFXLauncher.exe
└─ app
   ├─ GeradorOFX.exe
   ├─ version.json
   └─ _internal
```

O launcher permanece fora de `app`, portanto não é substituído pelas releases.
O script monta essa estrutura pronta em `dist\GeradorOFX_Distribuicao`. Copie
essa pasta inteira para a máquina do usuário; não execute arquivos de `build`.

## Gerar uma release

```powershell
.\release.ps1 -Bump patch
```

Use `minor` para novas funcionalidades e `major` para mudanças incompatíveis.
Sem `-Bump`, o script reconstrói a versão atual. Ele gera:

```text
Gerador_OFX_<VERSAO>.zip
Gerador_OFX_<VERSAO>.zip.sha256.txt
manifest.release.json
dist\GeradorOFXLauncher.exe
```

## Publicar na rede

O caminho padrão é:

```text
Z:\Comum\TI\Apps Instalação\Gerador_OFX
├─ manifest.json
└─ releases
   └─ Gerador_OFX_<VERSAO>.zip
```

1. Copie o ZIP para `releases`.
2. Edite o `changelog` do `manifest.release.json`.
3. Confirme `version`, `zip_path` e `sha256`.
4. Copie-o para a rede com o nome `manifest.json`, somente depois do ZIP.
5. Valide primeiro em uma máquina piloto.

Para usar outro local sem recompilar, configure antes de abrir o launcher:

```powershell
$env:OFX_MANIFEST_PATH = "X:\Outro local\manifest.json"
```

O launcher compara versões, mostra as alterações, copia o ZIP para uma pasta
temporária, valida seu SHA-256 e mantém backup para rollback em caso de falha.
