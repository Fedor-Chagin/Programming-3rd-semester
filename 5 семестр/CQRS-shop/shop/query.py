"""Query Service: каталог и история заказов читаются только из готовой проекции."""
import os
from flask import Flask, request, jsonify
from .db import transaction
from .model import FIELDS
from .benchmark import measure

app=Flask(__name__)

SORTS = {"popular":"rating DESC, id","price_asc":"price ASC, id",
         "price_desc":"price DESC, id","name":"name ASC, id","default":"id"}


@app.get("/health")
def health():
    return {"service":"query","status":"ok"}


@app.get("/api/query/catalog")
def catalog():
    conditions=["visible=1"]
    params=[]
    category=request.args.get("category","")
    search=request.args.get("q","").strip()[:100]
    if category:
        conditions.append("category=?")
        params.append(category)
    if search:
        escaped=search.lower().replace("!", "!!").replace("%", "!%").replace("_", "!_")
        conditions.append("(LOWER(name) LIKE ? ESCAPE '!' OR LOWER(brand) LIKE ? ESCAPE '!')")
        params.extend([f"%{escaped}%"]*2)
    if request.args.get("in_stock")=="1":
        conditions.append("stock>0")
    ordering=SORTS.get(request.args.get("sort","default"),SORTS["default"])
    with transaction() as db:
        items=db.all(f"SELECT {FIELDS} FROM read.catalog WHERE "+" AND ".join(conditions)+
                     " ORDER BY "+ordering,tuple(params))
    return jsonify(items=items)


@app.get("/api/query/orders")
def orders():
    with transaction() as db:
        return jsonify(items=db.all("SELECT id,total,quantity,created_at FROM read.orders ORDER BY id DESC LIMIT 30"))


@app.get("/api/demo/read")
def read_status():
    with transaction() as db:
        state=db.one("SELECT last_event_id,processed_count FROM read.projection_state WHERE id=1")
        items=db.all("SELECT id,name,price,stock FROM read.catalog WHERE visible=1 ORDER BY id")
        orders=db.one("SELECT COUNT(*) AS n FROM read.orders")["n"]
    return {**state,"products":items,"orders":orders}


@app.post("/api/demo/benchmark")
def benchmark():
    # Изолированный диагностический эксперимент. Только здесь сравниваем с исходной моделью.
    try:
        return jsonify(measure())
    except ValueError as exc:
        return jsonify(error=str(exc)),400


if __name__=="__main__":
    app.run(host=os.getenv("BIND_HOST","127.0.0.1"),port=int(os.getenv("QUERY_PORT","8002")),threaded=True)
