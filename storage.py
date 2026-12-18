"""SQLite connections and deterministic fixture initialization."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

from asset_domain import SNAPSHOT, SOURCE, iso_utc


@contextmanager
def connect(path, *, readonly=False):
    target = Path(path).resolve().as_uri() + "?mode=ro" if readonly else str(path)
    db = sqlite3.connect(target, uri=readonly)
    db.row_factory = sqlite3.Row
    try:
        db.create_function('iso_utc', 1, iso_utc, deterministic=True)
        db.execute('PRAGMA foreign_keys=ON')
        with db:
            yield db
    finally:
        db.close()


def initialize(path):
    """Build a deterministic synthetic dataset; never overwrite an existing dataset."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS assets (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, group_name TEXT NOT NULL,
                region TEXT NOT NULL, source_status TEXT NOT NULL, x INTEGER, y INTEGER,
                observed_at TEXT, value REAL, unit TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS measurements (
                asset_id TEXT NOT NULL REFERENCES assets(id), timestamp TEXT NOT NULL,
                value REAL, PRIMARY KEY(asset_id,timestamp));
            CREATE TABLE IF NOT EXISTS records (
                id TEXT PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(id),
                timestamp TEXT NOT NULL, stage TEXT NOT NULL, title TEXT NOT NULL,
                result TEXT NOT NULL, note TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS record_lookup ON records(asset_id,stage,timestamp);
            CREATE INDEX IF NOT EXISTS measurement_chronology ON measurements(asset_id,iso_utc(timestamp),timestamp);
            CREATE INDEX IF NOT EXISTS record_chronology ON records(iso_utc(timestamp) DESC,timestamp DESC,id);
            CREATE INDEX IF NOT EXISTS asset_record_chronology ON records(asset_id,iso_utc(timestamp) DESC,timestamp DESC,id);
        ''')
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM metadata WHERE key=?', ('seed_version',)).fetchone():
            return
        now = datetime.fromisoformat(SNAPSHOT)
        items = [
            ('P-01', '保护棚模块 01', '保护棚', '上层 A 区', '使用中', 120, 80, 2, 34.2),
            ('P-02', '保护棚模块 02', '保护棚', '上层 B 区', '待复核', 340, 80, 3, 35.1),
            ('P-03', '保护棚模块 03', '保护棚', '上层 C 区', '已就位', 560, 80, 35, 33.8),
            ('D-01', '吊盘模块 01', '吊盘', '下层 A 区', '使用中', 120, 250, 1, 32.4),
            ('D-02', '吊盘模块 02', '吊盘', '下层 B 区', '已就位', 340, 250, 2, 0.0),
            ('D-03', '吊盘模块 03', '吊盘', '下层 C 区', '未填报', 560, 250, None, None),
        ]
        for index, (aid, name, group, region, status, x, y, age, value) in enumerate(items):
            observed = (now - timedelta(minutes=age)).isoformat() if age is not None else None
            db.execute('INSERT INTO assets VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (aid, name, group, region, status, x, y, observed, value, '°C'))
            # P-03 ends at its old observation; missing samples are explicit SQL NULLs.
            end = datetime.fromisoformat(observed) if observed else now
            for j in range(24):
                ts = end - timedelta(minutes=5*(23-j))
                val = None if value is None or j in (7,8) else round(value+(j%5-2)*0.15, 2)
                if j == 23:
                    val = value
                db.execute('INSERT INTO measurements VALUES (?,?,?)', (aid, ts.isoformat(), val))
            for j, (stage, title, result) in enumerate([
                ('组装', '模块信息登记', '已记录'), ('检查', '连接部位检查记录', '已记录'),
                ('就位', '区域与构件对应确认', '已记录'), ('使用', '作业阶段信息更新', '已记录'),
                ('检查', '阶段复核记录', '待复核' if aid == 'P-02' else '已记录'),
            ]):
                ts = now - timedelta(minutes=120-j*20-index)
                db.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?)',
                           (f'R-{aid}-{j+1:02d}', aid, ts.isoformat(), stage, title, result,
                            '用于验证构件关联与记录检索；不代表现场检查结论。'))
        db.executemany('INSERT INTO metadata VALUES (?,?)',
                       [('seed_version','1'), ('snapshot',SNAPSHOT), ('source',SOURCE)])


