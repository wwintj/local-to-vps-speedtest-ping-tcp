import asyncio
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.database import (
    add_node,
    delete_node,
    get_all_nodes,
    get_last_result,
    get_node_by_id,
    get_results_by_node,
    init_db,
    save_result,
    update_node,
)
from app.monitor import run_test_for_node
from app.network_diag import get_diagnostic_info

app = FastAPI(title="Local to VPS Speedtest Ping TCP")
templates = Jinja2Templates(directory="app/templates")
scheduler = AsyncIOScheduler()


class NodeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    host: str = Field(min_length=1, max_length=255)
    region: str = ""
    ssh_port: int = 22
    http_url: str = ""


class NodeUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    host: str = Field(min_length=1, max_length=255)
    region: str = ""
    ssh_port: int = 22
    http_url: str = ""


@app.on_event("startup")
async def startup_event() -> None:
    await init_db()
    scheduler.add_job(scheduled_monitor, "interval", minutes=15, id="scheduled_monitor", replace_existing=True)
    scheduler.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)


async def scheduled_monitor() -> None:
    nodes = await get_all_nodes()
    diag = await get_diagnostic_info()
    exit_ip = diag.get("exit_ip", "Unknown")
    for node in nodes:
        if node.get("is_active"):
            result = await run_test_for_node(node, exit_ip)
            await save_result(result)


def sort_nodes_by_last_ping(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def sort_key(node: dict[str, Any]) -> tuple[float, float, str]:
        last = node.get("last_result") or {}
        try:
            ping = float(last.get("ping_avg"))
        except (TypeError, ValueError):
            ping = float("inf")
        try:
            tcp = float(last.get("tcp_latency"))
        except (TypeError, ValueError):
            tcp = float("inf")
        return ping, tcp, str(node.get("name") or "")

    return sorted(nodes, key=sort_key)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/diagnostics")
async def api_get_diagnostics() -> dict[str, Any]:
    return await get_diagnostic_info()


@app.get("/api/nodes")
async def api_get_nodes() -> list[dict[str, Any]]:
    nodes = await get_all_nodes()
    for node in nodes:
        node["last_result"] = await get_last_result(node["id"])
    return sort_nodes_by_last_ping(nodes)


@app.post("/api/nodes")
async def api_add_node(node: NodeCreate) -> dict[str, Any]:
    node_id = await add_node(node.name, node.host, node.region, node.ssh_port, node.http_url)
    created_node = await get_node_by_id(node_id)
    if not created_node:
        return {"status": "error", "message": "Node creation failed"}

    diag = await get_diagnostic_info()
    result = await run_test_for_node(created_node, diag.get("exit_ip", "Unknown"))
    await save_result(result)
    return {"status": "success", "node_id": node_id, "test_result": result}


@app.put("/api/nodes/{node_id}")
async def api_update_node(node_id: int, node: NodeUpdate) -> dict[str, str]:
    await update_node(node_id, node.name, node.host, node.region, node.ssh_port, node.http_url)
    return {"status": "success"}


@app.delete("/api/nodes/{node_id}")
async def api_delete_node(node_id: int) -> dict[str, str]:
    await delete_node(node_id)
    return {"status": "success"}


@app.post("/api/test/{node_id}")
async def api_test_node(node_id: int) -> dict[str, Any]:
    node = await get_node_by_id(node_id)
    if not node:
        return {"error": "Node not found"}

    diag = await get_diagnostic_info()
    result = await run_test_for_node(node, diag.get("exit_ip", "Unknown"))
    await save_result(result)
    return result


@app.post("/api/test-all")
async def api_test_all_nodes() -> dict[str, Any]:
    nodes = await get_all_nodes()
    diag = await get_diagnostic_info()
    exit_ip = diag.get("exit_ip", "Unknown")

    async def run_and_save(node: dict[str, Any]) -> dict[str, Any]:
        result = await run_test_for_node(node, exit_ip)
        await save_result(result)
        return {
            "id": node["id"],
            "name": node["name"],
            "host": node["host"],
            "status": result.get("status"),
            "ping_avg": result.get("ping_avg"),
            "tcp_latency": result.get("tcp_latency"),
        }

    active_nodes = [node for node in nodes if node.get("is_active")]
    results = await asyncio.gather(*(run_and_save(node) for node in active_nodes))
    return {"status": "success", "count": len(results), "results": results}


@app.get("/api/results/{node_id}")
async def api_get_results(node_id: int) -> list[dict[str, Any]]:
    return await get_results_by_node(node_id)
