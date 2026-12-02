# PowerShell equivalent of tools/env.sh
#   . .\tools\env.ps1

$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:MEDIA_ROOT = $Root
$env:PATH = "$Root\tools\bin;$Root\tools\node\node_modules\.bin;$Root\tools\venv\Scripts;$env:PATH"
$env:VIRTUAL_ENV = "$Root\tools\venv"
$env:npm_config_prefix = "$Root\tools\node"
$env:npm_config_cache = "$Root\tools\cache\npm"
$env:PIP_CACHE_DIR = "$Root\tools\cache\pip"
$env:U2NET_HOME = "$Root\tools\models\u2net"
