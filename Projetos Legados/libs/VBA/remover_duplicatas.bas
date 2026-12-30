' Este código se destina a fazer varreduras em planilhas excel (limitadas a pasta de trabalho ativa)
' Ele verifica linhas *Totalmente* iguais e destaca para que o usuário possa remover
' Uma observação é que ele não destaca o registro original, somente o registro cópia


Public Sub MarcarDuplicatasExatas()
    Dim ws As Worksheet
    Dim rng As Range
    Dim dados As Variant
    Dim dict As Object
    Dim i As Long, j As Long, nCols As Long, nLin As Long
    Dim chave As String
    Dim qtdMarcadas As Long

    On Error GoTo TrataErro

    Set ws = ActiveSheet

    ' Desbloqueia a planilha
    ws.Unprotect

    Set rng = ws.UsedRange
    If rng.Rows.Count < 2 Then GoTo Finalizar

    dados = rng.Value2
    nLin = UBound(dados, 1)
    nCols = UBound(dados, 2)

    Set dict = CreateObject("Scripting.Dictionary")
    dict.CompareMode = 1

    Application.ScreenUpdating = False

    For i = 2 To nLin
        chave = ""

        For j = 1 To nCols
            If IsError(dados(i, j)) Then
                chave = chave & "|#ERRO#"
            ElseIf IsEmpty(dados(i, j)) Or IsNull(dados(i, j)) Then
                chave = chave & "|"
            Else
                chave = chave & "|" & CStr(dados(i, j))
            End If
        Next j

        If dict.Exists(chave) Then
            rng.Rows(i).Interior.Color = RGB(255, 255, 0)
            qtdMarcadas = qtdMarcadas + 1
        Else
            dict.Add chave, i
        End If
    Next i

Finalizar:
    Application.ScreenUpdating = True

    ' Protege novamente a planilha
    ws.Protect

    MsgBox "Linhas marcadas como duplicata: " & qtdMarcadas, vbInformation
    Exit Sub

TrataErro:
    Dim mensagem As String
    mensagem = Err.Description

    ' Garante a restauração mesmo após erro
    On Error Resume Next
    Application.ScreenUpdating = True
    ws.Protect
    On Error GoTo 0

    MsgBox "Erro ao executar a macro: " & mensagem, vbExclamation

End Sub