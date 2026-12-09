$env:TEMP = 'D:\dev-cache\temp'
$env:TMP = $env:TEMP
$env:npm_config_cache = 'D:\dev-cache\npm'
$env:npm_config_prefix = 'D:\dev-tools\npm-global'
$env:npm_config_userconfig = 'D:\dev-tools\npmrc'
$env:PIP_CACHE_DIR = 'D:\dev-cache\pip'
$env:PLAYWRIGHT_BROWSERS_PATH = 'D:\dev-cache\playwright'
$env:POETRY_CACHE_DIR = 'D:\dev-cache\poetry'
$env:HF_HOME = 'D:\dev-cache\huggingface'
New-Item -ItemType Directory -Force $env:TEMP, 'D:\dev-tools' | Out-Null
