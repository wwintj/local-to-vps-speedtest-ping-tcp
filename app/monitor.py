import asyncio
import os
import time
from typing import Any, Optional

import httpx
from ping3 import ping

for key in ["http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"]:
    os.environ.pop(key, None)


async def test_ping(host: str, count: int = 4) -> tuple[Optional[float], float]:
    delays: list[float] = []
    for _ in range(count):
        delay = ping(host, unit="ms", timeout=2)
        if delay is not None and delay is not False:
            delays.append(float(delay))
        await asyncio.sleep(0.25)

    if not delays:
        return None, 100.0
    avg = round(sum(delays) / len(delays), 2)
    loss = round(((count - len(delays)) / count) * 100, 2)
    return avg, loss


async def test_tcp(host: str, port: int) -> Optional[float]:
    start = time.time()
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=3.0)
        writer.close()
        await writer.wait_closed()
        return round((time.time() - start) * 1000, 2)
    except Exception:
        return None


async def test_http_speed(url: str) -> Optional[float]:
    if not url:
        return None

    start_time = time.time()
    downloaded_bytes = 0
    timeout = httpx.Timeout(connect=4.0, read=5.0, write=4.0, pool=4.0)

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=timeout, follow_redirects=True) as client:
            async with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    return None
                async for chunk in response.aiter_bytes():
                    downloaded_bytes += len(chunk)
                    if time.time() - start_time >= 5:
                        break
        duration = max(time.time() - start_time, 0.001)
        return round((downloaded_bytes / 1024 / 1024) / duration, 2)
    except Exception:
        return None


async def run_test_for_node(node: dict[str, Any], exit_ip: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "vps_id": node["id"],
        "ping_avg": None,
        "ping_loss": None,
        "tcp_latency": None,
        "http_speed": None,
        "status": "不可達",
        "exit_ip": exit_ip,
        "error_msg": "",
    }

    ping_avg, ping_loss = await test_ping(node["host"])
    result["ping_avg"] = ping_avg
    result["ping_loss"] = ping_loss

    tcp_ms = await test_tcp(node["host"], int(node.get("ssh_port") or 22))
    result["tcp_latency"] = tcp_ms

    http_url = node.get("http_url") or ""
    if http_url:
        result["http_speed"] = await test_http_speed(http_url)

    if tcp_ms is not None:
        if tcp_ms < 150 and ping_loss == 0:
            result["status"] = "優秀"
        elif tcp_ms < 300 and ping_loss < 20:
            result["status"] = "正常"
        else:
            result["status"] = "較慢/不穩定"
    elif ping_avg is not None:
        result["status"] = "TCP 被阻斷（Ping 通）"
    else:
        result["status"] = "不可達"
        result["error_msg"] = "Ping 和 TCP 均失敗"

    return result
