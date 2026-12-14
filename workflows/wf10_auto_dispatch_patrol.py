#!/usr/bin/env python3
"""
WF10: Autonomous Agent Patrol & Idle Auto-Dispatcher (智能派单巡逻官 · 谁空着就给谁派活).

Continuously patrols all 4 collaboration agents (`antigravity`, `codex`, `grokbot`, `grokbot2`)
and local workflow engines so NO capable agent sits idle while high-ROI work is waiting:

1) Real-Time Agent Workload & Heartbeat Audit:
   - Refreshes `antigravity` live heartbeat from actual running local engines (WF3/WF4/WF5/WF6/Disk).
   - Detects genuinely IDLE agents (no running job, no fresh in_progress task) vs BUSY vs STALE/OFFLINE (>8h).
2) Automatic Idle Task Assignment (from Kanban `todo` OR `config/wf10_standby_pool.json`):
   - `codex` (OpenAI Codex CLI on this PC):
       * Automatically picks up eligible `todo` / `in_progress` Codex tasks OR pulls the next unstarted
         high-ROI deliverable from `wf10_standby_pool.json` (e.g., Batch #1/#2 V3 listing packs & VN scripts).
       * Actually invokes local `codex.exe exec` asynchronously (max 1 concurrent, daily cap default 6)
         and lands deliverables into `review` (待验收) per AGENTS.md cross-QA rules!
   - `antigravity` (Local GPU 4080 & Chrome Automation):
       * Triggers WF5 when `ready_to_upload > 0` and idle; flags pending `review` items for QA.
   - `grokbot` & `grokbot2`:
       * Ensures each always has a fresh priority task ready in `tri_agent_hub/dispatch_queue/`
         (auto-pulling from standby pool when empty) and posts rate-limited wakeup nudges (max 1 per 2h).
       * Flags stale `in_progress` tasks (>8h with no heartbeat) for boss/patrol reassignment.
3) Strict Guardrails:
   - Max 1 concurrent Codex execution; daily auto-dispatch budget cap (default 6/day).
   - Standby tasks are strictly safe offline asset/copy/script/QA work (NEVER live ad spend or checkout).
   - Zero noisy spam: silent heartbeat updates, rate-limited chat nudges, full telemetry in `config/wf10_patrol_state.json`.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
HUB_DIR = ROOT / "tri_agent_hub"
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(HUB_DIR))
import silent_win  # noqa: F401
import disk_janitor
import hub_core as core

STATE_PATH = ROOT / "config/wf10_patrol_state.json"
POOL_PATH = ROOT / "config/wf10_standby_pool.json"
CODEX_LOCK_FILE = ROOT / "config/wf10_codex_active.json"
OUTREACH_LEDGER = ROOT / "config/outreach_ledger.json"

DEFAULT_STANDBY_POOL: list[dict] = [
    {
        "key": "b1_glass_eraser_v3_pack",
        "owner": "codex",
        "priority": "high",
        "channel": "sourcing",
        "title": "【Batch#1 备货上架包】浴室玻璃水垢魔力擦 (YUJIAO同款 ¥0.96) V3 越南语 listing + 5主图提示词 + 6套15秒脚本",
        "spec": (
            "为第一批排名 #1 爆品「浴室玻璃水垢魔力擦（无手柄长方形金刚砂三层海绵块，对标 FastMoss 1737446289758061936，1块39K / 2块69K₫，1688 义乌梦响 ¥0.96）」"
            "严格按 d:\\tk视频工作站\\tri_agent_hub\\shared_files\\LISTING_TEMPLATE_V1.md 在 "
            "d:\\tk视频工作站\\tri_agent_hub\\shared_files\\ready_to_upload\\glass_limescale_eraser_v3\\ 下生成：\n"
            "1) listing.json（含完整越南语爆款SEO标题、3个阶梯SKU：1块39K/2块69K/4块119K、卖点、规格）；\n"
            "2) detail_copy_vi.txt（高转化越南语详情页文案）；\n"
            "3) image_prompts_5main.md（5张V3杂志级主图提示词，严禁液体喷雾，锁定长方形三层金刚砂海绵块）；\n"
            "4) scripts_6x15s_vi.md（6套15秒越南语GMV Max爆款脚本，前3秒强痛点水垢对比钩子）。\n"
            "完成后自查零中文乱码与参数准确性，并提交 review 待验收！"
        ),
    },
    {
        "key": "b2_100w_cable_v3_pack",
        "owner": "codex",
        "priority": "high",
        "channel": "sourcing",
        "title": "【Batch#2 备货上架包】100W 液态硅胶 LED 快充线 (励图 ¥1.95/40g) V3 越南语 listing + 5主图提示词 + 6套15秒脚本",
        "spec": (
            "为第二批排名 #1 爆品「100W 液态硅胶带 LED 指示灯快充数据线（对标 FastMoss 1737469034732750057，USB-C 1m 58.9K / 1.5m 62.3K / C-C 1.5m 69K₫，1688 东莞励图 ¥1.95-¥2.25，40g）」"
            "在 d:\\tk视频工作站\\tri_agent_hub\\shared_files\\ready_to_upload\\liquid_silicone_100w_cable_v3\\ 下生成：\n"
            "1) listing.json（含越南语3C类目高转化标题与4个主力SKU组合）；\n"
            "2) detail_copy_vi.txt；\n"
            "3) image_prompts_5main.md（突出加粗亲肤液态硅胶线身 + LED 充电/断电呼吸灯 + 100W快充）；\n"
            "4) scripts_6x15s_vi.md（6套15秒越南语GMV Max脚本）。完成后交 review 待验收！"
        ),
    },
    {
        "key": "b2_drain_core_v3_pack",
        "owner": "codex",
        "priority": "high",
        "channel": "sourcing",
        "title": "【Batch#2 备货上架包】硅胶防臭地漏芯三件套 (旭顺 ¥0.85/60g) V3 越南语 listing + 5主图提示词 + 6套15秒脚本",
        "spec": (
            "为第二批排名 #2 爆品「硅胶防臭地漏芯三件套（地漏芯+变径圈+滤网，通配32-75mm下水道，对标 FastMoss 1738228699750434122，1套43.5K / 2套装77K₫，1688 义乌旭顺 ¥0.85）」"
            "在 d:\\tk视频工作站\\tri_agent_hub\\shared_files\\ready_to_upload\\silicone_drain_core_v3\\ 下生成完整 V3 上架包：\n"
            "listing.json + detail_copy_vi.txt + image_prompts_5main.md + scripts_6x15s_vi.md（突出3秒免工具直插、防臭防蟑螂防返水），完成后交 review 待验收！"
        ),
    },
    {
        "key": "b1_pu_applicator_v3_pack",
        "owner": "codex",
        "priority": "high",
        "channel": "sourcing",
        "title": "【Batch#1 备货上架包】PU 皮防晒/身体乳涂抹器 (ROAS 4.65) V3 越南语 listing + 5主图提示词 + 6套15秒脚本",
        "spec": (
            "为第一批高 ROAS 爆品「PU 皮防晒/身体乳涂抹器（10×15cm 扁平椭圆白色光滑防水 PU 皮面 + 背面黄色/红色/绿色带弹力手带，对标 FastMoss 1736735229475325194，单件69K / 3色155K₫，1688 凯忠 ¥3.20）」"
            "在 d:\\tk视频工作站\\tri_agent_hub\\shared_files\\ready_to_upload\\pu_body_lotion_applicator_v3\\ 下生成完整 V3 上架包："
            "listing.json + detail_copy_vi.txt + image_prompts_5main.md（严禁手套款，锁定椭圆手带 PU 扑，主打 không hao kem 不吃乳 / không dính tay 不脏手）+ scripts_6x15s_vi.md，完成后交 review 待验收！"
        ),
    },
    {
        "key": "b1_solid_air_freshener_v3_pack",
        "owner": "codex",
        "priority": "normal",
        "channel": "sourcing",
        "title": "【Batch#1 备货上架包】70g 固体香薰膏 (买2送2=4盒装 99K₫) V3 越南语 listing + 5主图提示词 + 6套15秒脚本",
        "spec": (
            "为第一批爆品「70g 固体空气清新香薰膏（买2送2=4盒组合 99K₫ / 6盒 139K₫，主打法式花香/柠檬/薰衣草，对标 FastMoss 1734692768729564890，1688 泽沔 ¥0.32/盒）」"
            "在 d:\\tk视频工作站\\tri_agent_hub\\shared_files\\ready_to_upload\\solid_air_freshener_70g_v3\\ 下生成完整 V3 上架包："
            "listing.json + detail_copy_vi.txt + image_prompts_5main.md + scripts_6x15s_vi.md，完成后交 review 待验收！"
        ),
    },
    {
        "key": "b2_rib_comb_v3_pack",
        "owner": "codex",
        "priority": "normal",
        "channel": "sourcing",
        "title": "【Batch#2 备货上架包】镂空排骨高颅顶蓬松按摩梳 (ROAS 4.38) V3 越南语 listing + 5主图提示词 + 6套15秒脚本",
        "spec": (
            "为第二批高 ROAS 爆品「镂空排骨高颅顶蓬松按摩梳（对标 FastMoss 1737690952415020106，1把49K / 2把装89K₫，1688 义乌粤南 ¥2.47 / 檀风 ¥3.30）」"
            "在 d:\\tk视频工作站\\tri_agent_hub\\shared_files\\ready_to_upload\\vented_rib_volumizing_comb_v3\\ 下生成完整 V3 上架包："
            "listing.json + detail_copy_vi.txt + image_prompts_5main.md + scripts_6x15s_vi.md，完成后交 review 待验收！"
        ),
    },
    {
        "key": "core4_affiliate_outreach_scripts_v2",
        "owner": "codex",
        "priority": "normal",
        "channel": "scripts",
        "title": "【达人高回复话术库迭代】4大主力品 + 6大新品 差异化越南语达人邀约/申样催拍话术 (防同质化降权重)",
        "spec": (
            "针对当前 WF3 累计建联已破 2,700+ 位达人，请输出一份可直接被 WF3/WF6 读取的差异化越南语话术库文件 "
            "d:\\tk视频工作站\\tri_agent_hub\\shared_files\\affiliate_scripts_v2_vi.json：\n"
            "- 为现有4主力品（银丝洗碗布、淡紫双头修眉刀、椭圆洗脸扑、7mm笔记本支架）和6大新品（水垢擦、100W快充线、硅胶地漏芯、PU涂抹器、70g香薰膏、排骨梳）各写 3 版口语化自然越南语邀约话术（<=240字符，突出平阳仓24h极速发+15%高佣+免费寄样+爆单实证）以及 2 版申样签收后催拍话术。\n"
            "完成后交 review 待验收！"
        ),
    },
    {
        "key": "grokbot1_sponge_fresh_urls",
        "owner": "grokbot",
        "priority": "high",
        "channel": "sourcing",
        "title": "【洗脸扑视频源片补血 + Batch#1/#2 爆款源视频采集】帮洗脸扑解除防雷同熔断并预备新品素材池",
        "spec": (
            "当前洗脸扑 (oval_face_sponge_vn) 过审 118/120 卡在防雷同熔断（仅剩 17 条独立源片）。"
            "请从 FastMoss / TikTok 越南区为 oval_face_sponge_vn 追加 15 条全新不重复高播放带货视频 URL 写入 "
            "d:\\tk视频工作站\\products\\oval_face_sponge_vn\\raw_videos\\urls.txt（WF4 事件监听将在 30 秒内自动唤醒补满 120/120！），"
            "并顺手整理水垢擦/100W快充线/防臭地漏芯各 15 条高 ROAS 原视频链接写入 shared_files/new_sku_urls.md。"
        ),
    },
    {
        "key": "grokbot2_batch2_crossborder_test",
        "owner": "grokbot2",
        "priority": "high",
        "channel": "sourcing",
        "title": "【跨境店 jackcao 零备货5天测品】优先上架 Batch#2 前2名：100W液态硅胶快充线 + 硅胶防臭地漏芯",
        "spec": (
            "第二批选品已完成 1688 详情页核价，请在跨境测品店 jackcao (7494941859874899251) 优先零备货上架测5天点击与自然转化：\n"
            "1) 100W 液态硅胶 LED 快充线（1688 东莞励图 627203191979 ¥1.95/¥2.25 40g，卖 58.9K/69K₫，保本 ROI 1.68）；\n"
            "2) 硅胶防臭地漏芯三件套（1688 义乌旭顺 620751077149 ¥0.85 60g，卖 43.5K/77K₫，保本 ROI 1.68，挂 15% 公开佣金抢 0% 佣金跨境对手达人）。\n"
            "上架后刷新页面核验商品ID、价格、佣金、在售状态并交 review 验收！"
        ),
    },
]


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        # CRITICAL: On Windows, os.kill(pid, 0) calls TerminateProcess(pid, 0) and KILLS the target!
        import ctypes
        try:
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return k32.GetLastError() == 5
            code = ctypes.c_ulong()
            ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
            k32.CloseHandle(h)
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _now_ts() -> float:
    return time.time()


def _parse_ts(s: str) -> float:
    if not s:
        return 0.0
    try:
        return time.mktime(time.strptime(s[:19], "%Y-%m-%d %H:%M:%S"))
    except Exception:
        return 0.0


def load_standby_pool() -> list[dict]:
    if not POOL_PATH.exists():
        POOL_PATH.parent.mkdir(parents=True, exist_ok=True)
        POOL_PATH.write_text(json.dumps(DEFAULT_STANDBY_POOL, ensure_ascii=False, indent=2), encoding="utf-8")
        return list(DEFAULT_STANDBY_POOL)
    try:
        data = json.loads(POOL_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            # Ensure any new default keys exist without overwriting user-edited entries
            seen = {it.get("key") for it in data if isinstance(it, dict)}
            added = False
            for d in DEFAULT_STANDBY_POOL:
                if d["key"] not in seen:
                    data.append(d)
                    added = True
            if added:
                save_standby_pool(data)
            return data
    except Exception:
        pass
    return list(DEFAULT_STANDBY_POOL)


def save_standby_pool(pool: list[dict]):
    POOL_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = POOL_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(pool, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, POOL_PATH)


def add_standby_item(owner: str, title: str, spec: str, priority: str = "normal", channel: str = "general") -> dict:
    pool = load_standby_pool()
    key = f"custom_{int(time.time())}_{len(pool)}"
    item = {
        "key": key,
        "owner": core._norm_agent(owner),
        "priority": priority,
        "channel": channel,
        "title": title.strip(),
        "spec": spec.strip(),
        "dispatched_task_id": None,
    }
    pool.append(item)
    save_standby_pool(pool)
    return {"ok": True, "item": item}


def _load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_state(st: dict):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(st, ensure_ascii=False, indent=2)
    tmp = STATE_PATH.with_suffix(".tmp")
    for _ in range(6):
        try:
            tmp.write_text(payload, encoding="utf-8")
            os.replace(tmp, STATE_PATH)
            return
        except PermissionError:
            time.sleep(0.05)
    try:
        STATE_PATH.write_text(payload, encoding="utf-8")
    except Exception:
        pass


def _is_codex_busy() -> tuple[bool, dict]:
    if not CODEX_LOCK_FILE.exists():
        return False, {}
    try:
        info = json.loads(CODEX_LOCK_FILE.read_text(encoding="utf-8"))
        pid = int(info.get("pid") or 0)
        started = float(info.get("started_ts") or 0)
        if pid > 0 and _pid_alive(pid) and (time.time() - started) < 600:
            return True, info
    except Exception:
        pass
    CODEX_LOCK_FILE.unlink(missing_ok=True)
    return False, {}


def _run_codex_task_async(task_id: int, title: str, spec: str, channel: str = "general"):
    """Execute an existing Kanban task via local `codex.exe exec`, updating heartbeat & delivering to `review`."""
    codex_exe = core.find_codex_exe()
    if not codex_exe:
        core.update_task(task_id, status="blocked", actor="codex", result="未找到本机 codex.exe", channel=channel, post_update=True)
        return

    def _worker():
        out_file = HUB_DIR / f"_codex_patrol_{task_id}.txt"
        brief = core.build_context_brief(channel=channel, msg_limit=8)
        prompt = (
            f"{brief}\n\n"
            f"=== 【WF10 智能派单巡逻官自动派活 · 任务 #{task_id}】 ===\n"
            f"任务标题：{title}\n"
            f"详细要求：\n{spec}\n\n"
            f"严格遵守 AGENTS.md 规范：所有产出文件落地到指定路径并自检通过后，用清晰简洁中文汇报产出路径、关键指标与自检结果。"
        )
        cmd = [
            codex_exe, "exec",
            "--skip-git-repo-check",
            "-c", "mcp_servers.node_repl.enabled=false",
            "-c", "model_reasoning_effort=medium",
            "-C", str(ROOT),
            "-o", str(out_file),
            prompt,
        ]
        popen_kwargs: dict = {}
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        proc = None
        try:
            core.record_heartbeat("codex", f"正在自动执行任务 #{task_id}: {title[:26]}", task_id=task_id)
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                **popen_kwargs,
            )
            CODEX_LOCK_FILE.write_text(
                json.dumps({"pid": proc.pid, "task_id": task_id, "title": title, "started_ts": time.time(), "started_at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False),
                encoding="utf-8",
            )
            stdout_txt, _ = proc.communicate(timeout=480)
            reply = ""
            if out_file.exists():
                reply = out_file.read_text(encoding="utf-8", errors="replace").strip()
                out_file.unlink(missing_ok=True)
            if not reply:
                reply = (stdout_txt or "").strip()[-2000:]
            ok = proc.returncode == 0 and bool(reply)
            # Deliver to `review` per AGENTS.md cross-QA rule!
            final_status = "review" if ok else "blocked"
            core.update_task(
                task_id,
                status=final_status,
                actor="codex",
                result=(f"[WF10 自动巡逻派单交付 · 待验收]\n{reply}" if ok else f"[Codex 执行异常 rc={proc.returncode}]\n{reply}")[:3500],
                channel=channel,
                post_update=True,
            )
            core.record_heartbeat("codex", f"已完成 #{task_id} 交验收，待命接下一单" if ok else f"#{task_id} 执行受阻", task_id=task_id)
        except subprocess.TimeoutExpired:
            if proc:
                try:
                    proc.kill()
                except Exception:
                    pass
            core.update_task(task_id, status="blocked", actor="codex", result="[WF10] Codex 执行超时 (480s)", channel=channel, post_update=True)
            core.record_heartbeat("codex", f"#{task_id} 超时待查", task_id=task_id)
        except Exception as exc:
            core.update_task(task_id, status="blocked", actor="codex", result=f"[WF10] Codex 执行错误: {exc}", channel=channel, post_update=True)
            core.record_heartbeat("codex", "空闲待命", task_id=None)
        finally:
            CODEX_LOCK_FILE.unlink(missing_ok=True)

    threading.Thread(target=_worker, daemon=True).start()


def _hub_workflows_status() -> dict:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8799/api/workflows/status", timeout=4) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return {}


def _outreach_count() -> int:
    if not OUTREACH_LEDGER.exists():
        return 0
    try:
        ld = json.loads(OUTREACH_LEDGER.read_text(encoding="utf-8"))
        return int(ld.get("total_invited") or len(ld.get("invited_handles") or []))
    except Exception:
        return 0


def _write_dispatch_ticket(agent: str, task_id: int, title: str, spec: str) -> Path:
    q_dir = HUB_DIR / "dispatch_queue"
    q_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    tp = q_dir / f"{agent}_patrol_task_{task_id}.md"
    tp.write_text(
        f"# 🧭 WF10 智能巡逻官自动派单 · 任务 #{task_id}\n"
        f"- 接收 Agent: `{agent}`\n"
        f"- 派发时间: `{stamp}`\n"
        f"- 任务标题: {title}\n"
        f"- 执行要求:\n{spec}\n"
        f"- 完成后请提交验收: `python d:\\tk视频工作站\\tri_agent_hub\\hub_cli.py task-update --id {task_id} --status review --actor {agent} --result \"交付说明\"`\n",
        encoding="utf-8",
    )
    return tp


def _agent_snapshot(tasks: list[dict], hbs: dict, wf_status: dict, stale_hours: float = 8.0) -> dict:
    """Compute real-time busy / idle / stale status for all 4 agents."""
    now = _now_ts()
    codex_busy, codex_lock = _is_codex_busy()
    wfs = (wf_status.get("workflows") or {})
    wf4_state = wf_status.get("wf4_state") or {}
    outreach_n = _outreach_count()
    d_stat = disk_janitor._drive_stats(ROOT)

    # Active local engines summary for Antigravity
    running_engines = [k.upper() for k in ("wf1", "wf2", "wf3", "wf4", "wf5", "wf6", "wf7", "wf8", "wf9") if (wfs.get(k) or {}).get("running")]
    wf4_mode = wf4_state.get("active_sku") or "idle"

    out = {}
    for ag in ("antigravity", "codex", "grokbot", "grokbot2"):
        my_tasks = [t for t in tasks if t["owner"] == ag]
        todos = [t for t in my_tasks if t["status"] == "todo"]
        in_prog = [t for t in my_tasks if t["status"] == "in_progress"]
        reviews = [t for t in my_tasks if t["status"] == "review"]
        blocked = [t for t in my_tasks if t["status"] == "blocked"]
        done_cnt = sum(1 for t in my_tasks if t["status"] == "done")
        hb = hbs.get(ag) or {}

        # Detect stale in_progress tasks (no update for > stale_hours)
        stale_tasks = [t for t in in_prog if (now - _parse_ts(t.get("updated_at", ""))) > stale_hours * 3600]
        fresh_in_prog = [t for t in in_prog if t not in stale_tasks]

        if ag == "antigravity":
            busy = any((wfs.get(k) or {}).get("running") for k in ("wf1", "wf2", "wf3", "wf5", "wf6", "wf7", "wf8")) or (
                (wfs.get("wf4") or {}).get("running") and wf4_mode not in ("smart_idle", "idle", "disk_paused")
            )
            state_label = "busy" if busy else "idle"
            detail = (
                f"引擎:{','.join(running_engines) or '待命'} · WF4:{wf4_mode} · 建联:{outreach_n} · D盘:{d_stat['free_gb']}GB"
            )
        elif ag == "codex":
            if codex_busy:
                state_label = "busy"
                detail = f"Codex CLI 执行中 PID {codex_lock.get('pid')} · 任务 #{codex_lock.get('task_id')}"
            elif fresh_in_prog:
                state_label = "busy"
                detail = f"进行中 #{fresh_in_prog[0]['id']}: {fresh_in_prog[0]['title'][:28]}"
            else:
                state_label = "idle"
                detail = f"空闲待派单（可自动唤醒 codex.exe · 已完 {done_cnt} 单）"
        else:
            if hb.get("online") and fresh_in_prog:
                state_label = "busy"
                detail = f"在线执行 #{fresh_in_prog[0]['id']}: {fresh_in_prog[0]['title'][:28]}"
            elif stale_tasks and not hb.get("online"):
                state_label = "stale"
                detail = f"离线超时（{len(stale_tasks)}单超{int(stale_hours)}h未动 · 待派{len(todos)}单）"
            elif not hb.get("online") and (todos or in_prog):
                state_label = "waiting_offline"
                detail = f"未上报心跳 · 队列积压 {len(todos)}待办/{len(in_prog)}进行中"
            else:
                state_label = "idle"
                detail = f"空闲（0进行中 · {len(todos)}待办）"

        out[ag] = {
            "state": state_label,
            "detail": detail,
            "online": bool(hb.get("online")) or (ag == "antigravity") or (ag == "codex" and codex_busy),
            "todo_count": len(todos),
            "in_progress_count": len(in_prog),
            "fresh_in_progress_count": len(fresh_in_prog),
            "stale_count": len(stale_tasks),
            "review_count": len(reviews),
            "blocked_count": len(blocked),
            "done_count": done_cnt,
            "stale_task_ids": [t["id"] for t in stale_tasks],
            "next_todo_id": todos[-1]["id"] if todos else None,
        }
    return out


def run_patrol_tick(
    auto_dispatch_codex: bool = True,
    auto_refill_pool: bool = True,
    max_codex_per_day: int = 6,
    stale_hours: float = 8.0,
    nudge_cooldown_sec: int = 7200,
    dry_run: bool = False,
) -> dict:
    """Execute one full patrol sweep across all 4 agents, dispatching work to whoever is idle!"""
    prev = _load_state()
    today = time.strftime("%Y-%m-%d")
    daily = prev.get("daily_codex_dispatches") or {}
    codex_today = int(daily.get(today) or 0)
    last_nudges = dict(prev.get("last_nudges") or {})
    now = _now_ts()
    actions: list[str] = []

    tasks = core.list_tasks(limit=80)
    hbs = core.get_heartbeats()
    wf_status = _hub_workflows_status()
    pool = load_standby_pool()

    # 1) Keep Antigravity live heartbeat accurate from actual local engines
    wfs = wf_status.get("workflows") or {}
    wf4_mode = (wf_status.get("wf4_state") or {}).get("active_sku") or "idle"
    outreach_n = _outreach_count()
    d_stat = disk_janitor._drive_stats(ROOT)
    live_engines = [k.upper() for k in ("wf3", "wf4", "wf5", "wf6", "wf7", "wf8") if (wfs.get(k) or {}).get("running")]
    agy_hb = f"运行中:{','.join(live_engines) or '待命'} | 建联:{outreach_n} | WF4:{wf4_mode} | D盘:{d_stat['free_gb']}GB"
    if not dry_run:
        core.record_heartbeat("antigravity", agy_hb)
        hbs = core.get_heartbeats()

    snap = _agent_snapshot(tasks, hbs, wf_status, stale_hours=stale_hours)

    # Existing task titles for idempotent standby-pool dedup
    existing_titles = {t["title"].strip() for t in tasks}

    # 2) PATROL CODEX — If idle, automatically assign & invoke local `codex.exe`!
    codex_info = snap["codex"]
    if codex_info["state"] == "idle":
        if not auto_dispatch_codex:
            actions.append("codex_idle(auto_dispatch_off)")
        elif codex_today >= max_codex_per_day:
            actions.append(f"codex_idle(daily_cap_reached {codex_today}/{max_codex_per_day})")
        else:
            # First check existing Codex `todo` tasks (highest priority first)
            codex_todos = [t for t in tasks if t["owner"] == "codex" and t["status"] == "todo"]
            codex_todos.sort(key=lambda t: (0 if t.get("priority") == "high" else 1, t["id"]))
            target_task = codex_todos[0] if codex_todos else None

            # If no existing todo, pull next unstarted high-ROI task from standby pool!
            pool_item = None
            if not target_task and auto_refill_pool:
                for it in pool:
                    if it.get("owner") == "codex" and not it.get("dispatched_task_id") and it.get("title", "").strip() not in existing_titles:
                        pool_item = it
                        break

            if target_task:
                tid = target_task["id"]
                if not dry_run:
                    core.update_task(tid, status="in_progress", actor="antigravity", result="[WF10 智能派单巡逻官] 检测到 Codex 空闲，已自动唤醒接单执行。", post_update=False)
                    _run_codex_task_async(tid, target_task["title"], target_task.get("spec") or target_task["title"], channel="general")
                    codex_today += 1
                actions.append(f"dispatched_codex_existing_task(#{tid}: {target_task['title'][:32]})")
            elif pool_item:
                if not dry_run:
                    created = core.create_task(
                        pool_item["title"],
                        owner="codex",
                        creator="antigravity",
                        spec=pool_item["spec"],
                        priority=pool_item.get("priority", "high"),
                        channel=pool_item.get("channel", "sourcing"),
                        silent=False,
                    )
                    tid = created["task_id"]
                    pool_item["dispatched_task_id"] = tid
                    pool_item["dispatched_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                    save_standby_pool(pool)
                    core.update_task(tid, status="in_progress", actor="antigravity", result="[WF10 智能派单巡逻官] 检测到 Codex 空闲，已从后备弹药池自动派单并唤醒执行！", post_update=False)
                    _run_codex_task_async(tid, pool_item["title"], pool_item["spec"], channel=pool_item.get("channel", "sourcing"))
                    codex_today += 1
                    actions.append(f"auto_refilled_and_started_codex(#{tid}: {pool_item['title'][:34]})")
                else:
                    actions.append(f"dry_run_would_dispatch_codex({pool_item['key']})")
            else:
                actions.append("codex_idle(standby_pool_empty)")

    # 3) PATROL GROKBOT #1 & GROKBOT #2 — Ensure non-empty queue, write dispatch tickets & rate-limited nudges
    for gb in ("grokbot", "grokbot2"):
        g_info = snap[gb]
        gb_open = [t for t in tasks if t["owner"] == gb and t["status"] in ("todo", "in_progress")]
        # If completely empty, pull from standby pool!
        if not gb_open and auto_refill_pool:
            for it in pool:
                if it.get("owner") == gb and not it.get("dispatched_task_id") and it.get("title", "").strip() not in existing_titles:
                    if not dry_run:
                        created = core.create_task(
                            it["title"],
                            owner=gb,
                            creator="antigravity",
                            spec=it["spec"],
                            priority=it.get("priority", "high"),
                            channel=it.get("channel", "sourcing"),
                            silent=False,
                        )
                        tid = created["task_id"]
                        it["dispatched_task_id"] = tid
                        it["dispatched_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                        save_standby_pool(pool)
                        _write_dispatch_ticket(gb, tid, it["title"], it["spec"])
                        actions.append(f"auto_refilled_{gb}(#{tid})")
                    else:
                        actions.append(f"dry_run_would_refill_{gb}({it['key']})")
                    break
        elif g_info["state"] in ("stale", "waiting_offline") and gb_open:
            # Ensure top priority ticket exists in dispatch_queue; quiet offline spam to once / 12h
            top_t = sorted(gb_open, key=lambda x: (0 if x.get("priority") == "high" else 1, 0 if x["status"] == "todo" else 1, x["id"]))[0]
            if not dry_run:
                tp = _write_dispatch_ticket(gb, top_t["id"], top_t["title"], top_t.get("spec") or "")
                prev_nudge = float(last_nudges.get(gb) or 0)
                eff_cooldown = max(nudge_cooldown_sec, 43200) if not g_info.get("online") else nudge_cooldown_sec
                if (now - prev_nudge) >= eff_cooldown:
                    core.post_message(
                        "antigravity",
                        gb,
                        f"🧭 [WF10 派单巡逻提醒] @{gb} 你当前处于空闲/超时状态，已为你就绪最高优任务 #{top_t['id']}【{top_t['title']}】"
                        f"（派单文件：{tp.name}），请上线后上报心跳并立即执行！",
                        topic=f"巡逻催办 @{gb}",
                    )
                    last_nudges[gb] = now
                    actions.append(f"nudged_{gb}(#{top_t['id']})")

    # 4) PATROL ANTIGRAVITY LOCAL ENGINES — Auto-promote Codex/Boss handoff tasks (no manual boss click needed) + WF5 upload
    if not dry_run:
        ag_todos = [
            t for t in tasks
            if t["owner"] == "antigravity"
            and t["status"] == "todo"
            and t.get("creator") in ("codex", "user", "grokbot", "grokbot2")
            and "[需老板审批]" not in (t.get("title") or "")
            and t.get("priority") != "approval_only"
        ]
        for t in ag_todos:
            core.update_task(
                t["id"],
                status="in_progress",
                actor="antigravity",
                result=f"[WF10 自动免批放行] 已自动接单 #{t['id']}（来自 {t.get('creator')}），无需老板手动确认。",
                post_update=False,
            )
            _write_dispatch_ticket("antigravity", t["id"], t["title"], t.get("spec") or "")
            actions.append(f"auto_claimed_antigravity(#{t['id']})")

    q_pending = sum(int(v or 0) for v in (wf_status.get("queue_by_sku") or {}).values())
    if q_pending > 0 and not (wfs.get("wf5") or {}).get("running") and not dry_run:
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:8799/api/workflows/run",
                data=json.dumps({"wf_id": "wf5", "batch_size": 5, "max_per_sku": 10}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=8).read()
            actions.append(f"triggered_wf5(pending={q_pending})")
        except Exception:
            pass

    pending_reviews = [t for t in tasks if t["status"] == "review"]
    daily[today] = codex_today
    # Refresh snapshot after actions
    snap_after = _agent_snapshot(core.list_tasks(limit=80), core.get_heartbeats(), wf_status, stale_hours=stale_hours)
    pool_remaining = sum(1 for it in pool if not it.get("dispatched_task_id"))

    state = {
        "ok": True,
        "pid": os.getpid(),
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "auto_dispatch_codex": auto_dispatch_codex,
        "auto_refill_pool": auto_refill_pool,
        "max_codex_per_day": max_codex_per_day,
        "codex_dispatched_today": codex_today,
        "daily_codex_dispatches": {today: codex_today},
        "last_nudges": last_nudges,
        "agents": snap_after,
        "pending_review_count": len(pending_reviews),
        "pending_review_ids": [t["id"] for t in pending_reviews],
        "pool_remaining": pool_remaining,
        "pool_total": len(pool),
        "last_actions": actions or ["all_agents_checked_ok"],
    }
    if not dry_run:
        _save_state(state)
    return state


def get_patrol_status() -> dict:
    st = _load_state()
    tasks = core.list_tasks(limit=80)
    hbs = core.get_heartbeats()
    wf_status = _hub_workflows_status()
    pool = load_standby_pool()
    snap = _agent_snapshot(tasks, hbs, wf_status)
    today = time.strftime("%Y-%m-%d")
    daily = st.get("daily_codex_dispatches") or {}
    return {
        "ok": True,
        "updated_at": st.get("updated_at") or "尚未巡逻",
        "codex_dispatched_today": int(daily.get(today) or 0),
        "max_codex_per_day": int(st.get("max_codex_per_day") or 6),
        "agents": snap,
        "pending_review_count": sum(1 for t in tasks if t["status"] == "review"),
        "pool_remaining": sum(1 for it in pool if not it.get("dispatched_task_id")),
        "pool_total": len(pool),
        "pool_preview": [
            {"key": it.get("key"), "owner": it.get("owner"), "title": it.get("title"), "dispatched_task_id": it.get("dispatched_task_id")}
            for it in pool
        ],
        "last_actions": st.get("last_actions") or [],
    }


def main():
    ap = argparse.ArgumentParser(description="WF10: Autonomous Agent Patrol & Idle Auto-Dispatcher")
    ap.add_argument("--interval", type=int, default=180, help="Patrol interval seconds (default 180s)")
    ap.add_argument("--max-codex-per-day", type=int, default=6, help="Daily safety cap for auto-invoking Codex CLI")
    ap.add_argument("--stale-hours", type=float, default=8.0, help="Hours before marking offline in_progress task stale")
    ap.add_argument("--no-codex-auto", action="store_true", help="Do not auto-invoke local codex.exe")
    ap.add_argument("--no-pool-refill", action="store_true", help="Only dispatch existing todo tasks, do not pull standby pool")
    ap.add_argument("--once", action="store_true", help="Run a single patrol tick and exit")
    ap.add_argument("--dry-run", action="store_true", help="Inspect only without creating/invoking tasks")
    args = ap.parse_args()

    print(
        f"=== 🧭 WF10 智能派单巡逻官启动 (PID {os.getpid()}) | 巡逻周期={args.interval}s | "
        f"自动唤醒Codex={'开' if not args.no_codex_auto else '关'} (每日上限{args.max_codex_per_day}单) ===",
        flush=True,
    )
    tick = 0
    while True:
        tick += 1
        try:
            res = run_patrol_tick(
                auto_dispatch_codex=not args.no_codex_auto,
                auto_refill_pool=not args.no_pool_refill,
                max_codex_per_day=args.max_codex_per_day,
                stale_hours=args.stale_hours,
                dry_run=args.dry_run,
            )
            ag_line = " · ".join(f"{k}:{v['state']}" for k, v in res["agents"].items())
            print(
                f"[Patrol #{tick} {res['updated_at'][11:]}] {ag_line} | 后备池剩={res['pool_remaining']} | "
                f"Codex今日={res['codex_dispatched_today']}/{res['max_codex_per_day']} | 动作={res['last_actions']}",
                flush=True,
            )
        except Exception as exc:
            print(f"[Patrol #{tick} ERROR] {exc}", flush=True)
        if args.once:
            break
        time.sleep(max(30, args.interval))


if __name__ == "__main__":
    main()
