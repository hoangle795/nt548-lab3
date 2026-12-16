# SCADA Digital Substation – IEC 61850

> **Đề tài thực tập:** Nghiên cứu và Mô phỏng Hệ thống SCADA trong Trạm Biến Áp Kỹ Thuật Số theo Tiêu chuẩn IEC 61850  
> **Đơn vị thực tập:** Tổng công ty Điện lực Thành phố Hồ Chí Minh (EVNHCMC)  
> **Định hướng:** SCADA – Digital Substation – IEC 61850 – OT Network

---

## 📌 Giới thiệu

Project được xây dựng trong quá trình **thực tập tại Tổng công ty Điện lực TP.HCM (EVNHCMC)**, với mục tiêu nghiên cứu kiến trúc hệ thống SCADA trong **trạm biến áp kỹ thuật số** và mô phỏng phương thức trao đổi dữ liệu giữa các thiết bị theo tiêu chuẩn **IEC 61850**.

Mô hình tập trung vào các chức năng chính của một hệ thống SCADA thu nhỏ:

- Thu thập dữ liệu từ các IED.
- Giám sát trạng thái và thông số vận hành.
- Lưu trữ dữ liệu lịch sử.
- Hiển thị dữ liệu trên HMI và Grafana.
- Điều khiển thiết bị từ giao diện HMI.
- Mô phỏng kết nối giữa trạm và Trung tâm điều độ.
- Phân vùng mạng OT/IT.
- Quản lý và triển khai hệ thống bằng Docker và Infrastructure as Code.

---

## 🏗️ Kiến trúc hệ thống

Mô hình mô phỏng gồm các thành phần chính:

                    ┌─────────────────────┐
                    │   Dispatch Center   │
                    │   Trung tâm điều độ │
                    └──────────┬──────────┘
                               │
                        ┌──────▼──────┐
                        │   Gateway   │
                        └──────┬──────┘
                               │
                    ───────────┼──────────
                         Station Bus
                         IEC 61850
                    ───────────┼──────────
                               │
              ┌────────────────┼────────────────┐
              │                │                │
          ┌───▼───┐        ┌───▼───┐        ┌───▼───┐
          │ IED131│        │ IED171│        │ IED172│
          └───┬───┘        └───┬───┘        └───┬───┘
              │                │                │
              └────────────────┼────────────────┘
                               │
                       ┌───────▼────────┐
                       │  SCADA Server  │
                       └───────┬────────┘
                               │
                ┌──────────────┼──────────────┐
                │              │              │
          ┌─────▼─────┐  ┌─────▼─────┐  ┌─────▼─────┐
          │   HMI Web │  │ InfluxDB  │  │  Grafana  │
          └───────────┘  └───────────┘  └───────────┘

---

## ⚡ Mô phỏng IEC 61850

Project mô phỏng 4 IED tương ứng với các ngăn lộ:

- `IED131`
- `IED171`
- `IED172`
- `IED112`

Các IED được xây dựng bằng **C** và thư viện **libiec61850**, mô phỏng quá trình trao đổi dữ liệu với SCADA Server thông qua giao thức **IEC 61850 MMS**.

Các thông số được mô phỏng gồm:

- Điện áp
- Dòng điện
- Công suất tác dụng
- Công suất phản kháng
- Tần số
- Hệ số công suất
- Nhiệt độ dầu máy biến áp
- Vị trí nấc phân áp
- Trạng thái máy cắt
- Trạng thái dao cách ly
- Trạng thái tiếp địa

---

## 🖥️ SCADA Server

`scada-server/` đóng vai trò là trung tâm xử lý dữ liệu của hệ thống.

Các chức năng chính:

- Thu thập dữ liệu từ các IED.
- Xử lý và chuẩn hóa dữ liệu.
- Theo dõi trạng thái thiết bị.
- Phát hiện điều kiện cảnh báo.
- Cung cấp REST API cho HMI và các thành phần khác.
- Tiếp nhận các yêu cầu điều khiển từ HMI.

---

## 🖥️ HMI Web

`hmi-web/` cung cấp giao diện giám sát và điều khiển hệ thống.

Các chức năng chính:

- Đăng nhập hệ thống.
- Phân quyền `Operator / Viewer`.
- Hiển thị thông số vận hành.
- Hiển thị trạng thái các thiết bị.
- Hiển thị cảnh báo.
- Điều khiển đóng/cắt máy cắt.
- Điều khiển tăng/giảm nấc phân áp.
- Ghi nhận lịch sử các lệnh điều khiển.

---

## 📊 Historian & Monitoring

### InfluxDB

`historian-db/` sử dụng **InfluxDB** để lưu trữ dữ liệu time-series từ hệ thống SCADA.

Dữ liệu được lưu phục vụ:

- Theo dõi lịch sử thông số.
- Phân tích biến động.
- Truy vấn dữ liệu theo thời gian.
- Cung cấp dữ liệu cho hệ thống trực quan hóa.

### Grafana

`grafana-server/` sử dụng **Grafana** để xây dựng dashboard giám sát.

Dashboard hiển thị:

- Điện áp.
- Dòng điện.
- Công suất.
- Tần số.
- Nhiệt độ.
- Trạng thái thiết bị.
- Dữ liệu theo thời gian.

---

## 🌐 Gateway & Dispatch Center

### Gateway

`gateway/` mô phỏng gateway truyền thông giữa hệ thống SCADA tại trạm và Trung tâm điều độ.

Mô hình kết nối:

IED  
↓  
SCADA Server  
↓  
Gateway  
↓  
Dispatch Center

Gateway thực hiện vai trò chuyển tiếp dữ liệu và yêu cầu điều khiển giữa hệ thống tại trạm và Trung tâm điều độ.

### Dispatch Center

`dispatch-center/` mô phỏng Trung tâm điều độ, có khả năng:

- Nhận dữ liệu từ trạm.
- Hiển thị trạng thái hệ thống.
- Gửi yêu cầu điều khiển xuống Gateway.

---

## 🔐 Phân vùng mạng OT/IT

Project xây dựng mô hình phân vùng mạng nhằm mô phỏng kiến trúc mạng trong môi trường vận hành công nghiệp.

                    IT Network
                        │
                   ┌────▼────┐
                   │ Gateway │
                   └────┬────┘
                        │
                  OT / Substation
                        │
           ┌────────────┼────────────┐
           │            │            │
          IED       SCADA Server    HMI

Mạng được phân tách thành:

- `substation-net` – mạng OT của trạm.
- `it-net` – mạng phía IT/điều khiển cấp trên.

Việc phân vùng giúp mô phỏng cách tổ chức mạng giữa **hệ thống vận hành OT** và **hệ thống CNTT IT**.

---

## 🏗️ Infrastructure

`infrastructure/` chứa các thành phần phục vụ triển khai hạ tầng.

Project sử dụng:

- **Docker** – đóng gói và triển khai các thành phần.
- **Terraform** – quản lý hạ tầng theo hướng Infrastructure as Code.
- **GNS3** – mô phỏng topology mạng.

Mục tiêu là xây dựng môi trường có thể triển khai lại một cách có cấu trúc và nhất quán.



## 🛠️ Công nghệ sử dụng

| Công nghệ | Vai trò |
|---|---|
| IEC 61850 | Tiêu chuẩn truyền thông trong trạm biến áp số |
| MMS | Trao đổi dữ liệu giữa IED và SCADA |
| GOOSE | Mô phỏng trao đổi sự kiện nhanh |
| libiec61850 | Xây dựng IED mô phỏng |
| C | Phát triển IED Simulation |
| Python | Phát triển SCADA Server |
| Docker | Container hóa hệ thống |
| GNS3 | Mô phỏng mạng |
| Terraform | Infrastructure as Code |
| InfluxDB | Lưu trữ dữ liệu lịch sử |
| Grafana | Giám sát và trực quan hóa |
| Wireshark | Phân tích lưu lượng mạng |

---

## 🚀 Triển khai

Môi trường triển khai được xây dựng theo mô hình container hóa.

Các thành phần chính được triển khai độc lập và kết nối thông qua Docker Network:

substation-net
├── IED131
├── IED171
├── IED172
├── IED112
├── SCADA Server
├── HMI Web
├── InfluxDB
└── Gateway

it-net
└── Dispatch Center

Các script triển khai được đặt trong repository nhằm hỗ trợ khởi tạo và chạy các thành phần của hệ thống.

---

## 🎯 Mục tiêu của Project

Project hướng đến việc kết hợp kiến thức:

- Mạng máy tính.
- Quản trị hệ thống.
- SCADA.
- IEC 61850.
- Docker.
- Infrastructure as Code.
- Giám sát và lưu trữ dữ liệu.

Từ đó xây dựng một **mô hình Digital Substation thu nhỏ** phục vụ nghiên cứu và học tập.

---

## 🏢 Bối cảnh thực tập

Project được phát triển dựa trên quá trình **nghiên cứu tài liệu kỹ thuật và tìm hiểu hệ thống tại Phòng Kỹ thuật – Ban Quản lý Dự án Lưới điện TP.HCM, EVNHCMC**.

Nội dung nghiên cứu tập trung vào:

- Kiến trúc hệ thống SCADA.
- Trạm biến áp kỹ thuật số.
- Tiêu chuẩn IEC 61850.
- IED và giao tiếp giữa các thiết bị.
- Station Bus và Process Bus.
- Hệ thống HMI và giám sát.
- Kết nối giữa trạm và Trung tâm điều độ.

Project là **mô hình mô phỏng phục vụ mục đích nghiên cứu**, không phải hệ thống điều khiển trực tiếp trên lưới điện thực tế.

---

## 👨‍💻 Author

**Lê Xuân Hoàng**

Student Project – Internship at **EVNHCMC**

> Nghiên cứu và mô phỏng hệ thống SCADA trong trạm biến áp kỹ thuật số theo tiêu chuẩn IEC 61850.
