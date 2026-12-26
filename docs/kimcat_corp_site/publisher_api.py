#!/usr/bin/env python3
"""Isolated TikTok Content Posting API (v2) Sandbox/Production Backend for Kim Cat Tam Dien.

Runs as a tiny standalone container (`kimcat-publisher-api`) with stdlib Python 3 only.
Credentials are loaded strictly from environment variables (/etc/kimcat_sandbox.env, chmod 600).
NEVER logs client secrets or access tokens.
"""
from __future__ import annotations

import base64
import hashlib
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

CLIENT_KEY = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
CLIENT_SECRET = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
REDIRECT_URI = os.environ.get("TIKTOK_REDIRECT_URI", "https://kimcat.vnoms88.cfd/oauth/callback").strip()
PORT = int(os.environ.get("PORT", "8091"))

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
USER_INFO_URL = "https://open.tiktokapis.com/v2/user/info/?fields=open_id,union_id,avatar_url,display_name"
VIDEO_LIST_URL = "https://open.tiktokapis.com/v2/video/list/?fields=id,title,cover_image_url,create_time,duration,view_count,like_count,share_url"
CREATOR_INFO_URL = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
DIRECT_POST_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
INBOX_UPLOAD_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
PUBLISH_STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"

# In-memory short-lived OAuth states & operator sessions (never persisted to disk)
OAUTH_STATES: dict[str, dict] = {}
SESSIONS: dict[str, dict] = {}
MAX_VIDEO_BYTES = 45 * 1024 * 1024  # 45 MiB safety cap


def _prune_maps() -> None:
    now = time.time()
    for k in [k for k, v in OAUTH_STATES.items() if now - v.get("ts", 0) > 900]:
        OAUTH_STATES.pop(k, None)
    for k in [k for k, v in SESSIONS.items() if now - v.get("ts", 0) > 7200]:
        SESSIONS.pop(k, None)


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def _http_json(url: str, method: str = "GET", headers: dict | None = None, body: bytes | None = None, timeout: int = 30) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if raw else {"error": raw}
        except Exception:
            parsed = {"error": raw[:400]}
        return e.code, parsed
    except Exception as e:
        return 502, {"error": {"code": "network_error", "message": str(e)}}


def _put_video_bytes(upload_url: str, video_bytes: bytes, content_type: str = "video/mp4") -> tuple[int, str]:
    total = len(video_bytes)
    headers = {
        "Content-Type": content_type,
        "Content-Length": str(total),
        "Content-Range": f"bytes 0-{total - 1}/{total}",
    }
    req = urllib.request.Request(upload_url, data=video_bytes, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")[:300]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")[:300]
    except Exception as e:
        return 502, str(e)


class PublisherHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        # Keep logs sanitized: log only method + path without query strings
        path_only = self.path.split("?", 1)[0]
        print(f"[kimcat-publisher-api] {self.command} {path_only}", flush=True)

    def _send_json(self, status: int, payload: dict, extra_headers: dict | None = None) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, private")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _get_session(self) -> tuple[str | None, dict | None]:
        _prune_maps()
        cookie_hdr = self.headers.get("Cookie", "")
        if not cookie_hdr:
            return None, None
        c = SimpleCookie()
        try:
            c.load(cookie_hdr)
        except Exception:
            return None, None
        morsel = c.get("kc_pub_sid")
        if not morsel:
            return None, None
        sid = morsel.value
        return sid, SESSIONS.get(sid)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 64 * 1024 * 1024:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/tiktok/health":
            self._send_json(200, {
                "ok": True,
                "configured": bool(CLIENT_KEY and CLIENT_SECRET),
                "client_key_prefix": CLIENT_KEY[:6] + "..." if CLIENT_KEY else "",
                "redirect_uri": REDIRECT_URI,
            })
            return

        if path == "/api/tiktok/auth-url":
            if not CLIENT_KEY or not CLIENT_SECRET:
                self._send_json(503, {"ok": False, "error": "Sandbox credentials not configured on server yet."})
                return
            _prune_maps()
            state = "pub_" + secrets.token_urlsafe(18)
            verifier, challenge = _pkce_pair()
            OAUTH_STATES[state] = {"ts": time.time(), "verifier": verifier}
            params = {
                "client_key": CLIENT_KEY,
                "scope": "user.info.basic,video.list,video.upload,video.publish",
                "response_type": "code",
                "redirect_uri": REDIRECT_URI,
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
            auth_url = AUTH_URL + "?" + urllib.parse.urlencode(params)
            self._send_json(200, {"ok": True, "auth_url": auth_url, "state": state})
            return

        if path == "/api/tiktok/session":
            _, sess = self._get_session()
            if not sess:
                self._send_json(200, {"ok": True, "connected": False, "configured": bool(CLIENT_KEY and CLIENT_SECRET)})
                return
            token = sess["access_token"]
            u_code, u_res = _http_json(USER_INFO_URL, "GET", {"Authorization": f"Bearer {token}"})
            c_code, c_res = _http_json(
                CREATOR_INFO_URL,
                "POST",
                {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                b"{}",
            )
            self._send_json(200, {
                "ok": True,
                "connected": True,
                "configured": True,
                "scope": sess.get("scope", ""),
                "user_http": u_code,
                "user": (u_res.get("data") or {}).get("user") or u_res,
                "creator_info_http": c_code,
                "creator_info": c_res.get("data") or c_res,
            })
            return

        if path == "/api/tiktok/videos":
            _, sess = self._get_session()
            if not sess:
                self._send_json(401, {"ok": False, "error": "Not connected to TikTok."})
                return
            token = sess["access_token"]
            v_code, v_res = _http_json(
                VIDEO_LIST_URL,
                "POST",
                {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                json.dumps({"max_count": 10}).encode("utf-8"),
            )
            self._send_json(200, {"ok": v_code == 200, "http_status": v_code, "data": v_res.get("data") or {}, "error": v_res.get("error")})
            return

        self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/tiktok/logout":
            sid, _ = self._get_session()
            if sid:
                SESSIONS.pop(sid, None)
            self._send_json(
                200,
                {"ok": True},
                {"Set-Cookie": "kc_pub_sid=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax"},
            )
            return

        if path == "/api/tiktok/exchange":
            if not CLIENT_KEY or not CLIENT_SECRET:
                self._send_json(503, {"ok": False, "error": "Sandbox credentials not configured on server yet."})
                return
            body = self._read_json_body()
            code = str(body.get("code", "")).strip()
            state = str(body.get("state", "")).strip()
            if not code:
                self._send_json(400, {"ok": False, "error": "Missing authorization code."})
                return
            st_info = OAUTH_STATES.pop(state, None)
            form = {
                "client_key": CLIENT_KEY,
                "client_secret": CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": REDIRECT_URI,
            }
            if st_info and st_info.get("verifier"):
                form["code_verifier"] = st_info["verifier"]
            encoded = urllib.parse.urlencode(form).encode("utf-8")
            t_code, t_res = _http_json(
                TOKEN_URL,
                "POST",
                {"Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache"},
                encoded,
            )
            access_token = t_res.get("access_token") or (t_res.get("data") or {}).get("access_token")
            if t_code != 200 or not access_token:
                self._send_json(400, {
                    "ok": False,
                    "http_status": t_code,
                    "error": t_res.get("error_description") or t_res.get("error") or t_res.get("message") or "Token exchange failed",
                })
                return
            sid = secrets.token_urlsafe(24)
            SESSIONS[sid] = {
                "ts": time.time(),
                "access_token": access_token,
                "open_id": t_res.get("open_id") or "",
                "scope": t_res.get("scope") or "",
            }
            self._send_json(
                200,
                {"ok": True, "open_id": SESSIONS[sid]["open_id"], "scope": SESSIONS[sid]["scope"]},
                {"Set-Cookie": f"kc_pub_sid={sid}; Path=/; Max-Age=7200; HttpOnly; Secure; SameSite=Lax"},
            )
            return

        if path in ("/api/tiktok/direct-post", "/api/tiktok/upload-draft"):
            _, sess = self._get_session()
            if not sess:
                self._send_json(401, {"ok": False, "error": "Please connect your TikTok account first."})
                return
            try:
                body = self._read_json_body()
            except Exception as e:
                self._send_json(400, {"ok": False, "error": f"Invalid JSON payload: {e}"})
                return

            b64_video = str(body.get("video_base64", "")).strip()
            if not b64_video:
                self._send_json(400, {"ok": False, "error": "No video file provided."})
                return
            try:
                video_bytes = base64.b64decode(b64_video)
            except Exception:
                self._send_json(400, {"ok": False, "error": "Invalid base64 video data."})
                return
            total_size = len(video_bytes)
            if total_size <= 0 or total_size > MAX_VIDEO_BYTES:
                self._send_json(400, {"ok": False, "error": f"Video size must be between 1 byte and {MAX_VIDEO_BYTES // (1024*1024)} MB."})
                return

            token = sess["access_token"]
            content_type = str(body.get("content_type") or "video/mp4")
            source_info = {
                "source": "FILE_UPLOAD",
                "video_size": total_size,
                "chunk_size": total_size,
                "total_chunk_count": 1,
            }

            if path == "/api/tiktok/upload-draft":
                init_payload = {"source_info": source_info}
                init_url = INBOX_UPLOAD_INIT_URL
            else:
                privacy_level = str(body.get("privacy_level", "")).strip()
                if not privacy_level:
                    self._send_json(400, {"ok": False, "error": "Privacy level must be explicitly selected before publishing."})
                    return
                post_info = {
                    "title": str(body.get("title", "")).strip()[:2200],
                    "privacy_level": privacy_level,
                    "disable_comment": not bool(body.get("allow_comment", False)),
                    "disable_duet": not bool(body.get("allow_duet", False)),
                    "disable_stitch": not bool(body.get("allow_stitch", False)),
                }
                if bool(body.get("disclose_commercial", False)):
                    post_info["brand_organic_toggle"] = bool(body.get("brand_organic", False))
                    post_info["brand_content_toggle"] = bool(body.get("brand_content", False))
                init_payload = {"post_info": post_info, "source_info": source_info}
                init_url = DIRECT_POST_INIT_URL

            i_code, i_res = _http_json(
                init_url,
                "POST",
                {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                json.dumps(init_payload).encode("utf-8"),
            )
            data = i_res.get("data") or {}
            publish_id = data.get("publish_id")
            upload_url = data.get("upload_url")
            if i_code != 200 or not publish_id or not upload_url:
                self._send_json(400, {
                    "ok": False,
                    "stage": "init",
                    "http_status": i_code,
                    "response": i_res,
                })
                return

            u_code, u_msg = _put_video_bytes(upload_url, video_bytes, content_type)
            if u_code not in (200, 201, 204):
                self._send_json(400, {
                    "ok": False,
                    "stage": "upload",
                    "http_status": u_code,
                    "publish_id": publish_id,
                    "upload_error": u_msg,
                })
                return

            self._send_json(200, {
                "ok": True,
                "mode": "draft" if path == "/api/tiktok/upload-draft" else "direct_post",
                "publish_id": publish_id,
                "bytes_uploaded": total_size,
                "upload_http": u_code,
            })
            return

        if path == "/api/tiktok/status":
            _, sess = self._get_session()
            if not sess:
                self._send_json(401, {"ok": False, "error": "Not connected."})
                return
            body = self._read_json_body()
            publish_id = str(body.get("publish_id", "")).strip()
            if not publish_id:
                self._send_json(400, {"ok": False, "error": "Missing publish_id."})
                return
            token = sess["access_token"]
            s_code, s_res = _http_json(
                PUBLISH_STATUS_URL,
                "POST",
                {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                json.dumps({"publish_id": publish_id}).encode("utf-8"),
            )
            self._send_json(200, {"ok": s_code == 200, "http_status": s_code, "data": s_res.get("data") or {}, "error": s_res.get("error")})
            return

        self._send_json(404, {"ok": False, "error": "Not found"})


if __name__ == "__main__":
    print(f"[kimcat-publisher-api] Starting on 0.0.0.0:{PORT} configured={bool(CLIENT_KEY and CLIENT_SECRET)}", flush=True)
    server = ThreadingHTTPServer(("0.0.0.0", PORT), PublisherHandler)
    server.serve_forever()
