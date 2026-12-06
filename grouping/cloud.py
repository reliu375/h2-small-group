"""从云端共享链接读取名单：Google 表格 / Google Drive 文件 / 个人 OneDrive

文件需要共享为「知道链接的任何人都可查看」。不需要登录。
"""
import base64
import io
import re
from urllib.parse import parse_qs, quote, urlparse

import requests

TIMEOUT = 20
MAX_BYTES = 20 * 1024 * 1024
USER_AGENT = "Mozilla/5.0 (fellowship-grouping-tool)"

GOOGLE_HOSTS = {"docs.google.com", "drive.google.com"}
ONEDRIVE_HOSTS = {"1drv.ms", "onedrive.live.com"}

# 个人 OneDrive 已迁移到 SharePoint 后端，匿名访问要先拿一个 "Badger" 令牌。
# 这是 OneDrive 网页版自己用的、未公开的接口，微软随时可能改动。
BADGER_TOKEN_URL = "https://api-badgerp.svc.ms/v1.0/token"
BADGER_APP_ID = "1141147648"
BADGER_APP_UUID = "5cbed6ac-a083-4e14-b191-b4ba07653de2"
PERSONAL_API = "https://my.microsoftpersonalcontent.com/_api/v2.0"
LEGACY_API = "https://api.onedrive.com/v1.0"

NOT_SHARED = "无法下载：请确认文件已共享为「知道链接的任何人都可查看」，并且链接没有过期。"


class CloudError(ValueError):
    pass


def fetch_shared_file(link):
    """下载共享链接指向的文件，返回带 .name（.xlsx / .csv）的 BytesIO，可直接交给 load_members"""
    link = link.strip()
    host = urlparse(link).hostname or ""
    if urlparse(link).scheme not in ("http", "https"):
        raise CloudError("请粘贴完整的链接（以 https:// 开头）")
    if host in GOOGLE_HOSTS:
        data = _google(link)
    elif host in ONEDRIVE_HOSTS:
        data = _onedrive(link)
    else:
        raise CloudError("目前只支持 Google 表格 / Google Drive 和个人 OneDrive 的共享链接")
    return _as_file(data)


def _get(url, **kwargs):
    headers = {"User-Agent": USER_AGENT, **kwargs.pop("headers", {})}
    try:
        resp = requests.get(url, headers=headers, timeout=TIMEOUT, stream=True, **kwargs)
    except requests.RequestException as e:
        raise CloudError(f"连不上服务器：{e}")
    return resp


def _read(resp):
    """读完响应内容（最多 MAX_BYTES），读完或出错都会关闭连接"""
    with resp:
        if resp.status_code in (401, 403, 404):
            raise CloudError(NOT_SHARED)
        if resp.status_code != 200:
            raise CloudError(f"下载失败（HTTP {resp.status_code}）")
        data = bytearray()
        try:
            for chunk in resp.iter_content(64 * 1024):
                data += chunk
                if len(data) > MAX_BYTES:
                    raise CloudError("文件太大（超过 20 MB），不像是成员名单")
        except requests.RequestException as e:
            raise CloudError(f"下载中断：{e}")
        return bytes(data)


def _parse_json(resp, what):
    try:
        data = resp.json()
    except ValueError:  # requests 的 JSONDecodeError 也是 ValueError
        data = None
    if not isinstance(data, dict):
        raise CloudError(f"{what} 返回的内容看不懂，可以先下载文件再上传")
    return data


def _as_file(data):
    head = data[:512].lstrip().lower()
    if data[:4] == b"PK\x03\x04":  # xlsx 是 zip
        name = "roster.xlsx"
    elif head.startswith((b"<!doctype html", b"<html")):  # 被转到登录页
        raise CloudError(NOT_SHARED)
    else:
        name = "roster.csv"
    f = io.BytesIO(data)
    f.name = name
    return f


# ---------- Google ----------

def _google(link):
    parsed = urlparse(link)
    m = re.search(r"/d/([A-Za-z0-9_-]+)", parsed.path)
    file_id = m.group(1) if m else parse_qs(parsed.query).get("id", [None])[0]
    if not file_id:
        raise CloudError("看不懂这个 Google 链接：找不到文件 ID")

    if "/spreadsheets/" in parsed.path:
        # 链接里带 gid 就读那一张工作表，否则读第一张
        export = f"https://docs.google.com/spreadsheets/d/{file_id}/export"
        gid = re.search(r"gid=(\d+)", parsed.fragment + "&" + parsed.query)
        if gid:
            params = {"format": "csv", "gid": gid.group(1)}
        else:
            params = {"format": "xlsx"}
        resp = _get(export, params=params)
        if resp.status_code == 200 and "text/html" not in resp.headers.get("Content-Type", ""):
            return _read(resp)
        resp.close()
        # 上传到 Drive 的 .xlsx 在表格里打开时（Office 兼容模式）不能 export，改为直接下载原文件

    resp = _get("https://drive.google.com/uc", params={"export": "download", "id": file_id})
    return _read(resp)


# ---------- OneDrive（个人） ----------

def _onedrive(link):
    resp = _get(link, allow_redirects=True)  # 展开 1drv.ms 短链接
    resp.close()
    query = parse_qs(urlparse(resp.url).query)

    def param(name):
        return query.get(name, [""])[0]

    redeem = param("redeem")
    if redeem:  # 已迁移到新后端的链接
        token = _badger_token()
        item = _json(_get(
            f"{PERSONAL_API}/shares/u!{quote(redeem, safe='')}/driveitem",
            headers={"Authorization": f"Badger {token}", "Prefer": "autoredeem"},
        ))
    else:
        resid = param("resid") or (param("id") if "!" in param("id") else "")
        cid = param("cid") or resid.split("!")[0]
        if cid and resid:  # 旧式链接
            url = f"{LEGACY_API}/drives/{quote(cid, safe='')}/items/{quote(resid, safe='')}"
            authkey = param("authkey")
            item = _json(_get(url, params={"authkey": authkey} if authkey else None))
        else:
            share_id = base64.urlsafe_b64encode(link.encode()).decode().rstrip("=")
            item = _json(_get(f"{LEGACY_API}/shares/u!{share_id}/root"))

    download_url = item.get("@content.downloadUrl")
    if not download_url:
        raise CloudError(NOT_SHARED)
    return _read(_get(download_url))


def _badger_token():
    try:
        resp = requests.post(
            BADGER_TOKEN_URL,
            json={"appId": BADGER_APP_UUID},
            headers={"AppId": BADGER_APP_ID, "User-Agent": USER_AGENT},
            timeout=TIMEOUT,
        )
    except requests.RequestException as e:
        raise CloudError(f"连不上 OneDrive：{e}")
    token = _parse_json(resp, "OneDrive").get("token") if resp.status_code == 200 else None
    if not token:
        raise CloudError(f"OneDrive 拒绝了匿名访问（HTTP {resp.status_code}），可以先下载文件再上传")
    return token


def _json(resp):
    with resp:
        if resp.status_code in (400, 401, 403, 404):
            raise CloudError(NOT_SHARED)
        if resp.status_code != 200:
            raise CloudError(f"OneDrive 返回 HTTP {resp.status_code}，可以先下载文件再上传")
        return _parse_json(resp, "OneDrive")
