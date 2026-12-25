"""Тонкий HTTP-шлюз: статика и маршрутизация к отдельным сервисам."""
import os
import urllib.request
import urllib.error
from flask import Flask, Response, request, jsonify

app=Flask(__name__,static_folder="static",static_url_path="/static")
COMMAND=os.getenv("COMMAND_URL","http://127.0.0.1:8001")
QUERY=os.getenv("QUERY_URL","http://127.0.0.1:8002")


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/health")
def health():
    return {"service":"gateway","status":"ok"}


@app.route("/api/<path:path>",methods=["GET","POST"])
def proxy(path):
    if path.startswith("commands/") or path in {"demo/write","demo/worker"}:
        target=COMMAND
    elif path.startswith("query/") or path in {"demo/read","demo/benchmark"}:
        target=QUERY
    else:
        return jsonify(error="Неизвестный маршрут"),404
    url=target+"/api/"+path
    if request.query_string:
        url+="?"+request.query_string.decode("ascii")
    req=urllib.request.Request(url,method=request.method,
                               data=request.get_data() if request.method=="POST" else None,
                               headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=60) as result:
            return Response(result.read(),status=result.status,content_type=result.headers.get("Content-Type","application/json"))
    except urllib.error.HTTPError as error:
        return Response(error.read(),status=error.code,content_type=error.headers.get("Content-Type","application/json"))
    except (urllib.error.URLError,TimeoutError):
        return jsonify(error="Сервис недоступен: "+target),503


if __name__=="__main__":
    app.run(host=os.getenv("BIND_HOST","127.0.0.1"),port=int(os.getenv("GATEWAY_PORT","8088")),threaded=True)
