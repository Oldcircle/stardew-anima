"""Economy tools — ship items into shipping bin, buy seeds at Pierre's."""

from __future__ import annotations

import time
from typing import Any

from ..world import find_item_slot, parse_inventory
from .farming import _walk_adjacent_to, _player_state, _direction_to_neighbor
from .registry import ToolResult, get_bridge, tool

# Vanilla starter farm: shipping bin sits at roughly (71, 14) just south of the
# farmhouse, near the grass strip. Tile coords; we walk adjacent and interact.
_SHIPPING_BIN = (71, 14)

# Pierre's shop interaction layout (verified live):
#   * Pierre stands behind the counter at (4, 17)
#   * The COUNTER OBJECT occupies (4, 18) — impassable, marked
#     "SeedShop Counter" in furniture_at_tile by StardojoMod
#   * Player stands at (4, 19) one row south, faces NORTH, and interacts.
#     The interact targets the counter tile and opens Pierre's shop menu.
_PIERRE_STAND = (4, 19)
_PIERRE_FACE = "north"


@tool(
    name="ship",
    description=(
        "★ 经济 ★ 把背包里的物品扔进集装箱卖掉（隔天结算）。脚本：1) 自动跨地图回到 Farm "
        "2) 走到集装箱旁 3) 装备物品 4) 投入。"
        "quantity 不传 = 投入该槽位的全部数量。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "item_name": {"type": "string", "description": "物品名"},
            "quantity": {"type": "integer", "minimum": 1, "description": "投入数量；不传 = 全部"},
        },
        "required": ["item_name"],
    },
)
def ship_handler(args: dict[str, Any]) -> ToolResult:
    item_name = args.get("item_name")
    if not item_name:
        return ToolResult(ok=False, summary="缺少 item_name", reason="missing_arg")

    bridge = get_bridge()
    obs = bridge.observe()
    location = obs.get("Player", {}).get("Location", "")

    # 1. ensure on Farm
    if location != "Farm":
        if not bridge.navigate_to("Farm"):
            return ToolResult(ok=False, summary=f"无法从 {location} 回到 Farm", reason="cannot_reach_farm")

    # 2. find item
    inv = parse_inventory(bridge.observe().get("Player", {}).get("Inventory"))
    item = find_item_slot(inv, item_name)
    if item is None:
        return ToolResult(ok=False, summary=f"背包里没有 {item_name}", reason="item_not_found")

    qty = args.get("quantity")
    qty = int(qty) if qty is not None else item.quantity

    # 3. walk to shipping bin
    bx, by = _SHIPPING_BIN
    if not _walk_adjacent_to(bridge, bx, by):
        return ToolResult(ok=False, summary="走不到集装箱", reason="path_blocked")

    # 4. equip and use (drops into bin when facing it)
    bridge.select_slot(item.slot)
    px, py, _, _ = _player_state(bridge)
    facing = _direction_to_neighbor(px, py, bx, by)
    if facing is not None:
        bridge.face(facing)
    # interact = open bin or drop in
    bridge.proxy.interact(facing if facing is not None else 0)

    return ToolResult(
        ok=True,
        summary=f"已把 {qty}× {item.name} 投入集装箱（隔天结算）",
        data={"item": item.name, "quantity": qty, "slot": item.slot},
    )


# ---------------------------------------------------------------------------
# shop_buy — Pierre's general store (seeds, fertilizer, basic supplies)
# ---------------------------------------------------------------------------


@tool(
    name="shop_buy",
    description=(
        "★ 经济 ★ 在 Pierre 的种子店买东西。脚本：1) 跨地图走到 SeedShop 2) 找 Pierre 的柜台 "
        "3) 触发商店菜单 4) 按物品名搜索可买物品 5) 购买指定数量。"
        "目前只支持 Pierre 的店——其他商店暂未封装。"
        "返回购买结果 + 余额。失败原因：钱不够 / 该店不卖该物品 / Pierre 不在（周三/午后）。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "item_name": {"type": "string", "description": "要买的物品名（'Parsnip Seeds' / 'Potato Seeds' 等）"},
            "quantity": {"type": "integer", "minimum": 1, "description": "买几个，默认 1"},
        },
        "required": ["item_name"],
    },
)
def shop_buy_handler(args: dict[str, Any]) -> ToolResult:
    item_name = args.get("item_name")
    if not item_name or not isinstance(item_name, str):
        return ToolResult(ok=False, summary="缺少 item_name", reason="missing_arg")
    qty = int(args.get("quantity") or 1)
    if qty <= 0:
        return ToolResult(ok=False, summary="quantity 必须 ≥ 1", reason="bad_quantity")

    bridge = get_bridge()

    # Direct open via the mod's open_shop API. This bypasses the right-click
    # simulation entirely: no need to walk to the counter, no pause/menu
    # interference, no pixel-math near-misses. The game just opens the menu.
    money_before = int(bridge.observe().get("Player", {}).get("Money", 0))
    resp = bridge._raw(f"open_shop%SeedShop%Pierre", timeout=10)
    if resp is None or resp.strip().lower() not in {"true", "ok"}:
        return ToolResult(
            ok=False,
            summary=f"无法打开 Pierre 的店（mod open_shop 返回 {resp!r}）",
            reason="shop_not_open",
            data={"response": resp},
        )
    time.sleep(0.4)

    obs = bridge.observe()
    menu = obs.get("CurrentMenuData") or {}
    shop_data = menu.get("shopMenuData") or menu.get("ShopMenuData")
    if not shop_data:
        return ToolResult(
            ok=False,
            summary=f"open_shop 返回 true 但 shopMenuData 为空（菜单类型 {menu.get('type', '?')}）",
            reason="shop_not_open",
        )

    # shopMenuData may be either a list of item entries or a dict wrapping
    # one. Normalize.
    if isinstance(shop_data, list):
        items_for_sale = shop_data
    elif isinstance(shop_data, dict):
        items_for_sale = (
            shop_data.get("items")
            or shop_data.get("forSale")
            or shop_data.get("ForSale")
            or []
        )
    else:
        items_for_sale = []
    if not isinstance(items_for_sale, list) or not items_for_sale:
        return ToolResult(
            ok=False,
            summary=f"商店库存为空或解析失败（type={type(shop_data).__name__}）",
            reason="shop_parse_error",
        )

    target_index = None
    target_price = None
    target_label = None
    for idx, entry in enumerate(items_for_sale):
        if not isinstance(entry, dict):
            continue
        name = (
            entry.get("name")
            or entry.get("Name")
            or entry.get("displayName")
            or entry.get("itemName")
            or ""
        )
        if not name:
            continue
        if item_name.lower() == str(name).lower() or item_name.lower() in str(name).lower():
            target_index = idx
            target_price = entry.get("price") or entry.get("Price") or 0
            target_label = name
            break

    if target_index is None:
        bridge.proxy._post_message("exit_menu")
        return ToolResult(
            ok=False,
            summary=f"Pierre 的店没卖 '{item_name}'。在卖的有 {len(items_for_sale)} 种",
            reason="item_not_for_sale",
            data={"sample": [_safe_name(e) for e in items_for_sale[:8] if isinstance(e, dict)]},
        )

    total_cost = int(target_price or 0) * qty
    if total_cost > money_before:
        bridge.proxy._post_message("exit_menu")
        return ToolResult(
            ok=False,
            summary=f"买 {qty}× {target_label} 需要 {total_cost}g，只有 {money_before}g",
            reason="not_enough_money",
            data={"price": target_price, "needed": total_cost, "have": money_before},
        )

    # ActionsAPI.choose_option does `index = index - 1` and treats index 0
    # as "exit menu". So to buy the i-th item, we pass i+1.
    bridge.choose_option(target_index + 1, qty, 0)
    time.sleep(0.5)
    bridge.proxy._post_message("exit_menu")
    time.sleep(0.3)

    after = bridge.observe()
    money_after = int(after.get("Player", {}).get("Money", 0))
    inv = parse_inventory(after.get("Player", {}).get("Inventory"))
    bought = find_item_slot(inv, item_name)
    actual_qty = bought.quantity if bought else 0

    return ToolResult(
        ok=True,
        summary=(
            f"在 Pierre 处买了 {qty}× {target_label}，"
            f"花费 {money_before - money_after}g，余额 {money_after}g"
        ),
        data={
            "item": target_label,
            "requested_quantity": qty,
            "inventory_quantity_after": actual_qty,
            "money_before": money_before,
            "money_after": money_after,
            "spent": money_before - money_after,
        },
    )


def _safe_name(entry: dict) -> str:
    return str(
        entry.get("name") or entry.get("Name") or entry.get("displayName") or entry.get("itemName") or "?"
    )
