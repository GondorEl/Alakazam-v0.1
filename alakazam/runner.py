"""Local-only adapter to poke-env; imports the dependency only at runtime."""
import asyncio
from dataclasses import asdict
from .core import RunConfig, append_result, local_server_ready, make_run_dir, summarize, write_json

async def run(config: RunConfig):
    config.validate()
    if not local_server_ready():
        raise RuntimeError('Local port 8000 is unavailable. Start your local Showdown server on 127.0.0.1:8000.')
    try:
        from poke_env import LocalhostServerConfiguration
        from poke_env.player import RandomPlayer, MaxBasePowerPlayer
    except ImportError as exc:
        raise RuntimeError('poke-env not installed. Install requirements.txt in your existing virtual environment.') from exc
    run_dir = make_run_dir(config.output)
    options = dict(battle_format=config.battle_format,
                   server_configuration=LocalhostServerConfiguration,
                   max_concurrent_battles=1, start_timer_on_battle_start=False)
    classes = {'random': RandomPlayer, 'power': MaxBasePowerPlayer}
    if 'heuristic' in (config.agent, config.opponent_agent):
        from .strategy import make_player_class
        classes['heuristic'] = make_player_class()
    if 'damage' in (config.agent, config.opponent_agent):
        from .damage import make_damage_player_class
        classes['damage'] = make_damage_player_class(config.battle_format)
    if 'speed' in (config.agent, config.opponent_agent):
        from .speed import make_speed_player_class
        classes['speed'] = make_speed_player_class(config.battle_format)
    if 'speed_safe' in (config.agent, config.opponent_agent):
        from .speed_safe import make_safe_speed_player_class
        classes['speed_safe'] = make_safe_speed_player_class(config.battle_format)
    if 'tactics' in (config.agent, config.opponent_agent):
        from .tactics import make_tactical_player_class
        classes['tactics'] = make_tactical_player_class(config.battle_format)
    if 'mechanics' in (config.agent, config.opponent_agent):
        from .mechanics import make_mechanics_player_class
        classes['mechanics'] = make_mechanics_player_class(config.battle_format)
    if 'mega' in (config.agent, config.opponent_agent):
        from .mega import make_mega_player_class
        classes['mega'] = make_mega_player_class(config.battle_format)
    if 'preview' in (config.agent, config.opponent_agent):
        from .preview import make_preview_player_class
        classes['preview'] = make_preview_player_class(config.battle_format)
    agent_class = classes[config.agent]
    # No credentials, public server, or ladder matchmaking in this release.
    players = []
    rows = []
    state = 'interrupted'
    # Avoid saving imported team text unnecessarily; teams stay in the original files.
    settings = {k: v for k, v in asdict(config).items() if k not in ('team', 'opponent_team', 'output')}
    def save_summary():
        write_json(run_dir / 'summary.json', {**settings, **summarize(rows), 'status': state})
    save_summary()
    try:
        agent = agent_class(**options, team=config.team)
        players.append(agent)
        if config.agent in ('heuristic','damage','speed','speed_safe','tactics','mechanics','mega','preview'):
            agent.decision_path = run_dir / 'decisions.jsonl'
        opponent = classes[config.opponent_agent](**options, team=config.opponent_team)
        if config.opponent_agent in ('heuristic','damage','speed','speed_safe','tactics','mechanics','mega','preview'):
            opponent.decision_path = run_dir / 'opponent-decisions.jsonl'
        players.append(opponent)
        seen = set()
        for i in range(config.count):
            print(f'Battle {i+1}/{config.count} ...', flush=True)
            await asyncio.wait_for(agent.battle_against(opponent, n_battles=1), timeout=config.timeout)
            for tag, battle in agent.battles.items():
                if tag in seen or not battle.finished:
                    continue
                seen.add(tag)
                row = append_result(run_dir / 'battles.jsonl', tag, battle.won, battle.turn)
                rows.append(row)
                print(f"  {row['outcome'].upper()} after {row['turns']} turns", flush=True)
            if len(rows) != i + 1:
                raise RuntimeError('Expected one new finished battle. See console and saved summary.')
            save_summary()
        state = 'completed'
    finally:
        save_summary()
        for player in players:
            try:
                await asyncio.wait_for(player.ps_client.stop_listening(), timeout=5)
            except Exception as exc:
                print(f'Listener cleanup warning: {exc}')
        print(f'Results: {run_dir.resolve()}', flush=True)
    return summarize(rows)
