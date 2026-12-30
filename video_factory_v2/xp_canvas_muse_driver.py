#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — `xp无限画布` (`http://127.0.0.1:19329`) Programmatic Muse Driver.

Allows our dedicated video production pipeline to:
  1. Upload 1:1 verified product reference images (and optional motion videos) directly into Boss's
     live `xp无限画布` local studio (`POST /api/upload`).
  2. Create a cleanly laid-out multi-shot project visible in real-time inside `xp无限画布` (`POST /api/project/new` + `/save`).
  3. Automatically ensure a configured Muse account is live & ready (with graceful multi-account failover
     if an account hits `exhaustedAt`).
  4. Submit shots via official `POST /api/batch`, monitor live progress, and export the returned Muse MP4s
     into `E:\TK_Video_Factory_V2\01_raw_inbox\{sku}\muse_xp\` ready for Vision QC & V2 editing.
"""
from __future__ import annotations

import json
import mimetypes
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

XP_BASE = "http://127.0.0.1:19329"
XP_LOCAL_ROOT = Path.home() / "AppData" / "Local" / "xpCanvasWin"
XP_MEDIA_DIR = XP_LOCAL_ROOT / "projects" / "media"
XP_ACCOUNTS_DIR = XP_LOCAL_ROOT / "muse-accounts"
XP_CHROME_CANDIDATES = [
    Path(r"E:\xp无限画布-Windows\xpCanvas-Win64\xpCanvas-Win64\app\bin\chrome-win64\chrome.exe"),
]


class XpCanvasClient:
    def __init__(self, base: str = XP_BASE) -> None:
        self.base = base.rstrip("/")
        self.host = urllib.parse.urlparse(self.base).netloc
        self._direct_procs: dict[str, subprocess.Popen] = {}

    @staticmethod
    def _find_xp_chrome() -> Path:
        for p in XP_CHROME_CANDIDATES:
            if p.exists():
                return p
        raise FileNotFoundError(f"xpCanvas bundled chrome.exe not found in {XP_CHROME_CANDIDATES}")

    def stop_account_chrome(self, account_id: str) -> None:
        """Cleanly stop both xpCanvas-managed and direct-launched headless Chrome for `account_id`."""
        try:
            st = self.get("/api/status")["web"]
            if st.get("accountId") == account_id:
                self.post_json("/api/browser", {"action": "stop", "accountId": account_id})
        except Exception:
            pass
        proc = self._direct_procs.pop(account_id, None)
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        # Also cleanly terminate any orphaned headless muse-accounts/<account_id> chrome process
        try:
            ps_cmd = (
                "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
                f"Where-Object {{ $_.CommandLine -match '{account_id}' -and $_.CommandLine -match '--headless' -and $_.CommandLine -notmatch '--type=' }} | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, timeout=8)
        except Exception:
            pass
        time.sleep(1.2)

    def cleanup(self) -> None:
        """Cleanly stop any headless Muse browser launched by this driver."""
        for aid in list(self._direct_procs.keys()):
            self.stop_account_chrome(aid)

    def _launch_direct_headless(self, account_id: str) -> bool:
        """Launch xpCanvas's Chrome directly to https://muse.ai/#jingji-background.

        Workaround for xpCanvas v2.1.0's `/muse-launch/<ts>` 1-second meta-refresh race bug where
        Chrome for Testing v159 frequently reloads the launch page before `launch.js` redirects,
        leaving the connector permanently stuck on `正在连接独立账号…`.
        """
        prof = XP_ACCOUNTS_DIR / account_id / "profile"
        conn = XP_ACCOUNTS_DIR / account_id / "connector"
        if not (prof / "Default").exists() or not (conn / "manifest.json").exists():
            return False
        chrome = self._find_xp_chrome()
        self.stop_account_chrome(account_id)
        proc = subprocess.Popen(
            [
                str(chrome),
                f"--user-data-dir={prof}",
                "--no-first-run",
                "--no-default-browser-check",
                f"--load-extension={conn}",
                "--headless=new",
                "--window-size=1360,960",
                "--disable-background-timer-throttling",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding",
                "--mute-audio",
                "https://muse.ai/#jingji-background",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._direct_procs[account_id] = proc
        return True

    def _headers(self, is_post: bool = False, extra: dict[str, str] | None = None) -> dict[str, str]:
        h = {"Host": self.host}
        if is_post:
            h["Origin"] = self.base
            h["X-Studio"] = "1"
        if extra:
            h.update(extra)
        return h

    def get(self, path: str, timeout: int = 20) -> dict[str, Any]:
        req = urllib.request.Request(self.base + path, headers=self._headers(False), method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def post_json(self, path: str, body: dict[str, Any], timeout: int = 30) -> dict[str, Any]:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self.base + path,
            data=data,
            headers=self._headers(True, {"Content-Type": "application/json"}),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"xpCanvas POST {path} HTTP {e.code}: {raw}") from e

    def upload_file(self, file_path: Path, display_name: str | None = None) -> dict[str, Any]:
        p = Path(file_path)
        if not p.exists():
            raise FileNotFoundError(f"Missing media file: {p}")
        data = p.read_bytes()
        fname = display_name or p.name
        mime = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
        headers = self._headers(
            True,
            {
                "Content-Type": mime,
                "Content-Length": str(len(data)),
                "X-Filename": urllib.parse.quote(fname),
            },
        )
        req = urllib.request.Request(self.base + "/api/upload", data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"xpCanvas upload {fname} HTTP {e.code}: {raw}") from e

    def ensure_muse_ready(
        self,
        wait_per_account_s: int = 55,
        *,
        exclude_ids: set[str] | None = None,
        prefer_id: str | None = None,
        strict_prefer: bool = False,
    ) -> dict[str, Any]:
        st = self.get("/api/status")
        w = st["web"]
        excl = set(exclude_ids or set())
        if (
            w.get("open")
            and w.get("ready")
            and w.get("attachments")
            and w.get("accountId") not in excl
            and (not prefer_id or w.get("accountId") == prefer_id)
        ):
            cur_acc = next((a for a in (w.get("accounts") or []) if a.get("id") == w.get("accountId")), None)
            if cur_acc and not cur_acc.get("exhaustedAt"):
                return w

        cur = w["accountId"]
        accounts = w.get("accounts") or []
        ordered: list[dict[str, Any]] = []
        seen: set[str] = set()
        for target_id in ([prefer_id] if prefer_id else []) + ([] if strict_prefer else [cur]):
            for a in accounts:
                aid = a.get("id")
                if aid == target_id and aid not in seen and aid not in excl and a.get("configured") and not a.get("exhaustedAt"):
                    ordered.append(a)
                    seen.add(aid)
        if not strict_prefer:
            for a in accounts:
                aid = a.get("id")
                if aid not in seen and aid not in excl and a.get("configured") and not a.get("exhaustedAt"):
                    ordered.append(a)
                    seen.add(aid)

        for acc in ordered:
            aid = acc["id"]
            st_now = self.get("/api/status")
            cur_now = st_now["web"]["accountId"]
            # Cleanly stop previous account's headless Chrome before switching
            if aid != cur_now:
                self.stop_account_chrome(cur_now)
                print(f"[xpCanvas] Switching Muse account -> {acc['name']} ({aid[:8]})", flush=True)
                try:
                    self.post_json("/api/account", {"action": "switch", "id": aid, "accountId": cur_now, "confirm": True})
                except Exception as e:
                    print(f"  [xpCanvas] /api/account switch warn: {e}", flush=True)
                time.sleep(1.5)
            # Bypass xpCanvas's `/muse-launch/` 1s meta-refresh bug by launching direct-URL headless Chrome!
            print(f"[xpCanvas] Direct-connecting Muse connector for {acc['name']} ({aid[:8]})...", flush=True)
            if not self._launch_direct_headless(aid):
                print(f"  [xpCanvas] Skipping {acc['name']}: local profile/connector not initialized", flush=True)
                continue

            t0 = time.time()
            stable_hits = 0
            while time.time() - t0 < wait_per_account_s:
                time.sleep(2.5)
                w2 = self.get("/api/status")["web"]
                if w2.get("open") and w2.get("ready") and w2.get("attachments") and w2.get("accountId") == aid:
                    stable_hits += 1
                    if stable_hits >= 2:
                        print(f"[xpCanvas] Muse READY & STABLE on {acc['name']} ({aid[:8]}) in {time.time() - t0:.1f}s!", flush=True)
                        return w2
                else:
                    stable_hits = 0
            print(f"  [xpCanvas] {acc['name']} ({aid[:8]}) did not reach ready in {wait_per_account_s}s -> trying next account...", flush=True)
            self.stop_account_chrome(aid)
        raise RuntimeError("No configured Muse account came online in xpCanvas!")

    def create_storyboard_project(
        self,
        project_name: str,
        shots_spec: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        shots_spec item:
          {
            "name": "01_痛点钩子",
            "prompt": "...",
            "seconds": 8,
            "ratio": "9:16",
            "video_asset": None or asset_sha,
            "image_assets": [(display_name, asset_sha), ...]
          }
        """
        proj_meta = self.post_json("/api/project/new", {"name": project_name, "empty": True})
        proj_id = proj_meta["id"]
        proj_ver = proj_meta["version"]

        nodes: list[dict[str, Any]] = []
        created_shots: list[dict[str, Any]] = []
        row_gap_y = 620

        # Deduplicate shared image nodes so the canvas looks clean and organized!
        shared_asset_nodes: dict[tuple[str, str], str] = {}
        img_stack_y = 80

        for idx, sp in enumerate(shots_spec):
            base_y = 80 + idx * row_gap_y
            shot_x = 460
            shot_id = str(uuid.uuid4())
            links: list[str | None] = [None, None, None]

            vid_asset = sp.get("video_asset")
            if vid_asset:
                vn_id = str(uuid.uuid4())
                nodes.append({
                    "id": vn_id,
                    "type": "video",
                    "name": f"动作视频 {idx + 1}",
                    "x": 80,
                    "y": base_y,
                    "asset": vid_asset,
                })
                links[0] = vn_id

            img_list = sp.get("image_assets") or []
            while len(links) < 1 + len(img_list):
                links.append(None)

            for i_pos, (img_label, img_sha) in enumerate(img_list, start=1):
                cache_key = ("image", img_sha)
                if cache_key in shared_asset_nodes:
                    img_node_id = shared_asset_nodes[cache_key]
                else:
                    img_node_id = str(uuid.uuid4())
                    nodes.append({
                        "id": img_node_id,
                        "type": "image",
                        "name": img_label[:50],
                        "x": 80,
                        "y": img_stack_y,
                        "asset": img_sha,
                    })
                    img_stack_y += 220
                    shared_asset_nodes[cache_key] = img_node_id
                links[i_pos] = img_node_id

            shot_node = {
                "id": shot_id,
                "type": "shot",
                "x": shot_x,
                "y": base_y,
                "ox": shot_x + 454,
                "oy": base_y,
                "links": links,
                "name": str(sp["name"])[:55],
                "prompt": str(sp["prompt"])[:8000],
                "seconds": int(sp.get("seconds") or 8),
                "ratio": str(sp.get("ratio") or "9:16"),
            }
            nodes.append(shot_node)
            refs = [vid_asset] + [sha for _, sha in img_list]
            while len(refs) < len(links):
                refs.append(None)
            created_shots.append({
                "id": shot_id,
                "name": shot_node["name"],
                "snapshot": [shot_node["prompt"], refs, shot_node["ratio"], shot_node["seconds"]],
            })

        saved = self.post_json(
            "/api/project/save",
            {"id": proj_id, "name": project_name, "version": proj_ver, "nodes": nodes},
        )
        return {"project": saved, "shots": created_shots}

    def submit_batch(self, shots: list[dict[str, Any]], *, prefer_id: str | None = None) -> dict[str, Any]:
        w = self.ensure_muse_ready(prefer_id=prefer_id)
        payload = {
            "request": str(uuid.uuid4()),
            "accountId": w["accountId"],
            "confirm": True,
            "entries": [{"shot": s["id"], "snapshot": s["snapshot"]} for s in shots],
        }
        return self.post_json("/api/batch", payload)

    def wait_for_jobs(
        self,
        job_ids: list[str],
        *,
        timeout_s: int = 1800,
        poll_interval_s: float = 8.0,
        auto_failover: bool = True,
    ) -> dict[str, dict[str, Any]]:
        t0 = time.time()
        last_print: dict[str, str] = {}
        offline_since = 0.0
        while time.time() - t0 < timeout_s:
            st = self.get("/api/state")
            jobs_by_id = {j["id"]: j for j in (st.get("jobs") or [])}
            w = st.get("web") or {}
            q = st.get("queue") or {}

            done_cnt = 0
            stuck_cnt = 0
            results: dict[str, dict[str, Any]] = {}
            for jid in job_ids:
                j = jobs_by_id.get(jid) or {}
                results[jid] = j
                state = str(j.get("state") or "")
                note = str(j.get("note") or "")
                sig = f"{state}|{note}"
                if last_print.get(jid) != sig:
                    elapsed = int(time.time() - t0)
                    print(f"  [{elapsed:4d}s] job={jid[:8]} shot={str((j.get('input') or {}).get('name') or '')[:18]} -> {state}: {note}", flush=True)
                    last_print[jid] = sig
                if state == "done" and j.get("asset"):
                    done_cnt += 1
                elif state in ("manual", "uncertain", "failed", "canceled"):
                    stuck_cnt += 1

            if done_cnt == len(job_ids):
                print(f"[xpCanvas] ALL {done_cnt}/{len(job_ids)} Muse jobs DONE!", flush=True)
                return results

            # Auto-heal connector if a job is stuck unclaimed in `waiting` (`issued=False`, zero spend!) >45s,
            # OR stuck in `running` (`phase=='sent'`) >360s (e.g. Muse replied `model_overloaded` without card).
            act_id = w.get("active")
            act_job = jobs_by_id.get(act_id) if act_id else None
            if (
                act_id
                and w.get("phase") == "sent"
                and act_job
                and act_job.get("state") == "running"
                and (time.time() - float(act_job.get("sentAt") or act_job.get("updated") or act_job.get("time") or 0) / 1000.0) >= 210.0
            ):
                print(f"[xpCanvas] Active job {act_id[:8]} stuck in 'running' >210s (likely Muse model_overloaded) -> detaching cleanly!", flush=True)
                try:
                    self.post_json("/api/detach", {"id": act_id})
                except Exception:
                    pass
                time.sleep(2.0)
                continue

            if (
                act_id
                and w.get("phase") == "waiting"
                and act_job
                and not act_job.get("issued")
                and (time.time() - float(act_job.get("updated") or act_job.get("time") or 0) / 1000.0) >= 45.0
            ):
                print(f"[xpCanvas] Active job {act_id[:8]} stuck unclaimed in 'waiting' >45s (zero spend) -> detaching & refreshing connector!", flush=True)
                try:
                    self.post_json("/api/detach", {"id": act_id})
                except Exception:
                    pass
                cur_aid = w.get("accountId")
                self.stop_account_chrome(cur_aid)
                try:
                    self.ensure_muse_ready(prefer_id=cur_aid)
                except Exception as e:
                    print(f"  [xpCanvas] Refresh connector warn: {e}", flush=True)
                time.sleep(2.0)
                continue

            if not (w.get("open") and w.get("ready")):
                if not offline_since:
                    offline_since = time.time()
                elif time.time() - offline_since >= 25.0 and not w.get("active"):
                    print("[xpCanvas] Connector offline >25s mid-batch -> self-healing direct reconnect (same account)!", flush=True)
                    try:
                        self.ensure_muse_ready(prefer_id=w.get("accountId"), strict_prefer=True, wait_per_account_s=75)
                        offline_since = 0.0
                        continue
                    except Exception as e:
                        print(f"  [xpCanvas] Reconnect attempt warn: {e}", flush=True)
                        offline_since = time.time()
            else:
                offline_since = 0.0

            # Self-healing read-only lookup for any job that echoed locally (`issued=True`) then had a transient WS drop!
            # NEVER resends! Only calls read-only `/api/receive` once Muse reconnects (`ready=True`), then resumes queue.
            if not w.get("active") and w.get("open") and w.get("ready"):
                uncertain_jobs = [
                    results[jid]
                    for jid in job_ids
                    if results[jid].get("state") in ("uncertain", "manual")
                    and not results[jid].get("asset")
                    and results[jid].get("issued")
                    and not results[jid].get("quotaWarning")
                    and results[jid].get("accountId") == w.get("accountId")
                ]
                if uncertain_jobs:
                    uj = uncertain_jobs[0]
                    last_lk = float(uj.get("lastLookupAt") or 0) / 1000.0
                    if time.time() - last_lk >= 25.0:
                        print(f"[xpCanvas] Self-healing read-only /api/receive lookup for {uj['id'][:8]} (zero re-spend)...", flush=True)
                        try:
                            self.post_json("/api/receive", {"id": uj["id"], "accountId": w["accountId"]})
                            time.sleep(poll_interval_s)
                            continue
                        except Exception as e:
                            print(f"  [xpCanvas] lookup skipped: {e}", flush=True)
                elif q.get("paused") and q.get("items"):
                    cur_id = w.get("accountId")
                    cur_acc = next((a for a in (w.get("accounts") or []) if a.get("id") == cur_id), None)
                    has_quota_warn = any(
                        results[jid].get("quotaWarning") and results[jid].get("accountId") == cur_id
                        for jid in job_ids
                    )
                    if (cur_acc and cur_acc.get("exhaustedAt")) or has_quota_warn:
                        if auto_failover:
                            print(f"[xpCanvas] Account {cur_id[:8]} exhausted quota -> rotating to next Muse account & resuming queue!", flush=True)
                            try:
                                w_new = self.ensure_muse_ready(exclude_ids={cur_id})
                                q_now = self.get("/api/status")["queue"]
                                if q_now.get("paused") and q_now.get("items"):
                                    self.post_json(
                                        "/api/queue",
                                        {"action": "resume", "version": q_now["version"], "accountId": w_new["accountId"], "confirm": True},
                                    )
                                    print(f"[xpCanvas] Queue resumed on new Muse account {w_new['accountId'][:8]}!", flush=True)
                            except Exception as e:
                                print(f"[xpCanvas] Auto-failover failed: {e}", flush=True)
                                return results
                    else:
                        # Previous job recovered cleanly! Auto-resume remaining queued shots!
                        print(f"[xpCanvas] All prior shots resolved -> auto-resuming {len(q['items'])} queued shot(s)!", flush=True)
                        try:
                            self.post_json(
                                "/api/queue",
                                {"action": "resume", "version": q["version"], "accountId": w["accountId"], "confirm": True},
                            )
                        except Exception as e:
                            print(f"  [xpCanvas] resume err: {e}", flush=True)

            if done_cnt + stuck_cnt == len(job_ids) and not q.get("items") and not w.get("active"):
                # Give uncertain issued jobs at least 6 minutes from their actual send/echo time before giving up
                has_fresh_uncertain = any(
                    results[jid].get("state") in ("uncertain", "manual")
                    and not results[jid].get("asset")
                    and results[jid].get("issued")
                    and not results[jid].get("quotaWarning")
                    and results[jid].get("accountId") == w.get("accountId")
                    and (
                        time.time()
                        - max(
                            float(results[jid].get("localEchoAt") or 0),
                            float(results[jid].get("permittedAt") or 0),
                            float(results[jid].get("updated") or 0),
                            float(results[jid].get("time") or 0),
                        )
                        / 1000.0
                    )
                    < 260.0
                    for jid in job_ids
                )
                if not has_fresh_uncertain:
                    print(f"[xpCanvas] Batch halted: done={done_cnt}, needs_attention={stuck_cnt}", flush=True)
                    return results

            time.sleep(poll_interval_s)
        raise TimeoutError(f"Timed out waiting for Muse jobs after {timeout_s}s")

    def acknowledge_job(self, job_id: str) -> bool:
        """Release xpCanvas's `uncertain` anti-double-spend lock AFTER read-only `/api/receive` has checked it."""
        try:
            self.post_json("/api/acknowledge", {"id": job_id, "confirm": True})
            print(f"[xpCanvas] Released uncertain protection lock on {job_id[:8]} via /api/acknowledge.", flush=True)
            return True
        except Exception as e:
            print(f"  [xpCanvas] acknowledge {job_id[:8]} skipped: {e}", flush=True)
            return False

    def clear_uncertain_by_shot_prefix(self, prefix: str) -> int:
        """Acknowledge any lingering unrecovered `uncertain`/`manual` jobs matching `prefix` so retries don't 400."""
        cleared = 0
        try:
            st = self.get("/api/state")
            for j in (st.get("jobs") or []):
                name = str((j.get("input") or {}).get("name") or "")
                if (
                    j.get("state") in ("uncertain", "manual")
                    and not j.get("asset")
                    and not j.get("clearedAt")
                    and (not prefix or name.startswith(prefix))
                ):
                    if self.acknowledge_job(j["id"]):
                        cleared += 1
        except Exception as e:
            print(f"  [xpCanvas] clear_uncertain_by_shot_prefix warn: {e}", flush=True)
        return cleared

    def copy_job_assets_to_dir(self, jobs: dict[str, dict[str, Any]], out_dir: Path) -> list[dict[str, Any]]:
        st = self.get("/api/state")
        assets_by_id = {a["id"]: a for a in (st.get("assets") or [])}
        out_dir.mkdir(parents=True, exist_ok=True)
        exported: list[dict[str, Any]] = []
        for idx, (jid, j) in enumerate(jobs.items(), start=1):
            aid = j.get("asset")
            if not aid or aid not in assets_by_id:
                continue
            a = assets_by_id[aid]
            src = XP_MEDIA_DIR / f"{aid}.{a['ext']}"
            shot_name = str((j.get("input") or {}).get("name") or f"shot_{idx:02d}")
            safe_name = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in shot_name).strip("_") or f"shot_{idx:02d}"
            dst = out_dir / f"MUSE_{idx:02d}_{safe_name}.{a['ext']}"
            shutil.copy2(src, dst)
            exported.append({
                "job_id": jid,
                "shot_name": shot_name,
                "asset_id": aid,
                "seconds": a.get("seconds"),
                "width": a.get("width"),
                "height": a.get("height"),
                "path": str(dst),
            })
        return exported
