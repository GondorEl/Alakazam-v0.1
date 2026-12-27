"""Create an explicit loopback-only local server configuration."""
from pathlib import Path
root = Path(__file__).resolve().parent / 'pokemon-showdown' / 'config'
sample = root / 'config-example.js'
config = root / 'config.js'
marker = '// Alakazam local-only configuration'
if not config.exists():
    config.write_text(sample.read_text(encoding='utf-8') + '\n', encoding='utf-8')
text = config.read_text(encoding='utf-8')
# Append last so these values override earlier exports; repeat safely.
if marker in text:
    text = text.split(marker, 1)[0]
config.write_text(text.rstrip() + '\n\n' + marker + '\nexports.bindaddress = "127.0.0.1";\nexports.port = 8000;\n', encoding='utf-8')
print('Configured Showdown for 127.0.0.1:8000 only.')
