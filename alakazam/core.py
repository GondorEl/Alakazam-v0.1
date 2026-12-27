"""Dependency-free configuration, team loading and results storage."""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import socket
import uuid

RANDOM_FORMAT = 'gen9randomdoublesbattle'
CHAMPIONS_FORMAT = 'gen9championsvgc2026regmd'

@dataclass(frozen=True)
class RunConfig:
    battle_format: str = RANDOM_FORMAT
    count: int = 1
    agent: str = 'power'
    team: str | None = None
    opponent_team: str | None = None
    timeout: int = 300
    output: Path = Path('runs')
    opponent_agent: str = 'random'

    def validate(self):
        if not re.fullmatch(r'[a-z0-9]+', self.battle_format):
            raise ValueError('Format must be a lowercase Showdown format ID.')
        if not 1 <= self.count <= 1000:
            raise ValueError('Choose 1–1000 battles per session.')
        if self.agent not in ('random', 'power', 'heuristic', 'damage', 'speed', 'speed_safe','tactics','mechanics','mega','preview') or self.opponent_agent not in ('random', 'power', 'heuristic', 'damage', 'speed', 'speed_safe','tactics','mechanics','mega','preview'):
            raise ValueError('Unknown agent.')
        if self.timeout < 10:
            raise ValueError('Timeout must be at least 10 seconds per battle.')
        if self.battle_format == RANDOM_FORMAT:
            if self.team or self.opponent_team:
                raise ValueError('Random doubles generates its own teams; omit team files.')
        elif not self.team or not self.opponent_team:
            raise ValueError('Custom formats require both team files (or use the same file twice).')
        return self


def read_team(path: str | None) -> str | None:
    if path is None:
        return None
    raw = Path(path).read_text(encoding='utf-8-sig').strip()
    if not raw or not any(line.lstrip().startswith('- ') for line in raw.splitlines()):
        raise ValueError(f'{path}: expected a nonempty Showdown text export with moves.')
    return raw + '\n'


def local_server_ready() -> bool:
    try:
        with socket.create_connection(('localhost', 8000), timeout=2):
            return True
    except OSError:
        return False


def make_run_dir(root: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path = root / f'{stamp}-{uuid.uuid4().hex[:8]}'
    path.mkdir(parents=True, exist_ok=False)
    return path


def write_json(path: Path, data: dict):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def append_result(path: Path, battle_id: str, won: bool | None, turns: int):
    outcome = 'win' if won is True else 'loss' if won is False else 'tie'
    row = {'battle_id': battle_id, 'outcome': outcome, 'turns': turns}
    with path.open('a', encoding='utf-8') as file:
        file.write(json.dumps(row) + '\n')
    return row


def summarize(rows: list[dict]) -> dict:
    total = len(rows)
    wins = sum(r['outcome'] == 'win' for r in rows)
    losses = sum(r['outcome'] == 'loss' for r in rows)
    ties = sum(r['outcome'] == 'tie' for r in rows)
    return {'completed': total, 'wins': wins, 'losses': losses, 'ties': ties,
            'win_rate': wins / total if total else None}
