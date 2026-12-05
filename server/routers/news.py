"""News feed endpoints."""
from typing import Literal

from fastapi import APIRouter

from core.jin10_mcp import status as jin10_mcp_status
from core.recent_news import get_recent_news

router = APIRouter(prefix='/api/news')


@router.get('/recent')
def recent_news(refresh: bool = False,
                provider: Literal['auto', 'eastmoney', 'google', 'jin10', 'domestic'] = 'auto'):
    return get_recent_news(refresh=refresh, provider=provider)


@router.get('/jin10/status')
def get_jin10_mcp_status():
    return jin10_mcp_status()
