@echo off
echo Criando as tarefas agendadas do "Onvio Alerta de Pendências"...

:: 08:30
schtasks /create /tn "Alerta de Pendencias 0830" /tr "cmd /c C:\Users\AiO-04\Documents\RPAs\RPA_Onvio_Alerta_Pendencias\venv\Scripts\python.exe C:\Users\AiO-04\Documents\RPAs\RPA_Onvio_Alerta_Pendencias\main.py" /sc daily /st 08:30 /ed 31/12/2030 /it /ru SYSTEM /f

:: 14:30
schtasks /create /tn "Alerta de Pendencias 1430" /tr "cmd /c C:\Users\AiO-04\Documents\RPAs\RPA_Onvio_Alerta_Pendencias\venv\Scripts\python.exe C:\Users\AiO-04\Documents\RPAs\RPA_Onvio_Alerta_Pendencias\main.py" /sc daily /st 14:30 /ed 31/12/2030 /it /ru SYSTEM /f

:: testes
schtasks /create /tn "Alerta de Pendencias teste" /tr "cmd /c C:\Users\AiO-04\Documents\RPAs\RPA_Onvio_Alerta_Pendencias\venv\Scripts\python.exe C:\Users\AiO-04\Documents\RPAs\RPA_Onvio_Alerta_Pendencias\main.py" /sc daily /st 17:22 /ed 31/12/2030 /it /ru SYSTEM /f

echo.
echo Todas as tarefas foram criadas com sucesso!
echo.
echo Abra o Agendador de Tarefas para verificar: "Dashboard Onvio RPA - HORARIO"
pause