import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta

from app.services.certificate_service import auto_finish_expired_projects

scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")


async def run_auto_certificate_task():
    print(f"[{datetime.now()}] 开始执行自动颁证扫描任务...")
    cert_count = await auto_finish_expired_projects()
    print(f"[{datetime.now()}] 自动颁证扫描任务完成，生成 {cert_count} 份证书")


def start_scheduler():
    scheduler.add_job(
        run_auto_certificate_task,
        trigger=IntervalTrigger(hours=1),
        id="auto_certificate_issuance",
        name="自动扫描过期项目并颁发证书",
        replace_existing=True,
        next_run_time=datetime.now() + timedelta(seconds=10),
    )
    scheduler.start()
    print("[定时任务] 已启动自动颁证扫描任务，每1小时执行一次")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        print("[定时任务] 已停止自动颁证扫描任务")
