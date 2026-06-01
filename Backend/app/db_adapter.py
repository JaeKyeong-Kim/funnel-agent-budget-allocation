"""
EDMOND DB Adapter — 데이터 소스 추상화 레이어
=============================================

현재: CSV 파일에서 직접 로드 (CSVAdapter) ← 기본값
미래: PostgreSQL / MySQL / BigQuery 연결 (DatabaseAdapter)

DB 전환 방법:
  1. 환경변수 설정:
       DATA_ADAPTER_TYPE=postgresql
       DB_HOST=your-db-host
       DB_PORT=5432
       DB_NAME=marketing_analytics
       DB_USER=edmond
       DB_PASSWORD=your-password
  2. pip install sqlalchemy psycopg2-binary
  3. 아래 DatabaseAdapter 클래스의 주석 해제

사용 예시:
  from app.db_adapter import get_adapter
  adapter = get_adapter()
  weeks = adapter.list_available_weeks()
  df = adapter.load_week("2024-W15")
  changed = adapter.get_new_or_modified_weeks()
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd


# ---------------------------------------------------------------------------
# 추상 인터페이스
# ---------------------------------------------------------------------------

class DataAdapter(ABC):
    """데이터 소스 추상 인터페이스 — CSV / DB 공통 API."""

    @abstractmethod
    def list_available_weeks(self) -> List[str]:
        """사용 가능한 주간 목록 반환 (정렬)."""

    @abstractmethod
    def load_week(self, week: str) -> pd.DataFrame:
        """특정 주간 원본 데이터 로드."""

    @abstractmethod
    def load_all(self) -> pd.DataFrame:
        """전체 데이터 로드 (주의: 2M+ 행 가능)."""

    @abstractmethod
    def health_check(self) -> Dict:
        """데이터 소스 연결 상태 확인."""

    def get_new_or_modified_weeks(self) -> List[str]:
        """신규 또는 변경된 주차 목록 반환 (서브클래스에서 재정의)."""
        return []


# ---------------------------------------------------------------------------
# CSV 어댑터 (현재 운영 중)
# ---------------------------------------------------------------------------

class CSVAdapter(DataAdapter):
    """Dataset/weekly/*.csv 파일 기반 어댑터 — 현재 기본값."""

    def __init__(self, weekly_dir: Path) -> None:
        self.weekly_dir = Path(weekly_dir)
        # 파일 → 마지막 수정시간 캐시 (변경 감지용)
        self._file_mtimes: Dict[str, float] = {}

    def list_available_weeks(self) -> List[str]:
        weeks: List[str] = []
        for f in sorted(self.weekly_dir.glob("*.csv")):
            name = f.stem
            # _weekly_summary.txt 등 메타 파일 제외
            if "-W" in name and not f.name.startswith("_"):
                weeks.append(name)
        return weeks

    def load_week(self, week: str) -> pd.DataFrame:
        fpath = self.weekly_dir / f"{week}.csv"
        if not fpath.exists():
            raise FileNotFoundError(f"Week file not found: {fpath}")
        df = pd.read_csv(fpath, low_memory=False)
        # 수정 시간 캐시 갱신
        self._file_mtimes[week] = fpath.stat().st_mtime
        return df

    def load_all(self) -> pd.DataFrame:
        frames: List[pd.DataFrame] = []
        for week in self.list_available_weeks():
            try:
                df = self.load_week(week)
                df["week"] = week
                frames.append(df)
            except Exception as exc:
                print(f"⚠️  [CSVAdapter] Skip {week}: {exc}")
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    def get_new_or_modified_weeks(self) -> List[str]:
        """파일 시스템 변경 감지 — 신규/수정된 주차만 반환."""
        changed: List[str] = []
        if not self.weekly_dir.exists():
            return changed
        for f in self.weekly_dir.glob("*.csv"):
            name = f.stem
            if "-W" not in name or f.name.startswith("_"):
                continue
            mtime = f.stat().st_mtime
            if self._file_mtimes.get(name, 0) < mtime:
                changed.append(name)
        return sorted(changed)

    def mark_loaded(self, weeks: Optional[List[str]] = None) -> None:
        """로드 완료 표시 — 이후 변경 감지에서 제외됨."""
        target = weeks or self.list_available_weeks()
        for week in target:
            fpath = self.weekly_dir / f"{week}.csv"
            if fpath.exists():
                self._file_mtimes[week] = fpath.stat().st_mtime

    def health_check(self) -> Dict:
        weeks = self.list_available_weeks()
        total_size = sum(
            (self.weekly_dir / f"{w}.csv").stat().st_size
            for w in weeks
            if (self.weekly_dir / f"{w}.csv").exists()
        )
        return {
            "type": "csv",
            "weeklyDir": str(self.weekly_dir),
            "weeksAvailable": len(weeks),
            "earliestWeek": weeks[0] if weeks else None,
            "latestWeek": weeks[-1] if weeks else None,
            "totalSizeMB": round(total_size / 1024 / 1024, 1),
        }


# ---------------------------------------------------------------------------
# DB 어댑터 (향후 연결용 플레이스홀더)
# ---------------------------------------------------------------------------

class DatabaseAdapter(DataAdapter):
    """
    PostgreSQL / MySQL 연결 어댑터 — 현재 미구현 (placeholder).

    활성화 방법:
      1. pip install sqlalchemy psycopg2-binary   # PostgreSQL
         또는: pip install sqlalchemy aiomysql    # MySQL
      2. 환경변수 설정 (아래 클래스 변수 참고)
      3. __init__ 아래 주석 해제
      4. DATA_ADAPTER_TYPE=postgresql 설정

    테이블 DDL (참고):
      CREATE TABLE weekly_campaigns (
        id               TEXT,
        week             TEXT,
        campaign_name    TEXT,
        segment          TEXT,
        channel          TEXT,
        region           TEXT,
        status           TEXT,
        order_date       DATE,
        spend_estimate   NUMERIC,
        conversions      NUMERIC,
        conversion_value NUMERIC,
        session_source   TEXT,
        PRIMARY KEY (id, week)
      );
      CREATE INDEX idx_campaigns_week ON weekly_campaigns (week);
    """

    DB_TYPE = os.getenv("DB_TYPE", "postgresql")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "5432"))
    DB_NAME = os.getenv("DB_NAME", "marketing_analytics")
    DB_USER = os.getenv("DB_USER", "edmond")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")

    def __init__(self) -> None:
        # ──── DB 연결 활성화 시 아래 주석 해제 ────────────────────────────
        # from sqlalchemy import create_engine, text
        # self.engine = create_engine(
        #     f"{self.DB_TYPE}://{self.DB_USER}:{self.DB_PASSWORD}"
        #     f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}",
        #     pool_pre_ping=True,
        # )
        # print(f"✅ DB Connected: {self.DB_TYPE}@{self.DB_HOST}/{self.DB_NAME}")
        # ──────────────────────────────────────────────────────────────────
        raise NotImplementedError(
            "DatabaseAdapter is not yet configured.\n"
            "Set DB_HOST / DB_PORT / DB_NAME / DB_USER / DB_PASSWORD environment variables,\n"
            "uncomment the SQLAlchemy code in __init__, and install the required driver.\n"
            "Then set DATA_ADAPTER_TYPE=postgresql (or mysql) to activate."
        )

    def _conn_str(self) -> str:
        return (
            f"{self.DB_TYPE}://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    def list_available_weeks(self) -> List[str]:
        # with self.engine.connect() as conn:
        #     result = conn.execute(text("SELECT DISTINCT week FROM weekly_campaigns ORDER BY week"))
        #     return [row[0] for row in result]
        raise NotImplementedError

    def load_week(self, week: str) -> pd.DataFrame:
        # return pd.read_sql(
        #     "SELECT * FROM weekly_campaigns WHERE week = :week",
        #     self.engine,
        #     params={"week": week},
        # )
        raise NotImplementedError

    def load_all(self) -> pd.DataFrame:
        # return pd.read_sql("SELECT * FROM weekly_campaigns ORDER BY week", self.engine)
        raise NotImplementedError

    def health_check(self) -> Dict:
        return {
            "type": self.DB_TYPE,
            "host": self.DB_HOST,
            "port": self.DB_PORT,
            "database": self.DB_NAME,
            "status": "not_configured",
            "note": "Set DATA_ADAPTER_TYPE + DB_* environment variables to activate.",
        }


# ---------------------------------------------------------------------------
# 팩토리 함수
# ---------------------------------------------------------------------------

def get_adapter(adapter_type: Optional[str] = None) -> DataAdapter:
    """
    데이터 어댑터 팩토리.

    환경변수 DATA_ADAPTER_TYPE:
      'csv'          (기본) — Dataset/weekly/*.csv 로드
      'postgresql'   — PostgreSQL 연결 (DatabaseAdapter 필요)
      'mysql'        — MySQL 연결 (DatabaseAdapter 필요)

    Args:
        adapter_type: 어댑터 유형 문자열 (None이면 환경변수 자동 참조)

    Returns:
        DataAdapter 인스턴스
    """
    t = adapter_type or os.getenv("DATA_ADAPTER_TYPE", "csv")

    if t == "csv":
        # Docker 볼륨 마운트 경로 우선, 없으면 로컬 개발 경로 사용
        weekly_dir = Path(os.getenv("WEEKLY_DIR", "/data/Dataset/weekly"))
        if not weekly_dir.exists():
            weekly_dir = (
                Path(__file__).parent.parent.parent / "Dataset" / "weekly"
            )
        adapter = CSVAdapter(weekly_dir)
        # 초기 로드 표시 — 현재 파일들을 "이미 로드됨"으로 마킹
        adapter.mark_loaded()
        return adapter

    elif t in ("postgresql", "mysql", "db"):
        return DatabaseAdapter()

    else:
        raise ValueError(
            f"Unknown DATA_ADAPTER_TYPE: '{t}'. "
            "Supported: 'csv', 'postgresql', 'mysql'."
        )
