#!/usr/bin/env bash
# Cách dùng: export 3 biến bên dưới rồi chạy script. Không commit giá trị thật.
set -euo pipefail
: "${SLACK_WEBHOOK_URL:?chưa đặt SLACK_WEBHOOK_URL}"
: "${SMTP_PASSWORD:?chưa đặt SMTP_PASSWORD (Gmail App Password)}"
: "${GRAFANA_ADMIN_PASSWORD:?chưa đặt GRAFANA_ADMIN_PASSWORD}"
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring create secret generic alertmanager-secrets \
  --from-literal=slack-webhook-url="$SLACK_WEBHOOK_URL" \
  --from-literal=smtp-password="$SMTP_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring create secret generic grafana-admin \
  --from-literal=admin-user=admin \
  --from-literal=admin-password="$GRAFANA_ADMIN_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -
