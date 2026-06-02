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

cecho() { printf '\033[1;36m%s\033[0m\n' "$*"; }
wecho() { printf '\033[1;33m%s\033[0m\n' "$*"; }

cecho "停止並刪除容器：$CONTAINER_NAME"
docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true

if [ -r /dev/tty ]; then
  printf "是否刪除鏡像 %s？[y/N]: " "$IMAGE_NAME" > /dev/tty
  read -r ans < /dev/tty || true
  case "$ans" in y|Y|yes|YES|Yes) docker rmi "$IMAGE_NAME" >/dev/null 2>&1 || true;; esac

  printf "是否徹底刪除安裝目錄 %s？如確認請輸入 DELETE: " "$INSTALL_DIR" > /dev/tty
  read -r confirm < /dev/tty || true
  if [ "$confirm" = "DELETE" ]; then
    rm -rf "$INSTALL_DIR"
    cecho "已刪除安裝目錄。"
  else
    wecho "已保留安裝目錄。"
  fi
else
  wecho "非互動模式：已刪除容器，保留鏡像與目錄。"
fi
