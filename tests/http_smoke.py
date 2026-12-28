"""Exercise a real Uvicorn HTTP listener with a temporary SQLite database."""
import http.cookiejar
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error

root=pathlib.Path(__file__).resolve().parents[1]
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
origin=f"http://127.0.0.1:{port}"
with tempfile.TemporaryDirectory() as temp:
    env=dict(os.environ, BCL_INSECURE_DEV="1", BCL_ORIGINS=origin,
             BCL_DB_PATH=str(pathlib.Path(temp)/"test.sqlite3"))
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1",
                           "--port",str(port),"--no-access-log"],cwd=root,env=env,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    clients=[urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())) for _ in range(2)]
    def req(client,path,payload=None,csrf=None,method="POST"):
        headers={}
        if payload is not None:
            headers={"Content-Type":"application/json","Origin":origin,"X-CSRF-Token":csrf or ""}
        request=urllib.request.Request(origin+path,data=json.dumps(payload).encode() if payload is not None else None,
                                       headers=headers,method=method if payload is not None else "GET")
        try:
            with client.open(request,timeout=8) as r: return r.status,r.read()
        except urllib.error.HTTPError as e:
            return e.code,e.read()
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("Uvicorn exited on startup.")
            try:
                if req(clients[0],"/healthz")[0]==200: break
            except (urllib.error.URLError,TimeoutError):
                pass
            time.sleep(.1)
        else: raise RuntimeError("HTTP listener did not start.")
        a,b=clients
        assert req(a,"/")[0]==200
        count=len(json.loads(req(a,"/catalog.json")[1]))
        assert count>=2886
        assert req(a,"/api/bookshelf")[0]==401
        ca=json.loads(req(a,"/api/account")[1])["csrfToken"]
        cb=json.loads(req(b,"/api/account")[1])["csrfToken"]
        assert ca!=cb
        status,reply=req(a,"/api/auth/signup",{"username":"SmokeReaderA","password":"Test-only-Secure-1234"},ca)
        assert status==200,(status,reply)
        ca=json.loads(reply)["csrfToken"]
        status,reply=req(b,"/api/auth/signup",{"username":"SmokeReaderB","password":"Test-only-Secure-7642"},cb)
        assert status==200,(status,reply)
        cb=json.loads(reply)["csrfToken"]
        book={"id":"r001","title":"The Holy Bible","author":"Sacred Scripture","url":"","isbn":"","notes":"Test notes","owned":True,"status":"reading"}
        assert req(a,"/api/bookshelf",book,"bad-token")[0]==403
        assert req(a,"/api/bookshelf",book,ca)[0]==200
        assert json.loads(req(a,"/api/bookshelf")[1])["items"][0]["status"]=="reading"
        assert json.loads(req(b,"/api/bookshelf")[1])["items"]==[]
        assert req(a,"/api/auth/logout",{},ca)[0]==200
        assert req(a,"/api/bookshelf")[0]==401
        ca=json.loads(req(a,"/api/account")[1])["csrfToken"]
        status,reply=req(a,"/api/auth/login",{"username":"smokereadera","password":"Test-only-Secure-1234"},ca)
        assert status==200,(status,reply)
        ca=json.loads(reply)["csrfToken"]
        assert json.loads(req(a,"/api/bookshelf")[1])["items"][0]["owned"] is True
        assert req(a,"/api/bookshelf",{"id":"r001"},ca,method="DELETE")[0]==200
        assert json.loads(req(a,"/api/bookshelf")[1])["items"]==[]
        print(f"PASS: real Uvicorn HTTP entry point, {count} records, two independent accounts, CSRF, save, logout, relogin, persistence, delete.")
    finally:
        proc.terminate()
        try: out,_=proc.communicate(timeout=5)
        except subprocess.TimeoutExpired: proc.kill();out,_=proc.communicate()
        if proc.returncode not in (0,-15):
            print(out,file=sys.stderr)
