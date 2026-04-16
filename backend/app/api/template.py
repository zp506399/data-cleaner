"""
DataScrub 配置模板 API
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ConfigTemplate
from ..schemas.template import TemplateCreate, TemplateResponse, TemplateUpdate

router = APIRouter(prefix="/api/templates", tags=["配置模板"])


@router.post("", response_model=TemplateResponse, status_code=201)
def create_template(body: TemplateCreate, db: Session = Depends(get_db)):
    template = ConfigTemplate(
        name=body.name,
        description=body.description,
        config=body.config,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@router.get("", response_model=list[TemplateResponse])
def list_templates(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    keyword: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(ConfigTemplate)
    if keyword:
        query = query.filter(ConfigTemplate.name.like(f"%{keyword}%"))

    offset = (page - 1) * page_size
    return query.order_by(ConfigTemplate.updated_at.desc()).offset(offset).limit(page_size).all()


@router.get("/{template_id}", response_model=TemplateResponse)
def get_template(template_id: int, db: Session = Depends(get_db)):
    template = db.query(ConfigTemplate).filter(ConfigTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    return template


@router.put("/{template_id}", response_model=TemplateResponse)
def update_template(template_id: int, body: TemplateUpdate, db: Session = Depends(get_db)):
    template = db.query(ConfigTemplate).filter(ConfigTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")

    if body.name is not None:
        template.name = body.name
    if body.description is not None:
        template.description = body.description
    if body.config is not None:
        template.config = body.config

    db.commit()
    db.refresh(template)
    return template


@router.delete("/{template_id}", status_code=204)
def delete_template(template_id: int, db: Session = Depends(get_db)):
    template = db.query(ConfigTemplate).filter(ConfigTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")

    db.delete(template)
    db.commit()
