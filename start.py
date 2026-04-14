"""Start both the Slack bot and FastAPI web server."""
import multiprocessing
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def run_slack_bot():
    from slack_bolt.adapter.socket_mode import SocketModeHandler
    import config
    import db
    from app import app, _start_scheduler

    db.init_db()
    _start_scheduler()
    logging.info("⚡ Slack bot starting…")
    SocketModeHandler(app, config.SLACK_APP_TOKEN).start()


def run_web_server():
    import uvicorn
    import config

    logging.info(f"🌐 FastAPI starting on port {config.WEB_PORT}…")
    uvicorn.run("web:app", host="0.0.0.0", port=config.WEB_PORT, log_level="info")


if __name__ == "__main__":
    bot_process = multiprocessing.Process(target=run_slack_bot, name="slack-bot")
    web_process = multiprocessing.Process(target=run_web_server, name="web-server")

    bot_process.start()
    web_process.start()

    logging.info("🚀 SDR Prospect Bot — both services running")

    bot_process.join()
    web_process.join()
