#!/usr/bin/env bash
set -Eeuo pipefail

APP_NAME="local-to-vps-speedtest-ping-tcp"
DEFAULT_REPO_URL="https://github.com/wwintj/local-to-vps-speedtest-ping-tcp.git"
REPO_URL="${REPO_URL:-$DEFAULT_REPO_URL}"

cecho() { printf '\033[1;36m%s\033[0m\n' "$*"; }
wecho() { printf '\033[1;33m%s\033[0m\n' "$*"; }
eecho() { printf '\033[1;31m%s\033[0m\n' "$*"; }

ask() {
  local prompt="$1"
  local default="$2"
  local answer=""
  if [ -r /dev/tty ]; then
    printf "%s [%s]: " "$prompt" "$default" > /dev/tty
    IFS= read -r answer < /dev/tty || true
  fi
  echo "${answer:-$default}"
}

ask_yn() {
  local prompt="$1"
  local default="$2"
  local answer=""
  if [ -r /dev/tty ]; then
    printf "%s [%s]: " "$prompt" "$default" > /dev/tty
    IFS= read -r answer < /dev/tty || true
  fi
  answer="${answer:-$default}"
  case "$answer" in
    y|Y|yes|YES|Yes) return 0 ;;
    *) return 1 ;;
  esac
}

need_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    eecho "缺少必要命令：$1"
    exit 1
  fi
}

cecho "============================================================"
cecho " local-to-vps-speedtest-ping-tcp 交互式安裝器"
cecho "============================================================"

eedocker="docker"
need_cmd docker

INSTALL_DIR=$(ask "請輸入安裝目錄" "/mnt/user/appdata/${APP_NAME}")
CONTAINER_NAME=$(ask "請輸入 Docker 容器名稱" "$APP_NAME")
IMAGE_NAME=$(ask "請輸入 Docker 鏡像名稱" "${APP_NAME}:latest")
DOCKER_NETWORK=$(ask "請輸入 Docker 網路" "br0")
CONTAINER_IP=$(ask "請輸入容器固定 IP（bridge 模式可留空）" "192.168.8.210")
APP_PORT=$(ask "請輸入 Web 端口（bridge 模式映射用；br0 模式仍訪問容器 IP:8000）" "8000")
TZ_VALUE=$(ask "請輸入時區" "Asia/Shanghai")

CLEAR_DATA="false"
if ask_yn "是否清空舊資料 data/monitor.db？重裝推薦 yes" "y"; then
  CLEAR_DATA="true"
fi

cecho "\n安裝參數："
printf '  安裝目錄: %s\n' "$INSTALL_DIR"
printf '  容器名稱: %s\n' "$CONTAINER_NAME"
printf '  鏡像名稱: %s\n' "$IMAGE_NAME"
printf '  Docker 網路: %s\n' "$DOCKER_NETWORK"
printf '  容器 IP: %s\n' "$CONTAINER_IP"
printf '  Web 端口: %s\n' "$APP_PORT"
printf '  時區: %s\n' "$TZ_VALUE"
printf '  清空舊資料: %s\n' "$CLEAR_DATA"

if [ -r /dev/tty ]; then
  if ! ask_yn "確認開始安裝？" "y"; then
    wecho "已取消。"
    exit 0
  fi
fi

if ! docker network inspect "$DOCKER_NETWORK" >/dev/null 2>&1; then
  eecho "Docker 網路不存在：$DOCKER_NETWORK"
  wecho "Unraid 上通常需要 Settings -> Docker 啟用 custom network，並確認 br0 存在。"
  exit 1
fi

mkdir -p "$INSTALL_DIR"

if [ -f "./Dockerfile" ] && [ -d "./app" ]; then
  cecho "檢測到當前目錄已有項目文件，使用當前目錄同步到安裝目錄。"
  SRC_DIR="$(pwd)"
  if [ "$SRC_DIR" != "$INSTALL_DIR" ]; then
    tar --exclude='./data' --exclude='./.git' -cf - . | (cd "$INSTALL_DIR" && tar -xf -)
  fi
else
  cecho "從 GitHub 下載項目：$REPO_URL"
  if command -v git >/dev/null 2>&1; then
    if [ -d "$INSTALL_DIR/.git" ]; then
      git -C "$INSTALL_DIR" pull --ff-only
    elif [ -z "$(find "$INSTALL_DIR" -mindepth 1 -maxdepth 1 ! -name data ! -name .install.env -print -quit)" ]; then
      tmp_parent="$(dirname "$INSTALL_DIR")"
      tmp_base="$(basename "$INSTALL_DIR")"
      rm -rf "$INSTALL_DIR/.git" 2>/dev/null || true
      git clone "$REPO_URL" "$INSTALL_DIR"
    else
      tmpdir="$(mktemp -d)"
      git clone "$REPO_URL" "$tmpdir"
      tar --exclude='./.git' --exclude='./data' -C "$tmpdir" -cf - . | (cd "$INSTALL_DIR" && tar -xf -)
      rm -rf "$tmpdir"
    fi
  else
    need_cmd curl
    need_cmd tar
    tmpfile="$(mktemp)"
    curl -fsSL "${REPO_URL%.git}/archive/refs/heads/main.tar.gz" -o "$tmpfile"
    tar -xzf "$tmpfile" -C "$INSTALL_DIR" --strip-components=1
    rm -f "$tmpfile"
  fi
fi

mkdir -p "$INSTALL_DIR/data"
if [ "$CLEAR_DATA" = "true" ]; then
  rm -f "$INSTALL_DIR/data/monitor.db"
fi

cat > "$INSTALL_DIR/.install.env" <<ENVEOF
APP_NAME="$APP_NAME"
INSTALL_DIR="$INSTALL_DIR"
CONTAINER_NAME="$CONTAINER_NAME"
IMAGE_NAME="$IMAGE_NAME"
DOCKER_NETWORK="$DOCKER_NETWORK"
CONTAINER_IP="$CONTAINER_IP"
APP_PORT="$APP_PORT"
TZ_VALUE="$TZ_VALUE"
ENVEOF

cecho "停止舊容器（如存在）..."
docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true

cecho "構建 Docker 鏡像..."
docker build -t "$IMAGE_NAME" "$INSTALL_DIR"

RUN_ARGS=(
  -d
  --name "$CONTAINER_NAME"
  --restart unless-stopped
  --cap-add NET_RAW
  -v "$INSTALL_DIR/data:/app/data"
  -e "TZ=$TZ_VALUE"
  -e "HTTP_PROXY="
  -e "HTTPS_PROXY="
  -e "ALL_PROXY="
  -e "http_proxy="
  -e "https_proxy="
  -e "all_proxy="
  --health-cmd "curl -f http://127.0.0.1:8000/health || exit 1"
  --health-interval 30s
  --health-timeout 5s
  --health-retries 3
  --health-start-period 20s
)

if [ "$DOCKER_NETWORK" = "bridge" ]; then
  RUN_ARGS+=( -p "${APP_PORT}:8000" )
else
  RUN_ARGS+=( --network "$DOCKER_NETWORK" )
  if [ -n "$CONTAINER_IP" ]; then
    RUN_ARGS+=( --ip "$CONTAINER_IP" )
  fi
fi

cecho "啟動容器..."
docker run "${RUN_ARGS[@]}" "$IMAGE_NAME"

sleep 6

cecho "容器狀態："
docker ps --filter "name=$CONTAINER_NAME"

if [ "$DOCKER_NETWORK" = "bridge" ]; then
  URL="http://$(hostname -I 2>/dev/null | awk '{print $1}'):${APP_PORT}"
else
  URL="http://${CONTAINER_IP}:8000"
fi

cecho "============================================================"
cecho "安裝完成！"
cecho "Web 面板：$URL"
cecho "============================================================"
wecho "重要提醒：如果你使用 OpenWrt / Passwall / OpenClash / Sing-box，請為容器 IP ${CONTAINER_IP} 設定源 IP 直連，否則測速可能走代理。"
