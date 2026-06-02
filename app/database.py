import os
from typing import Any, Optional

import aiosqlite

DB_PATH = os.environ.get("DB_PATH", "data/monitor.db")


async def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS vps_nodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                host TEXT NOT NULL,
                region TEXT DEFAULT '',
                ssh_port INTEGER DEFAULT 22,
                http_url TEXT DEFAULT '',
                is_active BOOLEAN DEFAULT 1,
                remark TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS test_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vps_id INTEGER,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                ping_avg REAL,
                ping_loss REAL,
                tcp_latency REAL,
                http_speed REAL,
                status TEXT,
                exit_ip TEXT,
                error_msg TEXT,
                FOREIGN KEY(vps_id) REFERENCES vps_nodes(id)
            )
            """
        )
        await db.commit()


async def get_all_nodes() -> list[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM vps_nodes ORDER BY id DESC") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def get_node_by_id(node_id: int) -> Optional[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM vps_nodes WHERE id=?", (node_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def add_node(name: str, host: str, region: str, ssh_port: int, http_url: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO vps_nodes (name, host, region, ssh_port, http_url)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, host, region, ssh_port, http_url or ""),
        )
        await db.commit()
        return int(cursor.lastrowid)


async def update_node(node_id: int, name: str, host: str, region: str, ssh_port: int, http_url: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE vps_nodes
            SET name=?, host=?, region=?, ssh_port=?, http_url=?
            WHERE id=?
            """,
            (name, host, region, ssh_port, http_url or "", node_id),
        )
        await db.commit()


async def delete_node(node_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM vps_nodes WHERE id=?", (node_id,))
        await db.execute("DELETE FROM test_results WHERE vps_id=?", (node_id,))
        await db.commit()


async def save_result(result: dict[str, Any]) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO test_results
            (vps_id, ping_avg, ping_loss, tcp_latency, http_speed, status, exit_ip, error_msg)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.get("vps_id"),
                result.get("ping_avg"),
                result.get("ping_loss"),
                result.get("tcp_latency"),
                result.get("http_speed"),
                result.get("status"),
                result.get("exit_ip"),
                result.get("error_msg", ""),
            ),
        )
        await db.commit()


async def get_results_by_node(node_id: int, limit: int = 15) -> list[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT * FROM test_results
            WHERE vps_id=?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (node_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def get_last_result(node_id: int) -> Optional[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT * FROM test_results
            WHERE vps_id=?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (node_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
