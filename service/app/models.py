from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str]


class Method(Base):
    __tablename__ = "methods"
    code: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    description: Mapped[str]
    computable: Mapped[bool]


class Experiment(Base):
    __tablename__ = "experiments"
    __table_args__ = (
        CheckConstraint("horizon BETWEEN 1 AND 500"),
        CheckConstraint("hypothesis IN ('H1','H2')"),
        CheckConstraint("status='completed'"),
        CheckConstraint(
            "(builtin AND owner_id IS NULL AND seed_key IS NOT NULL) OR (NOT builtin AND owner_id IS NOT NULL AND seed_key IS NULL)"
        ),
        Index("ix_comparison", "hypothesis", "protocol", "horizon", "dataset"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    hypothesis: Mapped[str]
    model: Mapped[str] = mapped_column(ForeignKey("methods.code"), index=True)
    config: Mapped[dict[str, object]] = mapped_column(JSON)
    dataset: Mapped[str]
    protocol: Mapped[str]
    horizon: Mapped[int]
    status: Mapped[str] = mapped_column(default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    source: Mapped[str]
    builtin: Mapped[bool]
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    seed_key: Mapped[str | None] = mapped_column(unique=True)
    metrics: Mapped[list["Metric"]] = relationship(
        cascade="all, delete-orphan", order_by="Metric.name"
    )

    @property
    def unit(self) -> str:
        return "с" if self.hypothesis == "H1" else "кадр"


class Metric(Base):
    __tablename__ = "metrics"
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[float | None]
