from __future__ import annotations

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from ai_employees.common.models import EmployeeType

from .config import WorkerConfig
from .runtime import WorkerRuntime


def build_worker_application(runtime: WorkerRuntime, config: WorkerConfig) -> Application:
    application = Application.builder().token(config.telegram_bot_token).build()

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return

        command_lines = ["命令: /pause /resume /runonce /health"]
        if config.employee == EmployeeType.B:
            if config.disable_local_b_strategy_commands:
                command_lines.append("B策略本地命令已禁用，请在总控使用 /b_strategy /b_promote /b_discard")
            else:
                command_lines.append("B命令: /strategy /promote_candidate /discard_candidate")

        await update.message.reply_text(
            "Worker已上线。\n"
            f"worker_id={config.worker_id}\n"
            f"employee={config.employee.value}\n"
            + "\n".join(command_lines)
        )

    async def pause(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        runtime.paused = True
        await update.message.reply_text("已暂停拉取任务")

    async def resume(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        runtime.paused = False
        await update.message.reply_text("已恢复拉取任务")

    async def health(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        await update.message.reply_text(
            f"状态: {'paused' if runtime.paused else 'running'}\n"
            f"controller: {config.controller_base_url}\n"
            f"employee: {config.employee.value}\n"
            f"disable_local_b_strategy_commands: {config.disable_local_b_strategy_commands}"
        )

    async def runonce(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        handled = await runtime.poll_once()
        await update.message.reply_text("已执行一次轮询" if handled else "暂无可执行任务")

    async def strategy(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        snapshot = runtime.get_training_snapshot()
        if not snapshot:
            await update.message.reply_text("仅员工B支持训练策略状态查询")
            return
        await update.message.reply_text(
            "策略状态\n"
            f"active: {snapshot.get('active_strategy_version', '-')}\n"
            f"candidate: {snapshot.get('candidate_strategy_version', '-')}\n"
            f"stage: {snapshot.get('candidate_stage', '-')}\n"
            f"last_score: {snapshot.get('last_score', 0)}\n"
            f"avg_score_5: {snapshot.get('avg_score_5', 0)}\n"
            f"recent_failures: {snapshot.get('recent_failures', 0)}\n"
            f"notes: {snapshot.get('notes', '-') or '-'}"
        )

    async def promote_candidate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        snapshot = runtime.promote_candidate(operator=str(update.effective_user.id))
        if not snapshot:
            await update.message.reply_text("仅员工B支持候选策略发布")
            return
        await update.message.reply_text(
            f"发布结果: active={snapshot.get('active_strategy_version', '-')}\n"
            f"candidate={snapshot.get('candidate_strategy_version', '-')}\n"
            f"stage={snapshot.get('candidate_stage', '-')}\n"
            f"notes={snapshot.get('notes', '-') or '-'}"
        )

    async def discard_candidate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        snapshot = runtime.discard_candidate(operator=str(update.effective_user.id))
        if not snapshot:
            await update.message.reply_text("仅员工B支持候选策略回滚")
            return
        await update.message.reply_text(
            f"回滚结果: active={snapshot.get('active_strategy_version', '-')}\n"
            f"candidate={snapshot.get('candidate_strategy_version', '-')}\n"
            f"stage={snapshot.get('candidate_stage', '-')}\n"
            f"notes={snapshot.get('notes', '-') or '-'}"
        )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("pause", pause))
    application.add_handler(CommandHandler("resume", resume))
    application.add_handler(CommandHandler("health", health))
    application.add_handler(CommandHandler("runonce", runonce))

    if config.employee == EmployeeType.B and not config.disable_local_b_strategy_commands:
        application.add_handler(CommandHandler("strategy", strategy))
        application.add_handler(CommandHandler("promote_candidate", promote_candidate))
        application.add_handler(CommandHandler("discard_candidate", discard_candidate))

    return application


def _is_chat_allowed(update: Update, config: WorkerConfig) -> bool:
    if not config.allowed_chat_ids:
        return True
    return bool(update.effective_chat and update.effective_chat.id in config.allowed_chat_ids)
