# local-to-vps-speedtest-ping-tcp

本項目是一個部署在本地網路中的 VPS 直連測速監控面板，適合 Unraid、OpenWrt、iKuai、旁路由、Passwall / OpenClash / Sing-box 等複雜家庭或工作室網路環境。

它的核心用途是：從你的本地網路出發，測試到多台 VPS 的真實連線品質，包括：

- Ping 平均延遲
- Ping 丟包率
- TCP 連線延遲，預設測 SSH 連接埠 22
- 可選 HTTP 下載速度
- 容器當前公網出口 IP
- 容器預設閘道、DNS、代理環境變數診斷

> 注意：本工具只能在應用層禁用 `HTTP_PROXY`、`HTTPS_PROXY`、`ALL_PROXY` 等代理變數，無法繞過路由器層面的透明代理。如果你的 OpenWrt / Passwall / OpenClash / Sing-box 對容器 IP 做了透明代理，請為容器固定 IP 設定「源 IP 直連」。

---

## 推薦部署方式：交互式一鍵安裝

在 Unraid 終端執行：

```bash
curl -fsSL https://raw.githubusercontent.com/wwintj/local-to-vps-speedtest-ping-tcp/main/install.sh | bash
```

安裝器會詢問：

- 安裝目錄
- Docker 容器名稱
- Docker 鏡像名稱
- Docker 網路，Unraid 通常是 `br0`
- 容器固定 IP，例如 `192.168.8.210`
- Web 端口，bridge 模式使用
- 時區
- 是否清空舊資料

Unraid + br0 模式安裝完成後，一般訪問：

```text
http://192.168.8.210:8000
```

---

## 手動安裝

```bash
git clone https://github.com/wwintj/local-to-vps-speedtest-ping-tcp.git
cd local-to-vps-speedtest-ping-tcp
bash install.sh
```

---

## 更新

進入安裝目錄：

```bash
cd /mnt/user/appdata/local-to-vps-speedtest-ping-tcp
bash update.sh
```

更新腳本會：

1. 嘗試 `git pull`
2. 詢問是否清空資料庫
3. 停止舊容器
4. 重新構建鏡像
5. 啟動新容器

---

## 卸載

```bash
cd /mnt/user/appdata/local-to-vps-speedtest-ping-tcp
bash uninstall.sh
```

卸載腳本會刪除容器，並詢問是否刪除鏡像和安裝目錄。

---

## 使用說明

### 新增 VPS

點擊右上角「新增 VPS」，填寫：

- 節點名稱
- IP 位址或網域名稱
- 地區
- SSH 連接埠，預設 22
- HTTP 測速 URL，可選

新增後會自動進行一次測速。

### 一鍵測速全部 VPS

點擊「一鍵測速全部 VPS」，所有 VPS 會並發測試。測試完成後，列表會按照最新 Ping 從小到大排序。

### 歷史記錄

點擊每個節點後面的「歷史」，可查看最近 15 次測速結果。

---

## Ping / TCP / HTTP 分別代表什麼？

### Ping

使用 ICMP 測試平均延遲和丟包率。部分 VPS 或防火牆可能禁 Ping。

### TCP

預設連線 VPS 的 SSH 連接埠 `22`，用於測試實際 TCP 建連延遲。如果你的 SSH 不是 22，請在新增節點時填寫真實端口。

### HTTP 測速 URL

可選。如果你在 VPS 上放了一個測試文件，例如：

```text
http://your-vps/100MB.test
```

面板可以測試 HTTP 下載速度。

---

## OpenWrt / Passwall / OpenClash 重要提醒

如果你的容器 IP 是：

```text
192.168.8.210
```

請在 OpenWrt / Passwall 中為這個源 IP 設定直連，否則面板測到的可能是代理後的速度，不是真實本地直連品質。

在面板頂部「本地網路診斷」中查看：

- 公網出口 IP
- 預設閘道
- DNS
- 代理變數

如果公網出口 IP 顯示的是代理節點 IP，說明還沒有真正直連。

---

## GitHub 倉庫建議名稱

```text
local-to-vps-speedtest-ping-tcp
```

Docker 容器名和鏡像名也建議保持一致：

```text
local-to-vps-speedtest-ping-tcp
local-to-vps-speedtest-ping-tcp:latest
```
