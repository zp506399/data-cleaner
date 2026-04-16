from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from ..database import Base


class FieldMapping(Base):
    __tablename__ = "field_mapping"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("clean_task.id"), nullable=False)
    excel_header = Column(String(200), nullable=False)
    db_field = Column(String(200), nullable=False)
    is_core = Column(Boolean, default=False)
    sort_order = Column(Integer, default=0)

    task = relationship("CleanTask", back_populates="field_mappings")
    plugin_bindings = relationship("PluginBinding", back_populates="field_mapping", cascade="all, delete-orphan")


class PluginBinding(Base):
    __tablename__ = "plugin_binding"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mapping_id = Column(Integer, ForeignKey("field_mapping.id"), nullable=False)
    plugin_name = Column(String(100), nullable=False)
    is_required = Column(Boolean, default=False)
    fail_action = Column(String(20), default="nullify")  # nullify / discard
    plugin_params = Column(JSON, default={})
    sort_order = Column(Integer, default=0)

    field_mapping = relationship("FieldMapping", back_populates="plugin_bindings")
