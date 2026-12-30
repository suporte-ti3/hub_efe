# Onvio Alerta de Pendências

Cópia de referência da rotina em produção. Não importar main.py no Hub: o módulo executa chamadas externas no carregamento. Executar somente na máquina RPA após homologação. O instalador BAT é referência histórica, não executar nesta etapa.

A interface de monitoramento é exclusivamente visual nesta fase. Não há telemetria, comunicação com a máquina RPA ou acionamento remoto. Horários previstos no instalador: 08:30 e 14:30; tarefa de teste 17:22 não confirmada em produção. O código ignora sábados e domingos.

Dependências da rotina: selenium, requests, python-dotenv. Credenciais permanecem externas. O comentário com possível credencial foi retirado da cópia integrada; revisar e rotacionar caso seja real, inclusive no histórico Git.

Próxima etapa: definir contrato de telemetria, armazenamento compartilhado e permissões de leitura. Registrar início, fim, resultado por departamento, aceite do fluxo Power Automate e falhas, sem tokens ou credenciais.
