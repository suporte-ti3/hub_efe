#!/usr/bin/env bash
# Instalacao e execucao em um comando: bash run.sh
set -e
python3 -m venv .venv
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt
./.venv/bin/python manage.py migrate
./.venv/bin/python manage.py seed_demo || true
echo ""
echo "Acesse http://127.0.0.1:8000  |  logins: admin@efe.com.br / consultor@efe.com.br / cliente@empresa.com.br  senha: efe12345"
./.venv/bin/python manage.py runserver
