#!/usr/bin/env python3
"""Resumable public Dukascopy archive -> private Google Drive, one request at a time."""
from __future__ import annotations
import argparse, csv, datetime as dt, hashlib, io, json, lzma, os, pathlib, re
import subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile, http.client

HOST = "datafeed.dukascopy.com"
BASE = f"https://{HOST}/datafeed/"
SYMBOLS = ("EURUSD","XAUUSD","BTCUSD","DOLLARIDXUSD","LIGHTCMDUSD","BRENTCMDUSD","USA30IDXUSD")
MIN_DELAY = 5.0
MAX_BODY = 20 * 1024**2
MAX_RAW = 100 * 1024**2
TOTAL_SECONDS = 5 * 3600
DEFAULT_START = "2025-12-01"
DEFAULT_END = "2026-12-23"
DEFAULT_REMOTE = None

class Halt(Exception): pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never switch hosts, routes, or protocols to work around an access restriction.
        raise urllib.error.HTTPError(req.full_url, code, msg, headers, fp)

OPENER = urllib.request.build_opener(NoRedirect())
last_request = 0.0
last_completed = None

def day_keys(day: dt.date):
    for hour in range(24):
        for sym in SYMBOLS:
            yield f"{sym}/{day.year:04d}/{day.month-1:02d}/{day.day:02d}/{hour:02d}h_ticks.bi5"

def validate(data: bytes):
    if not data:
        return 0
    dec = lzma.LZMADecompressor()
    raw = dec.decompress(data, max_length=MAX_RAW+1)
    if not dec.eof or dec.unused_data or len(raw)>MAX_RAW or len(raw)%20:
        raise ValueError("Invalid LZMA hourly tick stream")
    if raw:
        for i in (0,len(raw)-20):
            if int.from_bytes(raw[i:i+4],"big") >= 3600000:
                raise ValueError("Invalid hourly timestamp offset")
    return len(raw)//20

def fetch(key: str, delay: float):
    global last_request, last_completed
    if last_completed is not None:
        time.sleep(max(0, last_completed + delay - time.monotonic()))
    last_request = time.monotonic()
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    raw = b""
    status = 0
    ticks = None
    note = ""
    meta = {}
    try:
        req=urllib.request.Request(BASE+key, headers={"Accept":"application/octet-stream","User-Agent":"HistoricalTickArchive/1.0"})
        print(f"REQUEST {started} | {key} | one in flight | timeout 90s | post-response delay {delay:g}s",flush=True)
        with OPENER.open(req,timeout=90) as resp:
            status=resp.status
            raw=resp.read(MAX_BODY+1)
            elapsed=time.monotonic()-last_request
            if len(raw)>MAX_BODY:
                raise ValueError("Oversized response")
            declared=resp.headers.get("Content-Length")
            if declared is not None and len(raw)!=int(declared):
                raise ValueError("Incomplete HTTP body")
            if status != 200: raise Halt(f"HTTP {status}")
            ticks=validate(raw)
            note="validated" if ticks else "empty response / zero ticks"
        meta={"status":"ok" if ticks else "empty","http":status,
              "bytes":len(raw),"ticks":ticks,"sha256":hashlib.sha256(raw).hexdigest(),
              "request_utc":started,"elapsed_s":round(elapsed,3),"note":note}
        return raw,meta
    except urllib.error.HTTPError as ex:
        status=ex.code
        elapsed=time.monotonic()-last_request
        retry_after=ex.headers.get("Retry-After")
        ex.close()
        if status==404:
            return b"",{"status":"missing","http":404,"bytes":0,"ticks":0,
                "request_utc":started,"elapsed_s":round(elapsed,3),
                "note":"HTTP 404; not proof of market closure"}
        raise Halt(f"HTTP {status} after {elapsed:.3f}s; Retry-After={retry_after or 'not supplied'}. Pausing; no automatic retry.") from None
    except Halt:
        raise
    except (OSError,ValueError,lzma.LZMAError,http.client.HTTPException) as ex:
        raise Halt(f"{key}: request failed after {time.monotonic()-last_request:.3f}s: {type(ex).__name__}. Pausing; no automatic retry.") from None
    finally:
        last_completed = time.monotonic()

def rc(*args, capture=False):
    p=subprocess.run(["rclone",*args,"--retries","2","--low-level-retries","2","--contimeout","15s","--timeout","60s"],
                     text=True,capture_output=capture,check=False)
    if p.returncode:
        # Never print config/credentials; rclone failure must stop before more data requests.
        raise Halt(f"Drive operation {args[0]} failed (rclone exit {p.returncode})")
    return p.stdout if capture else ""

def archive_read(path, day):
    valid=set(day_keys(day))
    data={}
    rows={}
    with zipfile.ZipFile(path) as z:
        meta=json.loads(z.read("manifest.json"))
        if meta["utc_day"]!=day.isoformat(): raise ValueError("Checkpoint day mismatch")
        for key,row in meta["hours"].items():
            if key not in valid or row.get("status") not in {"ok","empty","missing"}:raise ValueError("Invalid checkpoint")
            if row["status"]=="ok":
                raw=z.read(key)
                if hashlib.sha256(raw).hexdigest()!=row["sha256"] or validate(raw)!=row["ticks"]:
                    raise ValueError("Checkpoint hash or tick count mismatch")
                data[key]=raw
            elif row["status"]=="empty" and row.get("bytes",0):
                raw=z.read(key)
                if validate(raw)!=0 or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
                    raise ValueError("Empty archive checksum mismatch")
                data[key]=raw
            rows[key]=row
    return data,rows

def archive_write(path,day,data,rows):
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_STORED) as z:
        for key,raw in sorted(data.items()): z.writestr(key,raw)
        z.writestr("manifest.json",json.dumps({"utc_day":day.isoformat(),"requested_hours":168,
            "resolved_hours":len(rows),"hours":rows},indent=2))
    if archive_read(path,day)[1]!=rows:raise ValueError("Archive verification failed")

def config_load(args):
    cfg={}
    if args.config:
        cfg=json.loads(pathlib.Path(args.config).read_text(encoding="utf-8"))
        if cfg.get("confirmed_provider_ready") is not True:
            raise Halt("Set confirmed_provider_ready only after normal provider access is restored.")
    else:
        if not args.confirm_provider_ready:raise Halt("Provider access must be confirmed before running.")
    start=dt.date.fromisoformat(cfg.get("start_date",args.start_date))
    end=dt.date.fromisoformat(cfg.get("end_date",args.end_date))
    delay=float(cfg.get("delay_seconds",args.delay_seconds))
    dest=cfg.get("drive_path",args.drive_path) or f"gdrive:DukascopyTickData/{start.isoformat()}_to_{end.isoformat()}"
    if start>end or (end-start).days>399 or end>=dt.datetime.now(dt.timezone.utc).date():
        raise ValueError("Choose <=400 complete UTC days; end date is inclusive.")
    if not MIN_DELAY<=delay<=600:raise ValueError("delay_seconds must be 5–600.")
    if not re.fullmatch(r"gdrive:[A-Za-z0-9_/-]+",dest) or ".." in dest:
        raise ValueError("Use a private gdrive: folder; other remotes are not supported.")
    return start,end,delay,dest.rstrip("/")

def run(args):
    start,end,delay,dest=config_load(args)
    # Verify Drive authentication and create dedicated private folders before network downloads.
    rc("mkdir",dest+"/daily")
    rc("mkdir",dest+"/partial")
    complete=set(rc("lsf",dest+"/daily","--files-only",capture=True).splitlines())
    partial=set(rc("lsf",dest+"/partial","--files-only",capture=True).splitlines())
    deadline=time.monotonic()+TOTAL_SECONDS
    day=start
    total=0
    with tempfile.TemporaryDirectory(prefix="dukascopy-") as work:
        work=pathlib.Path(work)
        while day<=end:
            filename=day.isoformat()+".zip"
            if filename in complete:
                print(f"{day} | complete archive already on Drive; skipped",flush=True)
                day+=dt.timedelta(days=1);continue
            local=work/filename
            data={};rows={}
            if filename in partial:
                rc("copyto",dest+"/partial/"+filename,str(local))
                data,rows=archive_read(local,day)
            if time.monotonic()+120>deadline:
                print("Run time budget reached; safely resumable from Drive.",flush=True)
                return
            def checkpoint(final=False):
                archive_write(local,day,data,rows)
                where=dest+("/daily/" if final else "/partial/")+filename
                rc("copyto",str(local),where,*(["--immutable"] if final else []))
                print(f"Drive {'daily' if final else 'checkpoint'}: {day} | {len(rows)}/168 hours | {sum(r['ticks'] for r in rows.values()):,} ticks",flush=True)
            count_since_save=0
            try:
                for key in day_keys(day):
                    if key in rows:continue
                    if time.monotonic()+120>deadline:
                        checkpoint()
                        print("Run time budget reached; safely resumable from Drive.",flush=True)
                        return
                    raw,meta=fetch(key,delay)
                    rows[key]=meta
                    if raw:data[key]=raw
                    count_since_save+=1
                    total+=1
                    print(f"{day} | {key} | HTTP {meta['http']} | {meta['elapsed_s']:.3f}s | {meta['bytes']:,} bytes | {meta['ticks']:,} ticks",flush=True)
                    if count_since_save>=14:
                        checkpoint();count_since_save=0
                checkpoint(final=True)
            except (Halt,KeyboardInterrupt) as ex:
                if rows:checkpoint()
                raise Halt(f"{day} | {len(rows)}/168 hours saved. {ex}") from None
            day+=dt.timedelta(days=1)
    print(f"Completed requested day archives. New resolved hours this run: {total}. Each day's manifest records missing/empty intervals; audit them before backtesting.",flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config")
    p.add_argument("--start-date",default=DEFAULT_START)
    p.add_argument("--end-date",default=DEFAULT_END)
    p.add_argument("--delay-seconds",type=float,default=MIN_DELAY)
    p.add_argument("--drive-path",default=DEFAULT_REMOTE)
    p.add_argument("--confirm-provider-ready",action="store_true")
    args=p.parse_args()
    try:run(args)
    except Halt as e:
        print(f"PAUSED: {e}",file=sys.stderr,flush=True)
        return 2
    return 0

if __name__=="__main__":raise SystemExit(main())
