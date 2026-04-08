"""Social tools — talk_to and give_gift, anima-style.

Important constraint: AI does NOT generate dialogue text. The game produces
all NPC speech. The AI only chooses *who* to talk to and *which option* to
pick when the game presents a branching menu.
"""

from __future__ import annotations

from typing import Any

from ..world import find_item_slot, parse_inventory
from .farming import _walk_adjacent_to, _direction_to_neighbor, _player_state
from .inventory import _equip_by_name
from .registry import ToolResult, get_bridge, tool


def _find_npc(obs: dict, name: str) -> dict | None:
    """Look up an NPC by name in the top-level NPCs list."""
    for n in obs.get("NPCs", []) or []:
        if str(n.get("Name", "")).strip().lower() == name.strip().lower():
            return n
    return None


def _navigate_to_npc(bridge, npc: dict) -> bool:
    """Pathfind across maps to land adjacent to ``npc``.

    Cross-map walks take ~30s of game time during which the NPC may have moved
    along their schedule. After arriving on the right map we re-observe the
    NPCs list and pull the *current* position before the final approach.
    """
    target_loc = npc.get("Location")
    if not target_loc:
        return False

    cur_loc = bridge.observe().get("Player", {}).get("Location")
    if cur_loc != target_loc:
        if not bridge.navigate_chain(target_loc):
            return False

    # Re-fetch the NPC's *current* position now that we're on the right map.
    fresh = bridge.observe()
    name = npc.get("Name")
    fresh_npc = None
    for n in fresh.get("NPCs", []) or []:
        if str(n.get("Name", "")).strip().lower() == str(name).strip().lower():
            fresh_npc = n
            break
    target = fresh_npc or npc
    pos = target.get("Position")
    if not isinstance(pos, list) or len(pos) < 2:
        return False
    if str(target.get("Location", "")) != target_loc:
        # NPC walked off this map between hops; bail
        return False
    try:
        nx = int(pos[0])
        ny = int(pos[1])
    except (TypeError, ValueError):
        return False

    # Update the npc dict in place so the caller's friendship-delta lookup
    # also uses the fresh data.
    npc["Position"] = pos
    if fresh_npc and "Friendship" in fresh_npc:
        npc.setdefault("Friendship", fresh_npc["Friendship"])

    return _walk_adjacent_to(bridge, nx, ny)


@tool(
    name="talk_to",
    description=(
        "和某个 NPC 说话。脚本：1) 在游戏的 NPC 列表里找到他/她当前所在地图 2) 跨地图寻路过去 "
        "3) 走到旁边面对他 4) 触发对话 5) 自动推进所有非分支对话 6) 返回好感度变化。"
        "**对话内容由游戏决定，AI 不写台词**。如果 NPC 弹出了选项菜单，会返回 needs_choice=True，"
        "然后你用 choose_dialog_option 选择。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "npc_name": {"type": "string", "description": "NPC 名（'Abigail' / 'Sebastian' / 'Robin' 等）"}
        },
        "required": ["npc_name"],
    },
)
def talk_to_handler(args: dict[str, Any]) -> ToolResult:
    name = args.get("npc_name")
    if not name or not isinstance(name, str):
        return ToolResult(ok=False, summary="缺少 npc_name 参数", reason="missing_arg")

    bridge = get_bridge()
    obs = bridge.observe()
    npc = _find_npc(obs, name)
    if npc is None:
        return ToolResult(ok=False, summary=f"今天没看到 {name}", reason="npc_not_found")

    friendship_before = int(npc.get("Friendship", 0))

    if not _navigate_to_npc(bridge, npc):
        return ToolResult(
            ok=False,
            summary=f"找到 {name} 在 {npc.get('Location')}，但走不过去",
            reason="path_blocked",
            data={"location": npc.get("Location")},
        )

    # Face the NPC
    px, py, _, _ = _player_state(bridge)
    nx = int(npc["Position"][0])
    ny = int(npc["Position"][1])
    facing = _direction_to_neighbor(px, py, nx, ny)
    if facing is not None:
        bridge.face(facing)

    bridge.proxy.interact(facing if facing is not None else 0)

    # Auto-advance non-branching dialogue. We poll for ~5 cycles, choosing
    # option 0 each time, until the menu closes or a real branching menu shows.
    needs_choice = False
    branch_options: list[str] = []
    for _ in range(8):
        post = bridge.observe()
        menu = post.get("CurrentMenuData") or {}
        menu_type = menu.get("type") or menu.get("MenuType") or ""
        if not menu_type or menu_type.lower() in {"no menu", "none", ""}:
            break
        # If a real choice menu is open (DialogueQuestion / responses present)
        responses = menu.get("responses") or menu.get("Responses")
        if responses and isinstance(responses, list) and len(responses) > 1:
            needs_choice = True
            branch_options = [str(r) for r in responses[:8]]
            break
        # otherwise advance
        bridge.choose_option(0, None, None)

    # Re-read friendship after interaction
    post = bridge.observe()
    npc_after = _find_npc(post, name)
    friendship_after = int(npc_after.get("Friendship", friendship_before) if npc_after else friendship_before)
    delta = friendship_after - friendship_before

    if needs_choice:
        return ToolResult(
            ok=True,
            summary=f"和 {name} 的对话出现了选项，等你 choose_dialog_option",
            data={
                "needs_choice": True,
                "options": branch_options,
                "friendship_delta": delta,
            },
        )

    return ToolResult(
        ok=True,
        summary=f"和 {name} 聊完了，好感 {friendship_before} → {friendship_after} ({'+' if delta >= 0 else ''}{delta})",
        data={
            "needs_choice": False,
            "friendship_before": friendship_before,
            "friendship_after": friendship_after,
            "friendship_delta": delta,
        },
    )


@tool(
    name="give_gift",
    description=(
        "给一个 NPC 送礼物。脚本：1) 装备物品 2) 找到 NPC 当前所在地 3) 跨地图走过去 "
        "4) 把礼物给他 5) 返回反应（喜爱/喜欢/中性/不喜欢/讨厌）和好感度变化。"
        "**注意**：每个 NPC 每周只能收 2 次礼物，生日当天送喜爱礼物效果是 8 倍。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "npc_name": {"type": "string"},
            "item_name": {"type": "string"},
        },
        "required": ["npc_name", "item_name"],
    },
)
def give_gift_handler(args: dict[str, Any]) -> ToolResult:
    npc_name = args.get("npc_name")
    item_name = args.get("item_name")
    if not npc_name or not item_name:
        return ToolResult(ok=False, summary="缺少 npc_name 或 item_name", reason="missing_arg")

    bridge = get_bridge()

    # 1. equip the gift
    equip_res = _equip_by_name(item_name)
    if not equip_res.ok:
        return equip_res

    # 2. find the NPC
    obs = bridge.observe()
    npc = _find_npc(obs, npc_name)
    if npc is None:
        return ToolResult(ok=False, summary=f"今天没看到 {npc_name}", reason="npc_not_found")

    friendship_before = int(npc.get("Friendship", 0))

    # 3. walk to NPC
    if not _navigate_to_npc(bridge, npc):
        return ToolResult(ok=False, summary=f"走不到 {npc_name}", reason="path_blocked")

    # 4. face and interact (game treats interact-with-equipped-item as gift)
    px, py, _, _ = _player_state(bridge)
    nx = int(npc["Position"][0])
    ny = int(npc["Position"][1])
    facing = _direction_to_neighbor(px, py, nx, ny)
    if facing is not None:
        bridge.face(facing)
    bridge.proxy.interact(facing if facing is not None else 0)

    # auto-advance any "you gave X to Y" dialog
    for _ in range(5):
        post = bridge.observe()
        menu = post.get("CurrentMenuData") or {}
        if not (menu.get("type") or menu.get("MenuType")):
            break
        bridge.choose_option(0, None, None)

    post = bridge.observe()
    npc_after = _find_npc(post, npc_name)
    friendship_after = int(npc_after.get("Friendship", friendship_before) if npc_after else friendship_before)
    delta = friendship_after - friendship_before

    # Classify reaction by friendship delta (Stardew gift values)
    if delta >= 80:
        reaction = "loved"
    elif delta >= 45:
        reaction = "liked"
    elif delta >= 20:
        reaction = "neutral"
    elif delta >= 0:
        reaction = "neutral"
    elif delta >= -20:
        reaction = "disliked"
    else:
        reaction = "hated"

    return ToolResult(
        ok=True,
        summary=f"送 {item_name} 给 {npc_name}：{reaction}（好感 {'+' if delta >= 0 else ''}{delta}）",
        data={
            "reaction": reaction,
            "friendship_before": friendship_before,
            "friendship_after": friendship_after,
            "friendship_delta": delta,
        },
    )


# Keep the low-level escape hatches for menus the high-level wrappers don't cover.

@tool(
    name="interact_in_direction",
    description=(
        "**Escape hatch** — 与前方瓦片上的对象交互（开告示牌/捡地上物品/打开未封装的菜单）。"
        "对话/送礼请用 talk_to 和 give_gift。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "direction": {"type": "string", "enum": ["north", "east", "south", "west"]}
        },
        "required": ["direction"],
    },
)
def interact_handler(args: dict[str, Any]) -> ToolResult:
    from ..bridge.proxy import parse_direction

    direction = args.get("direction")
    if direction is None:
        return ToolResult(ok=False, summary="缺少 direction", reason="missing_arg")
    try:
        d = parse_direction(direction)
    except ValueError as e:
        return ToolResult(ok=False, summary=str(e), reason="bad_direction")

    bridge = get_bridge()
    bridge.interact(d)
    obs = bridge.observe()
    menu = obs.get("CurrentMenuData") or {}
    menu_type = menu.get("type") or menu.get("MenuType")
    details = menu.get("Details") or menu.get("details") or ""
    if menu_type and menu_type.lower() not in {"no menu", "none"}:
        return ToolResult(ok=True, summary=f"打开了菜单 {menu_type} {details}".strip(), data={"menu_type": menu_type})
    return ToolResult(ok=True, summary="完成交互（无菜单）")


@tool(
    name="choose_dialog_option",
    description=(
        "在已经打开的对话/菜单里选一个选项。用于：1) talk_to 返回 needs_choice=True 后的对话分支选择 "
        "2) 商店买卖菜单 3) Robin 建造菜单等。option 是 0 起的序号。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "option": {"type": "integer", "minimum": 0},
            "quantity": {"type": "integer", "minimum": 0},
        },
        "required": ["option"],
    },
)
def choose_option_handler(args: dict[str, Any]) -> ToolResult:
    try:
        option = int(args["option"])
    except (KeyError, TypeError, ValueError):
        return ToolResult(ok=False, summary="option 必须是整数", reason="missing_arg")
    quantity = args.get("quantity")
    qty = int(quantity) if quantity is not None else None
    get_bridge().choose_option(option, qty, None)
    return ToolResult(ok=True, summary=f"选择了选项 {option}")
