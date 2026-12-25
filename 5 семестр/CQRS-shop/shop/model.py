"""Данные, которые нужны каталогу. Проекция используется Worker и при инициализации."""
from datetime import datetime, timezone

# Один и тот же состав результата применяется в SQL без CQRS и в проекции CQRS.
SOURCE_SELECT = """
SELECT p.id, p.name, p.category, p.brand, p.spec, p.visible,
       pr.price, i.stock,
       CAST(COALESCE(ROUND(AVG(r.rating), 2), 0) AS DOUBLE PRECISION) AS rating,
       COUNT(r.id) AS review_count
FROM write.products p
JOIN write.prices pr ON pr.product_id = p.id
JOIN write.inventory i ON i.product_id = p.id
LEFT JOIN write.reviews r ON r.product_id = p.id
"""
SOURCE_GROUP = """
GROUP BY p.id, p.name, p.category, p.brand, p.spec, p.visible, pr.price, i.stock
"""
FIELDS = "id,name,category,brand,spec,visible,price,stock,rating,review_count"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def source_product(db, product_id):
    return db.one(SOURCE_SELECT + " WHERE p.id = ? " + SOURCE_GROUP, (product_id,))


def project_product(db, product_id):
    product = source_product(db, product_id)
    if product:
        upsert_catalog(db, [product])


def upsert_catalog(db, products):
    db.many("""
        INSERT INTO read.catalog
        (id,name,category,brand,spec,visible,price,stock,rating,review_count)
        VALUES (?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET
          name=excluded.name, category=excluded.category, brand=excluded.brand,
          spec=excluded.spec, visible=excluded.visible, price=excluded.price,
          stock=excluded.stock, rating=excluded.rating, review_count=excluded.review_count
        """, [tuple(p[k] for k in FIELDS.split(",")) for p in products])


def emit(db, event_type, product_id, order_id=None):
    """Событие пишется той же транзакцией, что и изменение исходных данных."""
    return db.one("""
        INSERT INTO write.events(event_type, product_id, order_id, created_at)
        VALUES (?,?,?,?) RETURNING id
        """, (event_type, product_id, order_id, now()))["id"]
