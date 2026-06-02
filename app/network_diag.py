import os
import subprocess
from typing import Any

import httpx


def run_cmd(cmd: str) -> str:
    try:
        result = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.STDOUT, timeout=5)
        return result.strip()
    except Exception as exc:
        return f"Error: {exc}"


async def get_exit_ip() -> str:
    ip_apis = [
        "https://api.ipify.org?format=json",
        "https://api.ip.sb/jsonip",
        "https://ifconfig.co/json",
    ]
    errors: list[str] = []
    timeout = httpx.Timeout(connect=5.0, read=5.0, write=5.0, pool=5.0)

    async with httpx.AsyncClient(trust_env=False, timeout=timeout) as client:
        for url in ip_apis:
            try:
                resp = await client.get(url)
                resp.raise_for_status()
                data: Any = resp.json()
                ip = data.get("ip") or data.get("ip_addr")
                if ip:
                    return str(ip)
            except Exception as exc:
                errors.append(f"{url}: {exc}")
    return "請求均失敗: " + "; ".join(errors[:2])


async def get_diagnostic_info() -> dict[str, Any]:
    ip_addr = run_cmd("ip -4 addr show eth0 | grep inet | awk '{print $2}'")
    gateway = run_cmd("ip route | grep default")
    dns = run_cmd("cat /etc/resolv.conf | grep nameserver")

    proxy_envs = {key: value for key, value in os.environ.items() if "proxy" in key.lower() and value}
    proxy_status = "未檢測到代理變數（安全）" if not proxy_envs else str(proxy_envs)
    exit_ip = await get_exit_ip()

    return {
        "container_ip": ip_addr,
        "gateway": gateway,
        "dns": dns,
        "proxy_env": proxy_status,
        "exit_ip": exit_ip,
    }
