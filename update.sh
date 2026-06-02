#!/usr/bin/env bash
set -Eeuo pipefail

if [ -f .install.env ]; then
  # shellcheck disable=SC1091
  source .install.env
fi

APP_NAME="${APP_NAME:-local-to-vps-speedtest-ping-tcp}"
INSTALL_DIR="${INSTALL_DIR:-$(pwd)}"
CONTAINER_NAME="${CONTAINER_NAME:-$APP_NAME}"
IMAGE_NAME="${IMAGE_NAME:-$APP_NAME:latest}"
DOCKER_NETWORK="${DOCKER_NETWORK:-br0}"
CONTAINER_IP="${CONTAINER_IP:-192.168.8.210}"
APP_PORT="${APP_PORT:-8000}"
TZ_VALUE="${TZ_VALUE:-Asia/Shanghai}"

cecho() { printf '\033[1;36m%s\033[0m\n' "$*"; }
wecho() { printf '\033[1;33m%s\033[0m\n' "$*"; }
ask_yn() {
  local prompt="$1" default="$2" answer=""
  if [ -r /dev/tty ]; then
    printf "%s [%s]: " "$prompt" "$default" > /dev/tty
    IFS= read -r answer < /dev/tty || true
  fi
  answer="${answer:-$default}"
  case "$answer" in y|Y|yes|YES|Yes) return 0;; *) return 1;; esac
}

cd "$INSTALL_DIR"

if [ -d .git ]; then
  cecho "拉取 GitHub 最新代碼..."
  git pull --ff-only
else
  wecho "當前目錄不是 git 倉庫，跳過 git pull。"
fi

if ask_yn "是否清空 data/monitor.db？" "n"; then
  rm -f "$INSTALL_DIR/data/monitor.db"
fi

cecho "停止舊容器..."
docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true

cecho "重新構建鏡像..."
docker build --no-cache -t "$IMAGE_NAME" "$INSTALL_DIR"

RUN_ARGS=(-d --name "$CONTAINER_NAME" --restart unless-stopped --cap-add NET_RAW -v "$INSTALL_DIR/data:/app/data" -e "TZ=$TZ_VALUE" -e "HTTP_PROXY=" -e "HTTPS_PROXY=" -e "ALL_PROXY=" -e "http_proxy=" -e "https_proxy=" -e "all_proxy=" --health-cmd "curl -f http://127.0.0.1:8000/health || exit 1" --health-interval 30s --health-timeout 5s --health-retries 3 --health-start-period 20s)
if [ "$DOCKER_NETWORK" = "bridge" ]; then
  RUN_ARGS+=(-p "${APP_PORT}:8000")
else
  RUN_ARGS+=(--network "$DOCKER_NETWORK")
  [ -n "$CONTAINER_IP" ] && RUN_ARGS+=(--ip "$CONTAINER_IP")
fi

docker run "${RUN_ARGS[@]}" "$IMAGE_NAME"
sleep 6
docker ps --filter "name=$CONTAINER_NAME"
cecho "更新完成。"
