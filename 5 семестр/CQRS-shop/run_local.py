"""Локальный запуск без Docker. Применяется SQLite, если DATABASE_URL не задан."""
import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser(description="Запуск микросервисов CQRS Shop")
    parser.add_argument("--benchmark-size",type=int,default=20000)
    parser.add_argument("--port",type=int,default=8088)
    args=parser.parse_args()
    if not 1024<=args.port<=65535 or args.port in (8001,8002):
        parser.error("Порт должен быть от 1024 до 65535 и отличаться от 8001 и 8002")
    if args.benchmark_size<0:
        parser.error("benchmark-size must be non-negative")
    env=dict(os.environ,PYTHONUNBUFFERED="1",BIND_HOST="127.0.0.1",
             GATEWAY_PORT=str(args.port))
    subprocess.run([sys.executable,"-m","shop.init_db","--benchmark-size",str(args.benchmark_size)],
                   cwd=ROOT,env=env,check=True)
    processes=[]
    def shutdown():
        for process in processes:
            if process.poll() is None:process.terminate()
        for process in processes:
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill()
    signal.signal(signal.SIGTERM,lambda sig,frame:sys.exit(0))
    try:
        for module in ("command","query","worker","gateway"):
            processes.append(subprocess.Popen([sys.executable,"-m","shop."+module],cwd=ROOT,env=env))
        print(f"Открой http://localhost:{args.port} . Остановка: Ctrl+C",flush=True)
        while True:
            if any(p.poll() is not None for p in processes):
                raise RuntimeError("Один из сервисов завершился. Проверь сообщения выше.")
            time.sleep(.5)
    except KeyboardInterrupt:
        print("Остановка сервисов…",flush=True)
    finally:
        shutdown()


if __name__=="__main__":
    main()
