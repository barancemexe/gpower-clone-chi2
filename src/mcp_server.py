"""MCP katmanı (CONTRACT.md 1.0.0, bölüm 7): tek araç, CLI ile aynı motor ve aynı JSON satırı.

FastMCP yerine alt düzey Server kullanılır: FastMCP tanımadığı alanları sessizce atar ve
tür hatalarını kendi biçiminde döndürür. Burada istek motora olduğu gibi iletilir, bu yüzden
UNKNOWN_PARAM ve INVALID_VALUE yanıtları da CLI ile birebir aynıdır.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp import types  # noqa: E402
from mcp.server.lowlevel import Server  # noqa: E402  (mcp<2 gerekir)
from mcp.server.stdio import stdio_server  # noqa: E402

from engine import FIELDS, TEST, respond  # noqa: E402

TOOL = types.Tool(
    name="power_analysis",
    description=(
        "Ki-kare bağımsızlık (kontenjans tablosu) testi için güç analizi yapar.\n"
        "mode=a-priori: w, alpha, power, df zorunlu; gereken en küçük n_total bulunur.\n"
        "mode=post-hoc: w, alpha, n_total, df zorunlu; ulaşılan power bulunur.\n"
        "mode=sensitivity: alpha, power, n_total, df zorunlu; saptanabilir en küçük w bulunur.\n"
        "mode=criterion: w, power, n_total, df zorunlu; gereken alpha bulunur.\n"
        "mode=compromise: w, beta_alpha_ratio, n_total, df zorunlu; alpha, beta, power bulunur.\n"
        "Moda ait olmayan alan gönderilmemelidir; varsayılan değer yoktur.\n"
        "Yanıt tek satır JSON'dur. Hata yanıtı: {error, code, field}."
    ),
    inputSchema={
        "type": "object",
        "properties": {
            "test": {"type": "string", "enum": [TEST]},
            "mode": {"type": "string", "enum": list(FIELDS)},
            "w": {"type": "number", "description": "Etki büyüklüğü (Cohen w), > 0"},
            "alpha": {"type": "number", "description": "I. tip hata olasılığı, 0-1 arası"},
            "power": {"type": "number", "description": "Hedef güç, 0-1 arası"},
            "n_total": {
                "type": "integer",
                "description": "Bütün grupların toplam örneklemi, >= 2",
            },
            "beta_alpha_ratio": {"type": "number", "description": "beta/alpha oranı, > 0"},
            "df": {"type": "integer", "description": "(satır-1)*(sütun-1), >= 1"},
        },
        "required": ["test", "mode"],
    },
)

server = Server("gpower-clone")


@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [TOOL]


@server.call_tool(validate_input=False)  # doğrulamayı motor yapar
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name != TOOL.name:
        raise ValueError(f"Bilinmeyen araç: {name}")
    return [types.TextContent(type="text", text=respond(arguments)[0])]


async def main() -> None:
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
