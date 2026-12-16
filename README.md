# NT548 - Bài tập thực hành 03

**Xây dựng hệ thống giám sát cho ứng dụng microservices trên Kubernetes với Prometheus, Grafana và Alertmanager**

## Mục lục
- [Kiến trúc](#kiến-trúc)
- [Cấu trúc mã nguồn](#cấu-trúc-mã-nguồn)
- [0. Chuẩn bị môi trường](#0-chuẩn-bị-môi-trường)
- [Ứng dụng mẫu](#ứng-dụng-mẫu)
- [Câu 1. kube-prometheus-stack](#câu-1-kube-prometheus-stack)
- [Câu 2. cert-manager và Ingress TLS](#câu-2-cert-manager-và-ingress-tls)
- [Câu 3. ServiceMonitor](#câu-3-servicemonitor)
- [Câu 4. Alert rule và Alertmanager](#câu-4-alert-rule-và-alertmanager)
- [Câu 5. Dashboard Grafana](#câu-5-dashboard-grafana)
- [Xử lý sự cố](#xử-lý-sự-cố)
- [Dừng, chạy lại, dọn dẹp](#dừng-chạy-lại-dọn-dẹp)

## Kiến trúc

```text
Trình duyệt --HTTPS--> Cilium Ingress --> Grafana / Prometheus / Alertmanager
Ứng dụng shop (/metrics), Node Exporter, kube-state-metrics, cAdvisor --> Prometheus
Prometheus --alert--> Alertmanager --> Slack, Email
Prometheus --dữ liệu--> Grafana
```

| Thành phần | Phiên bản |
|---|---|
| Kubernetes (kind, 1 node) | v1.36.4 |
| kind | v0.33.0 |
| Cilium (CNI + Ingress Controller) | 1.20.5 |
| cert-manager | v1.21.3 |
| **Helm chart kube-prometheus-stack** | **96.3.0** |

## Cấu trúc mã nguồn

```text
app/          Mã ứng dụng, Dockerfile
cluster/      Cấu hình kind và Cilium
k8s/          Deployment, Service của ứng dụng và loadgen
monitoring/   values.yaml, ClusterIssuer, Ingress, ServiceMonitor, PrometheusRule
dashboards/   2 dashboard JSON và kustomization.yaml (tạo ConfigMap)
scripts/      create-secrets.sh
```

## 0. Chuẩn bị môi trường

Môi trường đã chạy: Windows + WSL2 (Ubuntu), máy 8 GB RAM.

### 0.1. Cấu hình WSL2
Tạo hoặc sửa `%USERPROFILE%\.wslconfig` trên Windows, sau đó chạy `wsl --shutdown`:

```ini
[wsl2]
memory=6GB
swap=4GB
```

Không bật `networkingMode=mirrored`: khi bật, `kubectl` không kết nối được tới cụm kind (i/o timeout).

### 0.2. Công cụ
Cần có Docker (Docker Desktop bật WSL Integration, hoặc Docker Engine trong WSL), Git và:

```bash
# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -m 0755 kubectl /usr/local/bin/kubectl

# Helm
curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-4
chmod 700 get_helm.sh && ./get_helm.sh

# kind
curl -Lo kind https://kind.sigs.k8s.io/dl/v0.33.0/kind-linux-amd64
sudo install -m 0755 kind /usr/local/bin/kind
```

### 0.3. Lấy mã nguồn, tạo cụm và cài Cilium

```bash
git clone https://github.com/hoangle795/nt548-lab3.git
cd nt548-lab3

kind create cluster --config cluster/kind-config.yaml

helm repo add cilium https://helm.cilium.io/
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install cilium cilium/cilium --version 1.20.5 -n kube-system -f cluster/cilium-values.yaml
kubectl wait --for=condition=Ready nodes --all --timeout=5m
```

Cụm tắt CNI mặc định và kube-proxy. Cilium đảm nhận cả hai, đồng thời làm Ingress Controller (NodePort 30080/30443 ánh xạ ra cổng 80/443 của máy).

**Kiểm tra:**
```bash
kubectl get nodes                  # Ready
kubectl -n kube-system get pods    # cilium, cilium-envoy, coredns Running
kubectl get ingressclass           # có cilium
```

## Ứng dụng mẫu

Ba dịch vụ `frontend`, `products`, `orders` (mỗi dịch vụ 2 replica) dùng chung image, phân vai bằng biến `ROLE`. `frontend` gọi hai dịch vụ còn lại. `loadgen` tạo tải liên tục.

| Endpoint | Chức năng |
|---|---|
| `/api/shop` | Gọi products và orders |
| `/metrics` | Metrics Prometheus |
| `/api/fail` | Trả 500 (gây lỗi để demo) |
| `/api/slow` | Trễ 1,5 giây (demo) |

Metrics HTTP:
- `http_requests_total{method, path, status}`: số request và mã trạng thái.
- `http_request_duration_seconds` (histogram): độ trễ.

```bash
docker build -t shop-app:1.0 app/
kind load docker-image shop-app:1.0 --name nt548
kubectl apply -f k8s/
kubectl -n shop wait --for=condition=Available deploy --all --timeout=3m
kubectl -n shop get pods,svc       # 7 pod Running, 3 service
```

## Câu 1. kube-prometheus-stack

Cài Prometheus Operator, Prometheus, Alertmanager, Grafana, Node Exporter, kube-state-metrics vào namespace `monitoring`. Cấu hình ở `monitoring/values.yaml`, **chart version 96.3.0**.

### 1.1. Chuẩn bị thông tin gửi cảnh báo
- **Slack:** api.slack.com/apps → tạo app → Incoming Webhooks → Add New Webhook → chọn kênh.
- **Gmail:** bật xác minh 2 bước, tạo App Password tại myaccount.google.com/apppasswords.
- Sửa các dòng `ĐỔI` trong `monitoring/values.yaml`: email gửi, email nhận, tên kênh.

### 1.2. Tạo Secret
Token và mật khẩu chỉ nằm trong Kubernetes Secret, không ghi vào `values.yaml`.

```bash
read -rsp 'Slack webhook: ' SLACK_WEBHOOK_URL; echo; export SLACK_WEBHOOK_URL
read -rsp 'Gmail App Password: ' SMTP_PASSWORD; echo; export SMTP_PASSWORD
read -rsp 'Grafana admin password: ' GRAFANA_ADMIN_PASSWORD; echo; export GRAFANA_ADMIN_PASSWORD
./scripts/create-secrets.sh
```

| Secret | Key | Dùng cho |
|---|---|---|
| `alertmanager-secrets` | `slack-webhook-url`, `smtp-password` | Alertmanager (mount file) |
| `grafana-admin` | `admin-user`, `admin-password` | Đăng nhập Grafana |

### 1.3. Cài đặt
```bash
helm upgrade --install kps prometheus-community/kube-prometheus-stack \
  --version 96.3.0 -n monitoring -f monitoring/values.yaml --wait --timeout 10m
```

Các giám sát controller-manager, scheduler, etcd, kube-proxy được tắt vì trên kind các thành phần này không truy cập được (hoặc không tồn tại).

**Kiểm tra:**
```bash
helm list -n monitoring            # deployed, chart 96.3.0
kubectl -n monitoring get pods     # tất cả Running
kubectl -n monitoring get secret alertmanager-secrets grafana-admin
```

## Câu 2. cert-manager và Ingress TLS

### 2.1. Cài cert-manager
```bash
helm install cert-manager oci://quay.io/jetstack/charts/cert-manager \
  --version v1.21.3 -n cert-manager --create-namespace \
  --set crds.enabled=true --set startupapicheck.enabled=false --wait
```
`startupapicheck` là job kiểm tra một lần sau cài đặt. Nhóm tắt đi vì job này bị timeout trên máy 8 GB.

### 2.2. ClusterIssuer self-signed và Ingress
```bash
kubectl apply -f monitoring/issuer.yaml -f monitoring/ingress.yaml
```

| Giao diện | Hostname | Service | Secret TLS |
|---|---|---|---|
| Prometheus | prometheus.lab.local | kps-prometheus:9090 | prometheus-tls |
| Alertmanager | alertmanager.lab.local | kps-alertmanager:9093 | alertmanager-tls |
| Grafana | grafana.lab.local | kps-grafana:80 | grafana-tls |

Mỗi Ingress có `ingressClassName: cilium`, annotation `cert-manager.io/cluster-issuer: selfsigned` và khối `tls`.

### 2.3. Khai báo hostname
Trên Windows, mở PowerShell bằng quyền Administrator:
```powershell
Add-Content C:\Windows\System32\drivers\etc\hosts "`r`n127.0.0.1 prometheus.lab.local alertmanager.lab.local grafana.lab.local"
```
Trên Linux, thêm dòng tương tự vào `/etc/hosts`.

**Kiểm tra:**
```bash
kubectl get clusterissuer                     # selfsigned True
kubectl -n monitoring get certificate,ingress # 3 certificate True, class cilium
curl -kI --resolve grafana.lab.local:443:127.0.0.1 https://grafana.lab.local   # 302
```
Mở 3 địa chỉ `https://...lab.local`. Trình duyệt cảnh báo vì chứng chỉ self-signed: chọn **Advanced** → **Continue**. Grafana đăng nhập bằng `admin` và mật khẩu đã đặt.

## Câu 3. ServiceMonitor

```bash
kubectl apply -f monitoring/servicemonitor.yaml
```

| Trong ServiceMonitor | Ý nghĩa |
|---|---|
| `labels.release: kps` | Để Prometheus chọn ServiceMonitor |
| `namespaceSelector: shop` | Tìm Service trong namespace shop |
| `selector.matchLabels.part-of: shop` | Khớp label của 3 Service |
| `port: http`, `path: /metrics` | Port được đặt tên trong Service |

**Kiểm tra:** https://prometheus.lab.local/targets → `serviceMonitor/monitoring/shop/0` đạt **6/6 UP**.

Query thử:
```promql
sum by (service) (rate(http_requests_total{namespace="shop"}[1m]))
histogram_quantile(0.95, sum by (service, le) (rate(http_request_duration_seconds_bucket{namespace="shop"}[1m])))
```

## Câu 4. Alert rule và Alertmanager

```bash
kubectl apply -f monitoring/prometheusrule.yaml
```
`PrometheusRule` có label `release: kps`. Mỗi rule có `expr`, `for`, `labels.severity`, `annotations.summary`, `annotations.description`.

| Alert | Điều kiện | for | severity |
|---|---|---|---|
| `ShopServiceDown` (ứng dụng) | Deployment còn 0 replica sẵn sàng | 1m | critical |
| `ShopHighErrorRate` (ứng dụng) | Tỉ lệ 5xx > 5% | 1m | warning |
| `ShopHighLatencyP95` (ứng dụng) | p95 > 500 ms | 1m | warning |
| `ShopNodeCPUHigh` (node) | CPU > 80% | 2m | warning |

`ShopServiceDown` không dùng `up == 0`, vì khi scale về 0 thì target biến mất và biểu thức không còn dữ liệu.

**Alertmanager** (cấu hình trong `values.yaml`):
- Chỉ cảnh báo có nhãn `team="nt548"` được gửi tới Slack và Email; cảnh báo có sẵn của chart đi vào receiver `null`.
- `api_url_file` và `smtp_auth_password_file` đọc từ Secret `alertmanager-secrets`.
- `send_resolved: true` để báo khi sự cố đã hết.

**Kiểm tra rule:** https://prometheus.lab.local/alerts, tìm `Shop`.

### Gây lỗi để alert Firing
```bash
# ShopServiceDown
kubectl -n shop scale deploy products --replicas=0
# đợi 2-3 phút: Pending -> Firing -> nhận Slack và Email
kubectl -n shop scale deploy products --replicas=2    # nhận RESOLVED

# ShopHighErrorRate
kubectl -n shop exec deploy/loadgen -- python app.py hit /api/fail 300
# ShopHighLatencyP95
kubectl -n shop exec deploy/loadgen -- python app.py hit /api/slow 300
# ShopNodeCPUHigh (máy sẽ nặng trong khoảng 7 phút)
kubectl -n shop run cpu-burn --image=shop-app:1.0 --image-pull-policy=IfNotPresent --restart=Never -- burn 420
kubectl -n shop delete pod cpu-burn                   # sau khi quan sát xong
```

Minh chứng đã thực hiện: tắt `products` và nhận được thông báo qua cả Slack và Email.

## Câu 5. Dashboard Grafana

Hai dashboard tự xây dựng, lưu dạng JSON và nạp qua ConfigMap có label `grafana_dashboard: "1"` (sidecar Grafana tự đọc).

```bash
kubectl apply -k dashboards/
kubectl -n monitoring get configmap -l grafana_dashboard=1 | grep nt548
```

### 5.1. NT548 - Tài nguyên theo namespace (`dashboards/cluster-overview.json`)
Biến lọc `namespace`. Panel: số Pod, Pod Running, Pod không Running/Succeeded, số restart, CPU theo Pod, RAM theo Pod, trạng thái Pod theo namespace, danh sách Pod.

### 5.2. NT548 - Ứng dụng Shop (`dashboards/shop-app.json`)
Biến lọc `service`. Panel: request rate, tỉ lệ lỗi 5xx, độ trễ p50/p95/p99, request theo mã trạng thái, số replica sẵn sàng, target UP.

**Kiểm tra:** https://grafana.lab.local → Dashboards → tìm `NT548`. Đổi biến `namespace` giữa `shop` và `monitoring`, các panel phải đổi theo.

**Quan sát khi tắt `products`:** lỗi 5xx của `frontend` lên 100% (mã 502); request tới `orders` về 0 vì `frontend` gọi `products` trước; độ trễ giảm do request thất bại sớm.

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| `kubectl` báo i/o timeout trên WSL | Tắt `networkingMode=mirrored`, `wsl --shutdown`, tạo lại cụm |
| Cài cert-manager bị timeout | Thêm `--set startupapicheck.enabled=false` |
| Pod `Unknown` sau khi khởi động lại | `kubectl delete pod <tên> -n <namespace>` |
| Không mở được https | Kiểm tra file hosts và `kubectl -n kube-system get svc cilium-ingress` |
| Không nhận được cảnh báo | `kubectl -n monitoring logs alertmanager-kps-alertmanager-0 -c alertmanager` |

## Dừng, chạy lại, dọn dẹp

```bash
docker stop nt548-control-plane      # tạm dừng
docker start nt548-control-plane     # chạy lại, đợi vài phút
kind delete cluster --name nt548     # xoá toàn bộ
```
