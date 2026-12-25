"""Сравнение одного и того же запроса на нормализованных таблицах и проекции."""
import math
import statistics
import time
from .db import POSTGRES, transaction
from .model import SOURCE_SELECT, SOURCE_GROUP, FIELDS

# Подобранный пользователем паттерн сортировки: рейтинг, цена, ID.
NORMAL = (SOURCE_SELECT+" WHERE p.visible=0 AND p.category=? "+SOURCE_GROUP+
          " ORDER BY rating DESC, pr.price ASC, p.id ASC LIMIT 30")
CQRS = ("SELECT "+FIELDS+" FROM read.catalog WHERE visible=0 AND category=?"
        " ORDER BY rating DESC, price ASC, id ASC LIMIT 30")
CATS = ("GPU","CPU","MB","RAM","SSD","PSU","COOL","CASE")


def measure(repetitions=30):
    def elapsed(db,sql,params):
        start=time.perf_counter_ns()
        result=db.all(sql,params)
        return (time.perf_counter_ns()-start)/1_000_000,result

    def summary(values):
        return {"median":round(statistics.median(values),3),
                "p95":round(sorted(values)[math.ceil(len(values)*.95)-1],3),
                "mean":round(statistics.mean(values),3)}

    with transaction() as db:
        count=db.one("SELECT COUNT(*) AS n FROM write.products WHERE visible=0")["n"]
        reviews=db.one("""SELECT COUNT(*) AS n FROM write.reviews r JOIN write.products p ON p.id=r.product_id
                          WHERE p.visible=0""")["n"]
        if not count:
            raise ValueError("Добавьте тестовую выборку командой python -m shop.init_db")
        # Прогрев обеих моделей, затем чередование порядка замеров.
        db.all(NORMAL,("GPU",))
        db.all(CQRS,("GPU",))
        samples={"normal":[],"cqrs":[]}
        for index in range(repetitions):
            category=CATS[index%len(CATS)]
            queries=[("normal",NORMAL),("cqrs",CQRS)]
            if index%2:
                queries.reverse()
            outputs={}
            for name,query in queries:
                ms,rows=elapsed(db,query,(category,))
                samples[name].append(ms)
                outputs[name]=rows
            if outputs["normal"]!=outputs["cqrs"]:
                raise RuntimeError("Результаты запросов различаются, сравнение некорректно")
    return {"backend":"PostgreSQL" if POSTGRES else "SQLite", "products":count,"reviews":reviews,
            "repetitions":repetitions,"normal":summary(samples["normal"]),"cqrs":summary(samples["cqrs"]),
            "identical":True}
