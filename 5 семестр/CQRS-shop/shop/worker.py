"""Асинхронно строит модель чтения из событий transactional outbox."""
import os
import time
from .db import POSTGRES, transaction
from .model import project_product, now


def process_one():
    with transaction(write=True) as db:
        # В PostgreSQL блокировка control сериализует Worker и переключатель паузы.
        lock = " FOR UPDATE" if POSTGRES else ""
        if db.one("SELECT paused FROM write.control WHERE id=1" + lock)["paused"]:
            return False
        event = db.one("""
            SELECT id,event_type,product_id,order_id
            FROM write.events WHERE processed_at IS NULL ORDER BY id LIMIT 1
            """ + (" FOR UPDATE" if POSTGRES else ""))
        if not event:
            return False

        # Сводим текущие исходные данные товара в одну карточку.
        project_product(db,event["product_id"])
        if event["order_id"] is not None:
            order = db.one("""SELECT o.id,o.total,o.created_at,SUM(i.quantity) AS quantity
                              FROM write.orders o JOIN write.order_items i ON i.order_id=o.id
                              WHERE o.id=? GROUP BY o.id,o.total,o.created_at""", (event["order_id"],))
            db.execute("""INSERT INTO read.orders(id,total,quantity,created_at) VALUES(?,?,?,?)
                          ON CONFLICT(id) DO UPDATE SET total=excluded.total,quantity=excluded.quantity,
                          created_at=excluded.created_at""",
                       (order["id"],order["total"],order["quantity"],order["created_at"]))
        # Проекция и отметка обработки фиксируются вместе. При сбое обе откатываются.
        db.execute("UPDATE write.events SET processed_at=? WHERE id=?", (now(),event["id"]))
        db.execute("""UPDATE read.projection_state SET processed_count=processed_count+1,
                      last_event_id=CASE WHEN last_event_id>? THEN last_event_id ELSE ? END WHERE id=1""",
                   (event["id"],event["id"]))
        return True


def run():
    delay = float(os.getenv("WORKER_INTERVAL","0.35"))
    print("Worker: ожидание событий",flush=True)
    while True:
        try:
            process_one()
            time.sleep(delay)
        except Exception as exc:
            print(f"Worker: {exc}; повтор через 1 с",flush=True)
            time.sleep(1)


if __name__ == "__main__":
    run()
