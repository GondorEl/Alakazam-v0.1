"""Command-line interface for Alakazam V0.4.0."""
import argparse
import asyncio
import importlib.metadata
import shutil
import sys
from pathlib import Path
from . import __version__
from .core import RunConfig, RANDOM_FORMAT, CHAMPIONS_FORMAT, read_team, local_server_ready


def doctor():
    print(f'Alakazam {__version__} | Python {sys.version.split()[0]}')
    try:
        print('poke-env:', importlib.metadata.version('poke-env'))
        from poke_env import LocalhostServerConfiguration
        from poke_env.player import RandomPlayer, MaxBasePowerPlayer
        dependency_ok = True
    except (ImportError, importlib.metadata.PackageNotFoundError) as exc:
        print(f'poke-env unavailable: {exc}')
        dependency_ok = False
    for command in ('node', 'git'):
        print(f'{command}: {shutil.which(command) or "NOT FOUND"}')
    ready = local_server_ready()
    print('Local port 8000:', 'OPEN (not yet a verified Showdown connection)' if ready else 'CLOSED')
    print('Diagnostics:', 'PASS (port and dependency checks)' if dependency_ok and ready else 'FAIL')
    return 0 if dependency_ok and ready else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog='Alakazam', description='Private local Pokémon battle agent')
    parser.add_argument('--version', action='version', version=__version__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('doctor', help='Check dependencies and local server port')
    for name in ('smoke', 'battle'):
        p = sub.add_parser(name, help='Run local random doubles' if name == 'smoke' else 'Run a local custom-team match')
        p.add_argument('--count', type=int, default=1)
        p.add_argument('--agent', choices=('random', 'power', 'heuristic', 'damage', 'speed', 'speed_safe','tactics','mechanics','mega','preview'), default='heuristic')
        p.add_argument('--opponent-agent', choices=('random','power','heuristic','damage','speed','speed_safe','tactics','mechanics','mega','preview'), default='random')
        p.add_argument('--timeout', type=int, default=300, help='Seconds allowed per battle')
        p.add_argument('--output', type=Path, default=Path('runs'))
        if name == 'battle':
            p.add_argument('--format', default=CHAMPIONS_FORMAT)
            p.add_argument('--team', required=True)
            p.add_argument('--opponent-team', required=True)
    args = parser.parse_args(argv)
    if args.command == 'doctor':
        return doctor()
    try:
        cfg = RunConfig(battle_format=getattr(args, 'format', RANDOM_FORMAT), count=args.count,
                        agent=args.agent, team=read_team(getattr(args, 'team', None)),
                        opponent_team=read_team(getattr(args, 'opponent_team', None)),
                        timeout=args.timeout, output=args.output, opponent_agent=args.opponent_agent).validate()
        from .runner import run
        summary = asyncio.run(run(cfg))
        print(f"Completed {summary['completed']} | Wins {summary['wins']} | Losses {summary['losses']} | Ties {summary['ties']}")
        return 0
    except KeyboardInterrupt:
        print('Stopped by user. Completed results are retained.', file=sys.stderr)
        return 130
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
