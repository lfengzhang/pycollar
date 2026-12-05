"""Backtest research notes."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from core.backtest_notes import BacktestNotePayload, note_summary, save_note
from core.database import BacktestNote
from dependencies import get_db

router = APIRouter(prefix='/api/backtest-notes')


@router.get('')
def list_backtest_notes(page: int = Query(1, ge=1), db: Session = Depends(get_db)):
    page_size = 12
    notes = db.query(BacktestNote)
    rows = notes.order_by(BacktestNote.created_at.desc(), BacktestNote.id.desc()).offset(
        (page - 1) * page_size).limit(page_size)
    return {'items': [note_summary(note) for note in rows], 'total': notes.count()}


@router.get('/{note_id}')
def get_backtest_note(note_id: UUID, db: Session = Depends(get_db)):
    note = db.get(BacktestNote, str(note_id))
    if note is None:
        raise HTTPException(status_code=404, detail='回测心得不存在')
    return {**note_summary(note), 'content': note.content, 'snapshot': note.snapshot}


@router.put('/{note_id}')
def put_backtest_note(note_id: UUID, payload: BacktestNotePayload, db: Session = Depends(get_db)):
    save_note(db, str(note_id), payload)
    return {'id': str(note_id)}
