"""Command Service: изменение состояния, проверка правил, transactional outbox."""
import os
from flask import Flask, request, jsonify
from .db import transaction
from .model import emit, now

app = Flask(__name__)


class Conflict(Exception):
    pass


def number(value, name, minimum=1, maximum=1000000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name}: допустимое целое число от {minimum} до {maximum}")
    return value


def product_exists(db, product_id):
    product = db.one("SELECT id,name FROM write.products WHERE id=? AND visible=1", (product_id,))
    if product is None:
        raise ValueError("Товар не существует")
    return product


def place_order(items):
    """Проверка + списание + заказ + события в единой транзакции."""
    if not isinstance(items,list) or not items or len(items)>10:
        raise ValueError("Нужно от 1 до 10 позиций")
    quantities = {}
    for item in items:
        if not isinstance(item,dict):
            raise ValueError("Некорректная позиция")
        pid = number(item.get("id"), "ID")
        qty = number(item.get("quantity"), "Количество", maximum=100)
        quantities[pid] = quantities.get(pid,0) + qty
        if quantities[pid]>100:
            raise ValueError("Количество товара не должно превышать 100")

    with transaction(write=True) as db:
        reserved = []
        # Единый порядок блокировки товаров уменьшает риск взаимных блокировок.
        for pid, qty in sorted(quantities.items()):
            product = product_exists(db, pid)
            stock = db.one("""
                UPDATE write.inventory SET stock=stock-?
                WHERE product_id=? AND stock>=? RETURNING stock
                """, (qty,pid,qty))
            if stock is None:
                raise Conflict(f"Недостаточно товара: {product['name']}")
            price = db.one("SELECT price FROM write.prices WHERE product_id=?", (pid,))["price"]
            reserved.append((pid, qty, price))
        total = sum(qty*price for pid,qty,price in reserved)
        order_id = db.one("INSERT INTO write.orders(total,created_at) VALUES(?,?) RETURNING id",
                          (total,now()))["id"]
        events = []
        for pid,qty,price in reserved:
            db.execute("INSERT INTO write.order_items(order_id,product_id,quantity,price) VALUES(?,?,?,?)",
                       (order_id,pid,qty,price))
            events.append(emit(db,"OrderPlaced",pid,order_id))
    return {"order_id":order_id, "total":total, "events":events}


def change_product(product_id, action, value):
    with transaction(write=True) as db:
        product_exists(db,product_id)
        if action == "price":
            value = number(value,"Цена",maximum=10000000)
            db.execute("UPDATE write.prices SET price=? WHERE product_id=?", (value,product_id))
            event = "PriceChanged"
        elif action == "restock":
            value = number(value,"Поставка",maximum=100000)
            db.execute("UPDATE write.inventory SET stock=stock+? WHERE product_id=?", (value,product_id))
            event = "StockReplenished"
        elif action == "set_stock":
            value = number(value,"Остаток",minimum=0,maximum=100000)
            db.execute("UPDATE write.inventory SET stock=? WHERE product_id=?", (value,product_id))
            event = "StockAdjusted"
        elif action == "review":
            value = number(value,"Оценка",maximum=5)
            db.execute("INSERT INTO write.reviews(product_id,rating) VALUES(?,?)", (product_id,value))
            event = "ReviewAdded"
        else:
            raise ValueError("Неизвестная команда")
        event_id = emit(db,event,product_id)
    return {"event_id":event_id, "event_type":event}


@app.errorhandler(ValueError)
def bad_request(exc):
    return jsonify(error=str(exc)),400


@app.errorhandler(Conflict)
def conflict(exc):
    return jsonify(error=str(exc)),409


def json_body():
    data=request.get_json(silent=True)
    if not isinstance(data,dict):
        raise ValueError("Нужно передать JSON-объект")
    return data


@app.get("/health")
def health():
    return {"service":"command","status":"ok"}


@app.post("/api/commands/orders")
def order():
    return jsonify(place_order(json_body().get("items"))),201


@app.post("/api/commands/products/<int:product_id>/<action>")
def change(product_id,action):
    return jsonify(change_product(product_id,action,json_body().get("value"))),200


@app.post("/api/demo/worker")
def pause_worker():
    paused = json_body().get("paused")
    if type(paused) is not bool:
        raise ValueError("paused должен быть true или false")
    with transaction(write=True) as db:
        db.execute("UPDATE write.control SET paused=? WHERE id=1", (int(paused),))
    return {"paused":paused}


@app.get("/api/demo/write")
def write_status():
    """Диагностика стенда, не API каталога."""
    with transaction() as db:
        control = db.one("SELECT paused FROM write.control WHERE id=1")
        counts = db.one("SELECT COUNT(*) AS total, COUNT(processed_at) AS processed FROM write.events")
        items = db.all("""SELECT p.id,p.name,p.category,i.stock,pr.price 
                          FROM write.products p JOIN write.prices pr ON pr.product_id=p.id
                          JOIN write.inventory i ON i.product_id=p.id
                          WHERE p.visible=1 ORDER BY p.id""")
        events = db.all("""SELECT id,event_type,product_id,order_id,created_at,processed_at
                            FROM write.events ORDER BY id DESC LIMIT 15""")
        orders = db.one("SELECT COUNT(*) AS n FROM write.orders")["n"]
    return {"paused":bool(control["paused"]), **counts, "pending":counts["total"]-counts["processed"],
            "products":items,"events":events,"orders":orders}


if __name__ == "__main__":
    app.run(host=os.getenv("BIND_HOST","127.0.0.1"), port=int(os.getenv("COMMAND_PORT","8001")), threaded=True)
