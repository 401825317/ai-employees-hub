from __future__ import annotations

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from ai_employees.common.models import EmployeeType, JobCreateRequest

from .config import ControllerConfig
from .service import ControllerService


def build_telegram_application(
    service: ControllerService, config: ControllerConfig
) -> Application:
    application = Application.builder().token(config.telegram_bot_token).build()

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        await update.message.reply_text(
            "总控员工已上线。\n"
            "可用命令:\n"
            "/task A <内容>\n"
            "/task B <内容>\n"
            "/status <job_id>\n"
            "/approve <job_id>\n"
            "/reject <job_id>\n"
            "/jobs\n"
            "/b_strategy\n"
            "/b_promote\n"
            "/b_discard"
        )

    async def task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        if len(context.args) < 2:
            await update.message.reply_text("用法: /task A|B 任务内容")
            return
        employee_raw = context.args[0].upper().strip()
        if employee_raw not in {"A", "B"}:
            await update.message.reply_text("员工只能是 A 或 B")
            return

        request = JobCreateRequest(
            employee=EmployeeType(employee_raw),
            goal=" ".join(context.args[1:]).strip(),
            constraints=[],
        )
        created = service.create_job(
            request=request,
            created_by_chat_id=update.effective_chat.id,
            created_by_user_id=update.effective_user.id,
        )
        await update.message.reply_text(
            (
                f"✅ 已创建任务 `{created.job_id}`\n"
                f"员工: {created.employee.value}\n"
                f"风险: {created.risk_level.value}\n"
                f"状态: {created.status.value}"
            ),
            parse_mode="Markdown",
        )

    async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        if not context.args:
            await update.message.reply_text("用法: /status <job_id>")
            return
        job = service.get_job(context.args[0].strip())
        if not job:
            await update.message.reply_text("未找到任务")
            return
        await update.message.reply_text(
            (
                f"Job: `{job.job_id}`\n"
                f"员工: {job.employee.value}\n"
                f"状态: {job.status.value}\n"
                f"摘要: {job.result_summary or '-'}"
            ),
            parse_mode="Markdown",
        )

    async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        if not context.args:
            await update.message.reply_text("用法: /approve <job_id>")
            return
        job = service.approve_job(
            job_id=context.args[0].strip(),
            approver=str(update.effective_user.id),
        )
        if not job:
            await update.message.reply_text("未找到任务")
            return
        await update.message.reply_text(f"已处理审批: {job.job_id} -> {job.status.value}")

    async def reject(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        if not context.args:
            await update.message.reply_text("用法: /reject <job_id>")
            return
        job = service.reject_job(
            job_id=context.args[0].strip(),
            approver=str(update.effective_user.id),
        )
        if not job:
            await update.message.reply_text("未找到任务")
            return
        await update.message.reply_text(f"已拒绝: {job.job_id}")

    async def jobs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _is_chat_allowed(update, config):
            return
        records = service.list_jobs(limit=10)
        if not records:
            await update.message.reply_text("暂无任务")
            return
        lines = [
            f"`{job.job_id}` | {job.employee.value} | {job.status.value}"
            for job in records
        ]
        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    async def b_strategy(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await _create_b_control_job(
            update=update,
            config=config,
            service=service,
            action="snapshot",
            action_name="查询B策略状态",
        )

    async def b_promote(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await _create_b_control_job(
            update=update,
            config=config,
            service=service,
            action="promote_candidate",
            action_name="发布B候选策略",
        )

    async def b_discard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await _create_b_control_job(
            update=update,
            config=config,
            service=service,
            action="discard_candidate",
            action_name="放弃B候选策略",
        )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("task", task))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("approve", approve))
    application.add_handler(CommandHandler("reject", reject))
    application.add_handler(CommandHandler("jobs", jobs))
    application.add_handler(CommandHandler("b_strategy", b_strategy))
    application.add_handler(CommandHandler("b_promote", b_promote))
    application.add_handler(CommandHandler("b_discard", b_discard))
    return application


async def _create_b_control_job(
    *,
    update: Update,
    config: ControllerConfig,
    service: ControllerService,
    action: str,
    action_name: str,
) -> None:
    if not _is_chat_allowed(update, config):
        return
    try:
        created = service.create_b_control_job(
            action=action,
            created_by_chat_id=update.effective_chat.id,
            created_by_user_id=update.effective_user.id,
        )
    except ValueError as exc:
        await update.message.reply_text(str(exc))
        return

    await update.message.reply_text(
        (
            f"✅ 已创建B控制任务 `{created.job_id}`\n"
            f"动作: {action_name}\n"
            f"风险: {created.risk_level.value}\n"
            f"状态: {created.status.value}\n"
            "说明: 若为 awaiting_approval，请先 /approve <job_id>"
        ),
        parse_mode="Markdown",
    )


def _is_chat_allowed(update: Update, config: ControllerConfig) -> bool:
    if not config.allowed_chat_ids:
        return True
    return bool(update.effective_chat and update.effective_chat.id in config.allowed_chat_ids)
