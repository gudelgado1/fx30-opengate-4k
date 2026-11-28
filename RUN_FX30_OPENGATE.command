#!/bin/bash
cd "$(dirname "$0")" || exit 1
PY="$PWD/.venv/bin/python"
echo "================================================================"
echo "  SONY FX30 (FW 6.01) — 4K OPEN GATE 3:2 PRO (3840x2560)"
echo "================================================================"
echo "1) Verificar integridade offline dos binarios (--verify-offline)"
echo "2) Aplicar 4K Open Gate 3:2 Pro (--opengate-pro)"
echo "3) Probe read-only em modo Movie (--probe)"
echo "4) Limpar libJit.so residual da camera (--clean)"
read -r -p "Escolha [1..4]: " choice

if [ "$choice" = "1" ]; then
  "$PY" -I -B "$PWD/run_fx30_opengate.py" --verify-offline
  read -r -p "Pressione Return para fechar..."
  exit 0
fi

case "$choice" in
  2) ARGS="--opengate-pro" ;;
  3) ARGS="--probe" ;;
  4) ARGS="--clean" ;;
  *) echo "Opcao invalida."; exit 1 ;;
esac

echo ""
echo "AVISO: o loader grava libJit.so temporariamente em /tmp/jiritsu (/dev/nflasha6) e apaga ao concluir."
read -r -p "Digite 's' para autorizar (--allow-flash-staging) e continuar: " confirm
if [ "$confirm" != "s" ] && [ "$confirm" != "S" ]; then
  echo "Cancelado."
  exit 1
fi

sudo "$PY" -I -B "$PWD/run_fx30_opengate.py" $ARGS --allow-flash-staging
read -r -p "Pressione Return para fechar..."
