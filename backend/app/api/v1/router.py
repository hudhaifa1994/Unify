from fastapi import APIRouter

from app.api.v1 import (
    advances,
    approvals,
    attachments,
    auth,
    budgets,
    dashboard,
    debts,
    expenses,
    operations,
    programs,
    reports,
    sync,
    team,
    treasury,
    vouchers,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(programs.router)
api_router.include_router(budgets.router)
api_router.include_router(expenses.router)
api_router.include_router(team.router)
api_router.include_router(advances.router)
api_router.include_router(vouchers.router)
api_router.include_router(approvals.router)
api_router.include_router(reports.router)
api_router.include_router(attachments.router)
api_router.include_router(operations.router)
api_router.include_router(treasury.router)
api_router.include_router(debts.router)
api_router.include_router(sync.router)
